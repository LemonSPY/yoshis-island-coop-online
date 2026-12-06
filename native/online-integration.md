Online preview 2 integration with the upstream scaffold:

1. Enable `snesrecomp_enable_recomp_net(SuperMarioWorld2YoshisIslandSNESRecomp)`.
2. Define `SNESRECOMP_LOBBY_GAME_NAME="Yoshi Island Co-op"` on the game target.
3. In desktop/host_main.c, host_lobby_ensure_init must use that definition for
   id.game_name when present, falling back to g_game->display_name otherwise.
   Keep the original full display name in the window and launcher.
4. Build tools/yi_online_diagnostics.c as a separate console target, linking
   recomp_net and defining SNES_GAME_VERSION to the same release build pin.
5. Package YiOnlineDiagnostics.exe alongside the game executable. No ROM or
   netplay_secret belongs in a release archive.
6. Apply delay-pacing.patch to the framework's snes_host_app.c for preview 3.
   The session owns real-input admission; the extra refill latch is opt-in.
7. Skip Smw2UpdateCheckOnStart and the upstream update toggle in main.c when
   SNESRECOMP_LOBBY_GAME_NAME is defined. Only the co-op client updates this fork.

The short lobby identity avoids the server's shortening of the full game title
in list metadata, which failed the client's exact game-name filter. Gameplay
compatibility/version checks remain enabled. The diagnostics program only
relaxes its read-only list's version filter; it never joins or launches a game.
