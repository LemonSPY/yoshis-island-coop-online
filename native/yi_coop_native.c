/* USA 1.0 native actor multiplexing. World and sprite logic run once.
 * Player two uses the original 65816/GSU player routines, not host physics.
 * Guest addresses are from brunovalads/yoshisisland-disassembly.
 */
#include "yi_coop_native.h"
#include "common_rtl.h"
#include "common_cpu_infra.h"
#include "cpu_state.h"
#include "snes/interp_bridge.h"
#include "snes/ppu.h"
#include "snes/snes.h"
#include "snes/cart.h"
#include "snes/saveload.h"
#include <stddef.h>
#include <stdio.h>
#include <string.h>

enum { kPieces = 32, kArchSize = offsetof(CpuState, open_bus) };
static const uint16_t kSpriteTables[] = {
    0xf00,0xfa0,0x1040,0x10e0,0x1180,0x1220,0x12c0,0x1360,0x1400,
    0x14a0,0x1540,0x15e0,0x1680,0x1720,0x17c0,0x1860,0x1900,
    0x1976,0x19d6,0x1a36,0x1a96,0x1af6,0x1b56,0x1bb6,
    0x1c16,0x1c76,0x1cd6,0x1d36,0x1d96
};
enum { kSpriteTableCount = sizeof(kSpriteTables) / sizeof(kSpriteTables[0]) };
typedef struct Actor {
    uint8_t sr[0x200], previous[8], eggs[14];
    uint8_t follow[0x37c], misc[0x70];
    uint8_t jump[2];
} Actor;
typedef struct CoopNative {
    Actor primary, secondary, sprite_primary;
    uint8_t arch[kArchSize], input[4], sprite_input[4];
    uint8_t oam[0xaa0], draw_queue[0x22];
    uint16_t oam_next, sprite_disable, level;
    uint16_t sprite_delta[2];
    uint16_t camera_x, camera_y;
    uint16_t baby_saved;
    uint16_t recovery_ticks[2];
    uint8_t recovering[2], baby_owner, baby_masked, team_death;
    uint8_t sprite_directions[2], sprite_target, sprite_active, collision_id;
    uint16_t sprite_id, sprite_baby_before;
    uint8_t egg_owner[24];
    uint8_t pending_egg_count;
    uint8_t pending_eggs[6][kSpriteTableCount][4];
    uint8_t phase, ready, sprite_bound, camera_bound;
    uint8_t body_count;
    uint16_t body_base;
    uint32_t updates, world_updates;
} CoopNative;
static CoopNative s;
static PpuExtraObject s_objects[kPieces];
static uint16_t s_pixels[kPieces][256];
static unsigned s_object_count;
static bool s_hooks;
static FILE *s_trace;
static bool s_trace_opened;
static void restore_room_eggs(void);

static uint16_t word(const uint8_t *p, unsigned a)
{ return (uint16_t)(p[a] | (p[a + 1] << 8)); }
static void put(uint8_t *p, unsigned a, uint16_t v)
{ p[a] = (uint8_t)v; p[a + 1] = (uint8_t)(v >> 8); }

static void capture(Actor *a)
{
    memcpy(a->sr, g_sram, sizeof(a->sr));
    memcpy(a->previous, g_sram + 0x1e10, 8);
    memcpy(a->eggs, g_sram + 0x1df6, 14);
    memcpy(a->follow, g_ram + 0x5c0, sizeof(a->follow));
    memcpy(a->misc, g_ram + 0xc80, sizeof(a->misc));
    memcpy(a->jump, g_ram + 0x6b, 2);
}

static void bind(const Actor *a)
{
    /* Explicit private ranges: never include camera, shared baby, sprite
     * freeze flags, OAM pointers or the global graphics DMA queue. */
    static const uint16_t ranges[][2] = {
        {0x82, 0x92}, {0xa8, 0x114}, {0x11c, 0x124},
        {0x14a, 0x1b0}, {0x1b4, 0x1c6}, {0x1cc, 0x1f8}
    };
    for (unsigned i = 0; i < sizeof(ranges) / sizeof(ranges[0]); ++i)
        memcpy(g_sram + ranges[i][0], a->sr + ranges[i][0],
               ranges[i][1] - ranges[i][0]);
    memcpy(g_sram + 0x1e10, a->previous, 8);
    memcpy(g_sram + 0x1df6, a->eggs, 14);
    memcpy(g_ram + 0x5c0, a->follow, sizeof(a->follow));
    memcpy(g_ram + 0xc80, a->misc, sizeof(a->misc));
    memcpy(g_ram + 0x6b, a->jump, 2);
}

