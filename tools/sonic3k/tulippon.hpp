// Sonic 3 & Knuckles (Sonic Origins): the Tulippon object (Bloominator): a flower in the ground that, while on
// screen, shoots a ball up to the left and one to the right every two seconds.
//
// Portable core reconstructed from the behaviour of SonicOrigins.exe (entity 0x98 bytes, static 0x143db7fc0 of
// 0x18 bytes: class +0, the flower's hitbox +4, the ball's hitbox +0xc, frames +0x14, the shot's sound +0x16):
//   0x108c90  Update: the state slot (+0x60, run by 0x1400ad8f0)
//   0x2201c0  Draw: the animator (+0x78)
//   0x2889a0  Create (through 0x288980): visible one group over the Zone's +0x25e, active within its 128 px range,
//             flipped. Without data the flower: animation 0, State_Init. With data a ball: in the Zone's group,
//             animation 2, State_Ball
//   0x289000  State_Init: active 2, the timer (+0x70) 0, State_Idle at once
//   0x288f50  State_Idle: on screen (+0x5e) it counts; at 60 the timer is 0, animation 1 again, State_Shoot
//   0x288dc0  State_Shoot: by the timer: at 14 a ball to the left, at 44 one to the right (each made at 1 px left
//             and 22 px above it, 1 px a frame sideways and 5 px a frame up, Stage/Shot.wav), at 29 animation 1
//             again, at 49 State_Idle with the timer -60
//             The flower's states end with the animation, the players' touch (0x288ba0: Player_CheckBadnikTouch
//             0x1dffe0 with the hitbox +4, Player_CheckBadnikBreak 0x1dd0d0) and, off screen (API +0x80), Create
//             again without data
//   0x2892d0  State_Ball: off screen gone (API +0x60); else it moves, falls by 0x3800 and is animated, and a
//             player it touches (Player_CheckCollisionTouch 0x1dff50 with the hitbox +0xc) gets
//             Player_ProjectileHurt (0x1de0f0, player_projectile.hpp)
//   0x288c40  StageLoad: <zone folder>/Tulippon.bin, the hitboxes (-12, -20, 12, 20) and (-4, -4, 4, 4),
//             Stage/Shot.wav, the debug list (0x1c6c70) and the super forms' class list (0x1fd460)
//   0x12ad30  the static's initialiser: cleared, no frames and no sound (0xffff)
// Serialize is the empty 0x98b20. A second set of states (0x289050, 0x289180, 0x289210, 0x289290) belongs to
// another object's script (0x3acc05) and is not part of the object's own behaviour.
#pragma once

#include <cstdint>

#include "player_state_air.hpp"

namespace s3k_tulippon {

using s3k_player::StateSlot;
using s3k_player::state_set;

constexpr std::uint64_t kStateInit = 0x289000, kStateIdle = 0x288f50, kStateShoot = 0x288dc0,
                        kStateBall = 0x2892d0;

struct Hitbox {
    std::int16_t left = 0, top = 0, right = 0, bottom = 0;
};

struct TulipponEntity {
    std::int32_t x = 0, y = 0;                     // +0x8, +0xc
    std::int32_t vel_x = 0, vel_y = 0;             // +0x18, +0x1c
    std::int32_t update_range_x = 0, update_range_y = 0;   // +0x20, +0x24
    std::int32_t interaction = 0;                  // +0x4c
    std::uint8_t active = 0;                       // +0x54
    std::uint8_t draw_group = 0;                   // +0x57
    std::uint8_t draw_fx = 0;                      // +0x5b
    std::uint8_t visible = 0;                      // +0x5d
    std::uint8_t on_screen = 0;                    // +0x5e
    StateSlot state;                               // +0x60
    std::int32_t timer = 0;                        // +0x70
};

struct TulipponStatic {
    std::uint16_t class_id = 0;                    // +0
    Hitbox hitbox;                                 // +4
    Hitbox hitbox_ball;                            // +0xc
    std::uint16_t frames = 0;                      // +0x14
    std::uint16_t sfx_shot = 0;                    // +0x16
};

struct TulipponContext {
    std::uint8_t zone_25e = 0;                     // Zone static +0x25e
};

namespace detail {
inline std::int32_t add(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)+static_cast<std::uint32_t>(b));
}
}  // namespace detail

/** 0x2889a0: Create; a ball with data. Engine: set_animation(e, frames, anim, force, frame). */
template <class Engine>
inline void create(TulipponEntity& e, bool ball, const TulipponStatic& s, const TulipponContext& c, Engine& engine) {
    e.visible = 1;
    e.draw_group = static_cast<std::uint8_t>(c.zone_25e+1);
    e.active = 4;
    e.update_range_x = 0x800000;
    e.update_range_y = 0x800000;
    e.draw_fx |= 1;
    if (!ball) {
        engine.set_animation(e, s.frames, 0, true, 0);
        state_set(e.state, kStateInit);
    } else {
        --e.draw_group;
        engine.set_animation(e, s.frames, 2, true, 0);
        state_set(e.state, kStateBall);
    }
}

/** 0x288ba0: each player touching the flower (Player_CheckBadnikTouch) breaks it (Player_CheckBadnikBreak,
 * destroy 1). Engine: for_each_player(f), badnik_touch(p, e, hitbox), badnik_break(p, e, destroy). */
