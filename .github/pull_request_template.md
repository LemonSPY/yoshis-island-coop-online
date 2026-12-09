## What changes for players or developers

<!-- One or two sentences. Link the issue: Closes #… -->

## Area

<!-- Client / Legacy client / Game ports / Site and service / Specs and process (see AGENTS.md). One area per PR. -->

## Author

<!-- Person, or agent (Claude / Codex) and who started it. -->

## Compatibility

- Client protocol / game build:
- Save format: <!-- unchanged, or link the migration plan, backup and round-trip test -->
- Update: <!-- required or optional, and why -->

## Evidence

<!-- Commands run and their result. tools/check.sh at minimum. Use disposable saves and accounts. -->

## Not tested

<!-- Be explicit: OS, real two-PC session, packaged build, deployed site… -->

## Checklist

- [ ] Branched from the latest `main`; one area only
- [ ] `tools/check.sh` passes
- [ ] No ROMs, real saves, tokens or credentials
- [ ] No version, `compatibility.json` or `CHANGELOG.md` edits (release PRs only)
- [ ] Docs updated where behavior changed
