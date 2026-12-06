#include "yi_coop_session.h"
#include <string.h>

static bool playing(const YiCoopSession *s, unsigned p)
{
    return p < YI_PLAYERS && s->players[p].life == YI_PLAYING &&
        s->players[p].room_generation == s->room_generation;
}

void yi_coop_clear_eggs(YiCoopSession *s)
{
    memset(s->egg_owner, YI_NO_PLAYER, sizeof(s->egg_owner));
    for (unsigned p = 0; p < YI_PLAYERS; ++p) {
        memset(s->players[p].eggs, YI_NO_EGG, sizeof(s->players[p].eggs));
        s->players[p].egg_count = 0;
        memset(s->players[p].egg_kind, 0, sizeof(s->players[p].egg_kind));
    }
}

void yi_coop_init(YiCoopSession *s)
{
    memset(s, 0, sizeof(*s));
    s->baby.state = YI_BABY_CARRIED;
    s->baby.carrier = 0;
    yi_coop_clear_eggs(s);
}

bool yi_coop_begin_frame(YiCoopSession *s, uint64_t frame)
{
    if (s->has_frame && frame <= s->frame) return false;
    s->has_frame = true;
    s->frame = frame;
    s->actors_run = 0;
    for (unsigned p = 0; p < YI_PLAYERS; ++p)
        if (s->players[p].protection_frames)
            --s->players[p].protection_frames;
    return true;
}

bool yi_coop_begin_actor(YiCoopSession *s, unsigned p)
{
    if (!s->has_frame || s->transition.pending || !playing(s, p) ||
        (s->actors_run & (1u << p))) return false;
    s->actors_run |= (uint8_t)(1u << p);
    return true;
}

bool yi_coop_claim_egg(YiCoopSession *s, unsigned p, unsigned slot, uint16_t kind)
{
    if (!playing(s, p) || slot >= YI_EGG_SLOTS ||
        s->transition.pending || s->egg_owner[slot] != YI_NO_PLAYER ||
        s->players[p].egg_count >= YI_EGGS_PER_PLAYER) return false;
    YiPlayer *player = &s->players[p];
    player->egg_kind[player->egg_count] = kind;
    player->eggs[player->egg_count++] = (uint8_t)slot;
    s->egg_owner[slot] = (uint8_t)p;
    return true;
}

bool yi_coop_release_egg(YiCoopSession *s, unsigned p, unsigned slot)
{
    if (p >= YI_PLAYERS || slot >= YI_EGG_SLOTS ||
        s->egg_owner[slot] != p) return false;
    YiPlayer *player = &s->players[p];
    for (unsigned i = 0; i < player->egg_count; ++i) {
        if (player->eggs[i] != slot) continue;
        memmove(&player->eggs[i], &player->eggs[i + 1],
                player->egg_count - i - 1);
        memmove(&player->egg_kind[i], &player->egg_kind[i + 1],
                (player->egg_count - i - 1) * sizeof(player->egg_kind[0]));
        player->eggs[--player->egg_count] = YI_NO_EGG;
        player->egg_kind[player->egg_count] = 0;
        s->egg_owner[slot] = YI_NO_PLAYER;
        return true;
    }
    return false;
}

bool yi_coop_bind_carried_egg(YiCoopSession *s, unsigned p,
                             unsigned index, unsigned slot)
{
    if (!playing(s, p) || s->transition.pending || slot >= YI_EGG_SLOTS ||
        index >= s->players[p].egg_count ||
        s->players[p].eggs[index] != YI_NO_EGG ||
        s->egg_owner[slot] != YI_NO_PLAYER) return false;
    s->players[p].eggs[index] = (uint8_t)slot;
    s->egg_owner[slot] = (uint8_t)p;
    return true;
}

bool yi_coop_drop_baby(YiCoopSession *s, unsigned p, int32_t x, int32_t y)
{
    if (p >= YI_PLAYERS || s->baby.state != YI_BABY_CARRIED ||
        s->baby.carrier != p) return false;
    s->baby.state = YI_BABY_FLOATING;
    s->baby.carrier = YI_NO_PLAYER;
    s->baby.x = x;
    s->baby.y = y;
    return true;
}

