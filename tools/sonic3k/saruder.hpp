// Sonic 3 & Knuckles (Sonic Origins): the Saruder object (Monkey Dude): a monkey that climbs up and down a tree
// trunk, waves its arm, and throws a coconut at a player in front of it and below.
//
// Portable core reconstructed from the behaviour of SonicOrigins.exe (entity 0x160 bytes, static 0x143db7e60 of
// 0x80 bytes: class +0, the monkey's hitbox +4, the coconut's hitbox +0xc, three animators +0x18 (the arm's
// segment, animation 2), +0x38 (animation 1) and +0x58 (the coconut in the hand, animation 4), frames +0x78, the
// drop's sound +0x7a):
//   0x108c90  Update: the state slot (+0x60, run by 0x1400ad8f0)
//   0x2851f0  Draw (through 0x284fb0): a coconut its animator (+0x118); else the arm's root 13 px ahead and 2 px up
//             (4 px with the body's frame +0x120 not 0), its four segments along their angles (+0xc0, Sin256 and
//             Cos256 << 11), the last one the coconut in the hand until thrown (+0x10c below 4), else the
//             animator +0x138; then the body (+0x118) and the static's animation 1 at the hands' height (+0x100).
//             It walks the segments with +0xf0.
//   0x284fe0  Create (through 0x284fc0): visible in the Zone's group (+0x25e), active within its 128 px range,
//             flipped, its start (+0xf4, +0xf8, the direction +0xfc), the moves (+0x108) 3 if 0. Without data the
//             monkey: animation 0 (+0x118), animation 3 (+0x138), State_Init. With data a coconut: animation 4,
//             State_Coconut
//   0x285e10  State_Init: active 2, 1 px a frame down, the hands at its height, one move, the timer (+0x70) 1, the
//             done mask (+0x74) 0, the arm's speed (+0x110) 4, not throwing (+0x10c), State_Wait at once; then
//             the segments straight down, waiting 0, 8, 16 and 24 frames, each running 0x285bc0; and a Debris
//             (data 3, permanent +0x44, animation 1, the Zone's group +0x25f) that follows it (0x2850f0), the two
//             linked by their slots (+0x38)
//   0x285fa0  State_Wait: the animation; when the timer runs out the field +0x158 0, State_ClimbHands for 8
//   0x2860a0  State_ClimbHands: the hands (+0x100) move, the body's frame 0; after 8 State_ClimbBody
//   0x286010  State_ClimbBody: the body (y) moves; after 8 one move less: more moves State_ClimbHands, else the
//             other way, 60 frames State_Wait and the moves again
//             The monkey's states end with 0x2854d0: the players' touch (Player_CheckBadnikTouch 0x1dffe0 with
//             the hitbox +4, Player_CheckBadnikBreak 0x1dd0d0, destroy 1, then its Debris gone if still linked);
//             gone, nothing more. Not throwing, the nearest player (0x1e2990) ahead, within 128 px, below 32 px
//             above it and up to 128 px below, with it on screen (+0x5e) starts the throw (+0x10c 1, the target
//             +0x78 the first segment's angle). Throwing (3), the last segment's angle at most 0xa4 lets the
//             coconut go at the hand (1 px left of the arm's root, without the root's height), 2 px a frame ahead
//             and 4 px up, Stage/Drop.wav, +0x10c 4. Then the segments' states (+0x80, +0x90, +0xa0, +0xb0, with
//             +0xf0 the segment). Off screen (API +0x80) with its start too (API +0x88), its Debris gone, back to
//             its start and Create again.
//   0x285bc0  the segment's first state: all four done (+0x74 0xf) the second state and 0x285870; waiting, else
//             turning up to 0x80, then done
//   0x285c60  the segment's second state: all done 0x285870; waiting, else turning by the speed towards the
//             target (down with +0xd0 0, else up), then done
//   0x285870  the segment's next swing: its wait its index; not throwing or thrown (0, 4) speed 4, the wait x4,
//             the other way, and for the first the target from its angle by Rand(0, 0x60), within 0x20..0x80;
//             starting a throw (1) speed 5, the wait x2, down to 0xb0, and the last on to 2; winding up (2) the wait
//             x2, up to 0x60, the last on to 3; the last one clears the done mask
//   0x285d00  State_Coconut: moves, falls by 0x3800; off screen (API +0x80 not 1) gone; else the animation, and
//             a player it touches (Player_CheckCollisionTouch 0x1dff50, hitbox +0xc) gets Player_ProjectileHurt
//   0x2850f0  the Debris' state: at the linked entity's x and hands' height, its direction
//   0x2859c0  StageLoad: <zone folder>/Saruder.bin, the hitboxes (-10, -21, 7, 4) and (-4, -4, 4, 4), the static's
//             animators, Stage/Drop.wav, the debug list (0x1c6c70) and the super forms' class list (0x1fd460)
//   0x284f20  the static's initialiser: cleared, no frames and no sound (0xffff)
//   0x285810  Serialize: direction (uint8 +0x56), nummoves (int32 +0x108)
// Left out: the debug mode's spawn and sprite (0x285140, 0x285190), the editor (0x284f50, 0x2853d0), the debug
// names the states store (0x142e8c1d0).
#pragma once

