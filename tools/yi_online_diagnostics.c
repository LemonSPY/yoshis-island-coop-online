/* No SDL, ROM, UI, game input or save-state access. Reuse the normal lobby
 * library and saved device sign-in; never print credentials into the report. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <windows.h>
#include "recomp_net/auth.h"
#include "recomp_net/lobby_client.h"

static void quoted(FILE *out, const char *value) {
    char escaped[2048];
    rnet_lobby_json_escape(value ? value : "", escaped, sizeof(escaped));
    fprintf(out, "\"%s\"", escaped);
}

int main(int argc, char **argv) {
    const char *install = NULL, *output = NULL;
    const char *url = "ws://netplay.retcomm.net:8765";
    const char *title = "Yoshi Island Co-op";
    const char *version = SNES_GAME_VERSION;
    for (int i = 1; i + 1 < argc; i += 2) {
        if (!strcmp(argv[i], "--install-dir")) install = argv[i+1];
        else if (!strcmp(argv[i], "--output")) output = argv[i+1];
        else if (!strcmp(argv[i], "--server")) url = argv[i+1];
        else if (!strcmp(argv[i], "--title")) title = argv[i+1];
        else if (!strcmp(argv[i], "--version")) version = argv[i+1];
        else return 2;
    }
    if (!install || !output || strlen(title) > 63) return 2;
    char secret[2048];
    snprintf(secret, sizeof(secret), "%s/netplay_secret", install);
    rnet_account_set_secret_path(secret);
    rnet_account_init(url);
    ULONGLONG deadline = GetTickCount64() + 20000;
    do {
        rnet_account_pump();
        if (rnet_account_state() == RNET_ACCOUNT_SIGNED_IN ||
            rnet_account_state() == RNET_ACCOUNT_FAILED) break;
        Sleep(20);
    } while (GetTickCount64() < deadline);
    int signed_in = rnet_account_state() == RNET_ACCOUNT_SIGNED_IN;
    int connect_result = -1;
    if (signed_in) {
        RNetLobbyConfig cfg = {0};
        /* Read this title's public list without version filtering so a mismatch
         * is visible in the report. This tool never creates, joins or starts
         * a match; the game's normal compatibility checks stay unchanged. */
        cfg.game_name = title; cfg.game_version = "diagnostic+list";
        cfg.platform = "snes"; cfg.max_players = 2;
        rnet_lobby_configure(&cfg);
        rnet_lobby_set_display_name(rnet_account_handle());
        connect_result = rnet_lobby_connect(url);
        deadline = GetTickCount64() + 7000;
        ULONGLONG next_list = 0;
        do {
            rnet_lobby_pump();
            if (rnet_lobby_connected() && GetTickCount64() >= next_list) {
                rnet_lobby_request_list(); next_list = GetTickCount64() + 1000;
            }
            Sleep(20);
        } while (GetTickCount64() < deadline);
    }
    FILE *out = fopen(output, "w");
    if (!out) { rnet_lobby_disconnect(); return 3; }
    fprintf(out, "{\n\"schema\":1,\"signed_in\":%s,\"connect_result\":%d,\"connected\":%s,\"welcomed\":%s,\n\"game_id\":",
            signed_in ? "true" : "false", connect_result,
            rnet_lobby_connected() ? "true" : "false",
            rnet_lobby_player_id()[0] ? "true" : "false");
    quoted(out, title); fprintf(out, ",\"build\":"); quoted(out, version);
    fprintf(out, ",\"server\":"); quoted(out, url);
    fprintf(out, ",\"error\":");
    quoted(out, signed_in ? rnet_lobby_join_info()->last_error : "Saved sign-in unavailable; sign in through the game first.");
    fprintf(out, ",\n\"rooms\":[");
    int count = rnet_lobby_list_count();
    for (int i = 0; i < count; ++i) {
        RNetLobbyRow storage;
        if (!rnet_lobby_list_get(i, &storage)) continue;
        const RNetLobbyRow *row = &storage;
        if (i) fprintf(out, ",");
        fprintf(out, "{\"name\":"); quoted(out, row->name);
        fprintf(out, ",\"game_id\":"); quoted(out, row->game_name);
        fprintf(out, ",\"build\":"); quoted(out, row->game_version);
        fprintf(out, ",\"players\":%d,\"capacity\":%d,\"compatible\":%s}", row->player_count, row->max_slots,
                !strcmp(row->game_name, title) && !strcmp(row->game_version, version) ? "true" : "false");
    }
    fprintf(out, "]\n}\n"); fclose(out);
    int success = signed_in && rnet_lobby_connected() && rnet_lobby_player_id()[0];
    rnet_lobby_disconnect();
    return success ? 0 : 1;
}