static bool level_play(void)
{
    return g_sram && g_sram_size >= 0x8000 &&
        (g_ram[0x118] == 0x0f || g_ram[0x118] == 0x30);
}

static void seed(void)
{
    capture(&s.secondary);
    memset(s.secondary.eggs, 0, sizeof(s.secondary.eggs));
    memset(s.secondary.sr + 0x150, 0, 0x22);
    put(s.secondary.sr, 0x1d6, 120);
    s.ready = 1;
    s.recovering[0] = s.recovering[1] = 0;
    s.team_death = 0;
    s.baby_owner = 0;
    memset(s.egg_owner, 255, sizeof(s.egg_owner));
    restore_room_eggs();
    fprintf(stderr, "[yi-coop] second native Yoshi spawned at %u,%u\n",
            word(g_sram, 0x8c), word(g_sram, 0x90));
}

static void carry_room_eggs(void)
{
    s.pending_egg_count = 0;
    unsigned count = word(s.secondary.eggs, 0);
    for (unsigned i = 2; i <= count && i < 14; i += 2) {
        unsigned slot = word(s.secondary.eggs, i);
        if (slot > 0x5c || slot % 4 || !word(g_sram, 0xf00 + slot)) continue;
        unsigned egg = s.pending_egg_count++;
        for (unsigned t = 0; t < kSpriteTableCount; ++t)
            memcpy(s.pending_eggs[egg][t], g_sram + kSpriteTables[t] + slot, 4);
    }
}

static void restore_room_eggs(void)
{
    while (s.pending_egg_count && word(s.secondary.eggs, 0) < 12) {
        int slot;
        for (slot = 0x5c; slot >= 0x18; slot -= 4)
            if (!word(g_sram, 0xf00 + (unsigned)slot)) break;
        if (slot < 0x18) return; /* Retry when a native slot is actually free. */
        for (unsigned t = 0; t < kSpriteTableCount; ++t)
            memcpy(g_sram + kSpriteTables[t] + slot, s.pending_eggs[0][t], 4);
        put(g_sram, 0x10e2 + (unsigned)slot, word(s.secondary.sr, 0x8c));
        put(g_sram, 0x1182 + (unsigned)slot, word(s.secondary.sr, 0x90));
        put(g_sram, 0x1362 + (unsigned)slot, 0xffff); /* Rebuild OAM in the new room. */
        put(g_sram, 0x1722 + (unsigned)slot, 0xffff); /* Static carried-egg graphics. */
        put(g_sram, 0x14a0 + (unsigned)slot, 0xff);  /* Not a new room collectible. */
        unsigned count = word(s.secondary.eggs, 0) + 2;
        put(s.secondary.eggs, count, (uint16_t)slot);
        put(s.secondary.eggs, 0, (uint16_t)count);
        s.egg_owner[(unsigned)slot / 4] = 1;
        --s.pending_egg_count;
        memmove(s.pending_eggs[0], s.pending_eggs[1],
                s.pending_egg_count * sizeof(s.pending_eggs[0]));
    }
}

static void baby_bind(unsigned actor)
{
    if (s.baby_masked || actor == s.baby_owner || !(word(g_sram, 0x1b2) & 0x8000)) return;
    s.baby_saved = word(g_sram, 0x1b2);
    put(g_sram, 0x1b2, (uint16_t)(s.baby_saved & 0x7fff));
    s.baby_masked = 1;
}

static void baby_restore(void)
{
    if (!s.baby_masked) return;
    put(g_sram, 0x1b2, s.baby_saved);
    s.baby_masked = 0;
}

static void freeze_actor(Actor *a)
{
    put(a->sr, 0xac, 0);
    put(a->sr, 0x1ae, 1);
    put(a->sr, 0x1d6, 120);
}

static bool safe_anchor(const Actor *a)
{
    return !word(a->sr, 0xc0) && !word(a->sr, 0xac) &&
        !word(a->sr, 0x1ae) && !word(a->sr, 0x102) && !word(a->sr, 0xae);
}

/* Revive timing, in frames of recovery_ticks (already part of snapshot state;
 * only the cap grows, so the state layout and ABI are unchanged).
 *   < kStuckLogTicks         waiting for safe_anchor(teammate)
 *   == kStuckLogTicks        diagnostic line, once per stuck episode
 *   > kStuckLogTicks         counts only frames the teammate stays alive and
 *                            not dying; any other frame holds it at the log tick
 *   == kReviveFallbackTicks  revive on the teammate even though safe_anchor is
 *                            false (boss platforms: one of its five words never clears) */
enum { kStuckLogTicks = 120, kReviveFallbackTicks = 240 };

