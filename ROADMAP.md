# SplitSync roadmap

The task list for development. Order is priority. Detail and history stay in `SPLITSYNC_BACKLOG.md`.
Recalculate the block below with `python tools/loopbot/roadmap.py update`; don't edit its numbers by hand.

- `- [ ]` open, `- [x]` done (the script adds the time stamp).
- `(blocked: reason)` at the end of a line: can't be built yet. Skip it.

## Projection & Metrics
STATE: RUNNING
BLOCKER_REASON:
Active phase: 2. New UI becomes the real app
Tasks: 10 / 31 done
Velocity: 11.1 tasks/hour
Phase ETA: ~27 min of loop time
Release ETA: ~1.2 h of loop time (+8 blocked)
Updated: 2026-12-10 02:23

## Phase 1: Consolidate
- [x] Push the new-UI restyle ✓pre
- [x] Merge pull requests #32, #33 and the last file-sharing commit; close the rest ✓pre
- [x] Delete old branches and stale docs; write the development rules ✓pre
- [x] Release 0.3.0-preview.15 (file sending) ✓pre

## Phase 2: New UI becomes the real app
- [x] Package the new UI and Qt WebEngine into the installers (build `sidekick/ui` in `release.yml`, drop the spec excludes, smoke test `--new-ui` in the packaged app) ✓2026-12-10T01:56
- [x] Wire the new UI's sign-up screen to the site (issue #31 contract) ✓2026-12-10T02:01
- [x] Wire the new UI's profile setup screen to the site (issue #31 contract) ✓2026-12-10T02:08
- [x] Game folder scan: backend that matches known games by file hash, local only ✓2026-12-10T02:12
- [x] Game folder scan: show found games in My Games with Add / Review ✓2026-12-10T02:19
- [x] Game folder scan: use it in the games-folder step of profile setup ✓2026-12-10T02:23
- [ ] Profile page in the new UI
- [ ] Invites inbox in the new UI, behind a feature flag until the site has invites
- [ ] Room lobby screen in the new UI, behind a feature flag where it needs the site
- [ ] Confirm the packaged new UI passes `release.yml` on macOS and Linux (manual run, builds only) (blocked: needs main pushed)
- [ ] Make the new UI the default (old window stays reachable by a flag)
- [ ] Delete the old Qt window once the new UI covers every feature it had

## Phase 3: Social
- [ ] Open a `for-web` issue with the API contract for friend accounts, presence and invites
- [ ] Client friends interface with a local fake provider, behind a feature flag
- [ ] Connect friends and online status to the site (blocked: site friend API)
- [ ] One-tap invites (blocked: site invite API)
- [ ] Host's room settings shown live to everyone in the room
- [ ] Hand host to the next player when the host leaves

## Phase 4: Polish and services
- [ ] Open a `for-web` issue with the metadata proxy contract (`docs/gui.md` 5b)
- [ ] Real game covers and ratings through the site (blocked: metadata proxy)
- [ ] Shared cloud saves per `docs/saves.md` (blocked: account deletion, #20)
- [ ] Password reset from the launcher (blocked: email provider, #2)

## Phase 5: More games and platforms
- [ ] Super Mario World co-op through a Co-op Lab profile
- [ ] Wii/Dolphin: bring the spike (`spike/wii-libretro`) to a decision and a plan
- [ ] In-game menu (`docs/game-menus.md`)
- [ ] Public rooms (blocked: site lobby API)
- [ ] Code signing (blocked: owner decision)

## Waiting on you
- [ ] Push `main` and run the Release workflow by hand (or say the loop may), to check the new UI on macOS and Linux
- [ ] Pick an email provider and sending domain for password reset (#2)
- [ ] Confirm the owner account so the mods key can upload (#12)
- [ ] Create the code-patch signing key
- [ ] Decide whether to pay for code signing
- [ ] Decide how new players get the Yoshi game
- [ ] Run the Yoshi boss-platform revive test on your PC (`docs/coop-lab.md`)
- [ ] Update an installed preview.14 to 15 and say whether it worked
- [ ] Send a file between two real accounts on two home networks
