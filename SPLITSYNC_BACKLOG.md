# SplitSync backlog and handoff

## Now (2026-12-10)

- `main` holds everything: file sharing, the new web UI (`--new-ui`, build with `npm ci && npm run build`
  in `sidekick/ui`; not in the installers yet) and Co-op Lab.
- 0.3.0-preview.15 is **not released**; `launcher.latest` stays at preview.14 until it is tagged.
- The Yoshi boss-platform revive change in `native/yi_coop_native.c` has never been built or run.
- New UI still to do: wire sign-up and profile to the site, ROM folder scan, package it with the installers.
- Wii spike: local branch `spike/wii-libretro` only, not merged.

Status: site/account foundation shipped; all remaining client work is deferred to Claude. Use the current handoff at the end of this file. Earlier sections preserve the original product brief and Claude's progress record.

## Ownership and order

1. **Claude, separate branch/worktree:** commit current client changes, then implement client and game-facing items below. Keep existing two-player game ports and working saves intact.
2. **Codex, after that commit:** pull the new base; write the durable development, launch, menu, save, update, compatibility, and multiplayer design documents; rename repository and product references to SplitSync; create original logo and site styling; build the site and account foundation. Coordinate API contracts before either side implements cloud saves or login integration.
3. **Integration:** merge one side into the other, resolve conflicts, test with disposable data and two distinct accounts, then publish only after the integrated behavior is verified. A documentation entry is not evidence that a feature works.

## Original client brief (historical; remaining work is backlogged)

- Keep one portable, cross-platform source client and terminal interface. Share settings and core operations between GUI and terminal. Keep the no-packaged-EXE direction and OS-specific start scripts.
- Add an accessible startup flow: SplitSync name, original placeholder logo and credits, a loading indicator visible for at least three seconds, fade to black, then LemonSPY logo and “By LemonSPY” card with a Game Boy-inspired text reveal, then the client. Make animation skippable or reduced-motion aware after the required startup work completes. Do not delay an actionable error behind animation.
- Implement first-run login/signup UI and session handling against the agreed site API. Store credentials securely; never write passwords or tokens into logs. Offline behavior and account recovery need a defined policy before enforcing sign-in.
- Add update checks on launch and during idle. Show an idle-only, cancellable countdown for optional updates. Required updates must explain why play is blocked. Never interrupt an active game or an unsaved change for an optional update.
- Stage and verify updates before applying them; show a progress bar and `downloaded MB / total MB`; support retry and permitted skip; preserve the prior working version and roll back on corruption, failed verification, lost network, or failed launch. Relaunch only if replaced loading files require it. Define atomicity and rollback per OS.
- Maintain a machine-readable version/compatibility manifest and human-readable change log for each release. Permit incompatible clients into a lobby for communication, but block game launch with a clear required-version message. Check game build and co-op protocol compatibility, not only launcher version.
- Keep current game settings and save controls reachable in both GUI and terminal. Add mappings, volume, latency/FPS options, and host preferences through shared state where supported by the game ports. Label unsupported controls honestly.
- Add local save change detection, portable saves, Documents-folder backups, restore/list actions, and corruption handling. Preserve actual save data during updates. Cloud sync and friend sharing wait for the site API contract.

## Claude progress (branch `docs/splitsync-backlog`, 2026-12-09)

Evidence: `python -m unittest discover -s sidekick/source -p "test_*.py"` (19 tests) and
`python sidekick/source/main.py --gui --smoke-test` pass on Windows. Packaged release
`sidekick-v0.3.0-preview.1` (Windows installer, macOS DMG, Linux AppImage, portable builds)
was built, smoke-tested in CI and published from tag `sidekick-v0.3.0-preview.1`.

**Note on direction:** the user explicitly asked for standalone packaged builds with
installers per OS, which supersedes the "no packaged EXE" line above. Source start scripts
still work alongside the installers.