#include <cstdint>

#include "player_state_air.hpp"

namespace s3k_saruder {

using s3k_player::StateSlot;
using s3k_player::state_set;

constexpr std::uint64_t kStateInit = 0x285e10, kStateWait = 0x285fa0, kStateClimbHands = 0x2860a0,
                        kStateClimbBody = 0x286010, kStateCoconut = 0x285d00, kArmSwing = 0x285bc0,
                        kArmFollow = 0x285c60, kStateDebrisFollow = 0x2850f0;

struct Hitbox {
    std::int16_t left = 0, top = 0, right = 0, bottom = 0;
};

struct SaruderEntity {
    std::int32_t x = 0, y = 0;                             // +0x8, +0xc
    std::int32_t vel_x = 0, vel_y = 0;                     // +0x18, +0x1c
    std::int32_t update_range_x = 0, update_range_y = 0;   // +0x20, +0x24
    std::int32_t link = 0;                                 // +0x38
    std::uint16_t class_id = 0;                            // +0x3e
    std::uint8_t active = 0;                               // +0x54
    std::uint8_t direction = 0;                            // +0x56
    std::uint8_t draw_group = 0;                           // +0x57
    std::uint8_t draw_fx = 0;                              // +0x5b
    std::uint8_t visible = 0;                              // +0x5d
    std::uint8_t on_screen = 0;                            // +0x5e
    StateSlot state;                                       // +0x60
    std::int32_t timer = 0;                                // +0x70
    std::int32_t done = 0;                                 // +0x74
    std::int32_t target = 0;                               // +0x78
    StateSlot arm_state[4];                                // +0x80
    std::int32_t angle[4] = {};                            // +0xc0
    std::int32_t arm_dir[4] = {};                          // +0xd0
    std::int32_t delay[4] = {};                            // +0xe0
    std::uint8_t arm = 0;                                  // +0xf0
    std::int32_t start_x = 0, start_y = 0;                 // +0xf4, +0xf8
    std::uint8_t start_dir = 0;                            // +0xfc
    std::int32_t hands_y = 0;                              // +0x100
    std::int32_t moves = 0;                                // +0x104
    std::int32_t nummoves = 0;                             // +0x108
    std::int32_t throw_state = 0;                          // +0x10c
    std::int32_t speed = 0;                                // +0x110
    std::int32_t body_frame = 0;                           // +0x120 (the animator +0x118's frame)
    std::int32_t field_158 = 0;                            // +0x158
};

/** The fields of the Debris that carries the monkey's body. */
struct SaruderDebris {
    std::int32_t x = 0, y = 0;                             // +0x8, +0xc
    std::int32_t link = 0;                                 // +0x38
    std::int32_t permanent = 0;                            // +0x44
    std::uint8_t direction = 0;                            // +0x56
    std::uint8_t draw_group = 0;                           // +0x57
    StateSlot state;                                       // +0x60
};

struct SaruderStatic {
    std::uint16_t class_id = 0;                            // +0
    Hitbox hitbox;                                         // +4
    Hitbox hitbox_coconut;                                 // +0xc
    std::uint16_t frames = 0;                              // +0x78
    std::uint16_t sfx_drop = 0;                            // +0x7a
};

struct SaruderContext {
    std::uint8_t zone_25e = 0;                             // Zone static +0x25e
    std::uint8_t zone_25f = 0;                             // Zone static +0x25f
    std::uint16_t debris_class = 0;                        // Debris static +0
};

/** The animators: the entity's +0x118 and +0x138, the static's +0x18, +0x38 and +0x58. */
enum Animator : std::uint16_t { kBody = 0x118, kHand = 0x138, kStaticArm = 0x18, kStaticHands = 0x38, kStaticCoconut = 0x58 };

namespace detail {
inline std::int32_t add(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)+static_cast<std::uint32_t>(b));
}
inline std::int32_t sub(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)-static_cast<std::uint32_t>(b));
}
inline std::int32_t shl(std::int32_t a, int n) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a) << n);
}
}  // namespace detail

