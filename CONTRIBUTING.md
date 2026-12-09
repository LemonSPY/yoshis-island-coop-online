# Contributing to SplitSync

This guide covers how people and AI agents (Claude, Codex) work on this repository at the same time without breaking each other's work. Product rules are in [AGENTS.md](AGENTS.md). Read both before your first change.

## Daily workflow

1. **Pick or open an issue.** Assign yourself, or comment with the branch name you will use (agents: the person starting the agent does this). One issue per task.
2. **Create your own branch and folder:**

   ```bash
   tools/new-worktree.sh <owner> <topic>
   ```

   For example, `tools/new-worktree.sh codex site-password-reset` creates branch `codex/site-password-reset` from the latest `main` in `../yoshis-island-coop-online-worktrees/codex-site-password-reset`. Start the agent or editor **in that folder**. Two agents in one folder is the most common source of lost or mixed-up changes.
3. **Work in one area** (client, legacy client, game ports, site, specs; the table is in AGENTS.md). Keep commits focused.
4. **Check before you push:**

   ```bash
   tools/check.sh
   ```

   Add `--site` if you changed `site/`.
5. **Stay current with `main`** before opening or updating a PR:

   ```bash
   git fetch origin main && git merge origin/main
   ```

6. **Open a pull request** (draft while it is still in progress). Fill in the template, especially *Compatibility*, *Evidence* and *Not tested*.
7. **After merge,** remove the worktree:

   ```bash
   git worktree remove ../yoshis-island-coop-online-worktrees/<owner>-<topic>
   ```

### Cloud agents

Claude Code on the web and Codex cloud each run in their own container, so they do not share a folder. They still need their own branch, and they must start from the latest `main`. Give each cloud task one issue and one area. Do not give two agents overlapping issues at the same time.

### Running Claude and Codex locally at the same time

Each agent gets its own worktree (step 2). Do not point both at the main checkout. Claude reads `CLAUDE.md`, which imports `AGENTS.md`; Codex reads `AGENTS.md` directly, so both follow the same rules.

## Files that conflict easily

| File | Rule |
|---|---|
| `sidekick/source/library.py` (`APP_VERSION`), `sidekick/compatibility.json`, `CHANGELOG.md` table, `packaging/RELEASE_NOTES.md` | Edited **only** in a release PR. Feature PRs put their compatibility notes in the PR description. |
| `SPLITSYNC_BACKLOG.md` | Decisions and blocked dependencies only. Progress and evidence go in the PR and issue, not here. |
| `AGENTS.md`, `docs/*.md` | Contract changes get their own PR before the code that depends on them. |
| `site/package-lock.json` | Only change it via `npm install` in the PR that changes `site/package.json`. On a conflict, take `main`'s lockfile and re-run `npm install`. |

## Releases

One person (or one agent session that person starts) cuts a release at a time:

1. Branch `release/<version>` from `main`.
2. Follow [CHANGELOG.md → Releasing](CHANGELOG.md#releasing), using the compatibility notes from the merged PRs since the last tag.
3. Merge the release PR, then push the tag `sidekick-v<version>` from `main`.

## Branch names

| Who | Pattern |
|---|---|
| Claude | `claude/<topic>` |
| Codex | `codex/<topic>` |
| People | `<github-name>/<topic>` |
| Releases | `release/<version>` |

## Repository settings (maintainer, one-time)

These are GitHub settings and cannot be committed. In **Settings → Rules → Rulesets**, add a ruleset for the default branch `main`:

- Require a pull request before merging. Require 1 approval once a second person joins, and turn on *Require review from Code Owners*.
- Require status checks to pass: `python (3.10)`, `python (3.12)` and `site` (from the CI workflow). Turn on *Require branches to be up to date before merging*.
- Block force pushes and deletions.

In **Settings → General**, turn on *Automatically delete head branches* and *Allow squash merging* (set as the default), so each PR lands as one commit.
