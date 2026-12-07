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
