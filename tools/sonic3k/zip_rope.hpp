// Sonic 3 & Knuckles (Sonic Origins): the ZipRope object: AIZ's vine that a player in the air grabs at its end; it
// then slides down to the right with the player hanging on it, and at the end of its run either swings the player
// round and round until the player jumps off, or (catchFire) burns and falls away, throwing the player off.
//
// Portable core reconstructed from the behaviour of SonicOrigins.exe (entity 0x158 bytes, static 0x143db7b48 of 6
// bytes: the class +0x0, the sprites +0x4; Update 0x27aef0, LateUpdate 0x27aec0, Draw 0x27af00 and Create 0x27aed0
// are the wrappers):
//   0x27af10  Create: visible, the zone's low draw group (Zone static +0x25e), active in bounds, 128 px range; in
//             the editor the animator +0x70 on animation 0; otherwise three segments (+0x90), its start (+0x140),
//             +0xa4, +0x13c and +0x98 cleared and State_Init
//   0x27c070  State_Init: the segment (+0xd0), handle (+0xf0) and anchor (+0x110) animators on animations 0, 1 and
//             2 (forced), State_Idle
//   0x27c000  State_Idle: active; it sways (+0xa4 by 4, the swing +0x9c three times Sin512 of it, its step +0xa0
//             an eighth of that), then the end and the grab
//   0x27c240  State_Slide: 8 px right and 2 px down a frame, the swing up by 0x20 to 0x800, a frame counted
//             (+0x98); at the limit (+0x134) with catchFire (+0x130 1) State_Falling at that speed, its players
//             thrown off (in the air at 4 px a frame and 1 down, moved 8 px right and 2 down) and a Debris of type 3
//             made at it (its slot +0x13c); without it State_Spin. Then the end and, unless falling, the grab
//   0x27c410  State_Spin: the step down by 16 to 0, the swing down by 0x1c6 (15 bits); with no player held
//             State_LetGo; the end and the spin's hold (0x27b590)
//   0x27c130  State_LetGo: as the spin, until the swing is below 0x400: then still, +0xa4 cleared, the rest's
//             amplitude +0x138 16, State_Rest; the end and the grab
//   0x27c1c0  State_Rest: +0xa4 down by 4, the swing the amplitude times Sin512 of it (the amplitude down by one
//             at each zero while above 3); the end and the grab
//   0x27bfa0  State_Falling: moves, falling by 0x3800 a frame, its Debris 4 px above it
//   0x27bdb0  The end: from its position each segment 16 px along its angle ((swing >> 6) & 0x1ff, the swing
//             stepping by +0xa0), and the handle as far again along the last: +0xc4, +0xc8
//   0x27b900  The grab: at the end (the entity moved there for it), its speed the end's from the drawn one
//             (+0xbc); a cooldown (+0x94) counted down. A player held (State_CarriedByObject 0x15fa20) touching
//             (-8, -4, 8, 20) jumps off with jump (in the air, its draw group back, animation 15 at half speed, the
//             jump sound, 2 px a frame by left or right or half the rope's x speed, the rope's y speed less 3.5,
//             the cooldown 30), else is kept (+0x148 by its id) for the late update. A player in the air (+0x50 0)
//             touching (-10, -8, 10, 24) with its hitbox's width, while no cooldown runs, is held: its draw group
//             kept (+0xa8 by its id) and the zone's low one, carried, no input, animation 0x21, still, at the end
//             below by its hitbox's top, the grab sound; an idle rope starts to slide
//   0x27b590  The spin's hold: as the grab's held players with the box (-32, -32, 32, 32), the player turned with
//             the rope (+0x30 the angle +0x28 = swing >> 6) round the end by its hitbox's top, animation 0x3e
//   0x27b440  LateUpdate: each player kept is put at the end (the angle a step on while it is found) below by its
//             hitbox's top, held, and its camera (+0x130) follows at once (the Camera's LateUpdate 0x1c1e40)
//   0x27c490  Update: the state (the runner 0x1ad8f0); off screen with its start off screen too its Debris goes
//             (ResetEntity), it goes back to its start and Create runs again
//   0x27b070  Draw: the segments rotated (frame (swing >> 10) & 0x1f, rotation (swing >> 6) & 0xf), the first at
//             its position, each next 16 px on; the handle at the end unless a player spins on it; the anchor
//   StageLoad 0x27bee0 ("<zone folder>/SwingRope.bin", the debug list) and Serialize 0x27bd50 (catchFire +0x130
//   VAR_BOOL, limit +0x134 VAR_INT32) are the engine's.
// Left out: the editor (0x27b220, 0x27b390), the debug list's spawn and draw (0x27afc0, 0x27b010) and the state
// names the states store into the debug slot 0x142e8c1d0.
#pragma once