static void log_stuck_anchor(unsigned p, const Actor *anchor, bool teammate_free)
{
    fprintf(stderr,
        "[yi-coop] revive stuck p%u mode=%02x wram218=%02x(level-id-unverified) "
        "teammate_free=%u anchor sr c0=%u ac=%u 1ae=%u 102=%u ae=%u pos=%u,%u\n",
        p + 1, g_ram[0x118], g_ram[0x218], teammate_free ? 1u : 0u,
        word(anchor->sr, 0xc0), word(anchor->sr, 0xac), word(anchor->sr, 0x1ae),
        word(anchor->sr, 0x102), word(anchor->sr, 0xae),
        word(anchor->sr, 0x8c), word(anchor->sr, 0x90));
}

/* Alive and not dying, from fields this file already uses: 0x1ae is set by
 * freeze_actor/death_hook for a dying or frozen actor, and 0xac >= 6 is
 * excluded from contact (see sprite_start). A teammate falling into a pit
 * dies within the 120 frames this must hold for, which restarts the wait. */
static bool fallback_anchor_ok(const Actor *anchor)
{
    return !word(anchor->sr, 0x1ae) && word(anchor->sr, 0xac) < 6;
}

static void revive(Actor *a, const Actor *anchor)
{
    uint8_t eggs[14]; memcpy(eggs, a->eggs, sizeof(eggs));
    *a = *anchor;
    memcpy(a->eggs, eggs, sizeof(eggs));
    memset(a->sr + 0x150, 0, 0x22);
    put(a->sr, 0x1ae, 0); put(a->sr, 0x1d6, 120);
    put(a->sr, 0xa8, 0); put(a->sr, 0xaa, 0); put(a->sr, 0xb4, 0);
}

static void death_hook(CpuState *cpu, uint32_t pc)
{
    (void)pc;
    if (!level_play() || !s.ready || s.team_death) return;
    unsigned actor = (s.phase == 5 || s.phase == 3 || s.sprite_bound) ? 1 : 0;
    s.recovering[actor] = 1;
    s.recovery_ticks[actor] = 0;
    if (s.recovering[1 - actor]) {
        s.team_death = 1;
        return; /* The final death uses the stock retry/music path once. */
    }
    put(g_sram, 0xac, 0); put(g_sram, 0x1ae, 1);
    put(g_sram, 0x1d6, 120);
    if (s.baby_owner == actor && (word(g_sram, 0x1b2) & 0x8000))
        s.baby_owner = (uint8_t)(1 - actor);
    /* Both public death entries are long-call routines. This is the stock
     * terminal RTL; the caller's existing return frame remains balanced. */
    interp_bridge_pre_opcode_redirect(0x04f707);
    (void)cpu;
}

static uint8_t graphics_byte(uint8_t bank, uint16_t address)
{
    /* GSU's linear ROM banks and full cartridge-RAM bank. Reading backing
     * storage avoids advancing the guest bus while decoding presentation. */
    if (bank == 0x70)
        return address < (unsigned)g_sram_size ? g_sram[address] : 0;
    unsigned offset = ((unsigned)(bank & 0x1f) << 16) | address;
    return g_snes && g_snes->cart && offset < g_snes->cart->romSize
        ? g_snes->cart->rom[offset] : 0;
}

static uint16_t blue_yoshi(uint16_t color)
{
    unsigned r = color & 31, g = (color >> 5) & 31, b = (color >> 10) & 31;
    if (g > r + 2 && g > b + 2) { unsigned t = g; g = b; b = t; }
    return (uint16_t)(0x8000 | r | (g << 5) | (b << 10));
}

static void capture_static_piece(unsigned q)
{
    if (s_object_count >= kPieces || q + 8 > 0x2000) return;
    uint16_t attr = word(g_sram, q + 4);
    int x = (int16_t)word(g_sram, q), y = (int16_t)word(g_sram, q + 2);
    if (x < -64 || x > 320 || y < -64 || y > 288) return;
    unsigned width = (word(g_sram, q + 6) & 2) ? 16 : 8;
    unsigned base = (attr & 0x100) ? PPU_objTileAdr2(g_ppu) : PPU_objTileAdr1(g_ppu);
    unsigned palette = 128 + ((attr >> 9) & 7) * 16;
    uint16_t *pixels = s_pixels[s_object_count];
    for (unsigned yy = 0; yy < width; ++yy) for (unsigned xx = 0; xx < width; ++xx) {
        unsigned sx = (attr & 0x4000) ? width - 1 - xx : xx;
        unsigned sy = (attr & 0x8000) ? width - 1 - yy : yy;
        unsigned tile = (((attr & 0xff) + (sy / 8) * 16) & 0xf0) |
                        (((attr & 15) + sx / 8) & 15);
        unsigned adr = (base + tile * 16 + (sy & 7)) & 0x7fff;
        uint32_t planes = g_ppu->vram[adr] | ((uint32_t)g_ppu->vram[(adr + 8) & 0x7fff] << 16);
        unsigned bit = 7 - (sx & 7);
        unsigned index = ((planes >> bit) & 1) | (((planes >> (bit + 8)) & 1) << 1) |
            (((planes >> (bit + 16)) & 1) << 2) | (((planes >> (bit + 24)) & 1) << 3);
        pixels[yy * width + xx] = index ? blue_yoshi(g_ppu->cgram[palette + index]) : 0;
    }
    s_objects[s_object_count] = (PpuExtraObject){
        .x = x, .y = y, .width = (uint16_t)width, .height = (uint16_t)width,
        .stride = (uint16_t)width, .priority = (uint8_t)((attr >> 12) & 3),
        .math = 1, .oamSlot = 0, .order = s_object_count + 1, .pixels = pixels
    };
    ++s_object_count;
}

