// Sonic 3 & Knuckles (Sonic Origins): the AIZRockPile object: a pile of rocks, solid, pushed along by a player
// pushing against it if pushable, smashed from the top or the sides by the right moves (a roll on the ground at
// speed, Knuckles, a fire dash, a super Sonic, ...) into Debris pieces.
//
// Portable core reconstructed from the behaviour of SonicOrigins.exe (entity 0xc8 bytes, static 0x143db7780 of
// 0x23c bytes; Update 0x26cd20, Create 0x26cd30, Draw 0x1288d0 draws the animator +0x98 at its position):
//   0x26cd80  StaticLoad: the pieces' offsets and speeds by size (the static's +0x4..+0x22c)
//   0x26d2b0  Create: the sprite (animation 0, frame (act + 1) * 3 + size); outside the editor its pieces (4, 5 or
//             8) with their tables, active in bounds, visible, the low draw group, 128 px range, its start
//   0x26d910  Update: for each active player (only Knuckles with onlyKnux, only character 0x10 with onlyMighty,
//             else solid only) the box check with the frame's hitbox 1 (Player_CheckCollisionBox 0x1dfe20); on a
//             side a player pushing (animations 0x14, 0x15) moves it 1 px each 17 frames within pushable px of its
//             start, with the push sound each 34 frames, and moves along; a side smash (a roll at 4.5 px on the
//             ground, a fire dash, Knuckles, a super Sonic, character 8's hammer) or a top smash (a roll, Knuckles
//             gliding or falling, character 0x10's drop, character 8's hammer, Sonic's 0x46) breaks it; else a
//             SuperHammer touching it (0x9d600) does
//   0x26d6b0  the break: the pieces as Debris (data 2: falling by 0x1800, animation act + 1) with the table's
//             speeds, the break sound, the pile reset
//   0x26d820  StageLoad (the zone folder's Platform.bin, the LedgeBreak3 and Push sounds) and 0x26d5c0
//             Serialize (size, smashTop, pushable, smashSides, onlyKnux, onlyMighty) are the engine's.
// Left out: the editor.
#pragma once

#include <cstdint>

#include "player_state_air.hpp"