#include <cstdint>

#include "player_state_air.hpp"

namespace s3k_zip_rope {

using s3k_player::StateSlot;
using s3k_player::state_set;

constexpr std::uint64_t kStateInit = 0x27c070, kStateIdle = 0x27c000, kStateSlide = 0x27c240, kStateSpin = 0x27c410,
                        kStateLetGo = 0x27c130, kStateRest = 0x27c1c0, kStateFalling = 0x27bfa0;
// The player's states.
constexpr std::uint64_t kPlayerCarried = 0x15fa20, kPlayerAir = 0x1e63a0, kPlayerGround = 0x1ea160,
                        kGravityTrue = 0x1e31e0, kGravityNull = 0x1e31d0;

struct ZipEntity {
    std::int32_t x = 0, y = 0;                             // +0x8, +0xc
    std::int32_t vel_x = 0, vel_y = 0;                     // +0x18, +0x1c
    std::int32_t update_range_x = 0, update_range_y = 0;   // +0x20, +0x24
    std::int32_t angle = 0;                                // +0x28
    std::int32_t rotation = 0;                             // +0x30
    std::uint8_t active = 0;                               // +0x54
    std::uint8_t draw_group = 0;                           // +0x57
    std::uint8_t draw_fx = 0;                              // +0x5b
    std::uint8_t visible = 0;                              // +0x5d
    StateSlot state;                                       // +0x60
    std::uint8_t segments = 0;                             // +0x90
    std::int32_t cooldown = 0;                             // +0x94
    std::int32_t slide_timer = 0;                          // +0x98
    std::int32_t swing = 0;                                // +0x9c
    std::int32_t step = 0;                                 // +0xa0
    std::int32_t phase = 0;                                // +0xa4
    std::int32_t draw_groups[4] = {};                      // +0xa8
    std::int32_t drawn_x = 0, drawn_y = 0;                 // +0xbc, +0xc0
    std::int32_t end_x = 0, end_y = 0;                     // +0xc4, +0xc8
    std::int32_t segment_frame = 0;                        // +0xd8 (the segment animator's frame)
    std::int32_t catch_fire = 0;                           // +0x130
    std::int32_t limit = 0;                                // +0x134
    std::uint8_t rest_amp = 0;                             // +0x138
    std::uint8_t held = 0;                                 // +0x139
    std::int32_t debris_slot = 0;                          // +0x13c
    std::int32_t start_x = 0, start_y = 0;                 // +0x140, +0x144
    std::int32_t kept[4] = {};                             // +0x148
};

struct ZipPlayer {
    std::int32_t x = 0, y = 0;            // +0x8, +0xc
    std::int32_t vel_x = 0, vel_y = 0;    // +0x18, +0x1c
    std::int32_t rotation = 0;            // +0x30
    std::int32_t ground_vel = 0;          // +0x34
    std::int32_t on_ground = 0;           // +0x50
    std::uint8_t draw_group = 0;          // +0x57
    StateSlot state;                      // +0xf0
    StateSlot next_air;                   // +0x100
    StateSlot next_ground;                // +0x110
    StateSlot gravity;                    // +0x120
    std::uint16_t anim_speed = 0;         // +0x148 (the animator +0x138's speed)
    std::uint16_t ani_frames = 0;         // +0x190
    std::uint16_t player_id = 0;          // +0x196
    std::int32_t left = 0;                // +0x2b0
    std::int32_t right = 0;               // +0x2b4
    std::int32_t jump_press = 0;          // +0x2b8
    std::int32_t field_2c0 = 0;           // +0x2c0
    std::int32_t field_2c4 = 0;           // +0x2c4
};

struct ZipContext {
    bool in_editor = false;         // SceneInfo +0x2c != 0
    std::uint8_t draw_group = 0;    // Zone static +0x25e
    std::uint16_t ani_frames = 0;   // static +0x4
    std::uint16_t sfx_jump = 0;     // Player static +0x124c
    std::uint16_t sfx_grab = 0;     // Player static +0x1262
};

/** A hitbox as the engine's GetHitbox returns it. */
struct Box {
    std::int16_t left = 0, top = 0, right = 0, bottom = 0;
};

/** The rope's animators: the segment, the handle, the anchor, the editor's. */
enum Which : int { SEGMENT = 0, HANDLE = 1, ANCHOR = 2, EDITOR = 3 };

namespace detail {
inline std::int32_t add(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)+static_cast<std::uint32_t>(b));
}
inline std::int32_t sub(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)-static_cast<std::uint32_t>(b));
}
inline std::int32_t shl(std::int32_t v, int n) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(v)<<n);
}
inline std::int32_t mul(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)*static_cast<std::uint32_t>(b));
}
/** A segment's offset along @p angle: x by -Sin512 << 11, y by Cos512 << 11. */
template <class Engine>
inline void along(std::int32_t& x, std::int32_t& y, std::int32_t angle, Engine& engine) {
    x = add(x, shl(sub(0, engine.sin512(angle)), 11));
    y = add(y, shl(engine.cos512(angle), 11));
}
/** The player's hitbox 0 (GetHitbox on its animator), else the static default one. */
template <class Engine>
inline Box player_hitbox(ZipPlayer& p, Engine& engine) {
    const Box* h = engine.player_hitbox(p);
    return h ? *h : engine.default_hitbox();
}
}  // namespace detail