Done:
- **Startup flow** (`splash.py`): SplitSync card with placeholder logo, credits and loading
  ring (minimum 3 s and until the launcher is built), fade to black, "By LemonSPY" scroll
  with the lemon logo (`art/lemonspy.png`), fade into the client. Skippable once ready;
  **Reduce motion** setting (`motion on`) shortens it and stops the background drift.
  Startup errors (library lock, bad data) show immediately, not behind the animation.
- **Save backups** (`saves.py`, tests in `test_saves.py`): watches each game's saves, snapshots a
  change once it holds still for 4 s, writes verified copies to `<data>/backups` and
  `Documents/SplitSync/Backups`, keeps 40 per game, snapshots before game updates, launcher
  updates and restores, refuses to capture a save that turned empty, restores from whichever
  copy passes its SHA-256 check. GUI: Game setup → Save backups. Terminal: `backup`, `backups`, `restore <id>`.
  `saves/netplay` is never copied.
- **Compatibility manifest** (`sidekick/compatibility.json`, `CHANGELOG.md`): launcher `latest`,
  `minimum`, per-release `required`/`compatible_with`, per-game `launcher_minimum` and Yoshi
  `state_abi`. Fetched from the default branch every 10 min and cached for offline use.
  Clients below a minimum keep lobby browsing but **Play/Host/Join are blocked** with the reason.
  Release CI refuses a tag whose version, manifest and changelog disagree, and attaches the manifest.
- **Launcher updates** (`updater.py`, tests in `test_updater.py`): checks at launch and on idle (60 s
  no input, no game, no open panel → window comes to the front). Prompt shows versions and summary
  with a 5-4-3-2-1 countdown; optional updates can be skipped per version, required ones offer
  "Lobby only". Download shows a full-width bar with `x MB / y MB`, verifies against the
  release's `SHA256SUMS.txt`, and supports cancel / retry / skip. Nothing is replaced until the
  download verifies. Apply: Windows runs the Inno installer silently (it relaunches the app and
  rolls back on failure); macOS swaps the `.app` with `.old` rollback; Linux swaps the AppImage
  keeping `.previous`.

Still to do (client):
- **Verify the self-update on real installs.** The apply paths need a second published release
  (e.g. 0.3.1) to test end to end on each OS, including a pulled network cable and a damaged download.
- Packaged builds always relaunch after an update (the binary changes). "No relaunch unless
  loading files change" only applies to source checkouts; a hot-reloadable module split is backlog.
- Settings parity: terminal has `motion`, `backup(s)`, `restore`, `version`; host preferences
  beyond room name/delay are not exposed by the game ports yet.
- macOS Intel build: done in 0.3.0-preview.13. Code signing / notarisation for Windows
  and macOS, so first-run warnings disappear.

- **Host-controlled 2x / 4x speed for online play** (requested to skip intros). Needs native
  work in the pinned port, not the launcher: the host broadcasts a speed change at a frame
  boundary through the netplay channel, and both peers then simulate N frames per network frame
  with identical inputs, rendering only the last. Must first fix the recorded Turbo divergence
  (`tests/gameplay-turbo-determinism.json`: Turbo replays did not match, normal pacing did) and
  pass a two-process replay at 2x and 4x before enabling. Until then: the port's own Turbo key
  is fine for solo/local play only; do not use it online.

Blocked on decisions (see "Decisions needed" below):
- First-run login/signup needs an offline policy; the email/password site API is now deployed.
  Cloud backups are disabled pending a restore test, and friend sharing is deferred by the user.
- Progress-from-save calculation needs per-game save-field research; tracked in the multiplayer
  conversion docs Codex owns.

## Repository and site brief (historical)

- Rename the GitHub repository and client/documentation references to **SplitSync** with a clear description of portable co-op play for supported games. Preserve redirects and working launch paths where possible. Do not ship old binary releases or ROMs.
- Write a main development rules file that applies to manual prompts and development loops. Include scope checks, stop/rethink criteria before costly work, required evidence, preservation of game ports and saves, compatibility/version gates, and a definition of done. Add focused docs for client launch, game launch, in-game menus, saves, updates, online sessions, and game conversion design.
- Build a distinct SplitSync site with original branding, account registration/login foundation, and a documented API contract for identity, save backups, friend access, and releases. Apply the requested dark cinematic style without copying third-party artwork or interface assets.
- Keep the client integration backlog here until the site contracts and security model are decided. Do not represent mock authentication or local-only save copies as live cloud backup.

