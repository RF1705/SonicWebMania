// Sonic 3 & Knuckles (Sonic Origins): the Cyclone object (Rhinobot): it runs to and fro, skidding at the end of
// each run, turns at edges, walls and steep slopes, and charges at a player in front of it after a huff.
//
// Portable core reconstructed from the behaviour of SonicOrigins.exe (entity 0xe8 bytes, static 0x143db7ba0 of
// 0x10 bytes: class +0, hitbox +4, frames +0xc, the huff's sound +0xe):
//   0x27c550  Update: the state (+0x60); in mode +0x4c3510 4 gone left of the Zone's +0x190
//   0x27ca40  Draw (through 0x27c540): the dust (+0xc8) while it skids or huffs, 13 px ahead while running; the body
//   0x27c8e0  Create (through 0x27c5b0): visible in the Zone's group +0x25e, active within its 128 px range, its
//             start kept (+0x9c, +0xa0, +0xa4), flipped; the body's animation 0 and the dust's 2; State_Init
//   0x27d020  State_Init: active 2; facing and moving (+0x88, +0x8c) the start direction; accelerating by 0x1000 to
//             3 px a frame in its direction; State_Move at once
//   0x27d0d0  State_Move: the nearest player (0x1e2990) within 32 px up or down and 96 px ahead, the Cyclone
//             facing it and not skidding: State_Huff for 32 frames. Else it accelerates; at its top speed, or
//             stopped, the second state slot (+0x70) runs: the skid (0x27cb70: animation 1, faces back, the speed
//             and acceleration turned) or the turn (0x27d380: moves and looks the other way, animation 0). Below
//             2.5 px a frame in a skid the dust shows with the huff's sound.
//   0x27c5d0  the ground ahead (4 px, ObjectTileGrip and a wall check), and under it: an edge or a wall turns it
//             back, no ground lets it fall (State_Fall 0x27cf00); a slope over 0x10 against its way turns it too
//   0x27d2a0  State_Huff: then the charge (0x27ccc0: 4 px a frame, State_Charge 0x27ce60) until an edge or wall
//   0x27d300  off screen with its start off screen too it starts again from there
//   0x27cbf0  the players' touch (Player_CheckBadnikTouch 0x1dffe0 with the static's hitbox) breaks it
//             (Player_CheckBadnikBreak 0x1dd0d0)
//   0x27cd20  StageLoad: <zone folder>/Cyclone.bin, the hitbox (-14, -9, 23, 15), Stage/Huff.wav, the debug list
//             (0x1c6c70) and the super forms' class list (0x1fd460); 0x27cc90 Serialize: direction; 0x1078f0 the
//             static's initialiser
#pragma once

#include <cstdint>

#include "player_state_air.hpp"

namespace s3k_cyclone {

using s3k_player::StateSlot;
using s3k_player::state_set;

constexpr std::uint64_t kStateInit = 0x27d020, kStateMove = 0x27d0d0, kStateHuff = 0x27d2a0,
                        kStateCharge = 0x27ce60, kStateFall = 0x27cf00;
constexpr std::uint64_t kTurnSkid = 0x27cb70, kTurnTurn = 0x27d380, kTurnCharge = 0x27ccc0;   // the second slot's

struct Hitbox {
    std::int16_t left = 0, top = 0, right = 0, bottom = 0;
};

struct CycloneEntity {
    std::int32_t x = 0, y = 0;                     // +0x8, +0xc
    std::int32_t vel_x = 0, vel_y = 0;             // +0x18, +0x1c
    std::int32_t update_range_x = 0, update_range_y = 0;   // +0x20, +0x24
    std::int32_t angle = 0;                        // +0x28
    std::uint8_t active = 0;                       // +0x54
    std::uint8_t direction = 0;                    // +0x56
    std::uint8_t draw_group = 0;                   // +0x57
    std::uint8_t draw_fx = 0;                      // +0x5b
    std::uint8_t visible = 0;                      // +0x5d
    std::uint8_t on_screen = 0;                    // +0x5e
    StateSlot state;                               // +0x60
    StateSlot turn;                                // +0x70
    std::int32_t field_80 = 0;                     // +0x80
    std::int32_t timer = 0;                        // +0x84
    std::int32_t facing = 0;                       // +0x88
    std::int32_t moving = 0;                       // +0x8c
    std::int32_t dust = 0;                         // +0x90
    std::int32_t accel = 0;                        // +0x94
    std::int32_t top_speed = 0;                    // +0x98
    std::int32_t start_x = 0, start_y = 0;         // +0x9c, +0xa0
    std::uint8_t start_dir = 0;                    // +0xa4
};

struct CycloneStatic {
    std::uint16_t class_id = 0;                    // +0
    Hitbox hitbox;                                 // +4
    std::uint16_t frames = 0;                      // +0xc
    std::uint16_t sfx_huff = 0;                    // +0xe
};

struct CycloneContext {
    std::uint8_t collision_layers = 0;             // Zone static +0x240
    std::uint16_t fg_low = 0, fg_high = 0;         // Zone static +0x242, +0x244 (the layers' ids)
    std::uint8_t zone_25e = 0;                     // Zone static +0x25e
    std::int32_t zone_190 = 0;                     // Zone static +0x190
    std::int32_t mode_3510 = 0;                    // scene +0x4c3510
};

constexpr int kBody = 0, kDust = 1;                // the animators at +0xa8 and +0xc8

namespace detail {
inline std::int32_t add(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)+static_cast<std::uint32_t>(b));
}
inline std::int32_t neg(std::int32_t a) { return static_cast<std::int32_t>(0u-static_cast<std::uint32_t>(a)); }
inline std::int32_t dist(std::int32_t a, std::int32_t b) {
    const std::int32_t d = add(a, neg(b));
    return d>=0 ? d : add(b, neg(a));
}
}  // namespace detail

