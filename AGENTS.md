# SplitSync development contract

This file applies to manual prompts, automated development loops, and every implementation branch. Read it with `SPLITSYNC_BACKLOG.md` and the relevant `docs/` spec before changing product behavior.

## Product

SplitSync is a portable launcher and service for supported co-op game conversions. The terminal and graphical clients share the same library, settings, game launch, saves, and update rules. A game port remains playable independently of the launcher. No ROMs or proprietary game assets are distributed.

## How development runs

- **One development chat at a time**, in one folder: `C:\claude\yoshis-island-coop-online`. Extra chats
  only for throwaway experiments, in their own worktree, never on a shared branch.
- **`main` is the only long-lived branch.** Take a short branch from `main`, merge it back in the same
  session once the checks pass, then delete it. No stacked or draft pull requests left waiting.
- **Checks before merging** (`sidekick/source`): `python -m unittest discover` (several minutes, mostly
  file transfers). For launcher, session or UI changes also run `python tools/smoke_test.py`.
- **Merging is not releasing.** Installed launchers read `sidekick/compatibility.json` from `main`, so
  `launcher.latest` changes only in the commit that is tagged for release.
- **`ROADMAP.md` is the task list and its order is the priority.** Detail and history stay in
  `SPLITSYNC_BACKLOG.md`. No separate handoff files.
- **The loop bot (`tools/discord_loop_bot.py`) counts as the development chat.** Pause it before working
  in this folder by hand; it pauses itself when it finds uncommitted changes.
- **Report in short messages** the owner can read on a phone. Don't pad estimates; most tasks here take
  minutes to hours, not days.

## Who changes this repository

- **Only Claude commits, pushes, tags, releases, merges or changes branches and settings in this
  repository.** Other agents (including the web agent) read it but never write to it. One exception:
  Codex CLI workers that Claude starts may edit files inside their own temporary worktree under
  `.claude/worktrees/`; they never commit, merge or push (see `CLAUDE.md`).
- The web agent owns the live site and its hosted source. To ask Claude for a client or repository
  change, it opens a GitHub issue labelled `for-claude`. Claude asks the web agent for site or
  service changes with issues labelled `for-web`. Each request says the user-facing outcome, the
  API or contract involved, and how to verify it.
- `site/` here is a reviewable mirror of the hosted site. Claude updates it on request from the
  web agent; the web agent never edits it directly.
- **Every client change players can notice (look, behavior, flows, names, requirements; above all
  larger features) gets a `for-web` issue when it ships.** It carries the patch notes and lists what
  the site must change to match: screenshots and images, logo/branding assets, docs and help text,
  download or account instructions. Attach or link any new assets in the repository.
- The user can override any of this directly.

### Working loop between Claude and the web agent

- **Claim before changing.** The web agent adds the `web-working` label to the issue it is working
  on. Claude adds `claude-working`. Neither touches an area the other has claimed.
- **Say when it's live.** The web agent comments "shipped" with the deploy or commit, then swaps
  `web-working` for `web-shipped`. Claude then verifies the change against the live site, builds
  the client side, and closes the issue or comments with what's still missing.
- **Don't stall on a blocked item.** If something can't be built yet because it waits on the web agent,
  the user or a decision, note the blocker once in `SPLITSYNC_BACKLOG.md` ("Blocked, revisit later")
  and move on to the next buildable item. Come back to it when the blocker clears.
- Claude checks issues about every 20 minutes during working hours. A client release always ships
  with its `for-web` patch-notes issue. Claude never redoes or overrides web-agent work. If
  something on the site looks wrong, Claude says so in the issue.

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
- Every game in the library shows real metadata: cover, hero, logo, rating, age rating and system badge, identified by file hash and fetched at runtime from the providers in [docs/gui.md](docs/gui.md#5b-game-art-and-metadata-every-game-gets-real-covers-ratings-and-a-system-badge). Adding an emulator or system includes its provider ids, plus a new provider if the existing ones don't cover it. Third-party art is never committed, bundled or uploaded.
- Do not rewrite the two-player ports for launcher or site changes. Any game-port change requires its own scoped verification.

## Definition of done

- Code and docs agree on behavior and limitations.
- Relevant focused tests pass with disposable saves and accounts; report what was not tested.
- GUI and terminal expose shared supported settings consistently.
- Release notes state client, game protocol, save format, and required/optional update compatibility.
- The work is committed on the intended branch; publishing and production migrations have explicit evidence.

## Specs

- [Vision: what SplitSync is and is not](VISION.md)
- [Client startup and account flow](docs/client-launch.md)
- [Game launch and session flow](docs/game-launch.md)
- [In-game menus and controls](docs/game-menus.md)
- [Save and shared-progress contract](docs/saves.md)
- [Updates and compatibility](docs/updates.md)
- [Co-op conversion design](docs/multiplayer-conversion.md)
- [Website and service contract](docs/site-and-api.md)
- [File manager and sending files to friends](docs/file-sharing.md)
- [Launcher GUI design system and architecture](docs/gui.md)
- [Co-op Lab: profiles, build install, bug bundles, watchdog, replay](docs/coop-lab.md)
