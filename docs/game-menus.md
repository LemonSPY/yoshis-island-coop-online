# In-game menus and controls

**Status:** planned shared behavior; only expose actions a game adapter can perform.

- A configurable keyboard/controller shortcut opens an in-game overlay without changing gameplay input ownership. The overlay is navigable by controller, keyboard, and mouse; focus and escape/back behavior are consistent.
- Menu sections: Resume, Save/Load, Players and room, Controls, Audio, Display and latency, Accessibility, and Exit. Show host-only actions and their effects to guests.
- Controls can be remapped per player and device, with duplicate/conflict detection, defaults, and a safe way back if the confirm key is remapped. Settings persist across game versions.
- Audio volume/mute affect the local player immediately. FPS/latency labels distinguish measurement from desired target; a game adapter must report when changing a value requires restart or renegotiation.
- Save/Load shows timestamp, game, level/checkpoint, players, save format, and local/cloud/shared origin. A guest cannot replace the shared save without the authority defined in [saves](saves.md).
- Exit offers a stable save where supported, reports whether it succeeded, and returns to the launcher without killing the account or stream service.

Do not expose unsupported cheats as working controls. Test menu input while the game is paused, online, and disconnected.
