// Sonic 3 & Knuckles (Sonic Origins): the Ring object: the rings placed in a stage, still or moving, collected by
// the players, with their sparkles, drawn to a lightning shield, and the player's ring count and extra lives.
//
// Portable core reconstructed from the behaviour of SonicOrigins.exe (registered at 0x14003501a with its name at
// 0x140abcd4c, entity 0xe8 bytes, static 0x143db59b8 of 0x14 bytes; its Update and Draw run the state slots +0x60
// and +0x70 through 0x108c90 and 0x119bd0):
//   0x1ee0d0  Create (0x1ee080 reads SceneInfo's entity): visible, its draw group by planeFilter, a big ring (type
//             1) flipped and worth 5; with data (a lost ring) active 2 and animation 0; else its type's animation,
//             active in bounds, the amplitude >> 10, and by moveType its range, state and draw (see create)
//   0x1effb0  State_Normal, 0x1efc00 State_Linear (4), 0x1ef8e0 State_Circular (5), 0x1f0120 State_Track (6),
//             0x1efff0 State_Path (7): the drawn position, then the collection, then the Zone's ring frame
//   0x1ef020  the collection (Ring_Collect): each active player touching the ring (0x1dff50 with the static's
//             hitbox +4) on its plane takes its rings (a sidekick gives them to player 1), the ring sparkles (one
//             sparkle, or with ring style 3 four or eight scattered) and goes (or, in a mission with the reborn
//             flag, waits to come back); a lightning shield within 80 px draws it in (State_Attracted)
//   0x1ef7d0  State_Attracted: towards the player while its shield is the lightning one; else it is lost
//   0x1f0090  State_Sparkle, 0x1ee3d0 Draw_Sparkle; 0x1ee350 Draw_Normal, 0x1ee390 Draw_Oscillating (at the
//             drawn position); the ring's direction is its frame > 8
//   0x1e2e20  Player_GiveRings: the count kept to 0..999, an extra life at each 100 (0x1e2d90, the 1-up jingle
//             0x1d50a0 track 11, lives up to 99 outside the modes 1 and 2), the ring sound panned left and right
//             in turn; in competition (mode 3) the player's +0xe9 becomes 4
//   0x1ef660  StageLoad (the sprites by ring style, the hitbox -8..8, the sound, the DebugMode entry; with the
//             scene's +0x4c33f0 bit 11 every ring goes) and 0x1ef570 Serialize are the engine's.
// Left out: the lost rings' State_Lost 0x1efcc0 (its bounce 0x1f01d0) and Player_LoseRings 0x1eea60/0x1ee8c0 (a
// later step), State_MissionWaitReborn 0x1eff20, the stats call (API +0x608, absent here), the debug names the
// states store (0x142e8c1d0).
#pragma once

#include <cstdint>

#include "player_state_air.hpp"

