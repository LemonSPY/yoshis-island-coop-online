# Launcher redesign concept: glass shell

**Status:** design proposal for discussion. Nothing here is implemented. Friends, parties, host settings sync,
host migration and shared saves need the site/API work in [site-and-api.md](../site-and-api.md) and the save
contract in [saves.md](../saves.md) before any of them can ship. Screens use placeholder game names and the
original `island-gateway.png` art.

| Screen | File |
| --- | --- |
| Home | `1-home.png` |
| Lobby (guest view, right after a host change) | `2-lobby.png` |
| Saves (shared-save conflict) | `3-saves.png` |
| Controls (overlay on the lobby) | `4-controls.png` |

## Visual direction

- **Glass over the game.** The backdrop is the selected game's art, heavily blurred and tinted by two or three
  color blobs. Each game themes the whole app without new chrome. Panels are frosted (`blur 26px`,
  `saturate 170%`), with a 1 px light border and a top-edge highlight. There are three levels: panel → card → inset well.
- **One accent does the work.** Mint is reserved for go actions (Play, Ready, Join, Add) and good status. Coral is
  for leaving and conflicts. Amber is for "something changed / waiting". Everything else is neutral glass.
- **Big targets, few of them.** One primary button per area. Everything is usable with a controller: the
  top nav, dock and party bar form three focus rows, and LB/RB switch tabs.
- In Qt this maps to a blurred `QGraphicsScene` backdrop (already used for the splash) plus semi-transparent
  painted panels. True per-panel backdrop blur needs a render-to-texture pass or a pre-blurred backdrop sampled
  under each panel. Prototype that first, because it decides how "glassy" the app can get.

## Layout: three things that never move

```
┌ Top bar: logo · Home Library Lobby● Saves · search (Ctrl K) · 🎮 🔔 ⚙ · you ┐
├──────────────────────────── main ─────────────────────────┬── Friends dock ┤
│  changes with the tab                                     │  always there  │
├──────────────────────────── Party bar ───────────────────────────────────── ┤
│ game · your party / room slots · readiness checks · primary action          │
└─────────────────────────────────────────────────────────────────────────────┘
```

1. **Friends dock (right, always visible, collapsible to an avatar strip).** Friends drive everything: co-op, save
   sharing, joining. Grouped as *Playing now → Online → Offline → Requests*, each row with one contextual action
   (Join their room / Invite to yours / accept). Add by friend code at the top. Your own code is pinned at the bottom.
2. **Party bar (bottom, always visible).** Who you're about to play with, from any screen. It shows the game, player
   slots with seat (P1/P2) and device, and the three gating checks (**same build + protocol**, **same save
   revision**, **latency**). The primary action changes with state: *Play together* → *I'm ready* → *Start* (host,
   all ready) → *Rejoin*. When the checks fail, the button explains why instead of starting (e.g. "Jordan needs build 0.3.1").
3. **Top bar.** Four destinations only. Settings, notifications and the controller test are icons. Search finds games,
   friends and rooms.

## What's up front and what hides

| Up front (one click, always visible) | One level down | Tucked into Settings ⚙ |
| --- | --- | --- |
| Play together / Play solo / Host | Library management (add build, covers, packages) | Account, sign-out, export/delete |
| Friends + presence + Join/Invite | Full save history and restore | Updates channel, What's new history |
| Party / room slots and readiness | Room browser (public rooms) | Diagnostics, save logs for bug report |
| Shared-save status (synced / pull / conflict) | Per-game controls (F1 / 🎮 / in-game) | Default input delay, network/region |
| Who is host, what the host changed | Audio, display, latency per game | Storage paths, backups location |
| Update notice (idle only, never in a match) |  | Package owner tools (owner only) |

Rule of thumb: if it changes **who you play with** or **whether you can start**, it is up front. If it changes **how
the game feels for you**, it is one click away from anywhere (including in-game). If you set it once, it lives in Settings.

## Lobby and host settings

- **Room settings are one shared card.** Everyone sees the same values live. Only the host can edit, and guests see a
  lock and a short reason. Proposed settings: game and build (required match), which save to play (host picks
  shared revision / fresh / host's own), input delay, who can pause, privacy (friends / invite / public),
  spectators, drop handling (pause and wait N s), and host-leaves behavior.
- **Changes are announced.** A changed setting glows amber for a few seconds with "Changed by Mia · 8 → 6", and a
  line appears in the room feed. Any change to delay, save or build **clears everyone's Ready**, so nobody
  starts on terms they didn't see.
- **Host migration.** When the host leaves, host passes to the next player in join order. Settings carry over,
  a banner says who the host is now, and Ready resets. If the only remaining player is a guest, they become host
  of the same room. Mid-match, the match pauses (drop handling) instead of migrating. That needs a
  game-port decision first and is out of scope until the port supports it.
- **"Your seat"** is the per-player strip under the host card: input device, volume, edit bindings. These never need the host.

## Saves

- A **shared save** has members (friends), one authoritative revision, and a timeline. Writes are accepted only on
  top of the expected revision (see [saves.md](../saves.md)).
- Offline play on a shared save creates a branch. On reconnect, the conflict card shows **both** versions with
  progress summaries. The player picks which continues, and the other stays as a named backup. Never auto-discard.
- Home shows the two most relevant shared saves with one status pill each (*Synced*, *Pull*, *Conflict*).
- Local backups (already shipped) appear as the "Only you" group and are unaffected.

## Controls

- Opens over whatever you're doing (F1, the 🎮 top-bar button, or the in-game overlay) and returns you there.
- Per game, per player seat, per device. It has a live controller diagram (press a button to see it light up), a binding
  table with primary and alt, listen state for rebinding, and conflict detection with a plain-language fix.
- It always keeps a way back: the overlay binding and confirm/back cannot both be unbound.

## Suggested build order

1. Glass shell + top bar + Settings re-home (no new features, all current screens moved in).
2. Party bar driven by the existing room flow (build/protocol checks already exist in the client).
3. Controls overlay (shared with the in-game menu spec in [game-menus.md](../game-menus.md)).
4. Friends dock, once the site has friend invite/accept/revoke and presence.
5. Shared saves UI, once cloud saves and compare-and-swap revisions pass an end-to-end check.

## Open questions

- Does the dock collapse automatically on smaller windows (< 1280 px) or only by the user?
- Is public room browsing needed at launch, or are friends/invite-only rooms enough?
- Couch co-op: should a second local controller appear as a party slot ("Couch player 2")? The concept assumes yes.
- Does the host's chosen save always win, or must every member approve playing a save they share?

## Regenerating

`python source/build.py` writes the HTML into `source/`. Then run `node source/shoot.js <this folder> 2` (requires Playwright).
