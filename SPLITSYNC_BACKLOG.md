# SplitSync backlog and handoff

Status: planning only. This file records the requested product behavior; it does not claim that the features below are implemented. It was branched from `sidekick-terminal` at `d1350bf` so current client work can continue separately.

## Ownership and order

1. **Claude, separate branch/worktree:** commit current client changes, then implement client and game-facing items below. Keep existing two-player game ports and working saves intact.
2. **Codex, after that commit:** pull the new base; write the durable development, launch, menu, save, update, compatibility, and multiplayer design documents; rename repository and product references to SplitSync; create original logo and site styling; build the site and account foundation. Coordinate API contracts before either side implements cloud saves or login integration.
3. **Integration:** merge one side into the other, resolve conflicts, test with disposable data and two distinct accounts, then publish only after the integrated behavior is verified. A documentation entry is not evidence that a feature works.

## Do now: client work for Claude

- Keep one portable, cross-platform source client and terminal interface. Share settings and core operations between GUI and terminal. Keep the no-packaged-EXE direction and OS-specific start scripts.
- Add an accessible startup flow: SplitSync name, original placeholder logo and credits, a loading indicator visible for at least three seconds, fade to black, then LemonSPY logo and “By LemonSPY” card with a Game Boy-inspired text reveal, then the client. Make animation skippable or reduced-motion aware after the required startup work completes. Do not delay an actionable error behind animation.
- Implement first-run login/signup UI and session handling against the agreed site API. Store credentials securely; never write passwords or tokens into logs. Offline behavior and account recovery need a defined policy before enforcing sign-in.
- Add update checks on launch and during idle. Show an idle-only, cancellable countdown for optional updates. Required updates must explain why play is blocked. Never interrupt an active game or an unsaved change for an optional update.
- Stage and verify updates before applying them; show a progress bar and `downloaded MB / total MB`; support retry and permitted skip; preserve the prior working version and roll back on corruption, failed verification, lost network, or failed launch. Relaunch only if replaced loading files require it. Define atomicity and rollback per OS.
- Maintain a machine-readable version/compatibility manifest and human-readable change log for each release. Permit incompatible clients into a lobby for communication, but block game launch with a clear required-version message. Check game build and co-op protocol compatibility, not only launcher version.
- Keep current game settings and save controls reachable in both GUI and terminal. Add mappings, volume, latency/FPS options, and host preferences through shared state where supported by the game ports. Label unsupported controls honestly.
- Add local save change detection, portable saves, Documents-folder backups, restore/list actions, and corruption handling. Preserve actual save data during updates. Cloud sync and friend sharing wait for the site API contract.

## Do now: repository and site work for Codex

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

- Do not modify the current `sidekick-terminal` checkout or switch its branch while Claude has pending changes. Use separate worktrees and communicate integration commits.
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
