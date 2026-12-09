# SplitSync: co-op game launcher and service

SplitSync puts supported two-player game ports, online rooms, local saves, game downloads (mods) and updates into one library. The [SplitSync site](https://splitsync-lemonspy.devinmarr.chatgpt.site) has the project overview, your account, support and release notes.

You bring your own game files. **No ROMs or proprietary game assets are distributed.**

Development rules and feature contracts start at [AGENTS.md](AGENTS.md). Planned work is in [SPLITSYNC_BACKLOG.md](SPLITSYNC_BACKLOG.md), and release history is in [CHANGELOG.md](CHANGELOG.md).

## Download

Get the installer for your system from the newest `sidekick-v…` release on the [Releases page](https://github.com/LemonSPY/yoshis-island-coop-online/releases):

- **Windows:** setup `.exe`
- **macOS:** `.dmg` (`arm64` for Apple silicon, `x86_64` for Intel)
- **Linux:** `.AppImage`

Portable Windows and Linux builds are included too, and none of them need Python. Installer files still carry the old *Sidekick* name. See [packaging/RELEASE_NOTES.md](packaging/RELEASE_NOTES.md) for first-run steps.

The launcher updates itself. It checks the site's release feed every 30 seconds while testing is under way, and installs updates when you're not playing.

## Using it

1. **Sign in.** A SplitSync account is required. **Sign in with your browser** shows a code to approve on the site; email and password also work. After signing in you can play offline for up to 30 days.
2. **Add your game.** In **Game setup**, choose the native co-op build and add your own ROM. It is verified on your computer and never uploaded.
3. **Play or open the Lobby** to host or join a room. Both players need the same game build.
4. **Optional:**
   - **Downloads** in Game setup lists extra packages for each game. Required ones install before play.
   - **What's new** appears once after each update.
   - **Save logs for a bug report** (Activity or Settings) makes a zip with personal details blanked out. See the [support page](https://splitsync-lemonspy.devinmarr.chatgpt.site/support).

## Game-port status

The Yoshi's Island port is a development build of native simultaneous two-Yoshi co-op, based on mpolizel/SMW2Recomp v0.2.4. Super Mario World uses the player's own co-op build.

**Online play is experimental and not certified stable.**

- **Tested:** startup on loopback with simulated latency, jitter and loss.
- **Not yet validated:** full co-op gameplay, every boss, form and door, rollback coverage, reconnects, and a real two-PC internet session.
- **Measured results:** see `tests/`.

Earlier findings are in [docs/legacy-yoshicoopclient.md](docs/legacy-yoshicoopclient.md): determinism, the diagnostics checker and the pre-SplitSync client.

## Run from source

Python 3.10 or later:

```powershell
python sidekick/source/main.py          # terminal
python sidekick/source/main.py --gui    # window (needs sidekick/requirements-gui.txt)
```

On Windows you can double-click **Start SplitSync GUI.cmd** or **Start SplitSync.cmd**. On Linux, run `bash start-splitsync.sh`. These scripts set up Python and a private environment when needed. Details and terminal commands are in [sidekick/README.md](sidekick/README.md).

Run the tests with `python -m unittest discover -s sidekick/source -p "test_*.py"`.

## Releasing

1. Bump `APP_VERSION` in `sidekick/source/library.py`, then add the release to `sidekick/compatibility.json` and `CHANGELOG.md`.
2. Push the tag `sidekick-v<APP_VERSION>`; `.github/workflows/release.yml` builds, smoke-tests and publishes every platform.
3. Push `main`. Launchers see the new version through the site's release feed within seconds.

Game packages for Yoshi are built with `tools/prepare_update.ps1`. `native/` holds the title-specific co-op adapter; it is integrated with the pinned upstream port and is not a standalone game source tree.