bool yi_coop_rescue_baby(YiCoopSession *s, unsigned p)
{
    if (!playing(s, p) || s->transition.pending ||
        s->baby.state != YI_BABY_FLOATING) return false;
    /* The native contact handler must establish overlap before requesting. */
    s->baby.state = YI_BABY_CARRIED;
    s->baby.carrier = (uint8_t)p;
    return true;
}

void yi_coop_player_died(YiCoopSession *s, unsigned p)
{
    if (!playing(s, p) || s->transition.pending) return;
    YiPlayer *player = &s->players[p];
    yi_coop_drop_baby(s, p, player->x, player->y);
    player->life = YI_RECOVERING;
    player->protection_frames = 0;
    if (!playing(s, 0) && !playing(s, 1))
        s->team_event = YI_TEAM_RETRY_CHECKPOINT;
}

bool yi_coop_recover(YiCoopSession *s, unsigned p, unsigned anchor,
                     uint32_t generation, bool native_safe,
                     int32_t x, int32_t y)
{
    if (p >= YI_PLAYERS || p == anchor || !native_safe ||
        generation != s->room_generation || s->transition.pending ||
        s->team_event != YI_TEAM_NONE ||
        s->players[p].life != YI_RECOVERING || !playing(s, anchor)) return false;
    YiPlayer *player = &s->players[p];
    player->x = x;
    player->y = y;
    player->room_generation = generation;
    player->life = YI_PLAYING;
    player->protection_frames = 120;
    return true;
}

bool yi_coop_request_transition(YiCoopSession *s, unsigned p,
                                uint16_t destination, uint16_t exit_id)
{
    if (!playing(s, p) || s->team_event != YI_TEAM_NONE) return false;
    if (s->transition.pending) {
        return s->transition.destination == destination &&
               s->transition.exit_id == exit_id;
    }
    s->transition = (YiTransition){true, (uint8_t)p, destination, exit_id};
    return true;
}

bool yi_coop_commit_transition(YiCoopSession *s)
{
    if (!s->transition.pending || s->room_generation == UINT32_MAX) return false;
    /* Invalidate actors now. No old-room position is a destination spawn. */
    for (unsigned p = 0; p < YI_PLAYERS; ++p) {
        if (s->players[p].life == YI_WAITING_FOR_ROOM) return false;
    }
    ++s->room_generation;
    for (unsigned p = 0; p < YI_PLAYERS; ++p)
        s->players[p].life = YI_WAITING_FOR_ROOM;
    return true;
}

bool yi_coop_request_checkpoint_retry(YiCoopSession *s,
                                      uint16_t destination, uint16_t exit_id)
{
    if (s->team_event != YI_TEAM_RETRY_CHECKPOINT || s->transition.pending)
        return false;
    s->transition = (YiTransition){true, 0, destination, exit_id};
    return true;
}

bool yi_coop_room_ready(YiCoopSession *s, uint32_t generation,
                        const int32_t x[YI_PLAYERS], const int32_t y[YI_PLAYERS])
{
    if (!x || !y || generation != s->room_generation ||
        !s->transition.pending) return false;
    for (unsigned p = 0; p < YI_PLAYERS; ++p)
        if (s->players[p].life != YI_WAITING_FOR_ROOM) return false;
    /* Old sprite-slot identities do not survive a native room load. The
     * adapter must materialize each saved egg again in the new sprite pool. */
    memset(s->egg_owner, YI_NO_PLAYER, sizeof(s->egg_owner));
    for (unsigned p = 0; p < YI_PLAYERS; ++p)
        memset(s->players[p].eggs, YI_NO_EGG, sizeof(s->players[p].eggs));
    for (unsigned p = 0; p < YI_PLAYERS; ++p) {
        s->players[p].x = x[p];
        s->players[p].y = y[p];
        s->players[p].room_generation = generation;
        s->players[p].life = YI_PLAYING;
        s->players[p].protection_frames = 120;
    }
    if (s->baby.state == YI_BABY_FLOATING) {
        s->baby.carrier = s->transition.initiator;
        s->baby.state = YI_BABY_CARRIED;
    }
    s->transition.pending = false;
    s->team_event = YI_TEAM_NONE;
    return true;
}