/** 0x27c8e0: Create. Engine: set_animation(e, frames, which, anim, force, frame). */
template <class Engine>
inline void create(CycloneEntity& e, const CycloneStatic& s, const CycloneContext& c, Engine& engine) {
    e.visible = 1;
    e.draw_group = c.zone_25e;
    e.active = 4;
    e.update_range_x = 0x800000;
    e.update_range_y = 0x800000;
    e.start_x = e.x;
    e.start_y = e.y;
    e.start_dir = e.direction;
    e.draw_fx |= 1;
    engine.set_animation(e, s.frames, kBody, 0, true, 0);
    engine.set_animation(e, s.frames, kDust, 2, true, 0);
    state_set(e.state, kStateInit);
}

/** 0x27cb70: the skid: animation 1, faces back, its acceleration and top speed turned. */
template <class Engine>
inline void skid(CycloneEntity& e, const CycloneStatic& s, Engine& engine) {
    engine.set_animation(e, s.frames, kBody, 1, true, 0);
    e.facing ^= 1;
    state_set(e.turn, kTurnTurn);
    e.accel = detail::neg(e.accel);
    e.top_speed = detail::neg(e.top_speed);
}

/** 0x27d380: the turn: moves and looks the other way, no dust, animation 0. */
template <class Engine>
inline void turn(CycloneEntity& e, const CycloneStatic& s, Engine& engine) {
    e.moving ^= 1;
    e.direction ^= 1;
    e.dust = 0;
    engine.set_animation(e, s.frames, kBody, 0, true, 0);
    state_set(e.turn, kTurnSkid);
}

/** 0x27ccc0: the charge's start: 4 px a frame its way. */
inline void charge_start(CycloneEntity& e) {
    e.vel_x = e.moving!=0 ? 0x40000 : -0x40000;
    e.dust = 0;
    state_set(e.state, kStateCharge);
    state_set(e.turn, kTurnSkid);
}

/** The second state slot's runner (0x1400ad8f0 on +0x70). */
template <class Engine>
inline void run_turn(CycloneEntity& e, const CycloneStatic& s, Engine& engine) {
    if (e.turn.timer!=0) --e.turn.timer;
    switch (e.turn.callback) {
        case 0: break;
        case kTurnSkid: skid(e, s, engine); break;
        case kTurnTurn: turn(e, s, engine); break;
        case kTurnCharge: charge_start(e); break;
        default: engine.run_state(e.turn.callback); break;
    }
}

/** A slope's angle under the front: over 0x10 (or under 0xf1) against the way it moves turns it (0). */
inline bool slope(CycloneEntity& e, std::uint8_t angle) {
    e.angle = angle;
    if (angle<0x80) {
        if (angle<0x10||e.vel_x>=0) return true;
    } else {
        if (angle>0xf0||e.vel_x<=0) return true;
    }
    e.top_speed = detail::neg(e.top_speed);
    e.accel = detail::neg(e.accel);
    return false;
}

/** 0x27c5d0: whether it may go on (0: turn back). Engine: tile_grip(e, layers, mode, plane, xo, yo, tolerance),
 * tile_collision(e, layers, mode, plane, xo, yo, set_pos), get_tile(layer, tx, ty), tile_angle(tile, plane, mode). */
