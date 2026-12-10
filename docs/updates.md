# Updates, versions, and rollback

**Status:** target contract. Existing release/install paths need reconciliation with the current distribution decision.

- Every published release has a signed or otherwise authenticated manifest with client version, game build hashes, co-op protocol, save format, compatible version ranges, required/optional flag, release notes, asset sizes, and checksums.
- Check at client launch and periodically when idle. Optional updates show a cancellable five-second foreground countdown. An active game or unsaved operation defers installation. Required updates block incompatible game launch, while lobby text/discovery may remain available.
- Download into a staging directory, display transferred/total MB, verify all files and manifest, and prepare a backup of the working client and saves. Keep old files until the new build launches successfully. A lost connection, checksum mismatch, write failure, or failed launch restores the previous working build.
- The client remains on the loading/update screen until application completes. Relaunch only when a changed loaded file requires it; after relaunch, restore the previous library/room context where safe. Do not promise zero relaunch on every platform.
- A skipped optional update remains visible. Retry is idempotent and resumes or restarts safely. Release notes say which prior versions can share a lobby, launch a game, and read/write each save format.
- A migration must first back up local and cloud revisions, validate conversion, and retain a reverse path or old readable snapshot. If rollback cannot restore saves, do not apply the update automatically.

Before enabling an updater, run interrupted download, malicious/corrupt payload, insufficient disk, locked file, failed restart, incompatible lobby, and save-preservation tests on each supported OS.

## Code patches (code in 0.3.0-preview.15; switched on by the first full release with a patch key)

A code patch ships only the launcher's own Python modules and data files (a few hundred KB) to
installed builds, so small fixes don't need new installers. Full releases are still needed for
anything else.

- **What a patch can carry:** `sidekick/source/*.py` (not `app.py`, `bootstrap.py` or tests),
  `file-rules.json`, and the art folder. **Full release only:** new or changed Python packages
  (`requirements-gui.txt`), `packaging/`, `native/`, the web UI (`sidekick/ui/`), `app.py`, `bootstrap.py`, and any import the
  base build does not already bundle. `tools/make_patch.py` refuses a patch that needs any of these.
- **Signed:** `patch.json` lists every file's SHA-256 and is signed with Ed25519. The private key is
  the GitHub Actions secret `SPLITSYNC_PATCH_KEY`; the public key is `PUBLIC_KEY` in
  `sidekick/source/bootstrap.py`. A build without a public key never loads patches. Create the pair
  with `tools/patch_key.py` on your own computer.
- **Versions:** `launcher.latest` in `compatibility.json` is always the newest *full* release, so
  launchers from before patches keep working. `launcher.latest_patch` names a newer patch; its
  release entry has `"patch": true` and `"base"`, the oldest full build it applies to. A build older
  than `base` installs the full release first, then the patch.
- **Install:** the launcher downloads `splitsync-patch-<version>.zip` from the GitHub release
  `sidekick-patch-v<version>`, checks the signature, version, base and every file, unpacks to
  `<data>/patches/<version>.partial`, checks again, and renames. Nothing running changes. It then
  restarts; `app.py` → `bootstrap.install()` puts the patch's modules ahead of the build's.
- **Rollback:** every start counts until the launcher has been up for 5 seconds (GUI) or reaches its
  prompt (terminal). A patch that doesn't get there in 2 starts is marked bad and never reinstalled;
  the previous good patch, or the installed build, runs instead and the player is told. A damaged
  patch folder is skipped. Installing a newer full build ignores older patches. Saves and settings
  are never part of a patch. Log: `<data>/patches/patch.log`.
- **Source checkouts** update by checking out the release tag (`sidekick-patch-v<version>`).

### Publishing a patch

1. Bump `APP_VERSION` in `sidekick/source/library.py`.
2. In `sidekick/compatibility.json` add a release entry with `"patch": true`, `"base"` (usually the
   current `latest`), `required: false`, `compatible_with` and `summary`. Set `launcher.latest_patch`
   to the new version. Leave `launcher.latest` alone.
3. Add the CHANGELOG row. Push the branch: `.github/workflows/patch.yml` runs the tests, builds and
   signs the patch, and publishes the `sidekick-patch-v<version>` pre-release.
4. Merge to main. Launchers read `compatibility.json` from main and offer the patch.

Verified: a PyInstaller build (Linux) took a signed patch, loaded the patched modules and rules for
the GUI and terminal, kept it across restarts, and `test_patches.py` covers bad signatures, tampered
files, wrong base, not-newer versions, path escapes, rollback to the previous patch or the build, and
the update plan. Not yet verified: Windows and macOS packaged builds, and a patch published by CI.