/**
 * 0x27af10: Create. Engine: set_animation(e, which, frames, anim, forced, frame).
 */
template <class Engine>
inline void create(ZipEntity& e, const ZipContext& c, Engine& engine) {
    e.visible = 1;
    e.draw_group = c.draw_group;
    e.active = 4;
    e.update_range_x = 0x800000;
    e.update_range_y = 0x800000;
    if (c.in_editor) {
        engine.set_animation(e, EDITOR, c.ani_frames, 0, false, 0);
        return;
    }
    e.segments = 3;
    e.start_x = e.x;
    e.start_y = e.y;
    e.phase = 0;
    e.debris_slot = 0;
    e.slide_timer = 0;
    state_set(e.state, kStateInit, 0);
}

/** 0x27bdb0: the end of the rope into end_x, end_y (the drawn position and the angle kept). */
template <class Engine>
inline void compute_end(ZipEntity& e, Engine& engine) {
    const std::int32_t drawn_x = e.drawn_x, drawn_y = e.drawn_y, angle = e.angle;
    e.draw_fx = 2;
    e.drawn_x = e.x;
    e.drawn_y = e.y;
    std::int32_t s = e.swing;
    for (int i = 0; i<e.segments; ++i) {
        e.angle = (s>>6)&0x1ff;
        detail::along(e.drawn_x, e.drawn_y, e.angle, engine);
        s = detail::add(s, e.step);
    }
    e.draw_fx = 0;
    detail::along(e.drawn_x, e.drawn_y, e.angle, engine);
    e.end_x = e.drawn_x;
    e.end_y = e.drawn_y;
    e.angle = angle;
    e.drawn_x = drawn_x;
    e.drawn_y = drawn_y;
}

/** The release of a held player (the grab's and the spin's): jump with jump pressed. */
template <class Engine>
inline void release(ZipEntity& e, ZipPlayer& p, const ZipContext& c, Engine& engine) {
    p.field_2c4 = 1;
    state_set(p.state, kPlayerAir, 0);
    state_set(p.next_air, kPlayerAir, 0);
    state_set(p.next_ground, kPlayerGround, 0);
    state_set(p.gravity, kGravityTrue, 0);
    p.draw_group = static_cast<std::uint8_t>(e.draw_groups[p.player_id&3]);
    engine.set_player_animation(p, p.ani_frames, 0xf);
    p.anim_speed = static_cast<std::uint16_t>(p.anim_speed>>1);
    engine.play_sfx(c.sfx_jump);
    if (p.left==1) p.vel_x = -0x20000;
    else if (p.right==1) p.vel_x = 0x20000;
    else p.vel_x = e.vel_x>>1;
    p.on_ground = 0;
    p.vel_y = detail::sub(e.vel_y, 0x38000);
    p.field_2c0 = 0;
    e.cooldown = 30;
}