template <class Engine>
inline bool ground(CycloneEntity& e, const CycloneContext& c, Engine& engine) {
    using namespace detail;
    const std::int32_t x = e.x, y = e.y;
    const std::int32_t ahead = e.moving==0 ? -0x40000 : 0x40000;
    int found = engine.tile_grip(e, c.collision_layers, 0, 0, ahead, 0xf0000, 8);
    if (found==0) {
        if (engine.tile_collision(e, c.collision_layers, e.moving==0 ? 3 : 1, 0, ahead, 0xe0000, true)==1) return false;
    }
    e.y = y;
    e.x = x;
    if (found!=0) {
        engine.tile_grip(e, c.collision_layers, 0, 0, 0, 0xf0000, 8);
    } else {
        if (engine.tile_grip(e, c.collision_layers, 0, 0, 0, 0xf0000, 8)==1) return false;
        state_set(e.state, kStateFall);
    }
    const std::int32_t tx = add(ahead, e.x)>>20, ty = add(e.y, 0x130000)>>20;
    std::uint16_t tile = engine.get_tile(c.fg_high, tx, ty);
    if ((tile&0xfff)!=0xfff) return slope(e, engine.tile_angle(tile, 0, 0));
    tile = engine.get_tile(c.fg_low, tx, ty);
    if ((tile&0xfff)==0xfff) return true;
    return slope(e, engine.tile_angle(tile, 0, 0));
}

/** 0x27cbf0: each player touching it (Player_CheckBadnikTouch) breaks it (Player_CheckBadnikBreak, destroy 1).
 * Engine: for_each_player(f), badnik_touch(p, e, hitbox), badnik_break(p, e, destroy). */
template <class Engine>
inline void check_players(CycloneEntity& e, const CycloneStatic& s, Engine& engine) {
    engine.for_each_player([&](auto& p) {
        if (engine.badnik_touch(p, e, s.hitbox)==1) engine.badnik_break(p, e, 1);
    });
}

/** 0x27d300: off screen with its start off screen too (API +0x80, +0x88) it starts again there. */
template <class Engine>
inline void check_off_screen(CycloneEntity& e, const CycloneStatic& s, const CycloneContext& c, Engine& engine) {
    if (engine.on_screen(e)) return;
    if (engine.pos_on_screen(e.start_x, e.start_y, e.update_range_x, e.update_range_y)) return;
    e.x = e.start_x;
    e.y = e.start_y;
    e.direction = e.start_dir;
    create(e, s, c, engine);
}

/** The end of the states: both animations, the players, off screen. */
template <class Engine>
inline void finish(CycloneEntity& e, const CycloneStatic& s, const CycloneContext& c, Engine& engine) {
    engine.process_animation(e, kBody);
    engine.process_animation(e, kDust);
    check_players(e, s, engine);
    check_off_screen(e, s, c, engine);
}

/** The dust with the huff's sound, once (only heard on screen). */
template <class Engine>
inline void huff(CycloneEntity& e, const CycloneStatic& s, Engine& engine) {
    e.dust = 1;
    if (e.on_screen) engine.play_sfx(s.sfx_huff);
}

/** 0x1e2990: the player nearest to it (by the distances' sum along x and y; the first of equals), else the
 * entity in slot 0. Engine: player_position(slot) (API +0x38), for_each_player(f). */
template <class Engine>
inline auto nearest_player(const CycloneEntity& e, Engine& engine) {
    using namespace detail;
    auto best = engine.player_position(0);
    std::int32_t least = 0x7fffffff;
    engine.for_each_player([&](const auto& p) {
        const std::int32_t d = add(dist(p.x, e.x), dist(p.y, e.y));
        if (d<least) {
            best.x = p.x;
            best.y = p.y;
            least = d;
        }
    });
    return best;
}

/** 0x27d0d0: State_Move. */
template <class Engine>
inline void state_move(CycloneEntity& e, const CycloneStatic& s, const CycloneContext& c, Engine& engine) {
    using namespace detail;
    const auto p = nearest_player(e, engine);
    if (!ground(e, c, engine)) {
        e.facing = e.moving^1;
        e.vel_x = 0;
        turn(e, s, engine);
        finish(e, s, c, engine);
        return;
    }
    if (dist(p.y, e.y)<=0x200000&&dist(p.x, e.x)<=0x600000&&e.facing==e.moving&&
        (p.x>e.x ? 1 : 0)==e.facing&&e.dust==0) {
        state_set(e.state, kStateHuff);
        e.vel_x = 0;
        e.timer = 0x20;
        state_set(e.turn, kTurnCharge);
        huff(e, s, engine);
        finish(e, s, c, engine);
        return;
    }
    if (e.state.callback==kStateMove) {
        e.vel_x = add(e.vel_x, e.accel);
        e.x = add(e.x, e.vel_x);
        if (e.vel_x==0||(e.facing==0 ? e.vel_x<=e.top_speed : e.vel_x>=e.top_speed)) run_turn(e, s, engine);
    }
    if (e.moving==0) {
        if (e.facing==1&&e.vel_x>-0x28000&&e.dust==0) huff(e, s, engine);
    } else {
        if (e.facing==0&&e.vel_x<0x28000&&e.dust==0) huff(e, s, engine);
    }
    finish(e, s, c, engine);
}