static void capture_drawing(void)
{
    s_object_count = 0;
    if (s.recovering[1]) { PpuSetExtraObjects(g_ppu, NULL, 0); return; }
    unsigned count = s.body_count;
    if (count > 16 || s.body_base + 0x60 + count * 8 > 0x2000) return;
    for (unsigned i = 0; i < count; ++i) {
        unsigned q = s.body_base + 0x60 + i * 8;
        uint16_t attr = word(g_sram, q + 4);
        unsigned width = (word(g_sram, q + 6) & 2) ? 16 : 8;
        unsigned dma = 0x128 + i * 4;
        if (dma + 4 > 0x14a) break;
        uint16_t source = word(g_sram, dma);
        uint8_t bank = g_sram[dma + 2];
        unsigned palette = 128 + ((attr >> 9) & 7) * 16;
        uint16_t *pixels = s_pixels[s_object_count];
        for (unsigned y = 0; y < width; ++y) for (unsigned x = 0; x < width; ++x) {
            unsigned sx = (attr & 0x4000) ? width - 1 - x : x;
            unsigned sy = (attr & 0x8000) ? width - 1 - y : y;
            uint16_t row = (uint16_t)(source + (sy / 8) * 512 +
                                      (sx / 8) * 32 + (sy & 7) * 2);
            unsigned bit = 7 - (sx & 7), index = 0;
            index |= ((graphics_byte(bank, row) >> bit) & 1);
            index |= ((graphics_byte(bank, (uint16_t)(row + 1)) >> bit) & 1) << 1;
            index |= ((graphics_byte(bank, (uint16_t)(row + 16)) >> bit) & 1) << 2;
            index |= ((graphics_byte(bank, (uint16_t)(row + 17)) >> bit) & 1) << 3;
            pixels[y * width + x] = index ? blue_yoshi(g_ppu->cgram[palette + index]) : 0;
        }
        s_objects[s_object_count] = (PpuExtraObject){
            .x = (int16_t)word(g_sram, q), .y = (int16_t)word(g_sram, q + 2),
            .width = (uint16_t)width, .height = (uint16_t)width, .stride = (uint16_t)width,
            .priority = (uint8_t)((attr >> 12) & 3), .math = 1,
            .oamSlot = 0, .order = s_object_count + 1, .pixels = pixels
        };
        ++s_object_count;
    }
    if (word(g_sram, 0x150) >= 1 && word(g_sram, 0x150) <= 4) {
        for (unsigned i = 0; i < 12; ++i) {
            unsigned q = s.body_base + i * 8;
            unsigned tile = word(g_sram, q + 4) & 0x1ff;
            if (tile >= 0x20 && tile <= 0x3f) capture_static_piece(q);
        }
    }
    PpuSetExtraObjects(g_ppu, s_objects, s_object_count);
}

static void draw_start(CpuState *cpu, uint32_t pc)
{
    (void)pc;
    if (!level_play() || s.phase) return;
    if (g_ram[0xd0f] || g_ram[0xb0f]) return; /* message/pause */
    if (!s.ready) {
        if (word(g_sram, 0xac) != 0 || word(g_sram, 0x1ae)) return;
        seed();
    }
    capture(&s.primary);
    memcpy(s.arch, cpu, kArchSize);
    memcpy(s.input, g_ram + 0x35, 4);
    memcpy(s.oam, g_sram + 0x200, sizeof(s.oam));
    memcpy(s.draw_queue, g_sram + 0x128, sizeof(s.draw_queue));
    s.oam_next = word(g_sram, 0x92);
    s.sprite_disable = word(g_sram, 0x1b0);
    s.phase = 2;
    bind(&s.secondary);
    memcpy(g_ram + 0x35, g_ram + 0x940, 4);
    baby_bind(1);
    s.body_base = word(g_sram, 0x118);
    /* LoROM $18:8000 is file $0C0000 (GSU ROM bank $4C). */
    unsigned frame = word(g_sram, 0xbe);
    s.body_count = frame < 0x204 ? g_rom[0xc0000 + frame] : 0;
}