namespace s3k_rock_pile {

using s3k_player::StateSlot;
using s3k_player::state_set;

constexpr std::uint64_t kStateAir = 0x1e63a0, kStateDrop10 = 0x1e7c10;

/** 0x26cd80: the static's +0x4..+0x230, by (offset - 4) / 4: for each size the pieces' offsets, then the speeds
 * for a top smash, a smash from the right and one from the left (x, y pairs, 16.16). The last set ends a word
 * short: its eighth piece's y speed is the static's +0x230. */
constexpr std::int32_t kTable[] = {
    -0x40000, -0x40000, 0xc0000, -0x40000, -0xc0000, 0x40000, 0xc0000, 0x40000,                          // +0x4
    -0x10000, -0x20000, 0x10000, -0x1e000, -0x1b000, -0x1c000, 0x1c000, -0x1c000,                        // +0x24
    -0x30000, -0x30000, -0x2c000, -0x28000, -0x2c000, -0x28000, -0x28000, -0x20000,                      // +0x44
    0x2c000, -0x28000, 0x30000, -0x30000, 0x28000, -0x20000, 0x2c000, -0x28000,                          // +0x64
    -0x40000, -0xc0000, 0xb0000, -0xc0000, -0x40000, -0x40000, -0xc0000, 0xc0000, 0xc0000, 0xc0000,      // +0x84
    -0x30000, -0x30000, 0x2c000, -0x28000, -0x2c000, -0x28000, -0x28000, -0x20000, 0x28000, -0x18000,    // +0xac
    -0x30000, -0x30000, -0x2c000, -0x28000, -0x2c000, -0x28000, -0x28000, -0x20000, -0x28000, -0x18000,  // +0xd4
    -0x24000, -0x18000,                                                                                  // +0xfc
    0x2c000, -0x28000, 0x30000, -0x30000, 0x28000, -0x20000, 0x2c000, -0x28000, 0x24000, -0x18000,       // +0x104
    0x28000, -0x18000,                                                                                   // +0x12c
    -0x80000, -0x180000, 0xb0000, -0x1c0000, -0x40000, -0xc0000, 0xc0000, -0x40000,                      // +0x134
    -0xc0000, 0x40000, 0x40000, 0xc0000, -0xc0000, 0x1c0000, 0xc0000, 0x1c0000,                          // +0x154
    -0x30000, -0x30000, 0x2c000, -0x28000, -0x2c000, -0x28000, 0x28000, -0x20000,                        // +0x174
    -0x28000, -0x18000, 0x24000, -0x18000, -0x24000, -0x10000, 0x20000, -0x10000,                        // +0x194
    -0x30000, -0x30000, -0x2c000, -0x28000, -0x2c000, -0x28000, -0x28000, -0x20000,                      // +0x1b4
    -0x28000, -0x18000, -0x24000, -0x18000, -0x24000, -0x10000, -0x20000, -0x10000,                      // +0x1d4
    0x2c000, -0x28000, 0x30000, -0x30000, 0x28000, -0x20000, 0x2c000, -0x28000,                          // +0x1f4
    0x24000, -0x18000, 0x28000, -0x18000, 0x20000, -0x10000, 0x24000,                                    // +0x214
    -0x10000,  // +0x230: not a table's (StaticLoad's word pair 0, 0xffff), read as the last speed from the left
};
static_assert(sizeof(kTable)/sizeof(kTable[0])==(0x234-4)/4, "the static's speeds end at +0x230");

/** The static's value at @p offset (+0x4..+0x22c). */
constexpr std::int32_t table_at(std::uint32_t offset) { return kTable[(offset-4)/4]; }

struct RockPileEntity {
    std::int32_t x = 0, y = 0;                             // +0x8, +0xc
    std::int32_t update_range_x = 0, update_range_y = 0;   // +0x20, +0x24
    std::uint8_t active = 0;                               // +0x54
    std::uint8_t draw_group = 0;                           // +0x57
    std::uint8_t visible = 0;                              // +0x5d
    std::int32_t smash_top = 0;                            // +0x60
    std::int32_t pushable = 0;                             // +0x64 (the px it can be pushed, signed)
    std::int32_t smash_sides = 0;                          // +0x68
    std::int32_t size = 0;                                 // +0x6c (then the number of pieces)
    std::int32_t only_knux = 0;                            // +0x70
    std::int32_t only_mighty = 0;                          // +0x74
    std::uint64_t offsets = 0;                             // +0x78 (the tables: the static's offsets here)
    std::uint64_t speeds_top = 0;                          // +0x80
    std::uint64_t speeds_right = 0;                        // +0x88
    std::uint64_t speeds_left = 0;                         // +0x90
    std::int32_t start_x = 0, start_y = 0;                 // +0xb8, +0xbc
    std::int32_t push_timer = 0;                           // +0xc0
};

struct RockPlayer {
    std::int32_t x = 0, y = 0;            // +0x8, +0xc
    std::int32_t vel_x = 0, vel_y = 0;    // +0x18, +0x1c
    std::int32_t ground_vel = 0;          // +0x34
    std::int32_t on_ground = 0;           // +0x50
    std::uint8_t direction = 0;           // +0x56
    std::uint8_t collision_mode = 0;      // +0x5a
    std::uint8_t shield = 0;              // +0xe8
    StateSlot state;                      // +0xf0
    std::uint16_t animation = 0;          // +0x144
    std::uint16_t ani_frames = 0;         // +0x190
    std::int32_t character = 0;           // +0x1a8
    std::int32_t field_1e0 = 0;           // +0x1e0
    std::int32_t field_1f4 = 0;           // +0x1f4 (2: super)
    std::int32_t sidekick = 0;            // +0x20c
};

struct RockPileContext {
    bool in_editor = false;         // SceneInfo +0x2c == 1
    std::int32_t act = 0;           // Zone static +0x4
    std::uint8_t draw_group = 0;    // Zone static +0x25e
    std::uint8_t debris_group = 0;  // Zone static +0x25f
    std::uint16_t ani_frames = 0;   // static +0x234
    std::uint16_t sfx_break = 0;    // static +0x236 (Stage/LedgeBreak3.wav)
    std::uint16_t sfx_push = 0;     // static +0x238 (Stage/Push.wav)
};

/** A Debris entity's fields the break sets (s3k_debris::DebrisEntity has them all). */
struct Piece {
    std::int32_t vel_x = 0, vel_y = 0;
    std::uint8_t draw_group = 0;
    std::int32_t update_range_x = 0, update_range_y = 0;
    std::int32_t gravity = 0;
};

namespace detail {
inline std::int32_t add32(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)+static_cast<std::uint32_t>(b));
}
inline std::int32_t abs32(std::int32_t a) {
    return a<0 ? static_cast<std::int32_t>(0u-static_cast<std::uint32_t>(a)) : a;
}
}  // namespace detail

