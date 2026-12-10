# Handoff (2026-12-10)

Snapshot for the next development chat. Read after `AGENTS.md`. Update or delete it once it is out of date.

## Next
The owner wants to restructure how development is run before more feature work. Ask them what they have in mind.
They found multi-day estimates far too long, and parallel chats working on shared branches caused confusion.

## This branch: `claude/web-ui` (PR #32, worktree `C:\claude\splitsync-webui`)
Local commits are **not pushed**.

- New Svelte UI behind `python app.py --new-ui` (source in `sidekick/ui/`; run `npm ci && npm run build` first).
  Restyled to `docs/launcher-redesign/`, with splash and motion. Not in the installers yet.
- Client log: `<data>/logs/launcher.log` (`sidekick/source/logs.py`); `SPLITSYNC_DEBUG=1` for more.
  `send-logs` includes it.
- Smoke test: `python tools/smoke_test.py [-v]`. Opens both launcher windows, runs two clients (host and join),
  sends a file, plays a few seconds, scans logs. Silent unless something fails.

### Test status
- `test_bridge`, `test_webui`, `test_logbundle`, `test_session`: 25 passed with the logging changes.
- `test_files.py`: **2 failures** in a partial run (one was `TransferTest::test_receiver_closes_and_resumes`).
  Not yet known whether they happen without the logging changes. Check this first. The file takes several minutes.
- `tools/smoke_test.py`: **never run**. Needs Yoshi installed, a ROM added and a signed-in launcher on this PC.
- The remaining test files were not run after the logging changes.

## Not done
- Repo and docs cleanup (requested, not started). Candidates to check, not yet confirmed unused: `tests/*.json`,
  `docs/legacy-yoshicoopclient.md`, `docs/launcher-redesign/v1-boxed/`, `native/delay-pacing.patch`.
- New UI: sign-up and profile are not wired to the site, no ROM folder scan, and planned features
  (friends, invites, room lobby, shared saves, public rooms) show "Coming soon".
- Packaging the new UI and Qt WebEngine into the installers, then making it the default.

## Other branches and PRs
| Branch | PR | Notes |
|---|---|---|
| `claude/coop-lab` | #33 draft | Profiles, build auto-install, bug bundles, replay. Revive fix never built or run. No file overlap with the UI work. |
| `claude/brave-fermi-uas057` | #25 draft | Mockups and GUI spec. Already contained in #32 and #33. |
| `claude/elegant-edison-jnsoza` | #23 draft | File sharing. All but one doc commit (`1c85238`) is inside #25. |
| `claude/sharp-keller-trml1q` | #1 draft | Stale, far behind `main`. Candidate to close. |
| `spike/wii-libretro` | none | Local only (worktree `C:\claude\splitsync-wii-spike`), never pushed. |
| `sidekick-terminal`, `sidekick-launcher-ui` | none | Local, nothing that isn't on `main`. |

Suggested merge order (needs the owner's OK): #32, then #33, then `1c85238`; close #1, #23, #25.
`main` is at 0.3.0-preview.14.

## Website (web agent's side)
- Reported shipped: launcher sign-up and profile (#31, contract in its last comment), file mailbox (#24).
  The client has not been checked against either.
- Open: #2 password reset (owner must pick an email provider and sending domain), #12 mods catalog and owner key,
  #20 account deletion (before cloud saves), #34 file transfer help pages.
- Not yet requested, contracts needed for the new UI: friend accounts, presence, invites, metadata proxy
  (`docs/gui.md` section 5b).

## Waiting on the owner
Email provider and domain; mods owner account; code-patch signing key; code signing yes/no; how new players get
the Yoshi build; the boss-platform revive test (steps in PR #33).