/** 0x284fe0: Create; a coconut with data. Engine: set_animation(e, animator, frames, anim, force, frame). */
template <class Engine>
inline void create(SaruderEntity& e, bool coconut, const SaruderStatic& s, const SaruderContext& c, Engine& engine) {
    e.visible = 1;
    e.draw_group = c.zone_25e;
    e.active = 4;
    e.update_range_x = 0x800000;
    e.update_range_y = 0x800000;
    e.start_x = e.x;
    e.start_y = e.y;
    e.start_dir = e.direction;
    e.draw_fx |= 1;
    if (e.nummoves==0) e.nummoves = 3;
    if (!coconut) {
        engine.set_animation(e, kBody, s.frames, 0, true, 0);
        engine.set_animation(e, kHand, s.frames, 3, true, 0);
        state_set(e.state, kStateInit);
    } else {
        engine.set_animation(e, kBody, s.frames, 4, true, 0);
        state_set(e.state, kStateCoconut);
    }
}

/** 0x285870: the current segment's next swing. Engine: rand(min, max) (API +0x180). */
template <class Engine>
inline void swing(SaruderEntity& e, Engine& engine) {
    const unsigned i = e.arm;
    e.delay[i] = static_cast<std::int32_t>(i);
    switch (e.throw_state) {
        case 0:
        case 4:
            e.speed = 4;
            e.delay[i] = detail::shl(e.delay[i], 2);
            e.arm_dir[i] ^= 1;
            if (i==0) {
                e.target = e.angle[0];
                if (e.arm_dir[0]==0) {
                    e.target = detail::add(e.target, engine.rand(0, 0x60));
                    if (e.target>0x80) e.target = 0x80;
                } else {
                    e.target = detail::sub(e.target, engine.rand(0, 0x60));
                    if (e.target<0x20) e.target = 0x20;
                }
            }
            break;
        case 1:
            e.speed = 5;
            e.delay[i] = detail::shl(e.delay[i], 1);
            e.target = 0xb0;
            e.arm_dir[i] = 0;
            if (i==3) e.throw_state = detail::add(e.throw_state, 1);
            break;
        case 2:
            e.delay[i] = detail::shl(e.delay[i], 1);
            e.target = 0x60;
            e.arm_dir[i] = 1;
            if (i==3) e.throw_state = detail::add(e.throw_state, 1);
            break;
        default: break;
    }
    if (i==3) e.done = 0;
}

