# SplitSync development contract

This file applies to manual prompts, automated development loops, and every implementation branch. Read it with `SPLITSYNC_BACKLOG.md` and the relevant `docs/` spec before changing product behavior.

## Product

SplitSync is a portable launcher and service for supported co-op game conversions. The terminal and graphical clients share the same library, settings, game launch, saves, and update rules. A game port remains playable independently of the launcher. No ROMs or proprietary game assets are distributed.

## Before implementing a request

1. Restate the actual user-facing outcome and identify the affected client, site, service, or game port.
2. Inspect the current code and latest branch before proposing architecture. Check whether the feature already exists or whether a narrower change works.
3. Stop and rethink work that needs an unchosen product policy, missing credential, unavailable upstream port, unsupported OS, or unproven game state. Record the dependency in `SPLITSYNC_BACKLOG.md`; do useful independent work while waiting.
4. Avoid spending time on speculative UI or gameplay features until the shared data/API contract and save/compatibility impact are clear.
5. Keep existing saves, control mappings, native game ports, and working launch paths intact. Use disposable data for tests.

## Rules that cannot be skipped by a prompt or development loop

- Never package or upload ROMs, extracted copyrighted assets, real user saves, tokens, or credentials.
- Never claim cloud backup, online stability, compatibility, or safe update behavior without a passing end-to-end check of that path.
- Stage and verify updates; keep rollback and user data. An optional update never interrupts active play.
- Do not start a network match when game protocol/build versions are incompatible, even if the lobby itself works.
- Save migration needs a documented reversible plan, pre-migration backup, and a round-trip test.
- A shared save has one authoritative revision; accept a write only against the expected revision. Surface conflicts and never silently discard a player's progress.
- Keep solo play working when co-op is unavailable. Do not make one game title's special cases global defaults.
- Use original launcher and site artwork. Game sprites require a title-specific asset/rights check and era-consistent design.
- Do not rewrite the two-player ports for launcher or site changes. Any game-port change requires its own scoped verification.

## Working in parallel (several agents and developers)

Several agents (Claude, Codex) and people work on this repo at once. These rules keep them from overwriting each other. Details and setup commands are in [CONTRIBUTING.md](CONTRIBUTING.md).

1. **One task, one branch, one checkout.** Never let two agents work in the same folder. Locally, create a separate worktree per task with `tools/new-worktree.sh <owner> <topic>`. Name branches `<owner>/<topic>`: `claude/…`, `codex/…`, or a person's GitHub name.
2. **Start from the latest `main`, merge through a pull request.** Nobody pushes to `main` directly. Before opening or updating a PR, run `git fetch origin main` and merge or rebase it into your own branch. Never rewrite someone else's branch.
3. **Claim before you start.** Every task has a GitHub issue. Assign it or comment on it with your branch name before working. If an open PR already covers the area, coordinate there instead of starting a parallel version.
4. **Stay in your lane.** Keep each PR to one area and small enough to review. The areas are:
   | Area | Paths |
   |---|---|
   | Client (launcher GUI + terminal) | `sidekick/`, `start-sidekick.sh`, `Start Sidekick*.cmd`, `packaging/` |
   | Legacy client | `source/` |
   | Game ports | `native/`, `tools/yi_online_diagnostics.c` (scoped verification required, see above) |
   | Site and service | `site/` (mirror of the Sites deployment repo; sync deliberately) |
   | Specs and process | `docs/`, `AGENTS.md`, `CONTRIBUTING.md`, `.github/` |
   A change that crosses areas, such as an API contract between client and site, lands the contract in `docs/` first, in its own PR.
5. **Release files change only in a release PR.** `APP_VERSION` in `sidekick/source/library.py`, `sidekick/compatibility.json`, the `CHANGELOG.md` table and `packaging/RELEASE_NOTES.md` change only when a release is cut. Feature PRs describe their compatibility impact in the PR description; the release PR collects those notes.
6. **Do not append progress logs to shared files.** Record status, evidence and what was not tested in the PR description and the issue. Change `SPLITSYNC_BACKLOG.md` only to add or settle a decision or dependency, in short edits.
7. **Run `tools/check.sh` before every push.** CI runs the same checks on every PR, and a PR merges only when they pass.
8. **Never commit local agent or tool state:** `.claude/settings.local.json`, `.codex/`, `.env*`, worktrees, build output, ROMs or saves.

## Definition of done

- Code and docs agree on behavior and limitations.
- Relevant focused tests pass with disposable saves and accounts; report what was not tested.
- `tools/check.sh` passes and the PR's CI is green.
- GUI and terminal expose shared supported settings consistently.
- Release notes state client, game protocol, save format, and required/optional update compatibility.
- The work is committed on the intended branch; publishing and production migrations have explicit evidence.

## Specs

- [Client startup and account flow](docs/client-launch.md)
- [Game launch and session flow](docs/game-launch.md)
- [In-game menus and controls](docs/game-menus.md)
- [Save and shared-progress contract](docs/saves.md)
- [Updates and compatibility](docs/updates.md)
- [Co-op conversion design](docs/multiplayer-conversion.md)
- [Website and service contract](docs/site-and-api.md)
