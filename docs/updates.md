# Updates, versions, and rollback

**Status:** target contract. Existing release/install paths need reconciliation with the current distribution decision.

- Every published release has a signed or otherwise authenticated manifest with client version, game build hashes, co-op protocol, save format, compatible version ranges, required/optional flag, release notes, asset sizes, and checksums.
- Check at client launch and periodically when idle. Optional updates show a cancellable five-second foreground countdown. An active game or unsaved operation defers installation. Required updates block incompatible game launch, while lobby text/discovery may remain available.
- Download into a staging directory, display transferred/total MB, verify all files and manifest, and prepare a backup of the working client and saves. Keep old files until the new build launches successfully. A lost connection, checksum mismatch, write failure, or failed launch restores the previous working build.
- The client remains on the loading/update screen until application completes. Relaunch only when a changed loaded file requires it; after relaunch, restore the previous library/room context where safe. Do not promise zero relaunch on every platform.
- A skipped optional update remains visible. Retry is idempotent and resumes or restarts safely. Release notes say which prior versions can share a lobby, launch a game, and read/write each save format.
- A migration must first back up local and cloud revisions, validate conversion, and retain a reverse path or old readable snapshot. If rollback cannot restore saves, do not apply the update automatically.

Before enabling an updater, run interrupted download, malicious/corrupt payload, insufficient disk, locked file, failed restart, incompatible lobby, and save-preservation tests on each supported OS.
