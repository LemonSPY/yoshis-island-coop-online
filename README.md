# Yoshi Co-op Online — experimental preview

Windows client with an Update button, plus a development build of native
simultaneous two-Yoshi co-op based on mpolizel/SMW2Recomp v0.2.4.

**This is not a certified stable online release.** Short two-process startup
runs passed on loopback with simulated latency/jitter/loss. Full co-op gameplay,
all bosses/forms/doors, rollback state coverage, reconnects and a real two-PC
internet session still need validation. See tests/ for measured startup results.
The local co-op build has targeted movement, egg, recovery and save tests.

## Sidekick launcher — preview 5

Download [SidekickSetup.exe](https://github.com/LemonSPY/yoshis-island-coop-online/releases/download/v0.1.0-preview.5/SidekickSetup.exe)
on both PCs. The existing client's **Update** button can also deliver the
one-time installer; close the old game first. Setup copies your existing local
game, saves, controls and saved sign-in without deleting the original folder.

Sidekick provides a dark game library, keyboard bindings and automatic updates.
**Play together keeps the lobby and game inside Sidekick's window.** Compatible
updates coordinate both players, back up a shared checkpoint, restart into a
private room and restore the team. Both players must launch through Sidekick
with automatic/live updates enabled. Incompatible updates wait until quit.
The play toolbar now includes Save / Load, Online and Exit game, plus persistent
volume and mute controls. Exit game keeps a checkpoint; Resume saved state
restores it. Online can browse rooms while playing and saves before switching
to another lobby. Online save slots are managed by the host.
Super Mario World can be added as a local game; its online update adapter is
still future work. See [Sidekick setup, update behavior and validation](sidekick/README.md).

Checkpoint/restore, real executable replacement, staggered downloads, native
window reattachment and public-service room automation passed local tests.
Separate PCs/accounts and a full story playthrough still need validation.

## Legacy client instructions (pre-Sidekick)

Download YoshiCoopClient.exe from Releases on both PCs. No Python installation
is needed. Leave Preview channel checked and press Update. Choose your own USA
1.0 ROM, select Xbox or Keyboard, and click Play / Online rooms. Use the game's
Online / Netplay lobby to host or join the same room. Both players must use the
same build and network mode. Start with Delay sync; Rollback is experimental.
The framework supplies its default external lobby service and ICE transport;
this project does not operate or guarantee that service.

Each PC runs the game locally. The client imports and verifies the ROM locally;
ROMs are never included in releases or uploaded. Updates are SHA-256 checked,
staged to a separate version directory, and retain previous versions plus local
saves/configuration. Quit the game before updating. Update the game through this
client, not the upstream single-player updater. Keep the client folder together.

Keyboard: WASD, Space jump/flutter, Shift tongue/spit, Down swallow, E aim/throw,
Ctrl aim lock, Q recovery, Tab items, Enter pause/confirm.

Click **Keyboard controls…** in the client to change any action. Click its key,
press the replacement, and choose **Save controls**. Duplicate bindings are
rejected; **Reset defaults** restores the layout above. Select **Keyboard** as
your device before playing. Each PC configures its own local Yoshi, including
the guest. Controls are stored in userdata/controls.json outside game versions,
so they survive game updates and client restarts. Apply changes before launching
the game; an active session is not restarted.

If your client does not show Keyboard controls, close the client and download
the updated YoshiCoopClient.exe from the preview release into the same folder,
replacing the older executable. Keep userdata/ and installed/ beside it.

**Update now updates the client executable too.** It checks GitHub's SHA-256
digest, stages the new executable, updates the game, then closes and reopens the
client automatically. The previous client is retained as a .previous.exe backup.
ROMs, keyboard preferences and game saves stay in place. Close the game first.
Clients downloaded before this feature require one final manual replacement;
their old Update code cannot replace the client. Future updates use the button.

## Build and test the client

Python 3.12+: `python -m unittest discover -s source -p "test_*.py" -v`

`pyinstaller --onefile --windowed --name YoshiCoopClient source/client.py`

native/ contains the title-specific co-op adapter and state rules. It must be
integrated with the pinned upstream port/framework; it is not a standalone game
source tree. No ROM or generated game code is committed. Release runtime uses
build identity 0.1.0-preview.3, matching the installed game version.

Preview 3 removes an extra delay-sync refill wait that caused periodic freezes.
Native admission still requires real inputs from every player. The impaired
two-process startup comparison improved from about 37 FPS to 45 FPS; it remains
below 60 FPS in that stress case. See tests/delay-pacing-results.json. This
does not establish full online gameplay determinism or real-session performance.

## Background connection diagnostics

Preview 2 fixes lobby discovery by using the short lobby ID `Yoshi Island Co-op`.
The server shortened the old display title in room metadata, and the local
comparison discarded those rooms. Both PCs must update and recreate their room.

The client has **Check online connection**. It runs the separate native checker
without SDL, a game window, ROM access or save-state access. It checks the saved
device sign-in, WebSocket welcome, and this title's room list across versions.
Reports include room build compatibility and the local game SHA-256; they do not
include account secrets or session tokens and are not uploaded automatically.

For background troubleshooting run `YoshiCoopClient.exe --diagnose`. The report
is `logs/online-diagnostics.json` beside the client. The native checker also runs
directly: `YiOnlineDiagnostics.exe --install-dir <game-directory> --output <report.json>`.
It uses an existing saved sign-in and never opens a login browser. If none is
available, sign in through the game first. It never creates/joins a room or
starts gameplay; this check cannot certify NAT traversal, latency or desync.
Updates preserve the local device sign-in as well as saves and controls.

## Gameplay determinism findings

Two independent processes replayed identical co-op movement, jump, recovery,
tongue and egg inputs from the same checkpoint. At normal pacing, WRAM, SRAM,
VRAM and the complete final save state matched byte for byte. The corresponding
fast-forward/Turbo run did not match and remains an open issue. Do not use Turbo
for network play; full rollback gameplay validation is still pending. The
startup network stress tests are separate from this offline gameplay replay.

## Preparing subsequent updates

On the maintainer PC, source/prepare_update.ps1 -Version 0.1.0-preview.2 builds
the local online checkout with a distinct network version and creates a runtime
archive plus manifest.json. It does not publish automatically. After qualifying
that build, upload both files to a matching GitHub release. Friends only need
the client's Update button. Upload the current YoshiCoopClient.exe as well when
the client changes; its GitHub asset digest is used to verify client updates.
Never reuse a game version tag or publish a ROM/saves in an update archive.