/** 0x285bc0: the segment's first state: straight out to 0x80. */
template <class Engine>
inline void arm_swing(SaruderEntity& e, Engine& engine) {
    if (e.done==0xf) {
        state_set(e.arm_state[e.arm], kArmFollow);
        swing(e, engine);
    }
    const unsigned i = e.arm;
    if (e.delay[i]!=0) {
        e.delay[i] = detail::sub(e.delay[i], 1);
    } else if (e.angle[i]<0x80) {
        e.angle[i] = detail::add(e.angle[i], e.speed);
    } else {
        e.done |= static_cast<std::int32_t>(1u << (i & 31));
    }
}

/** 0x285c60: the segment's second state: towards the target. */
template <class Engine>
inline void arm_follow(SaruderEntity& e, Engine& engine) {
    if (e.done==0xf) swing(e, engine);
    const unsigned i = e.arm;
    if (e.delay[i]!=0) {
        e.delay[i] = detail::sub(e.delay[i], 1);
        return;
    }
    if (e.arm_dir[i]==0) {
        if (e.angle[i]<e.target) {
            e.angle[i] = detail::add(e.angle[i], e.speed);
            return;
        }
    } else if (e.angle[i]>e.target) {
        e.angle[i] = detail::sub(e.angle[i], e.speed);
        return;
    }
    e.done |= static_cast<std::int32_t>(1u << (i & 31));
}

/** The arm's hand: from the root (@p x, @p y) along the four segments, @p each(i) after each one. Engine: sin256(a),
 * cos256(a) (API +0x158, +0x160). */
template <class Engine, class Each>
inline void hand(const SaruderEntity& e, std::int32_t& x, std::int32_t& y, Engine& engine, Each each) {
    for (unsigned i = 0; i<4; ++i) {
        const std::int32_t sx = detail::shl(engine.sin256(e.angle[i]), 11);
        x = e.direction==0 ? detail::sub(x, sx) : detail::add(x, sx);
        y = detail::add(y, detail::shl(engine.cos256(e.angle[i]), 11));
        each(i);
    }
}

/**
 * 0x2854d0: the monkey's states' end. Engine: for_each_player(f), badnik_touch(p, e, hitbox), badnik_break(p, e,
 * destroy) (its result; the entity is read again after it), reset_slot(slot) (GetEntity and API +0x60),
 * nearest_player(e) (0x1e2990, {x, y}), create_coconut(cls, x, y) (CreateEntity with data 1, its fields),
 * play_sfx(sfx), run_state(e, callback) (another segment state), on_screen(e) (API +0x80, its value),
 * pos_on_screen(e) (API +0x88 with the start and the range).
 */
template <class Engine>
inline void finish(SaruderEntity& e, const SaruderStatic& s, const SaruderContext& c, Engine& engine) {
    engine.for_each_player([&](auto& p) {
        if (engine.badnik_touch(p, e, s.hitbox)==1&&engine.badnik_break(p, e, 1)!=0&&e.link!=0) engine.reset_slot(e.link);
    });
    if (e.class_id==0) return;
    if (e.throw_state==0) {
        const auto p = engine.nearest_player(e);
        bool ahead = false;
        if (e.direction==0) ahead = p.x<e.x;
        else if (e.direction==1) ahead = p.x>e.x;
        if (ahead) {
            std::int32_t dx = detail::sub(e.x, p.x);
            if (dx<0) dx = detail::sub(p.x, e.x);
            if (dx<=0x800000&&p.y>detail::sub(e.y, 0x200000)&&detail::sub(p.y, e.y)<=0x800000&&e.on_screen==1) {
                e.throw_state = 1;
                e.target = e.angle[0];
            }
        }
    } else if (e.throw_state==3&&e.angle[3]<=0xa4) {
        std::int32_t x = e.direction!=0 ? detail::add(e.x, 0xd0000) : detail::sub(e.x, 0xd0000), y = e.y;
        hand(e, x, y, engine, [](unsigned) {});
        SaruderEntity& n = engine.create_coconut(s.class_id, x, y);
        n.vel_x = e.direction!=0 ? 0x20000 : -0x20000;
        n.vel_y = -0x40000;
        n.direction = e.direction;
        engine.play_sfx(s.sfx_drop);
        e.throw_state = detail::add(e.throw_state, 1);
    }
    for (e.arm = 0; e.arm<4; ++e.arm) {
        StateSlot& slot = e.arm_state[e.arm];
        if (slot.timer!=0) --slot.timer;
        if (slot.callback==kArmSwing) arm_swing(e, engine);
        else if (slot.callback==kArmFollow) arm_follow(e, engine);
        else if (slot.callback!=0) engine.run_state(e, slot.callback);
    }
    if (engine.on_screen(e)!=0||engine.pos_on_screen(e)!=0) return;
    if (e.link!=0) engine.reset_slot(e.link);
    e.x = e.start_x;
    e.y = e.start_y;
    e.direction = e.start_dir;
    create(e, false, s, c, engine);
}

