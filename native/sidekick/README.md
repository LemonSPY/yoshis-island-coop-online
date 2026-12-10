# Native Sidekick checkpoint bridge

These files are hand-written framework source overlays for the pinned
snesrecomp and recomp-ui revisions in framework_pins.txt, on top of the Yoshi
co-op integration. They contain no generated game code or ROM data.

In the online CMake block, set the source-specific property:

```
set_source_files_properties(${SNESRECOMP_ROOT}/runner/src/netplay/snes_netplay.c
  PROPERTIES COMPILE_DEFINITIONS SNESRECOMP_SIDEKICK_STATE_ABI="yi-native-v2-exec1")
```

Keep the short lobby identity, online/ICE flags and release build identity.
The title adapter's co-op state is part of snapshots. Any incompatible change
to that state or the engine snapshot layout must change the compiled ABI and
manifest state_abi together. Only claim an ABI after restore testing.

The local session directory receives atomic status.json and accepts ready.json
with prepared, target, fingerprint and ABI. It does not expose arbitrary RAM or
controller writes. Native peer commands implement readiness probing, matched
frame hold, private slot-19 save/reconciliation, durable checkpoint commit and
agreed exit. The private filename is sidekick-update.sav; normal numbered slots
are untouched. Readiness probes defer without blocking simulation admission;
real state transfers still stall simulation normally.

On restart the launcher supplies SIDEKICK_AUTO_ROLE, SIDEKICK_AUTO_ROOM,
SIDEKICK_AUTO_PASSWORD and SIDEKICK_RESUME_FILE. Saved device authentication
creates/joins the same private online room; both peers ready automatically.
Existing snapshot transfer loads the host's backed-up state and resets the
input epoch before gameplay resumes. Never distribute netplay_secret or logs
containing account or TURN credentials. Saved authentication is local only.

Preview 5 adds a bounded local control inbox (`control.txt`) for states, exit
and lobby, with correlated `control-result.json` acknowledgments. Commands run
on the main loop; nested save/lobby menus also service exit/lobby requests.
Exit checkpoints use the normal snapshot format and atomic replacement, outside
the user's numbered slots. Sidekick copies them into durable checkpoint storage.
The online host restores its lobby checkpoint through the existing synchronized
snapshot transfer. A volume-only inbox accepts integers 0..100 and updates the
local output mixer independently of simulation state. No arbitrary paths, key
injection or memory writes are accepted through these controls.

## Boss-platform revive diagnostic and fallback (untested; not claimed fixed)

Problem: a downed player revives only when `safe_anchor(teammate)` holds (words
`0xc0, 0xac, 0x1ae, 0x102, 0xae` of the teammate's actor block all zero). On
boss platforms (sprite platforms) one of them reportedly never clears, so the
downed player never returns and nothing times out.

Change (`native/yi_coop_native.c`):

- `recovery_ticks` now counts past 120 (cap 240) instead of stopping at 120.
- When it reaches 120 and the safe revive has not happened, one line is logged
  per stuck episode: `[yi-coop] revive stuck pN mode=.. wram218=..(level-id-unverified) teammate_free=.. anchor sr c0=.. ac=.. 1ae=.. 102=.. ae=.. pos=x,y`.
  `wram218` is a guessed level-id candidate, not a verified address; the boss
  name you report matters more.
- From tick 120 the counter advances only on frames where the teammate is not
  also recovering and is alive and not dying (`0x1ae == 0` and `0xac < 6`, the
  same fields `freeze_actor`, `death_hook` and `sprite_start` already use). Any
  other frame holds it at 120. At 240 the existing `revive()` runs on the
  teammate (invincibility timer 120 is set by `revive()`), logging
  `fallback revive after 120 frames`.
- Solo play, the stock death path (`death_hook`, `team_death`) and the safe
  revive at tick >= 20 are unchanged.
- There is no direct pit detector. The 120-frame "alive and not dying" window
  is the pit guard: a teammate falling into a pit dies inside it, which makes
  it recovering and restarts the wait. This is a proxy, not proven.

**State ABI:** no change. `CoopNative` layout, `sizeof(s)` and the `YCO1`
header are untouched (only the value range of an existing field grew), so
`SNESRECOMP_SIDEKICK_STATE_ABI` and the manifest `state_abi` stay
`yi-native-v2-exec1`. Behaviour differs, so both peers must run the same build
(the existing build-version check already enforces that). If a later change
adds a field to `CoopNative`, change the compiled ABI and manifest `state_abi`
together after restore testing.

### Owner test steps (PC with the ROM and build tools)

1. Build the port with this file and run two instances (host + guest, or two
   local processes) with the log captured (`game.log` in the session folder, or
   stderr).
2. Go to a boss with a platform that carries the players (the one that
   reproduced the bug; note its name and world/level).
3. Let player 2 die (or hold the down-button recovery, `0x20`) while player 1
   stands on the boss platform. Stay alive on the platform. Repeat with player
   1 down and player 2 standing.
4. Expected if the diagnostic is right: about 2 s after going down (120 frames)
   a `[yi-coop] revive stuck` line; about 2 s later (240 frames total) a
   `fallback revive after 120 frames` line, and the downed player returns
   with blinking invincibility.
5. Also check: normal (non-boss) revive still prints
   `recovered on teammate footing` within about 20 frames; solo play; a death
   where both players die (team retry); the teammate dying into a pit while the
   other waits (must not produce a fallback revive onto the falling teammate).
6. Send back: boss name and level, which player was down, and every
   `[yi-coop] revive stuck` and `fallback revive` line from the log. The five
   `c0/ac/1ae/102/ae` values say which term blocks and decide whether the
   fallback should become a targeted fix.
7. Run a two-process replay/hash comparison for desync before trusting it
   online; none was run here.