## Multiplayer conversion rules to document

- Start each title with a game-specific audit: frame/state model, independent actors, camera, collision, doors, bosses, inventory, cutscenes, pause, checkpoints, save format, and network determinism. Preserve the original game's solo path.
- Specify two independent players first, then define how three or four players share camera, progression, lives, items, and boss outcomes. Avoid assuming that a one-player scene can safely duplicate an actor.
- Give each player distinct controls and identity. Prefer existing assets in the game's ROM/decomp or era and series-consistent characters. Add at least three extra character sprites only when the title's art format, assets, and rights make it practical. Do not pull visual ideas from later games outside the chosen game's timeline unless the design explicitly approves an exception.
- Define what “progress” means per game from actual save fields, including levels, exits, collectibles, bosses, and secret paths. Show an estimate/unknown state when the save lacks enough information; never invent a percentage.
- Borrow mechanics from later games, such as bubble recovery, only after checking interactions with camera, hazards, boss floors, moving platforms, checkpoint state, latency, and save compatibility. Test solo and two-PC play under latency/jitter before marking online play stable.

## Save and shared-progress requirements

- Store a primary save under the portable app data area and make a separate backup under the OS Documents/SplitSync folder. Use write-to-temp, integrity checks, and versioned snapshots; avoid two live writers to one save file.
- Back up whenever a stable save changes, and before any migration/update. Keep enough old snapshots to recover from corruption or accidental overwrite. Make restore explicit and show timestamp, game, version, and source.
- Cloud backup must be opt-in or clearly disclosed at account setup, encrypted in transit, scoped to the signed-in user, and reconciled against local revisions. Define conflict resolution and retention before enabling it.
- Shared saves need ownership, invite/accept, permission, and conflict rules. A friend must be able to continue solo after the other leaves without silently overwriting another active session. Record which game build and player set produced each revision.

## Do not do

- Do not modify the current `main` checkout or switch its branch while Claude has pending changes. Use separate worktrees and communicate integration commits.
- Do not rewrite or remove the two-player ports, ROM import flow, existing saves, or native game data to satisfy the launcher redesign.
- Do not bundle ROMs, extracted copyrighted game assets, user saves, account tokens, or secrets in the repository, site, releases, or diagnostics.
- Do not auto-update during gameplay, overwrite a working install before verification, discard rollback files on failure, or silently migrate save formats.
- Do not allow mismatched protocol/game builds to start a session merely because the client UI version matches.
- Do not promise zero-restart updates, cloud restore, shared saves, Linux gameplay, or two-PC reliability until those paths have been implemented and tested.
- Do not copy the provided launcher reference pixel-for-pixel or use its characters, logo, or background artwork.

## Decisions needed before dependent implementation

- Site domain and hosting, email/password versus OAuth, email verification, account deletion, and how required sign-in behaves offline.
- Cloud storage provider, quota/retention, encryption/key ownership, and whether users may export all their data.
- Shared-save model: one authorized shared timeline versus solo branches and merge/selection; who can invite, revoke, or restore.
- Required-update authority and signing key, release channel policy, and how long incompatible versions may remain in a lobby.
- Exact Debian and other Linux support target; whether native Linux game builds exist for each game.

## Acceptance checks before calling it done

- Clean Windows and Debian installs launch from source start scripts without requiring users to fetch Python manually where a supported package manager is available.
- Test optional/required, interrupted, corrupt, and successful updates with disposable installs; verify rollback and unchanged saves.
- Test two accounts, first login, logout/relogin, cloud backup/restore, shared-save conflict, and account permission revocation.
- Test mixed client and game protocol versions in one lobby: lobby entry works, incompatible game launch is blocked, compatible play starts.
- Test two independent PCs or isolated hosts with realistic latency/jitter, including reconnect, pause, death, boss transition, save/resume, and solo continuation. Record measured results and unresolved failures.

