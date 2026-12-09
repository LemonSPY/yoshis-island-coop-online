#!/usr/bin/env bash
# Run the same checks CI runs on every pull request.
#   tools/check.sh          Python checks (fast, no network)
#   tools/check.sh --site   also type-check and lint site/ (needs Node 22.13+)
set -euo pipefail
cd "$(dirname "$0")/.."

PY=${PYTHON:-python3}
command -v "$PY" >/dev/null || PY=python

step() { printf '\n== %s\n' "$*"; }

step "Compile Python sources"
"$PY" -m compileall -q sidekick/source source packaging/make_icon.py

step "Launcher unit tests (sidekick/source)"
"$PY" -m unittest discover -s sidekick/source -p 'test_*.py'

step "Legacy client unit tests (source)"
(cd source && "$PY" -m unittest discover -p 'test_*.py')

step "JSON manifests parse"
for f in sidekick/compatibility.json sidekick/channel-preview.json; do
  "$PY" -c 'import json,sys; json.load(open(sys.argv[1], encoding="utf-8"))' "$f"
done

step "No ROMs, saves or secrets tracked"
bad=$(git ls-files | grep -iE '\.(sfc|smc|srm|sav|pem|key)$|(^|/)\.env($|\.)|(^|/)\.dev\.vars|settings\.local\.json$' || true)
if [ -n "$bad" ]; then
  echo "These files must not be committed:"; echo "$bad"; exit 1
fi

if [ "${1:-}" = "--site" ]; then
  step "Site: install, type-check, lint"
  (cd site && npm ci --no-audit --no-fund && npx tsc --noEmit && npm run lint)
fi

printf '\nAll checks passed.\n'
