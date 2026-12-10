# Changelog

Every launcher release lists whether it can play with older clients. The
machine-readable source of truth is [`sidekick/compatibility.json`](sidekick/compatibility.json):
clients below `launcher.minimum` (or a game's `launcher_minimum`) may still open
lobbies but cannot launch that game until they update.

| Version | Date | Required | Plays with | Notes |
|---|---|---|---|---|
| 0.3.0-preview.15 | 2026-12-10 | no | 0.3.0-preview.1 – 0.3.0-preview.15 | Patch. File manager: *Files* in the left rail (terminal `files`, `file-add` …) keeps copies of any files from your PC. Send files to friends in your lobby, directly PC to PC with no port forwarding; they accept first, and transfers resume after a lost connection or either launcher closing (*Files → Transfers*; terminal `file-send`, `transfers`, `file-accept`). Game ROMs can't be sent (`sidekick/file-rules.json`). Needs the site mailbox (#24). Also contains the code-patch loader, switched off until a release carries the patch key. Also: a launcher log (`logs/launcher.log`, included in `send-logs`) and a terminal `install-build` command. No game protocol or save format change. |
| 0.3.0-preview.14 | 2026-12-09 | no | 0.3.0-preview.1 – 0.3.0-preview.14 | Patch. Program, installer, Mac app and download files are now named SplitSync (SplitSync.exe, SplitSync-Setup-…, SplitSync.app). Existing installs keep their folder, saves and settings; Sidekick shortcuts are replaced; Macs move Sidekick.app to SplitSync.app on update. Releases keep Sidekick-named copies so older launchers still update. |
| 0.3.0-preview.13 | 2026-12-09 | no | 0.3.0-preview.1 – 0.3.0-preview.13 | Patch. New Intel Mac build (Sidekick-…-macos-x86_64.dmg) next to Apple silicon; Intel Macs update themselves from it. No other changes. |
| 0.3.0-preview.12 | 2026-12-09 | no | 0.3.0-preview.1 – 0.3.0-preview.12 | Patch. Windows installer removes the 0.2.x launcher's duplicate *Sidekick* entry in Installed apps and its leftover update files. Self-update verified end to end (installed preview.10 → preview.11). |
| 0.3.0-preview.11 | 2026-12-09 | no | 0.3.0-preview.1 – 0.3.0-preview.11 | Patch. Settings → Account has *Download or delete your account*, which opens the site's account page (export and deletion). Local game saves are never touched. |
| 0.3.0-preview.10 | 2026-12-09 | no | 0.3.0-preview.1 – 0.3.0-preview.10 | Patch. Save logs for a bug report (Activity drawer and Settings; terminal `send-logs`): a zip of the last 5 sessions and game/diagnostic logs with emails, names, user folders, IPs and tokens blanked out. Nothing is uploaded. |
| 0.3.0-preview.9 | 2026-12-09 | no | 0.3.0-preview.1 – 0.3.0-preview.9 | Patch. After an update the launcher shows a What's new panel with the notes for every version since the one you last ran (once). The terminal prints them at startup; `whats-new` shows recent notes. |
| 0.3.0-preview.8 | 2026-12-09 | no | 0.3.0-preview.1 – 0.3.0-preview.8 | Patch. Sign in with your browser: the launcher shows a code and opens the SplitSync site to approve it (email/password still works; terminal `login` / `login-password`). Update checks read the SplitSync release feed first (about 15 s fresh), GitHub as fallback. |
| 0.3.0-preview.7 | 2026-12-09 | no | 0.3.0-preview.1 – 0.3.0-preview.7 | Patch. Game downloads: *Game setup → Downloads* lists encrypted packages (mods) for each game with Install/Update/Remove; required packages download before Play. Owner-only encrypter in Settings. Terminal: `mods`, `mod-install`, `mod-remove`, `mod-pack`, `mod-keys`. |
| 0.3.0-preview.6 | 2026-12-09 | no | 0.3.0-preview.1 – 0.3.0-preview.6 | Patch. New SplitSync logo (loader, sidebar, app icon); LemonSPY intro card off for now; update checks every 30 s during testing. |
| 0.3.0-preview.5 | 2026-12-09 | no | 0.3.0-preview.1 – 0.3.0-preview.5 | Patch. SplitSync account sign-in is required to play (offline up to 30 days after signing in). Mario World co-op setup check. Visible name is SplitSync. |
| 0.3.0-preview.4 | 2026-12-09 | no | 0.3.0-preview.1 – 0.3.0-preview.4 | Patch. |
| 0.3.0-preview.3 | 2026-12-09 | no | 0.3.0-preview.1 – 0.3.0-preview.3 | Patch. |
| 0.3.0-preview.2 | 2026-12-09 | no | 0.3.0-preview.1, 0.3.0-preview.2 | SplitSync startup splash; automatic save backups (app data + Documents) with restore; custom cover/background art per game; compatibility gate; in-app launcher updates. |
| 0.3.0-preview.1 | 2026-12-09 | yes | 0.3.0-preview.1 | First packaged launcher (Windows installer, macOS DMG, Linux AppImage); redesigned interface. |

## Releasing

1. Bump `APP_VERSION` in `sidekick/source/library.py`.
2. Add a `launcher.releases` entry to `sidekick/compatibility.json`, set `latest` (only now:
   installed launchers read it from `main`),
   and raise `minimum` if older clients must not launch games any more.
3. Add a row above. Mark **Required** when `minimum` moves.
4. Push tag `sidekick-v<version>`. CI refuses the release if these disagree.

Small fixes to the launcher's own code can ship as a **code patch** instead (no installers,
about 100 KB): see *Publishing a patch* in [docs/updates.md](docs/updates.md#publishing-a-patch).
Only full builds that carry the patch public key (`bootstrap.PUBLIC_KEY`) take them; preview.15 has the code but no key yet.
