# Converting a single-player game to co-op

**Status:** design rule for each game adapter; not a promise that arbitrary ROMs are supported.

1. Audit the game loop and save schema: frame state, inputs, actor ownership, camera, spawn/respawn, collision, moving platforms, doors, bosses, cutscenes, inventory, pause, and level transitions. Record which state is deterministic across machines.
2. Define two independent actors with distinct controls. Preserve solo play. For three or four players, explicitly specify camera bounds, spawn positions, collision, shared hazards, and how completion is credited.
3. Set rules for lives, bubbles/recovery, team wipe, offscreen play, checkpoints, shared items, special forms, boss rooms, and level exits. Later-series mechanics can inform behavior, but must be adapted to this game's state model and visual era.
4. Reuse art in the game's ROM/decomp when permitted. If the game needs three or more extra sprites, make them legible in existing dimensions/palette and consistent with the game's release era or series up to that era. Document when assets/rights/format make this impractical. Do not import characters or style from later timeline entries by default.
5. Parse actual save fields for level progress and migrations; define cloud/shared-save conflict handling before online play.
6. Test two local processes first, then independent PCs or isolated hosts with packet latency/jitter/loss. Compare state hashes and test doors, bosses, death, respawn, save/resume, reconnect, and solo continuation. Record failures rather than marking the title playtested on startup alone.

Each title gets its own adapter spec and feature matrix. A generic launcher setting must have a title-specific implementation or an explicit unsupported state.