/** The start of both handlers: the rope at its end, its speed the end's against the drawn one, the cooldown. */
inline void at_end(ZipEntity& e) {
    e.held = 0;
    e.x = e.end_x;
    e.y = e.end_y;
    e.vel_x = detail::sub(e.end_x, e.drawn_x);
    e.vel_y = detail::sub(e.end_y, e.drawn_y);
}

/**
 * 0x27b900: the grab. Engine: for_each_player(f) (the active players), touch(p, e, box) (Player_CheckCollisionTouch
 * 0x1dff50 against the entity at its position), touch_box(e, box, p, player_box) (CheckObjectCollisionTouchBox),
 * player_hitbox(p) (GetHitbox 0 of its animator, may be null), default_hitbox(), set_player_animation(p, frames,
 * anim) (not forced, frame 0; it writes the speed), play_sfx(sfx) (no loop, priority 0xff).
 */
template <class Engine>
inline void grab(ZipEntity& e, const ZipContext& c, Engine& engine) {
    const std::int32_t x = e.x, y = e.y;
    at_end(e);
    if (e.cooldown>0) --e.cooldown;
    const std::int32_t end_x = e.end_x, end_y = e.end_y;
    engine.for_each_player([&](ZipPlayer& p) {
        const unsigned id = p.player_id;
        e.kept[id&3] = 0;
        if (p.state.callback==kPlayerCarried) {
            if (engine.touch(p, e, Box{-8, -4, 8, 20})!=1) return;
            if (p.jump_press==1) release(e, p, c, engine);
            else e.kept[id&3] = 1;
            return;
        }
        if (e.cooldown!=0||p.on_ground!=0) return;
        const Box h = detail::player_hitbox(p, engine);
        if (engine.touch_box(e, Box{-10, -8, 10, 24}, p, Box{h.left, 0, h.right, 0})!=1) return;
        e.draw_groups[id&3] = p.draw_group;
        p.draw_group = c.draw_group;
        state_set(p.state, kPlayerCarried, 0);
        state_set(p.next_air, 0, 0);
        state_set(p.next_ground, 0, 0);
        state_set(p.gravity, kGravityNull, 0);
        engine.set_player_animation(p, p.ani_frames, 0x21);
        p.vel_x = 0;
        p.vel_y = 0;
        p.ground_vel = 0;
        p.x = end_x;
        p.y = detail::sub(end_y, detail::shl(h.top, 16));
        engine.play_sfx(c.sfx_grab);
        if (e.state.callback==kStateIdle) state_set(e.state, kStateSlide, 0);
        e.held = static_cast<std::uint8_t>(e.held|(1u<<(id&31)));
    });
    e.x = x;
    e.y = y;
}

/** 0x27b590: the spin's hold. Engine as grab. */
template <class Engine>
inline void spin_hold(ZipEntity& e, const ZipContext& c, Engine& engine) {
    const std::int32_t x = e.x, y = e.y;
    at_end(e);
    e.angle = e.swing>>6;
    if (e.cooldown>0) --e.cooldown;
    engine.for_each_player([&](ZipPlayer& p) {
        if (p.state.callback!=kPlayerCarried) return;
        if (engine.touch(p, e, Box{-32, -32, 32, 32})!=1) return;
        if (p.jump_press==1) {
            release(e, p, c, engine);
            return;
        }
        p.rotation = e.angle;
        const Box h = detail::player_hitbox(p, engine);
        const std::int32_t r = detail::shl(h.top, 7);
        p.x = detail::add(detail::mul(r, engine.sin512(e.angle)), e.x);
        p.y = detail::sub(e.y, detail::mul(r, engine.cos512(e.angle)));
        engine.set_player_animation(p, p.ani_frames, 0x3e);
        e.held = static_cast<std::uint8_t>(e.held|(1u<<(p.player_id&31)));
    });
    e.x = x;
    e.y = y;
}