## Current handoff after site version 4

The public site is [SplitSync](https://splitsync-lemonspy.devinmarr.chatgpt.site). Browser signup/login and native-client token login/logout are deployed. The site source and API contract are in `site/` and `docs/site-and-api.md`. Claude's preview releases already supply the splash, local/Documents save backups, compatibility manifest, and launcher update flow. Those completed items above are historical scope, not new work requests. Do not start client work in the site/repo handoff; Claude owns the client backlog below.

### Site login fixed — 2026-12-09

- Production Worker logs confirmed Cloudflare rejected PBKDF2 at 310,000 iterations. Site version 3 uses 100,000 and stores `password_iterations` per user; its migration defaults existing rows to 310,000. The live users table had zero rows before deployment, so no real account needed reset or deletion.
- The deployed HTTPS smoke test passed signup, browser `/api/auth/login` and session/logout, `POST /api/client/login`, bearer `GET /api/client/me`, `POST /api/client/logout`, and revoked-token `/me` returning JSON 401. Malformed/unknown email returns JSON `invalid_credentials`; `/api/client/saves` still returns JSON `cloud_saves_not_ready` (503). Run `SPLITSYNC_TEST_URL=https://splitsync-lemonspy.devinmarr.chatgpt.site node site/scripts/smoke-live-auth.mjs` to repeat with a new test account. Each run leaves a random test account in D1 until account deletion is implemented.
- Claude can now test the launcher sign-in against the live site and release it after its own client checks. The site smoke test does not establish launcher integration, game sign-in, or cloud saves.

### Claude: client work only

- Add first-run SplitSync account signup/sign-in using `POST /api/client/login` and account lookup at `GET /api/client/me`. Keep the 30-day bearer token in OS-protected storage; never store the password or log either secret. Provide logout through `POST /api/client/logout`. Display clear expiry, network failure, and bad-credential states. Decide and document offline access while required login is unavailable.
- Keep site account sign-in separate from the native game's existing online device sign-in until an explicit integration can replace it. Do not treat a site token as a game-service credential.
- Do **not** connect the client to `/api/client/saves` yet. It returns `503 cloud_saves_not_ready`; local and Documents backups remain the only verified save recovery paths.
- Finish SplitSync client naming/branding and link the public site and privacy note, without changing the existing save directory or invalidating current installations.
- For Super Mario World, the client currently registers a local compiled native co-op build; it does not apply the co-op mod to a plain ROM. A friend needs a matching compiled co-op build and their own clean USA ROM, but no decomp source. Add a guided setup or appropriately licensed runtime delivery. Keep ROMs out of the repository and release. Verify the native `simultaneous` mod is enabled before claiming two-player ready.
- Test the packaged client sign-in, game launch, update, and existing saves after the next Claude commit. Use disposable accounts and copies of saves. Record Windows and Debian results separately; do not interrupt the user's running game.

### Site and service work deferred

- Rename the GitHub repository to `SplitSync` and set its description to portable online co-op play for supported games. The linked GitHub app does not expose repository administration, and authenticated Chrome was unavailable to this chat. After rename, update hard-coded repository URLs in the client and site, preserving the old redirect until clients migrate.
- Resolve the production-style local preview stall on cloud-save download. `scripts/smoke-cloud-api.mjs` exercises upload, ownership, revision conflicts, and restore; keep `SPLITSYNC_CLOUD_ENABLED` unset until that test passes against a deployed Worker and a real client restore. Add retention, quota, interruption, and corruption tests before enabling it.
- Shared saves and friend invites are explicitly deferred. Later: one authoritative timeline, invite/accept/revoke, expected-revision writes, solo continuation, and conflict UI. Require verified identities or a secure one-time invite flow.
- Add email verification and password reset, self-service account export/deletion, stronger signup abuse limits, and token management/revocation UI before calling accounts stable.
- Add an authenticated release/compatibility feed on the site only if the GitHub release manifest cannot meet the client requirement. Do not duplicate authority without a sync plan.
- Confirm the final site domain, account privacy policy and support contact, and hosting-source sync from the GitHub mirror to the Sites deployment.

### Claude progress on the client handoff (2026-12-09, branch docs/splitsync-backlog, not released)

- **Done:** required SplitSync sign-in in the GUI (full-window sign-in, Create account opens the site,
  Settings → Account with sign out, website and privacy links) and terminal (`login`, `logout`,
  `account`; play/host/join/rooms refuse without sign-in). Token stored with Windows DPAPI, the macOS
  Keychain or Linux Secret Service; never in settings or logs. Without a Secret Service the sign-in
  lasts until the app closes.
- **Offline policy (decided by the user: sign-in required):** first sign-in needs the internet. A
  stored, unexpired token keeps the launcher usable when the service is unreachable or erroring; a
  token the service rejects (401) or past its 30-day expiry needs a new sign-in.
- **Done:** visible SplitSync naming (window, dialogs, site link). Executable, installer, data folder
  and release asset names stay "Sidekick" so existing installs keep updating; rename later together.
- **Done:** Mario co-op check (`mario_setup.py`): native co-op mod present, `simultaneous` feature on
  (Game setup toggle / `mario-coop on`, writes mods/state.toml with a backup), clean USA ROM at the
  path in rom.cfg (`mario-rom`). Mario launch refuses until ready.
- **Tested:** 30 unit tests incl. sign-in against a local stand-in of the client API (success, wrong
  password, 429, 500, offline, revoked, expired, logout) and the Mario check on real local builds.
- **Not tested / blocked:** sign-in against the live site. `POST /api/client/login` and
  `/api/auth/login` return 500 for any well-formed email (likely PBKDF2 310,000 iterations > the
  Workers limit of 100,000). Do not release this client until a real sign-in works, because sign-in
  is required and would lock every player out. Packaged-build and Debian/macOS tests follow the release.

## Next client and repository work (Claude, after 0.3.0-preview.5)

Focus: a clean client and repository. Website requests go to the web agent as `for-web` issues
(#2 password reset, #3 account export/deletion, #4 site text); its requests arrive as `for-claude`.

1. **New players cannot install Yoshi.** `sidekick/channel-preview.json` points at
   `v0.1.0-preview.5`, which has a tag but no published release, so the in-app download 404s.
   Needs a decision on how the compiled game build may be delivered, then a published package.
2. **Done 2026-12-09 — Repository cleanup:** remove the legacy `source/` YoshiCoopClient (superseded by Sidekick;
   keep `prepare_update.ps1` for game packages), rename the root start scripts, refresh README and
   `packaging/RELEASE_NOTES.md` (both predate required sign-in), and fix the stale launcher entry in
   `channel-preview.json`.
3. **Done 2026-12-10 (0.3.0-preview.14) — Finish the SplitSync rename:** program, installer, app bundle and download names are SplitSync; releases still carry Sidekick-named copies for older launchers' updaters. Drop those copies once no player runs a launcher older than preview.14. Was: installer, executable, release asset and tag names, keeping the
   Windows installer AppId, data folder and updater compatibility with existing installs.
   Optionally rename the GitHub repository to SplitSync (GitHub redirects the old URLs).
4. **"Forgot password?"** link in the sign-in screen once #2 ships.
5. **Done 2026-12-09 — Verify the self-update end to end** (installed preview.10 updated itself to preview.11 in ~15 s, then relaunched; preview.12 removes the 0.2.x launcher's duplicate uninstall entry and leftovers) on a real install moving to the next release.
6. Later: code signing (cost decision), progress-from-save, host 2x/4x speed
   (native netplay work).

7. **Done 2026-12-10 (ships with the next release)** — Minor: the updater keeps every downloaded installer in `<data>/downloads` (about 35 MB each); delete older ones after a successful update.

## Later (user, 2026-12-09)

- **Friends list** on the site, so players pick friends instead of typing account emails.
- **Host shares to the hosted lobby:** a host setting that offers a file to everyone in their room.
  Builds on the peer-to-peer transfers (one offer per player).

## Blocked, revisit later

- **Code patches** (`docs/updates.md`): built and tested on a Linux packaged build. Waits on the user
  running `tools/patch_key.py`, storing the private key as the `SPLITSYNC_PATCH_KEY` secret and giving
  Claude the public key for `bootstrap.PUBLIC_KEY`. Then ship it in the next full release after preview.15, and
  publish a first small patch to check Windows and macOS.
- **Sending files to friends**: peer to peer is built and passes a two-router NAT test (`test_nat.py`).
  It waits on the web agent's `/api/client/mailbox` (#24). Then test on two real home networks
  (Windows) before the release notes call it working.

- **Mods end to end** (#12): waits on the owner confirming their account with the web agent, so the owner key upload unlocks; then press *Send saved keys* and install the test package.
- **"Forgot password?" link** (#2): waits on the web agent's password reset, which needs the user to choose an email domain/provider.
- **Yoshi game delivery for new players** and **code signing**: user decisions.

## GUI-blocked backend items (new web UI, see docs/gui.md §0)

The new UI declares every item below with `status: 'planned'` and `needs: '<id>'`. Build them in roughly this order.

| id | What | Where | Blocked on |
| --- | --- | --- | --- |
| `client-signup` | Create an account from the launcher (email, password, 13+ confirmation) returning a bearer token | site + `account.py` | `for-web` issue: client signup endpoint |
| `profile` | Display name, unique @username (availability check), avatar upload/crop | site + client | `for-web` issue: profile fields + avatar storage |
| `rom-scan` | Auto-locate games: scan chosen folders, hash files, match known fingerprints, offer "Add all"; rescan on demand | `library.py` (new `scan`) | nothing, buildable now |
| `metadata` | Covers, hero, logo, ratings, system badge from providers (docs/gui.md §5b) | new `metadata/` | provider keys via site proxy (`for-web`) |
| `presence` | Online / in game / hosting status for friends | site + client | site API |
| `friend-accounts` | Friends as accounts (add by @username/code, requests). Today friends are a local list with optional email | site + `main.py` | site API |
| `invites` | One-tap room invites + notifications | site + client | `presence`, `friend-accounts` |
| `room-settings-sync` | Host's room settings visible live to every player; a change clears Ready | lobby protocol | protocol design |
| `host-handoff` | Next player becomes host when the host leaves the lobby | lobby protocol | `room-settings-sync` |
| `shared-saves` | Shared save timeline, conflicts, sync after playing | site + `saves.py` | cloud saves (deferred) |
| `ingame-menu` | Overlay with Controls/Save/Exit (docs/game-menus.md) | game ports | port work |
| `public-rooms`, `couch-seat` | Later | lobby | decisions |

## Co-op Lab (docs/coop-lab.md)

| id | What | Where | Blocked on |
| --- | --- | --- | --- |
| `lab-profiles` | Game profiles + loader; `library.GAMES` from profiles | `sidekick/games/`, `profiles.py` | built; owner review |
| `lab-autoinstall` | Install co-op build when ROM verifies | `coop_install.py`, `main.py` | needs a real release asset on the owner's PC to prove end to end |
| `lab-bundles` | Bundle format, validation, listing | `bundles.py`, `tools/coop_replay.py` | built with synthetic data only |
| `lab-invariants` | Invariant rules over snapshot streams | `invariants.py` | built with synthetic data only |
| `lab-native-recorder` | Native recorder + input playback + watchdog log | `native/yi_coop_native.c` | needs the C build; separate scoped verification; state ABI must not change |
| `lab-yi-boss-revive` | Boss-platform revive diagnostic + fallback | `native/yi_coop_native.c` | untested; owner PC steps in `native/sidekick/README.md` |
| `lab-mario-build-source` | Where the SMW co-op build is downloaded from | profile `mario` | decision: external build, no hosted source yet |
| `lab-widescreen` | Per-port widescreen | each port | later; own design per title |
| `lab-profile-ram-todo` | Fill TODO watchdog addresses (room/level id etc.) | profiles | disassembly check on owner's PC |
