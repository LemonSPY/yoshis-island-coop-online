# Game launch and online sessions

**Status:** target contract for each supported title. Current native ports have title-specific behavior.

1. Choose game, local ROM/install, profile, player count, and local controls. The launcher validates required game files locally; it never uploads a ROM.
2. For solo play, open the native game with the chosen local save. For online play, authenticate, choose host/join, and display room code, participants, roles, region, and connection health.
3. A room may be visible across client versions. Before Ready/Launch, compare release manifest, game build hash, co-op protocol, save format, ROM variant, and required feature flags. Explain mismatches and offer a supported update. Do not start an incompatible match.
4. Host preferences include input delay/latency strategy, player count, death/respawn policy, and title-supported cheats. Recommend conservative settings; list unsupported options rather than pretending they apply.
5. Starting an online session establishes a shared save revision and assigns distinct input devices/players. The host cannot silently take over another player's controls. Preserve deterministic input order and log nonsecret diagnostics.
6. On exit or disconnect, commit a stable checkpoint, release the shared-save lease, and offer resume/reconnect. Never copy a half-written save into backups.

Game-specific adapters document doors, bosses, camera, pause, moving floors, reconnect, rollback/delay, and which state must synchronize. Test on separate isolated processes and under latency/jitter before claiming online stability.