/** 0x27c070: State_Init. */
template <class Engine>
inline void state_init(ZipEntity& e, const ZipContext& c, Engine& engine) {
    engine.set_animation(e, SEGMENT, c.ani_frames, 0, true, 0);
    engine.set_animation(e, HANDLE, c.ani_frames, 1, true, 0);
    engine.set_animation(e, ANCHOR, c.ani_frames, 2, true, 0);
    state_set(e.state, kStateIdle, 0);
}

/** 0x27c000: State_Idle. */
template <class Engine>
inline void state_idle(ZipEntity& e, const ZipContext& c, Engine& engine) {
    e.active = 2;
    e.phase = (e.phase+4)&0x1ff;
    e.swing = detail::mul(engine.sin512(e.phase), 3);
    e.step = e.swing>>3;
    compute_end(e, engine);
    grab(e, c, engine);
}

/**
 * 0x27c240: State_Slide. Engine also: create_debris(x, y) (CreateEntity of the Debris class with data 3; its slot),
 * set_player_state as state_set.
 */
template <class Engine>
inline void state_slide(ZipEntity& e, const ZipContext& c, Engine& engine) {
    e.x = detail::add(e.x, 0x80000);
    e.y = detail::add(e.y, 0x20000);
    e.swing = detail::add(e.swing, 0x20);
    std::int32_t v = e.swing;
    if (v>0x800) {
        e.swing = 0x800;
        v = 0x800;
    }
    e.slide_timer = detail::add(e.slide_timer, 1);
    e.step = v>>3;
    if (e.slide_timer==e.limit) {
        if (e.catch_fire==1) {
            state_set(e.state, kStateFalling, 0);
            e.vel_x = 0x80000;
            e.vel_y = 0x20000;
            engine.for_each_player([&](ZipPlayer& p) {
                if (!(e.held&static_cast<std::uint8_t>(1u<<(p.player_id&31)))) return;
                state_set(p.state, kPlayerAir, 0);
                p.ground_vel = 0x40000;
                p.x = detail::add(p.x, 0x80000);
                p.y = detail::add(p.y, 0x20000);
                p.vel_x = 0x40000;
                p.vel_y = 0x10000;
            });
            e.debris_slot = engine.create_debris(e.x, e.y);
        } else {
            state_set(e.state, kStateSpin, 0);
        }
    }
    compute_end(e, engine);
    if (e.state.callback!=kStateFalling) grab(e, c, engine);
}

/** 0x27c410: State_Spin. */
template <class Engine>
inline void state_spin(ZipEntity& e, const ZipContext& c, Engine& engine) {
    e.step = detail::add(e.step, -16);
    if (e.step<=0) e.step = 0;
    e.swing = detail::sub(e.swing, 0x1c6)&0x7fff;
    if (e.held==0) state_set(e.state, kStateLetGo, 0);
    compute_end(e, engine);
    spin_hold(e, c, engine);
}

/** 0x27c130: State_LetGo. */
template <class Engine>
inline void state_let_go(ZipEntity& e, const ZipContext& c, Engine& engine) {
    e.step = detail::add(e.step, -16);
    if (e.step<=0) e.step = 0;
    e.swing = detail::sub(e.swing, 0x1c6)&0x7fff;
    if (e.swing<0x400) {
        e.swing = 0;
        e.phase = 0;
        e.rest_amp = 0x10;
        state_set(e.state, kStateRest, 0);
    }
    compute_end(e, engine);
    grab(e, c, engine);
}

/** 0x27c1c0: State_Rest. */
template <class Engine>
inline void state_rest(ZipEntity& e, const ZipContext& c, Engine& engine) {
    e.phase = (e.phase-4)&0x1ff;
    const std::int32_t s = detail::mul(e.rest_amp, engine.sin512(e.phase));
    e.swing = s;
    if (s==0&&e.rest_amp>3) --e.rest_amp;
    e.step = s>>3;
    compute_end(e, engine);
    grab(e, c, engine);
}

