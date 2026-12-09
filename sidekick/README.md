# Sidekick Terminal

A Windows terminal launcher for the existing Yoshi's Island and Super Mario
World native two-player ports. Python 3.10 or later is sufficient. Gameplay
still opens in the native game window. The game service handles rooms directly.

Close the old Sidekick client before using the terminal. From this branch run:

```powershell
python sidekick/source/main.py
```

Type `help` to see commands. Use `games` to verify each local installation.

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
