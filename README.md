# Yoshi Co-op Online — experimental preview

Windows client with an Update button, plus a development build of native
simultaneous two-Yoshi co-op based on mpolizel/SMW2Recomp v0.2.4.

**This is not a certified stable online release.** Short two-process startup
runs passed on loopback with simulated latency/jitter/loss. Full co-op gameplay,
all bosses/forms/doors, rollback state coverage, reconnects and a real two-PC
internet session still need validation. See tests/ for measured startup results.
The local co-op build has targeted movement, egg, recovery and save tests.

## Try the preview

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
build identity yi-coop-online-dev1; the client installs version 0.1.0-preview.1.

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