/** 0x27bfa0: State_Falling. Engine: move_debris(slot, x, y) (GetEntity of the slot, its position). */
template <class Engine>
inline void state_falling(ZipEntity& e, Engine& engine) {
    e.x = detail::add(e.x, e.vel_x);
    e.y = detail::add(e.y, e.vel_y);
    e.vel_y = detail::add(e.vel_y, 0x3800);
    engine.move_debris(e.debris_slot, e.x, detail::add(e.y, -0x40000));
}

/**
 * 0x27c490: Update. Engine also: run_state(e, callback) (any other callback), on_screen(e) (CheckOnScreen of the
 * entity with its range), pos_on_screen(x, y, range_x, range_y) (CheckPosOnScreen), reset_debris(slot)
 * (ResetEntity of the slot's entity to no class).
 */
template <class Engine>
inline void update(ZipEntity& e, const ZipContext& c, Engine& engine) {
    if (e.state.timer!=0) --e.state.timer;
    switch (e.state.callback) {
    case kStateInit: state_init(e, c, engine); break;
    case kStateIdle: state_idle(e, c, engine); break;
    case kStateSlide: state_slide(e, c, engine); break;
    case kStateSpin: state_spin(e, c, engine); break;
    case kStateLetGo: state_let_go(e, c, engine); break;
    case kStateRest: state_rest(e, c, engine); break;
    case kStateFalling: state_falling(e, engine); break;
    case 0: break;
    default: engine.run_state(e, e.state.callback); break;
    }
    if (engine.on_screen(e)) return;
    if (engine.pos_on_screen(e.start_x, e.start_y, e.update_range_x, e.update_range_y)) return;
    if (e.debris_slot!=0) engine.reset_debris(e.debris_slot);
    e.x = e.start_x;
    e.y = e.start_y;
    create(e, c, engine);
}

/**
 * 0x27b440: LateUpdate. Engine also: has_camera(p) (+0x130 set), camera_late_update(p) (the Camera's LateUpdate on
 * the player's camera).
 */
template <class Engine>
inline void late_update(ZipEntity& e, Engine& engine) {
    engine.for_each_player([&](ZipPlayer& p) {
        const unsigned id = p.player_id;
        if (e.kept[id&3]==0) return;
        e.angle = detail::add(e.angle, e.step);
        compute_end(e, engine);
        e.angle = detail::sub(e.angle, e.step);
        p.x = e.end_x;
        const Box h = detail::player_hitbox(p, engine);
        p.y = detail::sub(e.end_y, detail::shl(h.top, 16));
        e.held = static_cast<std::uint8_t>(e.held|(1u<<(id&31)));
        if (engine.has_camera(p)) engine.camera_late_update(p);
        e.kept[id&3] = 0;
    });
}

/**
 * 0x27b070: Draw. Engine: draw(e, which, at_drawn) (DrawSprite of the animator, at drawn_x, drawn_y or at the
 * entity; the segment animator's frame is segment_frame).
 */
template <class Engine>
inline void draw(ZipEntity& e, Engine& engine) {
    std::int32_t s = e.swing;
    e.segment_frame = (s>>10)&0x1f;
    e.rotation = (s>>6)&0xf;
    e.draw_fx = 2;
    engine.draw(e, SEGMENT, false);
    e.drawn_x = e.x;
    e.drawn_y = e.y;
    for (int i = 0; i<e.segments; ++i) {
        e.angle = (s>>6)&0x1ff;
        detail::along(e.drawn_x, e.drawn_y, e.angle, engine);
        s = detail::add(s, e.step);
        e.segment_frame = (s>>10)&0x1f;
        e.rotation = (s>>6)&0xf;
        engine.draw(e, SEGMENT, true);
    }
    e.draw_fx = 0;
    detail::along(e.drawn_x, e.drawn_y, e.angle, engine);
    if (!(e.state.callback==kStateSpin&&e.held!=0)) engine.draw(e, HANDLE, true);
    engine.draw(e, ANCHOR, false);
}

}  // namespace s3k_zip_rope