namespace s3k_ring {

using s3k_player::StateSlot;
using s3k_player::state_set;

constexpr std::uint64_t kStateNormal = 0x1effb0, kStateLinear = 0x1efc00, kStateCircular = 0x1ef8e0,
                        kStateTrack = 0x1f0120, kStatePath = 0x1efff0, kStateAttracted = 0x1ef7d0,
                        kStateLost = 0x1efcc0, kStateSparkle = 0x1f0090, kStateMissionWait = 0x1eff20,
                        kDrawNormal = 0x1ee350, kDrawOscillating = 0x1ee390, kDrawSparkle = 0x1ee3d0;

struct RingEntity {
    std::int32_t x = 0, y = 0;                       // +0x8, +0xc
    std::int32_t vel_x = 0, vel_y = 0;               // +0x18, +0x1c
    std::int32_t update_range_x = 0, update_range_y = 0;   // +0x20, +0x24
    std::int32_t angle = 0;                          // +0x28
    std::int32_t alpha = 0;                          // +0x2c
    std::uint16_t group = 0;                         // +0x3c
    std::uint16_t class_id = 0;                      // +0x3e
    std::uint8_t active = 0;                         // +0x54
    std::uint8_t direction = 0;                      // +0x56
    std::uint8_t draw_group = 0;                     // +0x57
    std::uint8_t draw_fx = 0;                        // +0x5b
    std::uint8_t ink_effect = 0;                     // +0x5c
    std::uint8_t visible = 0;                        // +0x5d
    StateSlot state;                                 // +0x60
    StateSlot draw;                                  // +0x70
    std::int32_t type = 0;                           // +0x80
    std::int32_t plane_filter = 0;                   // +0x84
    std::int32_t ring_amount = 0;                    // +0x88
    std::int32_t timer = 0;                          // +0x8c
    std::int32_t max_frame = 0;                      // +0x90
    std::uint64_t stored_player = 0;                 // +0x98 (the attracting player's entity)
    std::int32_t move_type = 0;                      // +0xa0
    std::int32_t amplitude_x = 0, amplitude_y = 0;   // +0xa4, +0xa8
    std::int32_t speed = 0;                          // +0xac
    std::int32_t draw_x = 0, draw_y = 0;             // +0xb0, +0xb4
    std::int32_t frame_id = 0;                       // +0xc0 (the animator at +0xb8)
    std::int16_t animation_id = 0;                   // +0xc4
    std::int16_t anim_speed = 0;                     // +0xc8
    std::int16_t frame_count = 0;                    // +0xce
    std::int32_t reborn_timer = 0;                   // +0xd8
    std::int32_t origin_x = 0, origin_y = 0;         // +0xdc, +0xe0
};

struct RingPlayer {
    std::int32_t x = 0, y = 0;            // +0x8, +0xc
    std::uint8_t collision_plane = 0;     // +0x59
    std::int32_t rings = 0;               // +0xd0
    std::int32_t lives = 0;               // +0xd4
    std::int32_t ring_extra_life = 0;     // +0xdc
    std::int8_t shield = 0;               // +0xe8
    std::uint8_t e9 = 0;                  // +0xe9
    std::int32_t sidekick = 0;            // +0x20c
};

/** The statics and scene values the ring reads and writes. */
struct RingContext {
    std::int32_t ring_frame = 0;          // Zone static +0x148
    std::int32_t zone_timer = 0;          // Zone static +0x14c
    std::uint8_t zone_25e = 0, zone_25f = 0;   // Zone static +0x25e, +0x25f
    std::int32_t ring_style = 4;          // scene +0x4c3404 (3: Mania's rings and sparkles)
    std::int32_t mission_mode = 0;        // scene +0x4c3510 (4: a mission)
    std::int32_t mission_flags = 0;       // scene +0x4c3538 (bit 1: rings come back)
    std::int32_t gift_flag = 0;           // scene +0x4c3528 (an extra life only through the stats call)
    std::int32_t game_mode = 0;           // scene +0
    std::uint8_t scene_seconds = 0, scene_minutes = 0;   // SceneInfo +0x45, +0x46
    std::int32_t pan_left = 0;            // Ring static +0xc: the next ring sound to the left
};

namespace detail {
inline std::int32_t add32(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)+static_cast<std::uint32_t>(b));
}
inline std::int32_t sub32(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)-static_cast<std::uint32_t>(b));
}
inline std::int32_t mul32(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)*static_cast<std::uint32_t>(b));
}
inline std::int32_t shl32(std::int32_t a, int n) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a) << n);
}
inline std::int32_t abs32(std::int32_t a) { return a<0 ? sub32(0, a) : a; }
}  // namespace detail

/** 0x1ee0d0, Create. @p lost: Create was given data (a lost ring). The engine's set_animation(ring, animation,
 * frame) sets the animator (forced) and its fields here. */
