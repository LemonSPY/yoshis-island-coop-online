## Install

| System | Download | How |
|---|---|---|
| **Windows 10/11** | `Sidekick-Setup-…-windows-x64.exe` | Run it, click **Install**. No admin rights needed; adds Start menu and desktop shortcuts. If SmartScreen appears: **More info → Run anyway**. |
| **macOS 11+ (Apple silicon)** | `Sidekick-…-macos-arm64.dmg` | Open the DMG and drag **Sidekick** onto **Applications**. First launch: right-click Sidekick → **Open** (or System Settings → Privacy & Security → **Open Anyway**). |
| **Linux x86-64** | `Sidekick-…-linux-x86_64.AppImage` | Mark it executable (right-click → Properties → *Allow executing*, or `chmod +x`) and double-click. |

Portable builds (`…-windows-x64-portable.zip`, `…-linux-x86_64.tar.gz`) run without installing. `SHA256SUMS.txt` lists checksums.

## What's in it

- Redesigned launcher: icon rail, live status pills, game switcher (Ctrl+1 / Ctrl+2), slide-in Lobby (browse / host / friends), Settings, key remapping, Game setup and Activity.
- Your library, settings and saves stay in your user data folder and survive reinstalling or uninstalling.

## Good to know

- **No ROM or game is included.** Add your own USA 1.0 Yoshi's Island ROM in **Game setup**.
- Native co-op game runtimes are Windows builds. On Linux, point **Game setup → Choose native game build** at a matching native Linux port. macOS currently runs the launcher only; no native macOS game builds exist yet.
- Online play is experimental and not certified. Both players need the same game build.
- Builds are not code-signed, which is why Windows and macOS show a first-run warning.