static void draw_done(CpuState *cpu, uint32_t pc)
{
    (void)pc;
    if (s.phase == 2) {
        capture_drawing();
        capture(&s.secondary);
        baby_restore();
        bind(&s.primary);
        memcpy(g_ram + 0x35, s.input, 4);
        memcpy(g_sram + 0x200, s.oam, sizeof(s.oam));
        memcpy(g_sram + 0x128, s.draw_queue, sizeof(s.draw_queue));
        put(g_sram, 0x92, s.oam_next);
        s.phase = 1;
        baby_bind(0);
        memcpy(cpu, s.arch, kArchSize);
        interp_bridge_pre_opcode_redirect(0x04fa67);
    } else if (s.phase == 1) {
        baby_restore();
        s.phase = 0;
    }
}

static void player_start(CpuState *cpu, uint32_t pc)
{
    (void)pc;
    if (!level_play() || !s.ready || s.phase || g_ram[0xd0f] || g_ram[0xb0f]) return;
    capture(&s.primary);
    memcpy(s.arch, cpu, kArchSize);
    memcpy(s.input, g_ram + 0x35, 4);
    s.sprite_disable = word(g_sram, 0x1b0);
    s.phase = 5;
    bind(&s.secondary);
    memcpy(g_ram + 0x35, g_ram + 0x940, 4);
    baby_bind(1);
}

static void player_done(CpuState *cpu, uint32_t pc)
{
    (void)pc;
    if (s.phase == 5) {
        capture(&s.secondary);
        baby_restore();
        if (s.team_death) {
            put(s.primary.sr, 0xac, word(g_sram, 0xac));
            put(s.primary.sr, 0x1ae, 0);
            s.sprite_disable = word(g_sram, 0x1b0);
        }
        bind(&s.primary);
        memcpy(g_ram + 0x35, s.input, 4);
        put(g_sram, 0x1b0, s.sprite_disable);
        s.phase = 6;
        baby_bind(0);
        memcpy(cpu, s.arch, kArchSize); /* Preserve all elapsed guest clocks. */
        interp_bridge_pre_opcode_redirect(0x04dd9e);
        return;
    }
    if (s.phase == 6) {
        baby_restore();
        s.phase = 0;
        capture(&s.primary);
        ++s.updates;
        if (s_trace) {
            fprintf(s_trace, "%u,%u,%u,%u,%u,%u,%u,%u,%u,%d,%u,%u,%u,%u\n", s.updates,
                    word(s.primary.sr, 0x8c), word(s.primary.sr, 0x90),
                    word(s.secondary.sr, 0x8c), word(s.secondary.sr, 0x90),
                    word(s.primary.eggs, 0), word(s.secondary.eggs, 0),
                    s.world_updates, s_object_count, s_object_count ? s_objects[0].x : -999,
                    word(g_sram, 0x94), word(s.secondary.sr, 0xb0),
                    word(s.secondary.sr, 0x150), word(s.secondary.sr, 0x168));
        }
        if (s.updates % 120 == 1)
            fprintf(stderr, "[yi-coop] native updates=%u p1=%u,%u p2=%u,%u input2=%04x pieces=%u\n",
                    s.updates, word(s.primary.sr, 0x8c), word(s.primary.sr, 0x90),
                    word(s.secondary.sr, 0x8c), word(s.secondary.sr, 0x90),
                    word(g_ram, 0x940), s_object_count);
    }
}

static void camera_start(CpuState *cpu, uint32_t pc)
{
    (void)cpu; (void)pc;
    if (!level_play() || !s.ready || s.phase || s.camera_bound ||
        word(g_sram, 0xac) || word(s.secondary.sr, 0xac) ||
        word(g_sram, 0x1e2a) || g_ram[0xb57]) return;
    capture(&s.primary);
    s.camera_x = word(g_sram, 0x8c); s.camera_y = word(g_sram, 0x90);
    for (unsigned axis = 0; axis < 2; ++axis) {
        unsigned pos = 0x8a + axis * 4, prev = axis * 4;
        uint32_t a = ((uint32_t)word(s.primary.sr, pos + 2) << 8) | (s.primary.sr[pos]);
        uint32_t b = ((uint32_t)word(s.secondary.sr, pos + 2) << 8) | (s.secondary.sr[pos]);
        uint32_t mean = (a + b) / 2;
        put(g_sram, pos, (uint16_t)(mean & 255));
        put(g_sram, pos + 2, (uint16_t)(mean >> 8));
        a = ((uint32_t)word(s.primary.previous, prev + 2) << 8) | s.primary.previous[prev];
        b = ((uint32_t)word(s.secondary.previous, prev + 2) << 8) | s.secondary.previous[prev];
        mean = (a + b) / 2;
        put(g_sram, 0x1e10 + prev, (uint16_t)(mean & 255));
        put(g_sram, 0x1e12 + prev, (uint16_t)(mean >> 8));
    }
    /* A shared view uses a centered window, rather than the solo player's
     * left/right look-ahead. Matching previous coordinates avoids feeding a
     * fictitious large velocity to the native GSU camera smoothing. */
    put(g_sram, 0x1e20, 112);
    s.camera_bound = 1;
}