template <class Engine>
inline void create(RingEntity& self, bool lost, const RingContext& c, Engine& engine) {
    using namespace detail;
    self.visible = 1;
    const bool high = self.plane_filter>0&&(sub32(self.plane_filter, 1)&2);
    self.draw_group = static_cast<std::uint8_t>((high ? c.zone_25f : c.zone_25e)+1);
    if (self.type==1) {
        self.draw_fx |= 1;
        self.ring_amount = 5;
    }
    if (lost) {
        self.active = 2;
        engine.set_animation(self, 0, 0);
        return;
    }
    engine.set_animation(self, static_cast<std::uint16_t>(self.type), 0);
    self.active = 4;
    self.amplitude_x >>= 10;
    self.amplitude_y >>= 10;
    std::uint64_t state = kStateNormal, draw = kDrawOscillating;
    switch (self.move_type) {
    case 4:
        self.update_range_x = add32(shl32(abs32(self.amplitude_x), 10), 0x400000);
        self.update_range_y = add32(shl32(abs32(self.amplitude_y), 10), 0x400000);
        state = kStateLinear;
        break;
    case 5:
        self.update_range_x = add32(shl32(abs32(self.amplitude_x), 10), 0x400000);
        self.update_range_y = add32(shl32(abs32(self.amplitude_y), 10), 0x400000);
        state = kStateCircular;
        break;
    case 6:
        self.update_range_x = add32(shl32(abs32(self.amplitude_x), 9), 0x400000);
        self.update_range_y = add32(shl32(abs32(self.amplitude_y), 9), 0x400000);
        state = kStateTrack;
        break;
    default:
        self.update_range_x = 0x400000;
        self.update_range_y = 0x400000;
        if (self.move_type==7) {
            self.active = 0;
            state = kStatePath;
        } else {
            self.origin_x = self.x;
            self.origin_y = self.y;
            draw = kDrawNormal;
        }
        break;
    }
    state_set(self.state, state);
    state_set(self.draw, draw);
}

/** 0x1e2d90: an extra life (through the stats call with the gift flag; none in the modes 1 and 2). */
template <class Engine>
inline void give_life(RingPlayer* p, const RingContext& c, Engine& engine) {
    if (c.gift_flag!=0) {
        engine.jingle_extra_life();
        return;
    }
    if (p->sidekick==1) p = &engine.player1();
    if (static_cast<std::uint32_t>(c.game_mode-1)<=1) return;
    if (p->lives<99) ++p->lives;
    engine.jingle_extra_life();
}

/** 0x1e2e20, Player_GiveRings. */
template <class Engine>
inline void give_rings(RingPlayer* p, std::int32_t amount, bool play_sound, RingContext& c, Engine& engine) {
    using namespace detail;
    if (p->sidekick==1) p = &engine.player1();
    p->rings = add32(p->rings, amount);
    if (p->rings>999) p->rings = 999;
    else if (p->rings<0) p->rings = 0;
    if (p->rings>=p->ring_extra_life) {
        give_life(p, c, engine);
        p->ring_extra_life = add32(p->ring_extra_life, 100);
        if (p->ring_extra_life>300) p->ring_extra_life = 1000;
    }
    if (play_sound) {
        engine.ring_sound(c.pan_left!=0 ? -1.0f : 1.0f);
        c.pan_left = c.pan_left!=0 ? 0 : 1;
    }
    if (c.game_mode==3) p->e9 = 4;
}

/** The sparkles the collection leaves (with ring style 3 four, or eight for a big ring, scattered). */
template <class Engine>
inline void sparkle(const RingEntity& self, const RingContext& c, Engine& engine) {
    if (c.ring_style==3) {
        const int count = self.type==1 ? 8 : 4;
        const std::int32_t r = self.type==1 ? 0x100000 : 0x80000;
        for (int i = 0; i<count; ++i) {
            const std::int32_t dy = engine.rand(-r, r);
            const std::int32_t dx = engine.rand(-r, r);
            RingEntity& s = engine.create_ring(detail::add32(self.x, dx), detail::add32(self.y, dy));
            state_set(s.state, kStateSparkle);
            state_set(s.draw, kDrawSparkle);
            s.active = 2;
            s.visible = 0;
            s.draw_group = self.draw_group==1 ? 1 : c.zone_25f;
            engine.set_animation(s, static_cast<std::uint16_t>(i%3+2), 0);
            std::int32_t frames = static_cast<std::uint16_t>(s.frame_count);
            if (s.animation_id==2) {
                s.alpha = 0xe0;
                frames >>= 1;
            }
            s.max_frame = frames-1;
            s.anim_speed = static_cast<std::int16_t>(engine.rand(6, 8));
            s.timer = 2*i;
        }
    } else {
        RingEntity& s = engine.create_ring(self.x, self.y);
        state_set(s.state, kStateSparkle);
        state_set(s.draw, kDrawSparkle);
        s.active = 2;
        s.visible = 0;
        s.draw_group = self.draw_group==1 ? 1 : c.zone_25f;
        engine.set_animation(s, 2, 0);
        s.timer = 0;
        s.max_frame = static_cast<std::uint16_t>(s.frame_count)-1;
    }
}