/** 0x26d2b0: Create. Engine: set_animation(frames, anim, frame) (the pile's animator +0x98, forced). */
template <class Engine>
inline void create(RockPileEntity& e, const RockPileContext& c, Engine& engine) {
    engine.set_animation(c.ani_frames, 0,
                         static_cast<std::int32_t>(static_cast<std::uint32_t>(c.act+1)*3u+static_cast<std::uint32_t>(e.size)));
    if (c.in_editor) return;
    switch (e.size) {
        case 0:
            e.size = 4;
            e.offsets = 0x4, e.speeds_top = 0x24, e.speeds_right = 0x44, e.speeds_left = 0x64;
            break;
        case 1:
            e.size = 5;
            e.offsets = 0x84, e.speeds_top = 0xac, e.speeds_right = 0xd4, e.speeds_left = 0x104;
            break;
        case 2:
            e.size = 8;
            e.offsets = 0x134, e.speeds_top = 0x174, e.speeds_right = 0x1b4, e.speeds_left = 0x1f4;
            break;
        default: break;
    }
    e.active = 4;
    e.visible = 1;
    e.draw_group = c.draw_group;
    e.update_range_x = 0x800000;
    e.update_range_y = 0x800000;
    e.start_x = e.x;
    e.start_y = e.y;
}

/** 0x26d6b0: the break into the pieces with the speeds at static offset @p speeds. Engine: create_debris(x, y)
 * (CreateEntity(Debris, 2, x, y), a Piece&), set_debris_animation(piece, frames, anim) (forced, frame 0),
 * play_sfx(sfx), reset_self() (ResetEntity). */
template <class Engine>
inline void smash(RockPileEntity& e, std::uint64_t speeds, const RockPileContext& c, Engine& engine) {
    using namespace detail;
    for (std::int32_t i = 0; i<e.size; ++i) {
        const std::uint32_t o = static_cast<std::uint32_t>(e.offsets)+8u*static_cast<std::uint32_t>(i);
        auto& piece = engine.create_debris(add32(table_at(o), e.x), add32(table_at(o+4), e.y));
        engine.set_debris_animation(piece, c.ani_frames, static_cast<std::uint16_t>(c.act+1));
        const std::uint32_t v = static_cast<std::uint32_t>(speeds)+8u*static_cast<std::uint32_t>(i);
        piece.vel_x = table_at(v);
        piece.vel_y = table_at(v+4);
        piece.draw_group = c.debris_group;
        piece.update_range_x = 0x800000;
        piece.update_range_y = 0x800000;
        piece.gravity = 0x1800;
    }
    engine.play_sfx(c.sfx_break);
    engine.reset_self();
}

/**
 * 0x26d910: Update. Engine: for_each_player(f) (the active players; f returns false to break the loop),
 * check_box(p) (Player_CheckCollisionBox with the hitbox 1 of the pile's frame: 0 none, 1 top, 2 left, 3 right,
 * 4 bottom), shield_animation(p) (the animation of the player's shield entity, slot + the player count, +0x94),
 * super_hammer(vx, vy) (0x9d600: a SuperHammer touching the pile and its speed), set_player_animation(p, frames,
 * anim) (not forced, frame 0), play_sfx, and smash's.
 */
