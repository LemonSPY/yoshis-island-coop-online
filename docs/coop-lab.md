# Co-op Lab

**Status:** design plus first tooling. Nothing here has been run against a real game build; the container that wrote it had no ROM and could not build the port. Verification steps for the owner's PC are in each section and in `native/sidekick/README.md`.

Co-op Lab is deterministic, no-AI tooling that makes co-op ports easier to ship, test and fix. Nothing in it runs inside a game loop except small native hooks specified in (c) and (d).

Rules from [AGENTS.md](../AGENTS.md) bind every part: no ROMs, extracted assets, real saves or tokens in any bundle or repo file; a game-port change needs its own scoped verification; Super Mario World's co-op build is external and we do not change its port.

## (a) Game profiles

One file per game: `sidekick/games/<id>/profile.json`, validated against `sidekick/games/profile.schema.json`, loaded by `sidekick/source/profiles.py`. `library.GAMES` is derived from the profiles through a compatibility shim, so existing callers keep the same keys (`title`, `lobby`, `exe`, `rom_hash`).

| Field | Meaning |
| --- | --- |
| `id`, `title`, `lobby` | Launcher key, display title, lobby game name |
| `systems` | e.g. `["snes"]` (feeds the system badge, docs/gui.md 5b) |
| `rom.sha256` | Accepted ROM fingerprints (headerless). Empty list means "not verified by us" |
| `coop_build` | Where the co-op build comes from, per OS: `source` (`channel` = existing channel catalog, `release-asset`, `catalog-package`, or `manual`), file name, `sha256`, `exe`, `exe_sha256` |
| `players` | `min`, `max` |
| `host_settings` | Definitions: `key`, `label`, `type` (`bool`/`int`/`choice`), `default`, `scope` (`host-only` or `broadcast`) |
| `watchdog.ram` | Named addresses: `name`, `space`, `address`, `size`, `semantics`, `evidence`. Only addresses evidenced in our C overlay or docs; the rest are `TODO` entries with no address |
| `invariants` | Rule list evaluated by `sidekick/source/invariants.py` (see (d)) |
| `metadata` | Provider ids for covers/ratings (placeholder until the providers are chosen) |

Adding a game means adding a profile, not editing launcher code. A profile may say `TODO`; the loader reports TODOs so gaps stay visible, and refuses to treat a TODO address as readable.

## (b) Co-op build auto-install

When a game is added and its ROM hash matches a profile fingerprint, the client installs that game's co-op build from the profile source using the existing verified path: `update_core.download` (HTTPS only, size limit), SHA-256 of the archive, `safe_extract`, exe SHA-256, staged under `versions/`, `installed.json` switched last, previous version retained (rollback), `PROTECTED` user files copied forward.

- Entry points: terminal `install-build [game]` and `Controller.install_coop_build(game)` for the bridge/UI. Both return a result dict and never raise into the UI.
- The manual "choose native build" override (`Library.register_executable`) always wins: if a custom executable is registered, auto-install does nothing and says so.
- A profile with `source.kind = manual` (Super Mario World today) cannot auto-install. The result says what the player must supply.
- Never during active play: callers must check idle before invoking, same as optional updates.
- No claim of working online play follows from an install; see AGENTS.md.

## (c) Session recording and bug bundles

A bundle is a zip (`.coopbundle.zip`) with no ROM, no save, no credentials:

