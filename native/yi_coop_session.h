#ifndef YI_COOP_SESSION_H
#define YI_COOP_SESSION_H

#include <stdbool.h>
#include <stdint.h>

enum { YI_PLAYERS = 2, YI_EGGS_PER_PLAYER = 6,
       YI_EGG_SLOTS = 24, YI_NO_PLAYER = 255, YI_NO_EGG = 255 };

typedef enum YiLife { YI_PLAYING, YI_RECOVERING, YI_WAITING_FOR_ROOM } YiLife;
typedef enum YiBabyState { YI_BABY_CARRIED, YI_BABY_FLOATING } YiBabyState;
typedef enum YiTeamEvent { YI_TEAM_NONE, YI_TEAM_RETRY_CHECKPOINT } YiTeamEvent;

typedef struct YiPlayer {
    YiLife life;
    int32_t x, y;
    uint32_t room_generation;
    uint16_t form; /* Native form identifier; never coerced to regular Yoshi. */
    uint16_t protection_frames;
    uint8_t eggs[YI_EGGS_PER_PLAYER]; /* Native sprite slot identities. */
    uint16_t egg_kind[YI_EGGS_PER_PLAYER];
    uint8_t egg_count;
} YiPlayer;

typedef struct YiBaby {
    YiBabyState state;
    uint8_t carrier;
    int32_t x, y;
} YiBaby;

typedef struct YiTransition {
    bool pending;
    uint8_t initiator;
    uint16_t destination;
    uint16_t exit_id;
} YiTransition;

typedef struct YiCoopSession {
    YiPlayer players[YI_PLAYERS];
    YiBaby baby;
    YiTransition transition;
    uint8_t egg_owner[YI_EGG_SLOTS];
    uint32_t room_generation;
    uint64_t frame;
    bool has_frame;
    uint8_t actors_run;
    YiTeamEvent team_event;
} YiCoopSession;

void yi_coop_init(YiCoopSession *s);
/* Called only at a real guest frame boundary. Duplicate/backward calls fail. */
bool yi_coop_begin_frame(YiCoopSession *s, uint64_t frame);
bool yi_coop_begin_actor(YiCoopSession *s, unsigned player);
bool yi_coop_claim_egg(YiCoopSession *s, unsigned player, unsigned native_slot,
                       uint16_t kind);
bool yi_coop_release_egg(YiCoopSession *s, unsigned player, unsigned native_slot);
bool yi_coop_bind_carried_egg(YiCoopSession *s, unsigned player,
                             unsigned inventory_index, unsigned native_slot);
void yi_coop_clear_eggs(YiCoopSession *s);
bool yi_coop_drop_baby(YiCoopSession *s, unsigned carrier, int32_t x, int32_t y);
bool yi_coop_rescue_baby(YiCoopSession *s, unsigned player);
void yi_coop_player_died(YiCoopSession *s, unsigned player);
/* Caller supplies a landing position validated by the native collision or
 * platform system. A living teammate alone is not proof of safe footing. */
bool yi_coop_recover(YiCoopSession *s, unsigned player, unsigned anchor,
                     uint32_t room_generation, bool native_safe,
                     int32_t x, int32_t y);
bool yi_coop_request_transition(YiCoopSession *s, unsigned player,
                                uint16_t destination, uint16_t exit_id);
bool yi_coop_request_checkpoint_retry(YiCoopSession *s,
                                      uint16_t destination, uint16_t exit_id);
bool yi_coop_commit_transition(YiCoopSession *s);
/* Must be called AFTER the destination's native spawn/boss initializer. */
bool yi_coop_room_ready(YiCoopSession *s, uint32_t room_generation,
                        const int32_t x[YI_PLAYERS],
                        const int32_t y[YI_PLAYERS]);

#endif
