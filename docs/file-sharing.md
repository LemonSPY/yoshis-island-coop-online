# File manager and sending files to friends

**Status:** the local file manager is built (GUI and terminal) and tested. Sending
and receiving are built in the client against the service contract below and
tested only against a local stand-in. **The SplitSync service does not offer
these endpoints yet.** Until it does, the client says "Sending files to friends
isn't live on the SplitSync service yet" and keeps working.

## File manager (local)

- Players add **any file from their PC** (GUI: *Files* in the left rail → *Add files*;
  terminal: `file-add "path"`). SplitSync copies the file into `<data>/files/store/<id>/`.
  The original is never moved or changed.
- Each entry records name, size, SHA-256, date added and, for received files, the
  sender's email. The index is `<data>/files/index.json`, written atomically.
- Actions: rename, remove (deletes only SplitSync's copy), *Save a copy to…* (never
  overwrites; adds ` (2)`), open folder. Export and send re-check the SHA-256 and
  refuse a damaged copy.
- File names are cleaned so they work on Windows, macOS and Linux. They cannot
  contain path separators or reserved device names.
- Limit: 4 GB per file in the file manager.
- The file manager is separate from game saves, save backups and game installs.
  It never writes into a game folder.

## Sending to friends

- Friends are the saved friends in *Lobby → Friends*. Sending needs the friend's
  **SplitSync account email** (new optional field; terminal `friend-email "Name" "email"`
  or `friend-add "Name" "Room" "email"`). Players can also send to any account email.
- GUI: the send button on a friend in *Lobby → Friends* (pick a stored file or add one
  from the PC), or the send button on a file in *Files*. Terminal: `file-send <id> "Friend or email"`.
- The recipient sees the file in *Files → From friends* (terminal `inbox`). Nothing downloads
  until they choose *Accept* (`file-accept <id>`). They can decline it instead (`file-decline <id>`).
  The launcher checks the inbox once a minute while signed in and says when new files arrive.
- An accepted file is downloaded to `<data>/files/incoming`, checked against the announced
  size and SHA-256, then moved into the file manager. A mismatch is thrown away and the
  file stays in the inbox so it can be retried. SplitSync never opens or runs a received
  file. Programs and scripts carry a warning, and accepting one asks for confirmation.
- **Game ROM images cannot be sent.** This covers SNES ROM file types (`.sfc .smc .swc .fig
  .sfx .bs`) and any file matching a supported game's clean ROM, with or without a
  copier header, whatever its name. Each player supplies their own ROM. The service should
  enforce the same check (`file_blocked`).
- Limit: 100 MB per sent file. Files expire after 7 days if not accepted.
- Sending does not touch saves, game builds or the co-op protocol. It is not a save-sharing
  feature: shared saves follow [saves.md](saves.md) and remain deferred.

## Service contract (proposed; site work requested from the web agent)

Bearer token from the client sign-in on every call. JSON errors use `{ "error": code }`.

| Call | Purpose |
|---|---|
| `POST /api/client/files` `{to, name, size, sha256}` | Create a drop for the account with email `to`. 201 `{id, expiresAt}`. Errors: `recipient_not_found` (404), `recipient_is_sender` (400), `file_too_large` (413, over 100 MB), `quota_exceeded` (429), `rate_limited` (429), `file_blocked` (422). |
| `PUT /api/client/files/{id}/content` | Raw bytes (`application/octet-stream`, `Content-Length` = size). Sender only. The server verifies size and SHA-256 (`hash_mismatch`, 422). The drop appears in the recipient's inbox only after this succeeds. |
| `GET /api/client/files/inbox` | `{files: [{id, name, size, sha256, from: {email}, sentAt, expiresAt}]}`: complete, unexpired drops for the caller. |
| `GET /api/client/files/{id}/content` | Recipient only. The raw bytes. |
| `DELETE /api/client/files/{id}` | Sender (cancel) or recipient (after accept, or decline). Deletes the object. `drop_not_found` (404) when gone. |

- While the feature is off, every route returns `503 {"error":"file_sharing_not_ready"}`. The
  client treats that, or a plain 404 with no code, as "not live yet".
- Storage: R2 object per drop, deleted on accept, decline, cancel or expiry (7 days). Count
  pending drops against a per-sender quota. Account deletion removes the account's sent and
  received drops (see issue #20).
- The sender learns whether an email has an account (`recipient_not_found`). If that is not
  acceptable, the service may instead accept silently and drop the file. The client handles both.

## Not tested

- Any real upload or download: the service routes do not exist yet. Tests use a local stand-in
  (`sidekick/source/test_files.py`): round trip, corrupt download, decline, refusals
  (self, unknown account, friend without email, ROM by extension and by hash, size), service not
  live and offline.
- Two real accounts on two PCs, large files near the limit, interrupted transfers, expiry.