- `bundle.json`: `format` (1), `game`, `created`, `client_version`, `build_version`, `exe_sha256`, `state_abi`, `rom_fingerprint` (the SHA-256 only), `frame_start`, `frame_count`, `players`, `snapshot_interval`, free-text `note`.
- `inputs.jsonl`: one line per frame from level start: `{"f": n, "p1": <u16>, "p2": <u16>}` (the two controller words the game already exchanges; Yoshi's Island: WRAM `0x35..0x38` for the active player and `0x940` for player two as read in `yi_coop_native.c`).
- `snapshots.jsonl`: one semantic snapshot every N frames (default 30): `{"f": n, "room": ..., "p1": {"x","y","state"...}, "p2": {...}, "camera": {...}, "flags": {...}, "recovering": [..]}`. Field names come from the profile's `watchdog.ram` names so the Python side needs no per-game code.
- `log.txt` (optional): the game log tail with credentials redacted by the existing `logbundle` rules.

Python side (this branch): format definition, validation and listing in `sidekick/source/bundles.py`. Because inputs per frame from level start plus a deterministic engine reproduce a run, the bundle is also a replay script.

**Native recorder hooks (specified, not implemented; needs the C build):** in `YiCoopNativeFrame()` when `level_play()` becomes true, open `bundle/` under `SIDEKICK_SESSION_DIR` when `SIDEKICK_RECORD=1`; each frame append the two input words after netplay admission (the per-frame merged inputs, not raw device state); every N frames write one snapshot line from `CoopNative` and `g_sram`. Rules: file writes buffered and flushed on level exit, crash handler or `control.txt` `bundle` command; no recorder state in `CoopNative` (it is serialized into snapshots, so adding it would force a state ABI change); recording must not change simulation, so run with it on and off and compare state hashes. Add a `bundle` command to the control inbox that finalises the files.

## (d) Invariant watchdog

Rules over snapshot streams, evaluated in Python (`sidekick/source/invariants.py`) for bundles and offline logs, and, for a few cheap checks, natively in the port with a rate-limited log line. Rule kinds (all deterministic):

- `max_stuck_frames`: a boolean/field condition may hold at most N consecutive frames (e.g. `recovering[p]` for 600 frames).
- `max_distance`: |p1 - p2| camera/position distance bounded unless a player is recovering.
- `never`: a field combination must never occur (e.g. both players recovering without `team_death`).
- `monotonic`: a field may not decrease inside a room.
- `equals_across_peers`: a field must match between the two peers' snapshots at the same frame (desync detector).

Each violation reports rule id, frame, player and the field values, so it can go straight into a bug report. Native watchdog: only logging, never changing gameplay; enabled by `YI_COOP_WATCHDOG=1`. Specified here, implemented only for the revive diagnostic in `yi_coop_native.c` (see below).

## (e) Headless replay runner

`tools/coop_replay.py`:

- `validate <bundle>`: structure, hashes, sizes, no forbidden file types (ROM/save/secret).
- `list [dir]`: bundles with game, build, frames, violations if `--check`.
- `check <bundle>`: run the invariants over the snapshot stream. Needs no game.
- `replay <bundle> --build <dir>`: if a matching build is present, write controlled commands to the session `control.txt` inbox. If not, it prints a clear "no matching build" message and exits 0 as a no-op. Current inbox commands are `states`, `exit`, `lobby` only; `replay` is a proposed one. The runner drives it only when the session's `status.json` lists `"replay"` under `commands` (a proposed field) and the state ABI and executable hash match the bundle; it stages `bundle.json` and `inputs.jsonl` under `<session>/replay/` and writes `<token> replay` to `control.txt`, then waits for the matching `control-result.json`. The protocol is covered by a test with a fake native side only. Injecting recorded inputs needs a native input-playback hook (`SIDEKICK_REPLAY=<bundle dir>` reading `inputs.jsonl` in the admission step); that hook is specified here, not built. Until then `replay` validates and stages the bundle and reports "native playback not available in this build".

Version/ABI mismatch between the bundle and the build refuses the replay (AGENTS.md: no run against an incompatible protocol).

## (f) Widescreen: later, per port

Widescreen is a per-port rendering project, not a launcher setting: the SNES PPU, sprite culling, the shared camera in `yi_coop_native.c` (centered window) and level scroll bounds all assume 256 px. It needs its own scoped design and verification per title, after the replay runner can prove determinism is unaffected (it should be render-only). Not scheduled; backlog row only. The launcher must not offer a widescreen setting until a port reports support (docs/multiplayer-conversion.md: generic settings need a title-specific implementation).

## Boss-platform respawn diagnostic (Yoshi's Island)

See `native/sidekick/README.md` for the owner test steps. Status: diagnostic and fallback added, **untested, not claimed fixed**.

## Implemented in this branch

| Piece | Where | Tested |
| --- | --- | --- |
| Profiles, schema, loader, `library.GAMES` shim | `sidekick/games/`, `sidekick/source/profiles.py` | `test_profiles.py` |
| Co-op build install | `sidekick/source/coop_install.py`, `main.py` (`install-build`, `Terminal.install_coop_build`) | `test_coop_install.py` against a fake local server; no real release was downloaded |
| Bundle format, validation, listing | `sidekick/source/bundles.py` | `test_bundles.py` (synthetic bundles) |
| Invariant rules | `sidekick/source/invariants.py` | `test_invariants.py` (synthetic snapshots) |
| Replay CLI | `tools/coop_replay.py` | `test_bundles.py`, including a fake native control inbox |
| Revive diagnostic and fallback | `native/yi_coop_native.c`, steps in `native/sidekick/README.md` | **not built or run** (no ROM/toolchain here); only the new helper functions were syntax-checked |

Not implemented: native recorder, native input playback, native watchdog log (specified above). Release of any of this needs a `for-web` patch-notes issue (AGENTS.md); none was opened because nothing here is released.
