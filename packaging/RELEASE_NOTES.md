## Install

| System | Download | How |
|---|---|---|
| **Windows 10/11** | `SplitSync-Setup-…-windows-x64.exe` | Run it and click **Install**. No admin rights are needed; it adds Start menu and desktop shortcuts. If SmartScreen appears, choose **More info → Run anyway**. |
| **macOS (Apple silicon or Intel)** | `SplitSync-…-macos-arm64.dmg` (Apple silicon) or `SplitSync-…-macos-x86_64.dmg` (Intel) | Open the DMG and drag the app onto **Applications**. On first launch, right-click it and choose **Open** (or go to System Settings → Privacy & Security → **Open Anyway**). |
| **Linux x86-64** | `SplitSync-…-linux-x86_64.AppImage` | Mark it executable (right-click → Properties → *Allow executing*, or `chmod +x`) and double-click it. |

Portable builds (`…-windows-x64-portable.zip`, `…-linux-x86_64.tar.gz`) run without installing. `SHA256SUMS.txt` lists the checksums. Releases also carry copies under the old *Sidekick-…* names so launchers older than 0.3.0-preview.14 can still update themselves; download the *SplitSync-…* files.

## First run

1. **Sign in** with your SplitSync account. **Sign in with your browser** shows a code to approve on the site; email and password also work. No account yet? Choose **Create account**.
2. Open **Game setup**, choose your game's native co-op build, and add your own ROM.
3. Press **Play**, or open the **Lobby** to host or join a room.

SplitSync updates itself. Each time it updates, **What's new** shows what changed.

## Good to know

- **No ROM or game is included.** Your ROM is verified on your computer and never uploaded.
- Your library, settings and saves stay in your user data folder. They survive reinstalling and uninstalling.
- Native co-op game runtimes are Windows builds. On Linux, point **Game setup → Choose native game build** at a matching native Linux port. macOS currently runs the launcher only.
- Online play is experimental and not certified. Both players need the same game build.
- **Files** (left rail) keeps copies of any files you add. Sending them to friends goes directly PC to PC with no port forwarding, once the SplitSync site adds its mailbox. Game ROMs can't be sent.
- Found a bug? Use **Activity → Save logs for a bug report** and attach the zip to a GitHub issue. Personal details are blanked out and nothing is uploaded automatically.
- Builds are not code-signed, which is why Windows and macOS show a first-run warning.