static void camera_done(CpuState *cpu, uint32_t pc)
{
    (void)cpu; (void)pc;
    if (!s.camera_bound) return;
    memcpy(g_sram + 0x8a, s.primary.sr + 0x8a, 8);
    memcpy(g_sram + 0x1e10, s.primary.previous, 8);
    s.camera_bound = 0;
}

static unsigned distance(int x, int y, const Actor *a)
{
    int32_t dx = (int16_t)(x - word(a->sr, 0x11c));
    int32_t dy = (int16_t)(y - word(a->sr, 0x11e));
    return (unsigned)((int64_t)dx * dx + (int64_t)dy * dy);
}

static void sprite_start(CpuState *cpu, uint32_t pc)
{
    (void)pc;
    if (!level_play() || !s.ready || s.phase || s.sprite_bound) return;
    unsigned slot = cpu->X & 0xff;
    if (slot > 0x5c || slot % 4) return;
    capture(&s.primary);
    int x = word(g_sram, 0x10e2 + slot), y = word(g_sram, 0x1182 + slot);
    bool owned = ((word(s.secondary.sr, 0x168) & 255) == slot + 1) && word(s.secondary.sr, 0x150);
    bool primary_owned = ((word(s.primary.sr, 0x168) & 255) == slot + 1) && word(s.primary.sr, 0x150);
    unsigned count = word(s.secondary.eggs, 0);
    for (unsigned i = 2; i <= count && i < 14; i += 2)
        if (word(s.secondary.eggs, i) == slot) { owned = true; s.egg_owner[slot / 4] = 1; }
    count = word(s.primary.eggs, 0);
    for (unsigned i = 2; i <= count && i < 14; i += 2)
        if (word(s.primary.eggs, i) == slot) { primary_owned = true; s.egg_owner[slot / 4] = 0; }
    bool target2 = owned || (!s.recovering[1] &&
        (s.recovering[0] || distance(x, y, &s.secondary) < distance(x, y, &s.primary)));
    unsigned id = word(g_sram, 0x1360 + slot);
    if (primary_owned) target2 = false;
    if (((id >= 0x22 && id <= 0x26) || (id >= 0x29 && id <= 0x2b)) &&
        s.egg_owner[slot / 4] < 2) target2 = s.egg_owner[slot / 4] == 1;
    if (id == 0x61 && (word(g_sram, 0x1b2) & 0x8000)) target2 = s.baby_owner == 1;
    s.sprite_active = 1;
    s.sprite_id = (uint16_t)id;
    s.sprite_baby_before = word(g_sram, 0x1b2);
    s.sprite_target = target2 ? 1 : 0;
    if (id != 0x61) baby_bind(s.sprite_target);
    if (!target2) return;
    s.sprite_primary = s.primary;
    s.sprite_delta[0] = word(g_sram, 0x1c16 + slot);
    s.sprite_delta[1] = word(g_sram, 0x1c18 + slot);
    memcpy(s.sprite_directions, g_sram + 0x17c2 + slot, 2);
    s.collision_id = g_sram[0x1d36 + slot];
    bind(&s.secondary);
    int16_t dx = (int16_t)(s.sprite_delta[0] + word(s.primary.sr, 0x11c) - word(g_sram, 0x11c));
    int16_t dy = (int16_t)(s.sprite_delta[1] + word(s.primary.sr, 0x11e) - word(g_sram, 0x11e));
    put(g_sram, 0x1c16 + slot, (uint16_t)dx);
    put(g_sram, 0x1c18 + slot, (uint16_t)dy);
    g_sram[0x17c2 + slot] = dx < 0 ? 2 : 0;
    g_sram[0x17c3 + slot] = dy < 0 ? 2 : 0;
    int half_w = word(g_sram, 0x1bb6 + slot) + word(g_sram, 0x120);
    int half_h = word(g_sram, 0x1bb8 + slot) + word(g_sram, 0x122);
    g_sram[0x1d36 + slot] = word(g_sram, 0xac) < 6 &&
        dx >= -half_w && dx < half_w && dy >= -half_h && dy < half_h ? 255 : 0;
    memcpy(s.sprite_input, g_ram + 0x35, 4);
    memcpy(g_ram + 0x35, g_ram + 0x940, 4);
    s.sprite_bound = (uint8_t)(slot + 1);
}