/** 0x285fa0: State_Wait. Engine: process_animation(e) (+0x118). */
template <class Engine>
inline void state_wait(SaruderEntity& e, const SaruderStatic& s, const SaruderContext& c, Engine& engine) {
    engine.process_animation(e);
    e.timer = detail::sub(e.timer, 1);
    if (e.timer<=0) {
        e.field_158 = 0;
        e.timer = 8;
        state_set(e.state, kStateClimbHands);
    }
    finish(e, s, c, engine);
}

/** 0x2860a0: State_ClimbHands. */
template <class Engine>
inline void state_climb_hands(SaruderEntity& e, const SaruderStatic& s, const SaruderContext& c, Engine& engine) {
    e.hands_y = detail::add(e.hands_y, e.vel_y);
    e.timer = detail::sub(e.timer, 1);
    e.body_frame = 0;
    if (e.timer<=0) {
        e.timer = 8;
        state_set(e.state, kStateClimbBody);
    }
    finish(e, s, c, engine);
}

/** 0x286010: State_ClimbBody. */
template <class Engine>
inline void state_climb_body(SaruderEntity& e, const SaruderStatic& s, const SaruderContext& c, Engine& engine) {
    const std::int32_t vy = e.vel_y;
    e.y = detail::add(e.y, vy);
    e.timer = detail::sub(e.timer, 1);
    if (e.timer<=0) {
        e.moves = detail::sub(e.moves, 1);
        if (e.moves>0) {
            e.timer = 8;
            state_set(e.state, kStateClimbHands);
        } else {
            e.timer = 0x3c;
            e.vel_y = detail::sub(0, vy);
            e.moves = e.nummoves;
            state_set(e.state, kStateWait);
        }
    }
    finish(e, s, c, engine);
}

/**
 * 0x285e10: State_Init. Engine: create_debris(cls, x, y) (CreateEntity with data 3, its fields),
 * set_debris_animation(d, frames, anim) (its animator +0x70, forced, frame 0), slot_of(e), slot_of_debris(d) (API +0x40).
 */
template <class Engine>
inline void state_init(SaruderEntity& e, const SaruderStatic& s, const SaruderContext& c, Engine& engine) {
    e.active = 2;
    e.vel_y = 0x10000;
    e.hands_y = e.y;
    e.moves = 1;
    e.timer = 1;
    e.done = 0;
    e.speed = 4;
    e.throw_state = 0;
    state_set(e.state, kStateWait);
    state_wait(e, s, c, engine);
    for (int i = 0; i<4; ++i) {
        e.angle[i] = 0;
        e.delay[i] = 8*i;
        state_set(e.arm_state[i], kArmSwing);
    }
    SaruderDebris& d = engine.create_debris(c.debris_class, e.x, e.y);
    d.permanent = 1;
    engine.set_debris_animation(d, s.frames, 1);
    d.draw_group = c.zone_25f;
    d.link = engine.slot_of(e);
    state_set(d.state, kStateDebrisFollow);
    e.link = engine.slot_of_debris(d);
}

/** 0x285d00: State_Coconut. Engine: on_screen(e), reset(e) (API +0x60), process_animation(e), player_touch(p, e,
 * hitbox) (0x1dff50), projectile_hurt(p, e) (0x1de0f0). */
