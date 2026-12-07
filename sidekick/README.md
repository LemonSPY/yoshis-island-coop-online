# Sidekick

A per-user Windows co-op launcher. Dark library, original two-player mark,
keyboard remapping, background downloads, session monitoring and automatic
reconnection for compatible Yoshi updates. Super Mario World can be added as
a local game; its online/live-update adapter is not implemented yet.

Play together opens the lobby and renderer inside the Sidekick window. The
native engine runs as a child process with its SDL window embedded in the play
page, without a second game taskbar window. Sidekick owns fullscreen and window
size. Returning to Library keeps the session running. During launcher updates,
the renderer is detached temporarily and reattached to the replacement launcher.

The play toolbar has **Save / Load**, **Online**, and **Exit game**. Save / Load
opens the native slot browser; the host manages synchronized online slots.
Exit game saves a separate exit checkpoint and closes normally. **Resume saved
state** in the library restores that checkpoint offline. Exiting the pre-game
lobby simply closes it because no game is running yet.

Online lists compatible rooms without pausing the game. **Open online lobby**
keeps an exit checkpoint and leaves the current match before hosting/joining
another room. The new host restores its checkpoint into the new match; the
guest receives the host's state. In the pre-game lobby, Online switches to the
network page in place. The volume slider and Mute affect your local game audio,
are usable during save-menu navigation, and persist across launches.

## Install

Download **SidekickSetup.exe** from the newest preview release on each PC.
Install once, keep automatic updates enabled, and use the desktop shortcut.
Setup copies existing `Downloads/installed` and `Downloads/userdata` when found,
including saved sign-in, controls and progress. Originals are retained. For a
different old location, use Settings → Import an existing Yoshi client folder.
Your own USA 1.0 ROM is required; nothing uploads it or your saves.

Initial migration from the old preview requires closing the old game once.
That build cannot make coordinated Sidekick checkpoints. Start the next online
session through Sidekick on both PCs. Sign in through the game if necessary,
then host/join Online Netplay. Both players must have the same game build.

## Updating while playing

Sidekick checks the public preview catalog every minute while it is running.
It verifies archive and executable SHA-256 before reporting local readiness.
The game waits for both peers to prepare the same release and compatible state
ABI. Gameplay continues during downloads. It then pauses at a shared frame,
saves and reconciles the checkpoint, and exchanges durable-save acknowledgments.
Only after native approval and process exit does each launcher back up the
checkpoint, activate the new immutable version, create/join a private room and
restore synchronized state. The guest does not have to click Update.

An incompatible update waits until the game closes. Failed downloads keep the
installed version. Verified checkpoints are retained outside version folders.
Previous versions remain installed. Closing the launcher while playing keeps
it in the tray. A launcher self-update reconnects to the existing game process.
Leave both launchers running with automatic and live updates enabled.

Programs: `%LOCALAPPDATA%/Programs/Sidekick`. Data:
`%LOCALAPPDATA%/Sidekick`. Windows Installed apps → Sidekick removes the launcher
and shortcuts, retaining games, ROMs and saves. Binaries are currently unsigned;
this release does not provide a trusted Windows publisher certificate.

## Build / replace Qt libraries

Python 3.12 and PySide6 6.11.2, PyInstaller 6.21.0:

```
python -m pip install PySide6==6.11.2 pyinstaller==6.21.0
python -m unittest discover -s sidekick/source -p "test*.py"
python -m PyInstaller --onefile --windowed --name Sidekick --icon sidekick/assets/sidekick.ico --add-data "sidekick/assets;assets" sidekick/source/main.py
```

Use absolute asset paths if changing `--specpath`. Copy the resulting executable
as SidekickSetup.exe for distribution. To replace LGPL Qt/PySide6 libraries,
install your modified PySide6 build into the Python environment and rebuild.
There is no restriction on reverse engineering to debug library modifications.
Licenses and source links are in assets/licenses. Launcher source uses the
repository MIT license.

## Validation and limits

Eight launcher recovery/install/control tests pass. Two native processes performed real
old/new executable replacement, checkpoint backup and synchronized restore.
Staggering downloads by 12 seconds preserved simulation progress, produced
byte-identical checkpoints and restored equal WRAM. Public lobby automatic
host/join/start and checkpoint restore passed using two local processes and
one saved account. See tests/sidekick-*.json.
Native Windows checks also verified lobby and renderer attachment, and that
the same game process reattaches after launcher replacement.
The preview 5 toolbar checks exercised save-menu access, graceful saved exit,
offline restore, host-only online slot permissions, reopening the embedded
network lobby, and switching network pages without restarting. Native mixer
checks verified mute and a 37 percent level while the save browser was open.

This does not establish separate-PC, separate-account NAT traversal, full-story
co-op correctness, zero desyncs, or crash/power-loss recovery across every
installation step. Rollback and Turbo remain experimental. Test a short session
with your friend before relying on in-match upgrades for a long playthrough.
