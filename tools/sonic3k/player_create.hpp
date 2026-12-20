#pragma once
// Sonic 3 & Knuckles (Sonic Origins) Player_Create, reconstructed from the behaviour of SonicOrigins.exe:
//   0x1e0730 Player_Create(player)
// Sets a new Player entity up: the character's sprite sets, ability state and spindash/limits, the
// default sizes and draw settings, the ground state, the input slot for player 1, a sidekick or a
// competition player, the rings, lives, shield and score carried over in the Player static, and finally
// the idle animation and the physics values (0x1e5670, player_physics.hpp).
//
// Engine calls: GetEntitySlot (API +0x40), SetSpriteAnimation (+0x388), GetFrame (+0x3a8, used to copy
// Sonic's frames), the input device assignment (+0x580), the shield restore 0x1e3040 and the physics.
#include <cstdint>
#include "player_state_air.hpp"

namespace s3k_player_create {

using s3k_player::StateSlot;
using s3k_player::state_set;

constexpr std::uint64_t STATE_GROUND = 0x1ea160;
constexpr std::uint64_t STATE_INPUT_P1 = 0x1e42a0, STATE_AI_CATCH_UP = 0x1e4110;
constexpr std::uint64_t STATE_1EBEC0 = 0x1ebec0;   // entered when the Player static's flags +0x122c have bit 7
constexpr std::uint64_t ABILITY_SONIC = 0x1dbdc0, ABILITY_TAILS = 0x1dc370, ABILITY_KNUCKLES = 0x1dbb80,
                        ABILITY_AMY = 0x1db9d0;
constexpr std::uint64_t STATE_2D8_SONIC = 0x1dddb0;   // Sonic's +0x2d8 slot with scene +0xc2cb4 bit 2

struct CreatePlayer {
    std::int32_t y = 0;                   // +0xc (only the integer half +0xe changes)
    std::int32_t scale_x = 0, scale_y = 0;   // +0x10, +0x14
    std::int32_t scene_value = 0;         // +0x48
    std::uint8_t field_54 = 0;            // +0x54
    std::uint8_t draw_group = 0;          // +0x57
    std::uint8_t collision_layers = 0;    // +0x58
    std::uint8_t field_5b = 0;            // +0x5b
    std::uint8_t visible = 0;             // +0x5d
    std::int32_t field_cc = 0;            // +0xcc
    std::int32_t rings = 0;               // +0xd0
    std::int32_t lives = 0;               // +0xd4
    std::int32_t score = 0;               // +0xd8
    std::int32_t field_dc = 0;            // +0xdc
    std::int32_t next_life_score = 0;     // +0xe0
    std::int32_t field_e4 = 0;            // +0xe4
    std::uint8_t shield = 0;              // +0xe8
    StateSlot state;                      // +0xf0
    std::int32_t field_178 = 0, field_17c = 0, field_180 = 0;   // +0x178..+0x183
    std::uint16_t sprite_set = 0;         // +0x190
    std::uint16_t tail_sprite_set = 0;    // +0x192 (0xffff: none)
    std::uint16_t slot = 0;               // +0x196
    std::int32_t character_id = 0;        // +0x1a8
    std::int32_t sidekick = 0;            // +0x20c
    std::int32_t field_214 = 0;           // +0x214
    std::int32_t field_254 = 0, field_258 = 0, field_25c = 0, field_260 = 0, field_264 = 0;   // +0x254..+0x267
    std::int32_t field_268 = 0;           // +0x268
    StateSlot input;                      // +0x290
    std::uint8_t controller = 0;          // +0x2a0
    StateSlot ability;                    // +0x2c8
    StateSlot slot_2d8;                   // +0x2d8
    std::int32_t field_36c = 0;           // +0x36c
    StateSlot saved_input;                // +0x378, a copy of +0x290
};

struct CreateContext {
    std::int32_t settings_2c = 0;         // settings +0x2c (1: only the sprite and character 1)
    std::uint16_t settings_26 = 0;        // settings +0x26 (a second player)
    std::int32_t game_mode = 0;           // scene +0
    std::uint8_t scene_flags = 0;         // scene +0x4c33f0
    std::uint8_t scene_c2cb4 = 0;         // scene +0xc2cb4
    std::int32_t scene_4c34a8 = 0;        // scene +0x4c34a8
    std::int32_t scene_4c3410 = 0;        // scene +0x4c3410 (2: no ground state)
    std::uint8_t byte_8c92 = 0;           // 0x143db8c92
    std::uint64_t qword_9178 = 0;         // 0x143fb9178 (nonzero: Amy 3 px lower)
    std::uint8_t zone_240 = 0, zone_260 = 0;   // Zone static +0x240 (layers), +0x260 (draw group)
    std::uint16_t sprite_sonic = 0, sprite_tails = 0, sprite_tails_tail = 0, sprite_knuckles = 0,
                  sprite_amy = 0;         // Player static +0x123c, +0x1240, +0x1242, +0x1244, +0x1246
    std::int32_t saved_rings = 0;         // Player static +0x1224
    std::int32_t saved_1228 = 0;          // Player static +0x1228
    std::int32_t saved_flags = 0;         // Player static +0x122c (bit 6, bit 7, shield in the rest)
    std::int32_t saved_lives = 0, saved_score = 0, saved_next_life = 0;   // Player static +0x1230..+0x1238
    std::int32_t (*sticks)[18] = nullptr; // stick tables (+0x3c: dead zone, a float)
};

// 0x1e0730
template <class E>
void create(CreatePlayer& p, CreateContext& c, E& e) {
    if (c.settings_2c==1) {
        e.set_animation(c.sprite_sonic, 0, p, true, 0);
        p.character_id = 1;
        return;
    }
    p.field_cc = c.byte_8c92;
    p.slot = e.entity_slot(p);
    const bool ability = !(c.game_mode==3 && (c.scene_flags&8)==0);
    auto add_y = [&](int px) {
        p.y = static_cast<std::int32_t>(static_cast<std::uint32_t>(p.y)+(static_cast<std::uint32_t>(px)<<16));
    };
    if (p.character_id==2) {
        p.sprite_set = c.sprite_tails;
        p.tail_sprite_set = c.sprite_tails_tail;
        p.field_214 = 0x10000;
        state_set(p.ability, ABILITY_TAILS);   // always, also in competition
        add_y(4);
        p.field_268 = 0x100000;
    } else if (p.character_id==4) {
        p.tail_sprite_set = 0xffff;
        p.sprite_set = c.sprite_knuckles;
        p.field_214 = 0x50000;
        if (ability) state_set(p.ability, ABILITY_KNUCKLES);
        p.field_268 = 0x140000;
    } else if (p.character_id==8) {
        p.tail_sprite_set = 0xffff;
        p.sprite_set = c.sprite_amy;
        p.field_214 = 0x20000;
        if (ability) state_set(p.ability, ABILITY_AMY);
        p.field_268 = 0x110000;
        if (c.qword_9178!=0) add_y(3);
    } else {
        p.tail_sprite_set = 0xffff;
        p.sprite_set = c.sprite_sonic;
        p.field_214 = 0x50000;
        if (ability) state_set(p.ability, ABILITY_SONIC);
        p.field_268 = 0x140000;
        if (c.scene_c2cb4&4) {
            state_set(p.slot_2d8, STATE_2D8_SONIC);
            for (int i = 0; i<4; ++i) e.copy_frame(p.sprite_set, 0xd, i+1, 0x4b, i);
            for (int i = 0; i<4; ++i) e.copy_frame(p.sprite_set, 0xe, i+1, 0x4c, i);
        }
    }
    p.field_258 = 0x50000;
    p.field_25c = 0;
    p.field_254 = 0xa0000;
    p.field_260 = -0x50000;
    p.field_264 = -0xa0000;
    p.field_54 = 2;
    p.scene_value = c.scene_4c34a8;
    p.visible = 1;
    p.draw_group = c.zone_260;
    p.scale_x = 0x200;
    p.scale_y = 0x200;
    if (c.scene_4c3410!=2) state_set(p.state, STATE_GROUND);
    p.sidekick = 0;
    p.controller = static_cast<std::uint8_t>(p.slot+1);
    const std::uint16_t second = c.settings_26;
    if (second!=0 && c.game_mode!=3) {
        if (!(second==1 && c.game_mode==2)) {
            e.assign_input(p.controller, -1);
            state_set(p.input, STATE_AI_CATCH_UP);
            p.sidekick = 1;
        }
    } else {
        state_set(p.input, STATE_INPUT_P1);
    }
    c.sticks[p.controller][15] = 0x3e99999a;   // 0.3f
    p.rings = c.saved_rings;
    p.field_dc = c.saved_1228;
    c.saved_rings = 0;
    c.saved_1228 = 100;
    p.field_e4 = static_cast<std::int32_t>((static_cast<std::uint32_t>(c.saved_flags)>>6)&1);
    c.saved_flags &= 0xbf;
    if (c.saved_flags>=0x80) {
        state_set(p.state, STATE_1EBEC0);
        c.saved_flags &= 0x7f;
    }
    if (c.saved_flags>=5) c.saved_flags %= 5;
    if (c.saved_flags!=0) {
        p.shield = static_cast<std::uint8_t>(c.saved_flags);
        e.restore_shield(p);
    }
    c.saved_flags = 0;
    std::int32_t next;
    if (c.game_mode==3) {
        p.score = 0;
        next = 50000;
    } else if (c.game_mode==2) {
        p.lives = 1;
        p.score = 0;
        next = 50000;
    } else {
        p.lives = c.saved_lives;
        p.score = c.saved_score;
        next = c.saved_next_life;
    }
    p.next_life_score = next;
    if (next<=p.score) {
        do next = static_cast<std::int32_t>(static_cast<std::uint32_t>(next)+50000u);
        while (next<=p.score);
        p.next_life_score = next;
    }
    p.collision_layers = c.zone_240;
    p.field_5b = 3;
    e.set_animation(p.sprite_set, 0, p, true, 0);
    e.update_physics(p);
    if (p.field_36c==0) {
        p.field_178 = 0x60000;
        p.field_17c = 0xa0000;
    } else {
        p.field_178 = 0x40000;
        p.field_17c = 0x60000;
    }
    p.field_180 = 0xc0000;
    p.saved_input = p.input;
}

}  // namespace s3k_player_create
