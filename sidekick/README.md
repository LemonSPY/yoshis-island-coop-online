# SplitSync launcher

The launcher for the Yoshi's Island and Super Mario World native two-player
ports, with a terminal and a graphical interface. The source folder and the
data folder are still called sidekick/Sidekick. Python 3.10 or later is sufficient. Gameplay
still opens in the native game window. The game service handles rooms directly.

Close any other copy of the launcher before using the terminal. Run:

```powershell
python sidekick/source/main.py
```

Type `help` to see commands. Use `games` to verify each local installation.

## Graphical library

Download and extract the repository ZIP. On Windows, double-click
**Start SplitSync GUI.cmd** for the GUI or **Start SplitSync.cmd** for the
terminal. If Python is missing, the script uses WinGet to install Python
for your account. If WinGet is unavailable, install Python from python.org
first. The GUI starter installs Qt into a private environment beside the
launcher when needed.

On Debian, open a terminal in the extracted folder and run:

```sh
bash start-splitsync.sh
bash start-splitsync.sh --terminal  # terminal interface
```

The first Debian run uses APT to install missing Python and desktop
dependencies. Approve the APT prompt and enter your sudo password if asked.
The GUI requires a desktop session. For other Linux distributions, install
Python 3.10 or later, venv support and Qt's system libraries first.

Both interfaces share their data folder and commands. Open one interface at
a time for each library. Pass `--data "path to a test folder"` to try a separate
library.

The game library shows the scope of playtesting, plays and resumes saves,
opens game setup, and hosts or joins native online rooms. Favorites and
friend room shortcuts are local. Terminal commands include `favorite`,
`friends`, `friend-add "Name" "Room"`, `delay 8`, `fps on`, and `settings`.
The *Files* drawer (terminal `files`, `file-add`, `file-send`, `transfers`) keeps
copies of any files you add and sends them directly to friends, with no port
forwarding; see [docs/file-sharing.md](../docs/file-sharing.md). Sending waits
on the SplitSync site mailbox.
The preferred delay may be overridden by the native lobby. Yoshi volume,
mute, and keyboard remapping use the existing game bridge. On Linux, use
**Game setup → Choose native game build** or the terminal's `game-path`
command. Linux gameplay requires matching native Linux ports supplied
separately. Browse rooms from the native lobby on Linux.

The GitHub repository currently has no released runtime downloads. Connect
an existing local installation and supply your own ROM.

- **Yoshi's Island:** `use yoshi`, then `update` if the game is missing. The
  launcher reads the existing Sidekick installation, ROM, settings and saves.
  Use `import "path to old launcher folder"` for a pre-Sidekick installation or
  `rom "path to your ROM"` to add your own USA 1.0 ROM.
- **Super Mario World:** `mario-path "path to SuperMarioWorldSNESRecomp.exe"`,
  then `use mario`. Point at the existing native co-op folder to retain its ROM,
  settings and saves. On the original workspace the latest custom build is in
  `outputs/SuperMarioWorldAudioRecovery`. Each PC supplies its own local build.
- **Online:** run `sign-in` once per game if device authentication is missing.
  This opens the port's existing sign-in screen. Close that window when done.
  Type `host "Room name"` on one PC, then `rooms` or `join "Room name"` on
  the other. Use a distinct public room name and matching game builds.
  Mario room lookup uses the checker shipped with the Yoshi runtime.
- **During play:** `save` opens Yoshi's save/load slots. The online host owns
  shared slots. `exit-game` saves a Yoshi checkpoint and exits, and `resume`
  restores it offline. `volume 35`, `mute`, and `unmute` change local Yoshi
  sound. Mario uses its own save, audio, input and quit controls. `saves` prints
  the current save locations.
- **Updates:** Yoshi checks the existing preview feed every minute. `update`
  checks immediately. Verified releases install into a new version directory
  and copy existing saves. Compatible active Yoshi matches can hand off through
  a synchronized checkpoint when both players prepare the update. Other
  updates wait for the game to close. `launcher-update` fast-forwards this
  source branch and restarts the terminal. Mario currently uses an external
  build because the public feed supplies no Mario package.

No ROM, save, or account file is packaged with this branch. For an isolated
test install use `--data "path to a test folder"`. The native port sources and
protocol are unchanged. Internet play on two separate PCs still needs testing.