static void sprite_done(CpuState *cpu, uint32_t pc)
{
    (void)cpu; (void)pc;
    if (s.sprite_active && s.sprite_id == 0x61 &&
        !(s.sprite_baby_before & 0x8000) && (word(g_sram, 0x1b2) & 0x8000))
        s.baby_owner = s.sprite_target;
    s.sprite_active = 0;
    baby_restore();
    if (!s.sprite_bound) return;
    unsigned slot = s.sprite_bound - 1;
    capture(&s.secondary);
    bind(&s.sprite_primary);
    memcpy(g_ram + 0x35, s.sprite_input, 4);
    put(g_sram, 0x1c16 + slot, s.sprite_delta[0]);
    put(g_sram, 0x1c18 + slot, s.sprite_delta[1]);
    memcpy(g_sram + 0x17c2 + slot, s.sprite_directions, 2);
    g_sram[0x1d36 + slot] = s.collision_id;
    s.sprite_bound = 0;
}

static void world_start(CpuState *cpu, uint32_t pc)
{ (void)cpu; (void)pc; ++s.world_updates; }

static void retry_confirm(CpuState *cpu, uint32_t pc)
{
    (void)pc;
    if (!s.team_death || g_ram[0x118] != 0x3d) return;
    /* Confirm the stock retry path, retaining its room/music initialization. */
    g_ram[0x37] |= 0x80;
    put(g_sram, 0x4094, 0);
    cpu->X = 0;
}

static void contact_start(CpuState *cpu, uint32_t pc)
{
    (void)pc;
    if (!level_play() || !s.ready || s.phase || s.recovering[1]) return;
    capture(&s.primary);
    memcpy(s.arch, cpu, kArchSize);
    memcpy(s.input, g_ram + 0x35, 4);
    s.phase = 3;
    bind(&s.secondary);
    memcpy(g_ram + 0x35, g_ram + 0x940, 4);
    baby_bind(1);
}

static void contact_done(CpuState *cpu, uint32_t pc)
{
    (void)pc;
    if (s.phase == 3) {
        capture(&s.secondary);
        baby_restore();
        bind(&s.primary);
        memcpy(g_ram + 0x35, s.input, 4);
        s.phase = 4;
        baby_bind(0);
        memcpy(cpu, s.arch, kArchSize);
        interp_bridge_pre_opcode_redirect(0x039815);
    } else if (s.phase == 4) {
        baby_restore();
        s.phase = 0;
    }
}

void YiCoopNativeReset(void)
{
    memset(&s, 0, sizeof(s));
    s_hooks = false;
    s_object_count = 0;
    if (g_ppu) PpuSetExtraObjects(g_ppu, NULL, 0);
}

