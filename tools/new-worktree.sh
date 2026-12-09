#!/usr/bin/env bash
# Give one task its own branch and folder so agents never share a checkout.
#   tools/new-worktree.sh <owner> <topic>
#   tools/new-worktree.sh codex site-password-reset
# Creates branch <owner>/<topic> from the latest origin/main in
# ../<repo>-worktrees/<owner>-<topic>. Remove it after the PR merges:
#   git worktree remove ../<repo>-worktrees/<owner>-<topic>
set -euo pipefail

if [ $# -ne 2 ]; then
  echo "usage: $0 <owner: claude|codex|github-name> <topic-in-kebab-case>" >&2
  exit 2
fi
owner=$1 topic=$2
case "$owner$topic" in *[!a-z0-9-]*)
  echo "owner and topic may contain only a-z, 0-9 and '-'" >&2; exit 2;;
esac

root=$(git rev-parse --show-toplevel)
branch="$owner/$topic"
dir="$(dirname "$root")/$(basename "$root")-worktrees/$owner-$topic"

git -C "$root" fetch origin main
if git -C "$root" show-ref --verify --quiet "refs/heads/$branch"; then
  git -C "$root" worktree add "$dir" "$branch"
else
  git -C "$root" worktree add -b "$branch" "$dir" origin/main
  git -C "$dir" branch --unset-upstream 2>/dev/null || true
fi

echo
echo "Ready: $dir  (branch $branch)"
echo "Start the agent in that folder. Push with: git push -u origin $branch"
