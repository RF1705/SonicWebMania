// Sonic 3 & Knuckles (Sonic Origins): the Debris object (a global object: pieces of broken things that fly, fall and
// vanish), as far as the AIZRockPile's pieces use it.
//
// Portable core reconstructed from the behaviour of SonicOrigins.exe (entity 0x148 bytes, static 0x143db5470 of
// 0x368 bytes; Update 0x1c5710, Create 0x1c5750, Draw 0x1c56e0 runs the draw slot +0x138):
//   0x1c5e80  Create: the draw slot 0x1c6390, active in bounds, visible, 128 px range, drawn rotated and flipped,
//             the objects' high draw group (Zone static +0x25f); the data, if any, its type (+0x114); outside the
//             editor its start (+0x118), animating, its two extra animators cleared, and by type its state: 0 the
//             fragments 0x1c6530, 1 0x1c69d0, 2 the move 0x1c6460, 3 none (types 1 to 3 active normally); active
//             normally too with a ScreenWrap object (0x1b1110)
//   0x1c6aa0  Update: a delay (+0x110, not for the fragments) shows it when it runs out (with its rotation
//             +0x104); the state; unless +0x130, a hurting one (+0x120) checks the players (0x1c5da0); active
//             normally it goes when off screen (with a ScreenWrap, below the foreground's height)
//   0x1c6460  State_Move: blinking with +0xf8, moves, turns by +0x100, falls by +0xf4; animating, it goes at the
//             frame with id 0x39; a timer (+0x10c) ends it
//   0x1c6390  Draw: its three animators (+0x70, +0x90, +0xb0) where set
// Left out: the fragments (0x1c6530) and 0x1c69d0 (no caller here: the engine runs them), the hurting check's
// players (0x1c5da0 does nothing unless +0x120, which nothing here sets), the debug names the states store
// (0x142e8c1d0), the ScreenWrap position wrap (0x1b1230; no ScreenWrap in AIZ).
#pragma once

#include <cstdint>

#include "player_state_air.hpp"

