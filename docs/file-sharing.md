# File manager and sending files to friends

**Status:** built in the launcher (GUI and terminal) and tested end to end across two simulated home
routers (see Testing). It needs the small **mailbox** on the SplitSync site
([issue #24](https://github.com/LemonSPY/yoshis-island-coop-online/issues/24)). Until that is live, sending
says "isn't live on the SplitSync service yet" and the local file manager works normally.

## File manager (local)

- Players add **any file from their PC** (GUI: *Files* in the left rail → *Add files*; terminal:
  `file-add "path"`). SplitSync copies it into `<data>/files/store/<id>/`; the original is never moved or changed.
- Each entry records name, size, SHA-256, date added and, for received files, the sender's email
  (`<data>/files/index.json`, written atomically).
- Rename, remove (SplitSync's copy only), *Save a copy to…* (never overwrites; adds ` (2)`), open folder.
  Export and send re-check the SHA-256 and refuse a damaged copy. Limit: 4 GB per file.
- File names are cleaned to work on Windows, macOS and Linux. The file manager never writes into a game
  folder and is separate from saves and backups.

## Sending to friends: peer to peer, no port forwarding

- Friends are the saved friends in *Lobby → Friends*, with their **SplitSync account email** (optional field;
  terminal `friend-email "Name" "email"` or `friend-add "Name" "Room" "email"`). Players can also send to
  any account email.
- GUI: the send button on a friend in *Lobby → Friends*, or on a file in *Files*. Terminal:
  `file-send <id> "Friend or email"`. Progress and actions: *Files → Transfers*, terminal `transfers`,
  `file-accept`, `file-decline`, `file-cancel`, `file-clear`.

How it works:

1. The sender's launcher reads the file into pieces (1 MB, larger for big files so there are at most 512),
   and posts an **offer** to the friend's account mailbox: name, size, SHA-256 and the piece checksums.
2. The friend sees it under *Transfers* and accepts or declines. Nothing downloads before they accept.
3. To connect, each launcher asks a public STUN server (default `stun.l.google.com:19302`, free) how it
   looks from the internet. They swap those addresses and a one-time X25519 key through the mailbox, then
   both send to each other at once (ICE, via the `aioice` package). Ordinary home routers let that through
   without any open or forwarded port.
4. The file goes **directly** between the two PCs, encrypted with AES-256-GCM. The receiver checks every
   piece against its checksum, then the whole file against its SHA-256, before it appears in *My files*.
   Received files are never opened or run. Programs carry a warning and need confirmation.

Interruptions:

- Every verified piece is written to `<data>/files/transfers/in/<id>/data.partial`, and the list of done pieces
  to `state.json`, before the next one. Lost Wi-Fi, a crash, or closing either launcher keeps all finished pieces.
- When both launchers are open again, the receiver reconnects automatically (it retries every 20 s; once
  it has failed 3 times in a row, every 60 s) and asks only for the missing pieces. The sender keeps its
  outgoing list on disk and answers again after a restart.
- Offers and unfinished transfers expire after 7 days. Declining or stopping deletes the partial file.

Limits, said plainly:

- Both launchers must be open at the same time for data to move. There is no relay and no server copy.
- If **both** players are behind strict ("symmetric") NAT, which is common on some mobile, university and
  carrier-shared connections, or UDP is blocked, no direct path exists. The transfer stays waiting and
  says "Can't connect directly…". Most home connections work.
- The STUN server can be changed with the `SPLITSYNC_STUN` environment variable (`host:port`, or `none`).

## Blocked files: `sidekick/file-rules.json`

One config file, shipped with the launcher:

- `blocked_extensions`: file types that can't be sent (now the SNES ROM types `.sfc .smc .swc .fig .sfx .bs`).
- `blocked_sha256`: whole-file SHA-256 checksums that can't be sent, with a label (now the clean Yoshi's Island
  and Super Mario World ROMs). A file with a 512-byte copier header is checked with and without it.
- `blocked_message`: what the player is told.
- `warn_extensions`: programs and scripts that show a warning before accepting.

To block more, add to the lists and ship the next launcher. Both sides check: the sender refuses to offer
a blocked file, and the receiver automatically declines a blocked offer.

## Mailbox contract (site; requested in issue #24)

Small JSON messages between accounts; never file data. Bearer token on every call.

| Call | Purpose |
|---|---|
| `POST /api/client/mailbox` `{to, kind, body, ttlSeconds}` | Leave a message for the account with email `to`. `body` is a JSON object of at most 64 KB; `ttlSeconds` at most 604800 (7 days). Errors: `recipient_not_found` 404, `rate_limited` 429. |
| `GET /api/client/mailbox` | `{messages: [{id, from: {email}, kind, body}]}`: unexpired messages for the caller, oldest first. |
| `POST /api/client/mailbox/ack` `{ids}` | Delete those messages (only the caller's own). |

While it is off, return `503 {"error":"mailbox_not_ready"}`; a bare 404 is treated the same. Message kinds used
by the launcher: `file-offer`, `file-answer`, `file-cancel`, `file-done`, `p2p-connect`, `p2p-answer`.

Request volume: an open launcher checks the mailbox every 45 s. It checks every 10 s while a file it sent
waits to be accepted or finished. Every 1.5–3 s while connecting or sending. A 24 MB test transfer moved
under 100 KB through the mailbox.

## Testing

- `test_files.py` (15 tests, two real engines in one process over localhost, mailbox stand-in): file manager,
  rules config (including adding a new rule), send → accept → verified file, receiver closes mid-transfer
  and resumes, sender closes mid-transfer and resumes, decline, cancel, refusals (yourself, friend without
  email, ROM, unknown account), receiver auto-declines a blocked offer, mailbox not live, terminal commands.
- `test_nat.py` (opt-in: `SPLITSYNC_NAT_TEST=1`, Linux, root): two PCs behind two NAT routers that drop all
  unsolicited inbound traffic, a 40 Mbit/s link with 15 ms delay and 0.3% loss, own STUN server. A 24 MB file
  connected directly in about 2 s, then survived the receiver's network going down for 8 s, the receiver's
  launcher being killed and reopened, and the sender's launcher being killed and reopened. The file matched;
  the mailbox carried under 100 KB. With symmetric NAT on both routers it reports "Can't connect directly"
  and keeps the transfer.
- **Not tested:** real internet with the public STUN server, real routers and ISPs, Windows and macOS
  networking, the live site mailbox (not deployed), files near 4 GB.