template <class Engine>
inline void state_coconut(SaruderEntity& e, const SaruderStatic& s, Engine& engine) {
    e.x = detail::add(e.x, e.vel_x);
    e.y = detail::add(e.y, e.vel_y);
    e.vel_y = detail::add(e.vel_y, 0x3800);
    if (engine.on_screen(e)!=1) {
        engine.reset(e);
        return;
    }
    engine.process_animation(e);
    engine.for_each_player([&](auto& p) {
        if (engine.player_touch(p, e, s.hitbox_coconut)==1) engine.projectile_hurt(p, e);
    });
}

/** 0x2850f0: the Debris' state: with the linked entity (@p parent, GetEntity of its +0x38's low 16 bits). */
template <class Parent>
inline void debris_follow(SaruderDebris& d, const Parent& parent) {
    d.direction = parent.direction;
    d.x = parent.x;
    d.y = parent.hands_y;
}

/** 0x108c90: Update. */
template <class Engine>
inline void update(SaruderEntity& e, const SaruderStatic& s, const SaruderContext& c, Engine& engine) {
    if (e.state.timer!=0) --e.state.timer;
    switch (e.state.callback) {
        case 0: break;
        case kStateInit: state_init(e, s, c, engine); break;
        case kStateWait: state_wait(e, s, c, engine); break;
        case kStateClimbHands: state_climb_hands(e, s, c, engine); break;
        case kStateClimbBody: state_climb_body(e, s, c, engine); break;
        case kStateCoconut: state_coconut(e, s, engine); break;
        default: engine.run_state(e, e.state.callback); break;
    }
}

/**
 * 0x2851f0: Draw. Engine: draw(animator, has_pos, x, y) (DrawSprite of the entity's or the static's animator, at
 * the position or its own), sin256, cos256. The segments are the static's arm, the last one the coconut in the hand
 * or, thrown, the animator +0x138.
 */
template <class Engine>
inline void draw(SaruderEntity& e, Engine& engine) {
    if (e.state.callback==kStateCoconut) {
        engine.draw(kBody, false, 0, 0);
        return;
    }
    std::int32_t x = detail::add(e.x, e.direction==0 ? -0xd0000 : 0xd0000);
    std::int32_t y = detail::add(e.y, e.body_frame==0 ? -0x20000 : -0x40000);
    engine.draw(kStaticArm, true, x, y);
    hand(e, x, y, engine, [&](unsigned i) {
        e.arm = static_cast<std::uint8_t>(i);
        Animator a = kStaticArm;
        if (i==3) a = e.throw_state<4 ? kStaticCoconut : kHand;
        engine.draw(a, true, x, y);
    });
    e.arm = 4;
    engine.draw(kBody, false, 0, 0);
    engine.draw(kStaticHands, true, e.x, e.hands_y);
}

/** 0x284f20: the static's initial values (its animators cleared by the engine). */
inline void static_init(SaruderStatic& s) {
    s = SaruderStatic{};
    s.frames = 0xffff;
    s.sfx_drop = 0xffff;
}

/** 0x2859c0: StageLoad. Engine: load_zone_frames(name), set_static_animation(animator, frames, anim) (forced,
 * frame 0), get_sfx(path), debug_add(cls), badnik_class(cls, a, b, c). */
template <class Engine>
inline void stage_load(SaruderStatic& s, Engine& engine) {
    s.frames = engine.load_zone_frames("Saruder");
    s.hitbox = Hitbox{-10, -21, 7, 4};
    s.hitbox_coconut = Hitbox{-4, -4, 4, 4};
    engine.set_static_animation(kStaticArm, s.frames, 2);
    engine.set_static_animation(kStaticHands, s.frames, 1);
    engine.set_static_animation(kStaticCoconut, s.frames, 4);
    s.sfx_drop = engine.get_sfx("Stage/Drop.wav");
    engine.debug_add(s.class_id);
    engine.badnik_class(s.class_id, 1, 1, 1);
}

}  // namespace s3k_saruder