/** 0x1ef020, the collection. The engine's for_each_player(f) calls f(RingPlayer&) for each active Player and
 * stops when it returns true (BreakForeachLoop); touch(player, ring) is 0x1dff50 with the static's hitbox,
 * circle(ring, player) the engine circle check of 80 px and 1 px; reset(ring) ResetEntity. Returns false once the
 * ring is gone. */
template <class Engine>
inline bool collect(RingEntity& self, RingContext& c, Engine& engine) {
    using namespace detail;
    const std::int32_t saved_x = self.x, saved_y = self.y;
    if (self.draw_x!=0) {
        self.x = self.draw_x;
        self.y = self.draw_y;
    }
    bool done = false, gone = false;
    engine.for_each_player([&](RingPlayer& found) {
        RingPlayer* p = &found;
        if (engine.touch(*p, self)==1) {
            if (self.plane_filter>0&&(sub32(self.plane_filter, 1)&1)!=p->collision_plane) return false;
            if (p->sidekick!=0) p = &engine.player1();
            if (self.type==1) {
                const std::int32_t hundreds = self.ring_amount/100*100;
                p->ring_extra_life = add32(p->ring_extra_life, hundreds);
                p->ring_extra_life = add32(p->ring_extra_life, hundreds);
                give_rings(p, self.ring_amount, true, c, engine);
            } else {
                give_rings(p, 1, true, c, engine);
            }
            sparkle(self, c, engine);
            done = true;
            if (c.mission_mode==4&&(c.mission_flags&2)&&self.move_type==0) {
                self.reborn_timer = c.scene_minutes*60+c.scene_seconds;
                self.x = self.origin_x;
                self.y = self.origin_y;
                state_set(self.state, kStateMissionWait);
                state_set(self.draw, 0);
            } else {
                engine.reset(self);
                self.group = 0x8000;
                gone = true;
            }
            return true;
        }
        if (self.state.callback!=kStateAttracted&&p->shield%5==4&&engine.circle(self, *p)) {
            self.draw_x = 0;
            state_set(self.state, kStateAttracted);
            state_set(self.draw, kDrawNormal);
            self.active = 2;
            self.stored_player = engine.player_id(*p);
            done = true;
            return true;
        }
        return false;
    });
    if (!done) {
        self.x = saved_x;
        self.y = saved_y;
    }
    return !gone;
}

/** The end of every placed ring's state: the collection, then (if it stays) the Zone's ring frame. */
template <class Engine>
inline void collect_and_frame(RingEntity& self, RingContext& c, Engine& engine) {
    collect(self, c, engine);
    self.frame_id = c.ring_frame;
}

// 0x1effb0, State_Normal.
template <class Engine>
inline void state_normal(RingEntity& self, RingContext& c, Engine& engine) {
    collect_and_frame(self, c, engine);
}

// 0x1efc00, State_Linear: Sin1024(timer * speed) times the amplitude, both ways.
template <class Engine>
inline void state_linear(RingEntity& self, RingContext& c, Engine& engine) {
    using namespace detail;
    self.draw_x = add32(mul32(engine.sin1024(mul32(c.zone_timer, self.speed)), self.amplitude_x), self.x);
    self.draw_y = add32(mul32(engine.sin1024(mul32(c.zone_timer, self.speed)), self.amplitude_y), self.y);
    collect_and_frame(self, c, engine);
}