namespace s3k_debris {

using s3k_player::StateSlot;
using s3k_player::state_set;

constexpr std::uint64_t kStateFragments = 0x1c6530, kState1 = 0x1c69d0, kStateMove = 0x1c6460, kDraw = 0x1c6390;

struct DebrisEntity {
    std::int32_t x = 0, y = 0;                             // +0x8, +0xc
    std::int32_t vel_x = 0, vel_y = 0;                     // +0x18, +0x1c
    std::int32_t update_range_x = 0, update_range_y = 0;   // +0x20, +0x24
    std::int32_t rotation = 0;                             // +0x30
    std::uint8_t active = 0;                               // +0x54
    std::uint8_t draw_group = 0;                           // +0x57
    std::uint8_t draw_fx = 0;                              // +0x5b
    std::uint8_t visible = 0;                              // +0x5d
    StateSlot state;                                       // +0x60
    std::uint16_t fragment_timer = 0;                      // +0xf0
    std::int32_t gravity = 0;                              // +0xf4
    std::int32_t blink = 0;                                // +0xf8
    std::int32_t animating = 0;                            // +0xfc
    std::int8_t rotate_speed = 0;                          // +0x100
    std::int32_t delay_rotation = 0;                       // +0x104
    std::int32_t field_108 = 0;                            // +0x108
    std::int32_t timer = 0;                                // +0x10c
    std::int32_t delay = 0;                                // +0x110
    std::int8_t type = 0;                                  // +0x114
    std::int32_t start_x = 0, start_y = 0;                 // +0x118, +0x11c
    std::int32_t hurts = 0;                                // +0x120
    std::int32_t screen_relative = 0;                      // +0x130
    StateSlot draw;                                        // +0x138
};

struct DebrisContext {
    bool in_editor = false;          // SceneInfo +0x2c
    std::uint8_t draw_group = 0;     // Zone static +0x25f
    bool screen_wrap = false;        // 0x1b1110: a ScreenWrap object (and its static) exists
};

/**
 * 0x1c5e80: Create with @p data (its type when non-zero). Engine: clear_animators(e) (the animators +0x90 and +0xb0
 * SetSpriteAnimation(0xffff, 0, ..., true, 0): no sprite).
 */
template <class Engine>
inline void create(DebrisEntity& e, std::uint64_t data, const DebrisContext& c, Engine& engine) {
    state_set(e.draw, kDraw, 0);
    e.active = 4;
    e.visible = 1;
    e.update_range_x = 0x800000;
    e.update_range_y = 0x800000;
    e.draw_fx = 3;
    e.draw_group = c.draw_group;
    if (data!=0) e.type = static_cast<std::int8_t>(data);
    if (c.in_editor) return;
    e.start_x = e.x;
    e.start_y = e.y;
    e.animating = 1;
    e.fragment_timer = 0;
    e.hurts = 0;
    e.field_108 = 0;
    engine.clear_animators(e);
    switch (e.type) {
        case 0: state_set(e.state, kStateFragments, 0); break;
        case 1:
            state_set(e.state, kState1, 0);
            e.active = 2;
            break;
        case 2:
            state_set(e.state, kStateMove, 0);
            e.active = 2;
            break;
        case 3:
            state_set(e.state, 0, 0);
            e.active = 2;
            break;
        default: break;
    }
    e.screen_relative = 0;
    if (c.screen_wrap) e.active = 2;
}

/** 0x1c6460: State_Move. Engine: process_animation(e) and frame_id(e) (API +0x3c8, +0x3b8 on +0x70);
 * destroy(e) (ResetEntity). Returns false once destroyed. */
template <class Engine>
inline bool state_move(DebrisEntity& e, Engine& engine) {
    e.visible = e.blink!=0 ? (e.visible!=1 ? 1 : 0) : 1;
    e.x = static_cast<std::int32_t>(static_cast<std::uint32_t>(e.x)+static_cast<std::uint32_t>(e.vel_x));
    e.y = static_cast<std::int32_t>(static_cast<std::uint32_t>(e.y)+static_cast<std::uint32_t>(e.vel_y));
    e.rotation = static_cast<std::int32_t>(static_cast<std::uint32_t>(e.rotation)+static_cast<std::uint32_t>(e.rotate_speed));
    e.vel_y = static_cast<std::int32_t>(static_cast<std::uint32_t>(e.vel_y)+static_cast<std::uint32_t>(e.gravity));
    if (e.animating!=0) {
        engine.process_animation(e);
        if (engine.frame_id(e)==0x39) {
            engine.destroy(e);
            return false;
        }
    }
    if (e.timer>0) {
        if (--e.timer==0) {
            engine.destroy(e);
            return false;
        }
    }
    return true;
}

/**
 * 0x1c6aa0: Update (with State_Move the only state run here; the others through engine.run_state). Engine as for
 * state_move, and: run_state(e, callback) for another state; check_players(e) (0x1c5da0, nothing unless +0x120); on_screen(e)
 * (CheckOnScreen with its range, API +0x80); layer_height() (the foreground's height in tiles, for a ScreenWrap).
 */
template <class Engine>
inline void update(DebrisEntity& e, const DebrisContext& c, Engine& engine) {
    bool run = true;
    if (e.state.callback!=kStateFragments&&e.delay!=0) {
        if (--e.delay>0) {
            run = false;
        } else {
            if (e.rotation!=e.delay_rotation) e.rotation = e.delay_rotation;
            e.visible = 1;
        }
    }
    if (run) {
        if (e.state.timer!=0) --e.state.timer;
        if (e.state.callback==kStateMove) {
            if (!state_move(e, engine)) return;
        } else if (e.state.callback!=0) {
            if (!engine.run_state(e, e.state.callback)) return;
        }
    }
    if (e.screen_relative!=0) return;
    if (e.hurts!=0) engine.check_players(e);
    if (e.active!=2) return;
    if (e.update_range_x<0||e.update_range_y<0) return;
    if (c.screen_wrap) {
        if ((static_cast<std::int16_t>(static_cast<std::uint32_t>(e.y) >> 16))<static_cast<std::int32_t>(engine.layer_height()) << 4) return;
    } else if (engine.on_screen(e)) {
        return;
    }
    engine.destroy(e);
}

}  // namespace s3k_debris
