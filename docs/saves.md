# Saves, backups, progress, and sharing

**Status:** target contract. Existing game saves remain authoritative until a tested migration is available.

## Local copies

- Keep the active save in the portable app data directory. On every completed, stable save change, create a versioned backup under the OS Documents/SplitSync directory. Back up before updates or migrations as well.
- Write a new file to a temporary path, flush it, verify its checksum and metadata, then atomically replace the destination when the filesystem supports it. Keep multiple older revisions and do not use sync of a live emulator memory file as a save.
- A backup includes game ID, game build, save format, timestamp, player set, source revision, and checksum. List and restore from both portable and Documents copies. Never package these copies with an app release.
- A missing Documents directory or permission error must be visible and must not delete the portable copy. Test recovery after truncated files, failed disk writes, and a damaged app folder.

## Cloud and shared timeline

- Email/password accounts own their cloud saves. Upload only explicit save data, never ROM or executable. Use HTTPS and server-side authorization for every read/write. Support export and deletion.
- Shared saves have an owner and invited members. A single authoritative revision is guarded by compare-and-swap: each update must name its expected previous revision. An outdated update returns a conflict with both revisions preserved for review.
- Either friend may continue solo when the other leaves. The service grants a time-bounded write lease or equivalent conflict protection; a second active writer cannot silently overwrite progress. Invite removal blocks future writes but does not erase local backups.
- Client queues offline changes and reconciles on reconnection; it never silently chooses a winner in a conflict. Define quota, retention, and encryption ownership before launch.

## Progress display

Each game adapter reads its actual save schema. Define a title-specific set of milestones (levels/exits, bosses, collectibles, secrets), their weights, and unknown fields. Show an estimate with its basis, or “unknown” when the save cannot support a reliable percentage. Never derive completion solely from play time.