// 0x1ef8e0, State_Circular: Cos1024 and Sin1024 of timer * speed + angle * 4.
template <class Engine>
inline void state_circular(RingEntity& self, RingContext& c, Engine& engine) {
    using namespace detail;
    const std::int32_t a = add32(mul32(c.zone_timer, self.speed), shl32(self.angle, 2));
    self.draw_x = add32(mul32(engine.cos1024(a), self.amplitude_x), self.x);
    const std::int32_t b = add32(mul32(c.zone_timer, self.speed), shl32(self.angle, 2));
    self.draw_y = add32(mul32(engine.sin1024(b), self.amplitude_y), self.y);
    collect_and_frame(self, c, engine);
}

// 0x1f0120, State_Track: back and forth along the amplitude, by the timer's bits and the direction.
template <class Engine>
inline void state_track(RingEntity& self, RingContext& c, Engine& engine) {
    using namespace detail;
    const std::int32_t t = shl32(c.zone_timer, 7);
    const std::int32_t low = t&0xffff;
    const std::uint8_t phase = static_cast<std::uint8_t>((t >> 16)&1);
    const std::int32_t px = mul32(low, self.amplitude_x) >> 6, py = mul32(low, self.amplitude_y) >> 6;
    const std::int32_t ax = shl32(self.amplitude_x, 15), ay = shl32(self.amplitude_y, 15);
    std::int32_t dx, dy;
    if (phase==self.direction) {
        dy = sub32(py, ay);
        dx = sub32(px, ax);
    } else {
        dy = sub32(ay, py);
        dx = sub32(ax, px);
    }
    self.draw_x = add32(dx, self.x);
    self.draw_y = add32(self.y, dy);
    collect_and_frame(self, c, engine);
}

// 0x1efff0, State_Path: moved by its speed, stopping at the target entity (slot +0xac).
template <class Engine>
inline void state_path(RingEntity& self, RingContext& c, Engine& engine) {
    using namespace detail;
    self.draw_x = add32(self.draw_x, self.vel_x);
    self.draw_y = add32(self.draw_y, self.vel_y);
    std::int32_t tx = 0, ty = 0;
    engine.entity_position(static_cast<std::uint16_t>(self.speed), tx, ty);
    if (self.vel_x>0 ? self.draw_x>tx : self.draw_x<tx) self.draw_x = tx;
    if (self.vel_y>0 ? self.draw_y>ty : self.draw_y<ty) self.draw_y = ty;
    collect_and_frame(self, c, engine);
}

// 0x1ef7d0, State_Attracted: the stored player's lightning shield pulls it (0xc000 towards, 0x3000 when already
// moving towards it); without the shield it is lost.
template <class Engine>
inline void state_attracted(RingEntity& self, RingContext& c, Engine& engine) {
    using namespace detail;
    RingPlayer& p = engine.player_of(self.stored_player);
    if (p.shield%5!=4) {
        state_set(self.state, kStateLost);
        self.alpha = 0x100;
        self.anim_speed = 0x80;
        self.ink_effect = 2;
    } else {
        if (self.x>p.x) self.vel_x = add32(self.vel_x, self.vel_x>0 ? -0xc000 : -0x3000);
        else self.vel_x = add32(self.vel_x, self.vel_x<0 ? 0xc000 : 0x3000);
        if (self.y>p.y) self.vel_y = add32(self.vel_y, self.vel_y>0 ? -0xc000 : -0x3000);
        else self.vel_y = add32(self.vel_y, self.vel_y<0 ? 0xc000 : 0x3000);
        self.x = add32(self.x, self.vel_x);
        self.y = add32(self.y, self.vel_y);
    }
    collect_and_frame(self, c, engine);
}

// 0x1f0090, State_Sparkle: hidden while its timer runs, then animated until its last frame, then gone.
template <class Engine>
inline void state_sparkle(RingEntity& self, Engine& engine) {
    using namespace detail;
    self.x = add32(self.x, self.vel_x);
    self.y = add32(self.y, self.vel_y);
    if (self.timer>0) {
        self.visible = 0;
        --self.timer;
        return;
    }
    self.visible = 1;
    engine.process_animation(self);
    if (self.frame_id>=self.max_frame) engine.reset(self);
}

/** 0x1ee350 / 0x1ee390: the direction the draws set (the frame past 8 flipped). */
inline void draw_direction(RingEntity& self) { self.direction = self.frame_id>8 ? 1 : 0; }

}  // namespace s3k_ring