template <class Engine>
inline void check_players(TulipponEntity& e, const TulipponStatic& s, Engine& engine) {
    engine.for_each_player([&](auto& p) {
        if (engine.badnik_touch(p, e, s.hitbox)==1) engine.badnik_break(p, e, 1);
    });
}

/** The flower's states' end: the animation, the players, and off screen (API +0x80) it is made again. */
template <class Engine>
inline void finish(TulipponEntity& e, const TulipponStatic& s, const TulipponContext& c, Engine& engine) {
    engine.process_animation(e);
    check_players(e, s, engine);
    if (engine.on_screen(e)==0) create(e, false, s, c, engine);
}

/** A ball, 1 px left of and 22 px above the flower. Engine: create_ball(cls, x, y) (CreateEntity with data 1, which
 * runs Create), play_sfx(sfx). */
template <class Engine>
inline void shoot(TulipponEntity& e, const TulipponStatic& s, std::int32_t vel_x, Engine& engine) {
    TulipponEntity& b = engine.create_ball(s.class_id, detail::add(e.x, -0x10000), detail::add(e.y, -0x160000));
    b.vel_x = vel_x;
    b.vel_y = -0x50000;
    engine.play_sfx(s.sfx_shot);
}

/** 0x288f50: State_Idle. */
template <class Engine>
inline void state_idle(TulipponEntity& e, const TulipponStatic& s, const TulipponContext& c, Engine& engine) {
    if (e.on_screen!=0) {
        e.timer = detail::add(e.timer, 1);
        if (e.timer>=0x3c) {
            e.timer = 0;
            engine.set_animation(e, s.frames, 1, true, 0);
            state_set(e.state, kStateShoot);
        }
    }
    finish(e, s, c, engine);
}

/** 0x289000: State_Init. */
template <class Engine>
inline void state_init(TulipponEntity& e, const TulipponStatic& s, const TulipponContext& c, Engine& engine) {
    e.active = 2;
    e.timer = 0;
    state_set(e.state, kStateIdle);
    state_idle(e, s, c, engine);
}

/** 0x288dc0: State_Shoot. */
template <class Engine>
inline void state_shoot(TulipponEntity& e, const TulipponStatic& s, const TulipponContext& c, Engine& engine) {
    const std::int32_t t = e.timer;
    e.timer = detail::add(t, 1);
    if (t==0xe) {
        shoot(e, s, -0x10000, engine);
    } else if (t==0x1d) {
        engine.set_animation(e, s.frames, 1, true, 0);
    } else if (t==0x2c) {
        shoot(e, s, 0x10000, engine);
    } else if (t==0x31) {
        e.timer = -0x3c;
        state_set(e.state, kStateIdle);
    }
    finish(e, s, c, engine);
}

/** 0x2892d0: State_Ball. Engine: on_screen(e) (API +0x80, its value), reset(e) (API +0x60), player_touch(p, e, hitbox) (0x1dff50),
 * projectile_hurt(p, e) (0x1de0f0). */
template <class Engine>
inline void state_ball(TulipponEntity& e, const TulipponStatic& s, Engine& engine) {
    if (engine.on_screen(e)!=1) {
        engine.reset(e);
        return;
    }
    e.x = detail::add(e.x, e.vel_x);
    e.y = detail::add(e.y, e.vel_y);
    e.vel_y = detail::add(e.vel_y, 0x3800);
    engine.process_animation(e);
    engine.for_each_player([&](auto& p) {
        if (engine.player_touch(p, e, s.hitbox_ball)==1) engine.projectile_hurt(p, e);
    });
}

/** 0x108c90: Update. */
template <class Engine>
inline void update(TulipponEntity& e, const TulipponStatic& s, const TulipponContext& c, Engine& engine) {
    if (e.state.timer!=0) --e.state.timer;
    switch (e.state.callback) {
        case 0: break;
        case kStateInit: state_init(e, s, c, engine); break;
        case kStateIdle: state_idle(e, s, c, engine); break;
        case kStateShoot: state_shoot(e, s, c, engine); break;
        case kStateBall: state_ball(e, s, engine); break;
        default: engine.run_state(e.state.callback); break;
    }
}

/** 0x2201c0: Draw. Engine: draw_sprite(e). */
template <class Engine>
inline void draw(const TulipponEntity& e, Engine& engine) {
    engine.draw_sprite(e);
}

/** 0x12ad30: the static's initial values. */
inline void static_init(TulipponStatic& s) {
    s = TulipponStatic{};
    s.frames = 0xffff;
    s.sfx_shot = 0xffff;
}

/** 0x288c40: StageLoad. Engine: load_zone_frames(name), get_sfx(path), debug_add(cls),
 * badnik_class(cls, a, b, c). */
template <class Engine>
inline void stage_load(TulipponStatic& s, Engine& engine) {
    s.frames = engine.load_zone_frames("Tulippon");
    s.hitbox = Hitbox{-12, -20, 12, 20};
    s.hitbox_ball = Hitbox{-4, -4, 4, 4};
    s.sfx_shot = engine.get_sfx("Stage/Shot.wav");
    engine.debug_add(s.class_id);
    engine.badnik_class(s.class_id, 1, 1, 1);
}

}  // namespace s3k_tulippon