/** 0x27d020: State_Init. */
template <class Engine>
inline void state_init(CycloneEntity& e, const CycloneStatic& s, const CycloneContext& c, Engine& engine) {
    e.active = 2;
    state_set(e.turn, kTurnSkid);
    e.moving = e.start_dir;
    e.facing = e.start_dir;
    e.accel = e.direction!=0 ? 0x1000 : -0x1000;
    e.top_speed = e.direction!=0 ? 0x30000 : -0x30000;
    e.field_80 = 0;
    e.timer = 0;
    e.dust = 0;
    e.vel_x = 0;
    state_set(e.state, kStateMove);
    state_move(e, s, c, engine);
}

/** 0x27d2a0: State_Huff: the dust; after the timer the second slot (the charge). */
template <class Engine>
inline void state_huff(CycloneEntity& e, const CycloneStatic& s, const CycloneContext& c, Engine& engine) {
    engine.process_animation(e, kDust);
    e.timer = detail::add(e.timer, -1);
    if (e.timer<=0) run_turn(e, s, engine);
    check_players(e, s, engine);
    check_off_screen(e, s, c, engine);
}

/** 0x27ce60: State_Charge: until an edge or a wall, then it turns and runs on. */
template <class Engine>
inline void state_charge(CycloneEntity& e, const CycloneStatic& s, const CycloneContext& c, Engine& engine) {
    e.x = detail::add(e.x, e.vel_x);
    if (!ground(e, c, engine)) {
        e.facing = e.moving^1;
        e.vel_x = 0;
        turn(e, s, engine);
        state_set(e.state, kStateMove);
    }
    finish(e, s, c, engine);
}

/** 0x27cf00: State_Fall: by 0x3800 until it grips the floor 16 px down; it lands with a huff and runs on. */
template <class Engine>
inline void state_fall(CycloneEntity& e, const CycloneStatic& s, const CycloneContext& c, Engine& engine) {
    using namespace detail;
    engine.process_animation(e, kDust);
    e.x = add(e.x, e.vel_x);
    e.y = add(e.y, e.vel_y);
    e.vel_y = add(e.vel_y, 0x3800);
    if (engine.tile_grip(e, c.collision_layers, 0, 0, 0, 0x100000, 8)==1) {
        e.vel_y = 0;
        engine.set_animation(e, s.frames, kBody, 0, true, 0);
        huff(e, s, engine);
        state_set(e.state, kStateMove);
        state_move(e, s, c, engine);
        return;
    }
    check_players(e, s, engine);
    check_off_screen(e, s, c, engine);
}

/** 0x27c550: Update. Engine: reset(e) (API +0x60). */
template <class Engine>
inline void update(CycloneEntity& e, const CycloneStatic& s, const CycloneContext& c, Engine& engine) {
    if (e.state.timer!=0) --e.state.timer;
    switch (e.state.callback) {
        case 0: break;
        case kStateInit: state_init(e, s, c, engine); break;
        case kStateMove: state_move(e, s, c, engine); break;
        case kStateHuff: state_huff(e, s, c, engine); break;
        case kStateCharge: state_charge(e, s, c, engine); break;
        case kStateFall: state_fall(e, s, c, engine); break;
        default: engine.run_state(e.state.callback); break;
    }
    if (c.mode_3510==4&&e.x<c.zone_190) engine.reset(e);
}

/** 0x27ca40: Draw. Engine: draw_sprite(e, which, has_pos, x, y). */
template <class Engine>
inline void draw(const CycloneEntity& e, Engine& engine) {
    if (e.dust==1) {
        std::int32_t x = e.x;
        if (e.state.callback==kStateMove) x = detail::add(x, e.moving==0 ? -0xd0000 : 0xd0000);
        engine.draw_sprite(e, kDust, true, x, e.y);
    }
    engine.draw_sprite(e, kBody, false, 0, 0);
}

/** 0x1078f0: the static's initial values: cleared, no frames and no sound (0xffff). */
inline void static_init(CycloneStatic& s) {
    s = CycloneStatic{};
    s.frames = 0xffff;
    s.sfx_huff = 0xffff;
}

/** 0x27cd20: StageLoad. Engine: load_zone_frames(name) (the zone's folder, stage scope), get_sfx(path),
 * debug_add(class) (0x1c6c70), badnik_class(class, hyper2, hyper3, trackable) (0x1fd460). */
template <class Engine>
inline void stage_load(CycloneStatic& s, Engine& engine) {
    s.frames = engine.load_zone_frames("Cyclone");
    s.hitbox = Hitbox{-14, -9, 23, 15};
    s.sfx_huff = engine.get_sfx("Stage/Huff.wav");
    engine.debug_add(s.class_id);
    engine.badnik_class(s.class_id, 1, 1, 1);
}

}  // namespace s3k_cyclone