template <class Engine>
inline void update(RockPileEntity& e, const RockPileContext& c, Engine& engine) {
    using namespace detail;
    engine.for_each_player([&](RockPlayer& p) -> bool {
        bool allowed;
        if (e.only_mighty==1&&p.character!=0x10) allowed = e.only_knux==1&&p.character==4;
        else allowed = e.only_knux!=1||p.character==4||e.only_mighty==1;
        if (!allowed) {
            engine.check_box(p);
            return true;
        }
        const std::uint16_t anim = p.animation;
        const std::int32_t saved_x = p.x, saved_y = p.y, saved_vx = p.vel_x, saved_vy = p.vel_y;
        const std::int32_t saved_ground_vel = p.ground_vel;
        const std::uint8_t saved_mode = p.collision_mode;
        const int side = engine.check_box(p);
        if (side==1) {
            if (e.smash_top!=0) {
                if (e.only_mighty==1&&!(p.character==0x10&&p.animation==0x46)) return true;
                const std::int32_t ch = p.character;
                std::int32_t hit;
                if (e.only_knux==1&&ch==4) hit = 1;
                else if (ch==1&&p.animation==0x46) hit = 1;
                else hit = anim==0xf ? 1 : 0;
                if (ch==0x10&&p.state.callback==kStateDrop10) {
                    hit = 1;
                } else if (ch==4&&e.only_knux!=0) {
                    const std::uint16_t a = p.animation;
                    if (static_cast<std::uint16_t>(a-0x47)<=2||a==0x4a) hit = 1;
                }
                if (ch==8&&p.animation==0x46) hit = 1;
                const bool landing = p.field_1e0==0||saved_mode==1||saved_mode==3;
                if ((p.sidekick==0 ? (landing ? 1 : 0) : 0)&hit) {
                    p.on_ground = 0;
                    if (ch==0x10&&p.state.callback==kStateDrop10) {
                        p.vel_y = add32(saved_vy, -0x10000);
                    } else {
                        if (ch==4&&e.only_knux!=0) {
                            state_set(p.state, kStateAir, 0);
                            engine.set_player_animation(p, p.ani_frames, 0xf);
                        }
                        p.vel_y = -0x30000;
                    }
                    smash(e, e.speeds_top, c, engine);
                    return false;
                }
            }
        } else if (side==2||side==3) {
            if (p.sidekick==0) {
                const std::int32_t range = e.pushable;
                if (range==0||static_cast<std::uint16_t>(p.animation-0x14)>1) {
                    e.push_timer = 0;
                } else {
                    const std::int32_t step = p.direction!=0 ? -0x10000 : 0x10000;
                    const std::int32_t timer = e.push_timer;
                    const std::int32_t old_x = e.x;
                    std::int32_t x = old_x;
                    if (timer%17==0) {
                        x = add32(old_x, step);
                        e.x = x;
                    }
                    const std::int32_t limit = add32(e.start_x, static_cast<std::int32_t>(static_cast<std::uint32_t>(range) << 16));
                    bool clamped = false, at_start = false;
                    if (range<0) {
                        if (x>e.start_x) {
                            e.x = x = e.start_x;
                            clamped = true;
                        } else if (x<limit) {
                            e.x = x = limit;
                            clamped = true;
                        }
                    } else {
                        if (x<e.start_x) {
                            e.x = x = e.start_x;
                            at_start = true;
                        } else if (x>limit) {
                            e.x = x = limit;
                            clamped = true;
                        }
                    }
                    if (!clamped&&!at_start&&timer%34==0) engine.play_sfx(c.sfx_push);
                    if (x!=old_x) p.x = add32(p.x, step);
                    p.x = static_cast<std::int32_t>(static_cast<std::uint32_t>(p.x)&0xffff0000u);
                    ++e.push_timer;
                }
            }
            if (e.smash_sides!=0) {
                std::int32_t hit = 0;
                if (anim==0xf) hit = (abs32(saved_ground_vel)>=0x48000&&p.on_ground==1) ? 1 : 0;
                if (p.shield==3) hit |= engine.shield_animation(p)==2 ? 1 : 0;
                const std::int32_t ch = p.character;
                std::int32_t s = (ch==1&&p.field_1f4==2) ? 1 : 0;
                if (ch==4) s = 1;
                s |= hit;
                if (ch==8) {
                    if (p.animation==0x46) s = 1;
                    s |= p.animation==0x47 ? 1 : 0;
                }
                if ((p.sidekick==0 ? s : 0)==1) {
                    p.y = saved_y;
                    p.x = saved_x;
                    p.vel_y = saved_vy;
                    p.vel_x = saved_vx;
                    p.ground_vel = saved_ground_vel;
                    smash(e, saved_x>=e.x ? e.speeds_right : e.speeds_left, c, engine);
                    return false;
                }
            }
        }
        std::int32_t hvx = 0, hvy = 0;
        if (engine.super_hammer(hvx, hvy)) {
            std::uint64_t speeds;
            if (abs32(hvx)<=abs32(hvy)) speeds = e.speeds_top;
            else speeds = hvx>0 ? e.speeds_left : e.speeds_right;
            smash(e, speeds, c, engine);
            return false;
        }
        return true;
    });
}

}  // namespace s3k_rock_pile