void YiCoopNativeFrame(void)
{
    if (!s_trace_opened) {
        const char *path = getenv("YI_COOP_TRACE");
        if (path && *path) {
            s_trace = fopen(path, "w");
            if (s_trace) { setvbuf(s_trace, NULL, _IONBF, 0);
                fputs("update,p1x,p1y,p2x,p2y,p1eggs,p2eggs,world,pieces,objx,camx,p2rel,mouth,heldslot\n", s_trace); }
        }
        s_trace_opened = true;
    }
    if (!s_hooks) {
        interp_bridge_add_pre_opcode_hook(0x04fa67, draw_start);
        interp_bridge_add_pre_opcode_hook(0x04fb22, draw_done);
        interp_bridge_add_pre_opcode_hook(0x04dd9e, player_start);
        interp_bridge_add_pre_opcode_hook(0x04de5e, player_done);
        interp_bridge_add_pre_opcode_hook(0x01c18f, camera_start);
        interp_bridge_add_pre_opcode_hook(0x01c193, camera_done);
        interp_bridge_add_pre_opcode_hook(0x0398da, sprite_start);
        interp_bridge_add_pre_opcode_hook(0x0398de, sprite_done);
        interp_bridge_add_pre_opcode_hook(0x01c18b, world_start);
        interp_bridge_add_pre_opcode_hook(0x04f6ca, death_hook);
        interp_bridge_add_pre_opcode_hook(0x04f6e2, death_hook);
        interp_bridge_add_pre_opcode_hook(0x039815, contact_start);
        interp_bridge_add_pre_opcode_hook(0x03989e, contact_done);
        interp_bridge_add_pre_opcode_hook(0x01e6c2, retry_confirm);
        s_hooks = true;
        fprintf(stderr, "[yi-coop] native two-actor hooks installed\n");
    }
    if (!level_play() && !s.phase && !s.sprite_bound) {
        if (s.ready && (g_ram[0x118] == 0x0b || g_ram[0x118] == 0x0d))
            carry_room_eggs();
        if (s.team_death || g_ram[0x118] == 0x11 || g_ram[0x118] == 0x12)
            s.pending_egg_count = 0;
        s.ready = 0;
        s_object_count = 0;
        PpuSetExtraObjects(g_ppu, NULL, 0);
    }
    if (level_play() && s.ready && !s.phase && !s.sprite_bound &&
        !s.camera_bound && !s.baby_masked && !s.sprite_active) {
        capture(&s.primary);
        restore_room_eggs();
        int dx = (int)word(s.secondary.sr, 0x8c) - word(s.primary.sr, 0x8c);
        int dy = (int)word(s.secondary.sr, 0x90) - word(s.primary.sr, 0x90);
        if (!s.recovering[0] && !s.recovering[1] &&
            (dx > 180 || dx < -180 || dy > 140 || dy < -140)) {
            int vx = (int16_t)word(s.primary.sr, 0xb4) + (int16_t)word(s.secondary.sr, 0xb4);
            unsigned leader = vx > 0 ? (dx > 0 ? 1u : 0u) :
                              vx < 0 ? (dx < 0 ? 1u : 0u) : 0u;
            unsigned laggard = 1 - leader;
            s.recovering[laggard] = 1; s.recovery_ticks[laggard] = 0;
            freeze_actor(laggard ? &s.secondary : &s.primary);
        }
        for (unsigned p = 0; p < 2; ++p) {
            Actor *a = p ? &s.secondary : &s.primary;
            Actor *anchor = p ? &s.primary : &s.secondary;
            unsigned held = word(g_ram, p ? 0x940 : 0x93c);
            if ((held & 0x20) && !s.recovering[p] && !s.recovering[1 - p]) {
                s.recovering[p] = 1; s.recovery_ticks[p] = 0; freeze_actor(a);
            }
            if (!s.recovering[p]) continue;
            unsigned before = s.recovery_ticks[p];
            bool teammate_free = !s.recovering[1 - p];
            if (before < kStuckLogTicks) ++s.recovery_ticks[p];
            else if (before < kReviveFallbackTicks)
                s.recovery_ticks[p] = (uint16_t)(teammate_free && fallback_anchor_ok(anchor)
                                                 ? before + 1 : kStuckLogTicks);
            if (before + 1 == kStuckLogTicks && s.recovery_ticks[p] == kStuckLogTicks &&
                !(teammate_free && safe_anchor(anchor)))
                log_stuck_anchor(p, anchor, teammate_free);
            if (s.recovery_ticks[p] >= 20 && teammate_free && safe_anchor(anchor)) {
                revive(a, anchor); s.recovering[p] = 0;
                fprintf(stderr, "[yi-coop] player %u recovered on teammate footing\n", p + 1);
            } else if (s.recovery_ticks[p] >= kReviveFallbackTicks && teammate_free &&
                       fallback_anchor_ok(anchor)) {
                log_stuck_anchor(p, anchor, teammate_free);
                revive(a, anchor); s.recovering[p] = 0;
                fprintf(stderr, "[yi-coop] player %u fallback revive after %u frames (safe_anchor never cleared)\n",
                        p + 1, (unsigned)kReviveFallbackTicks);
            }
        }
        bind(&s.primary);
    }
}

void YiCoopNativeSave(SaveLoadInfo *sli)
{
    uint32_t header[3] = {0x314f4359u, 2, sizeof(s)}; /* YCO1 */
    sli->func(sli, header, sizeof(header));
    sli->func(sli, &s, sizeof(s));
}

void YiCoopNativeLoad(SaveLoadInfo *sli)
{
    uint32_t header[3];
    YiCoopNativeReset();
    if (!sli->peek || !sli->peek(sli, 0, header, sizeof(header)) ||
        header[0] != 0x314f4359u || header[1] != 2 || header[2] != sizeof(s)) return;
    sli->func(sli, header, sizeof(header));
    sli->func(sli, &s, sizeof(s));
    if (s.phase > 6 || s.sprite_bound > 0x5d || s.body_count > 32 || s.pending_egg_count > 6)
        YiCoopNativeReset();
}

void YiCoopNativeLoaded(void)
{
    s_object_count = 0;
    PpuSetExtraObjects(g_ppu, NULL, 0);
}
