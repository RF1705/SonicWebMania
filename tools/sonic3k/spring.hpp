// Sonic 3 & Knuckles (Sonic Origins): the Spring object: springs pointing up or down, sideways or diagonally, that
// launch the players touching their face, with the spring sound.
//
// Portable core reconstructed from the behaviour of SonicOrigins.exe (entity 0xb8 bytes, static 0x143db5bd0: +0 the
// class id, +4 the sprites, +6 the sound; Update 0x1f7e60, Create 0x1f7e40, Draw 0x1f7e00 draws the animator +0x88):
//   0x1f7e70  Create: drawn flipped; outside the editor the type (+0x70) modulo 6, or the data's low byte with its
//             second byte the flip flag (+0x74); animation = type, its speed 0; active in bounds, visible, 96 px
//             range, the draw group by planeFilter (+0x78); by type / 2 the direction (the flip flag), the speed
//             (velOverride +0xb4 in its high word if positive, else 10 or 16 px a frame by type bit 0; diagonal 7.25
//             or 11.25), its sign by the direction, the hitbox (+0xa8) and the state; active normally with a
//             ScreenWrap object (0x1b1110)
//   0x1f98d0  Update: the sound timer (+0x84) runs down, the state runs, the animator runs and stops on its last
//             frame
//   0x1f8fd0  State_Vertical: up (direction 0) every active player on its plane (+0x78, when set), with the
//             spring's +0x4c set: the box check (0x1dfe20) on the hitbox one px higher, or the platform check
//             (0x1dfab0) for passThrough (+0xb0) and the platform types 0xfe and 0xff (0xff: only a player rising
//             faster than 5 px a frame), else a player on the ground, not rising, touching (0x1dff50) the 8 px over
//             its face; on the top the player is launched: its previous animation kept (+0x194: 5, 9, 11 or 13,
//             else 5), the carried states (0x1ec590, 0x1ec680) become 0x1ec590, others the air state with the
//             twirl (+0x7c: 0x10 super or 0x1c / 0x38 by direction) or the spring animation (0x11) unless the
//             gravity is turned (scene +0x4c34ac), a roll lifted by its jump offset (+0x214); off the ground, its
//             y speed the spring's, its tile mode (+0x48) the scene's +0x4c34a8, upright (+0x30 0x100, 0 in tile
//             mode 1); the spring animates (speed 0x80, frame 1), sounds once in 8 frames and swaps the plane
//             (+0x80); down (direction 1) the same from below (the box's bottom; on the ground the 8 px under its
//             face), without the animations, and with the gravity turned (scene +0x4c34ac 2) as up, mirrored
//   0x1f8b50  State_Horizontal: a player on the ground, standing still, touching the 8 px before its face, or
//             (a flag the loop keeps for the players after one that touched) the box check on that side, on the
//             ground if onGround (+0x50): launched with its x speed (the ground speed by the collision mode), the
//             ground or air state unless rolling or carried, a walk or run animation kept else 5, the control
//             locked for 16 frames, facing the spring's way
//   0x1f8790  State_Diagonal: a player touching its hitbox, not rising slower than it runs (unless on the ground),
//             is launched with both speeds (an eighth faster with a shield of 5 or more), in the air state (the
//             spring animations for the upward ones), facing its way, a roll lifted (or lowered with the gravity
//             turned) by its jump offset
// Left out: the S3K_BS_GachaSetup scene's part of State_Vertical (its static 0x143db1e40 is null outside it), the
// debug names the states store (0x142e8c1d0), the ScreenWrap position wrap (0x1b1230), the DebugMode entry
// (StageLoad 0x1f86a0), the editor.
#pragma once

#include <cstdint>

#include "player_state_air.hpp"

namespace s3k_spring {

using s3k_player::StateSlot;
using s3k_player::state_set;

constexpr std::uint64_t kStateVertical = 0x1f8fd0, kStateHorizontal = 0x1f8b50, kStateDiagonal = 0x1f8790;
constexpr std::uint64_t kStateAir = 0x1e63a0, kStateGround = 0x1ea160, kStateRoll = 0x1eba50;
constexpr std::uint64_t kStateCarried = 0x1ec590, kStateCarried2 = 0x1ec680;

struct Hitbox {
    std::int16_t left = 0, top = 0, right = 0, bottom = 0;
};

struct SpringEntity {
    std::int32_t x = 0, y = 0;                             // +0x8, +0xc
    std::int32_t vel_x = 0, vel_y = 0;                     // +0x18, +0x1c
    std::int32_t update_range_x = 0, update_range_y = 0;   // +0x20, +0x24
    std::int32_t interaction = 0;                          // +0x4c
    std::int32_t on_ground = 0;                            // +0x50 (onGround: launch only players on the ground)
    std::uint8_t active = 0;                               // +0x54
    std::uint8_t direction = 0;                            // +0x56
    std::uint8_t draw_group = 0;                           // +0x57
    std::uint8_t draw_fx = 0;                              // +0x5b
    std::uint8_t visible = 0;                              // +0x5d
    StateSlot state;                                       // +0x60
    std::int32_t type = 0;                                 // +0x70
    std::int32_t flip_flag = 0;                            // +0x74
    std::uint8_t plane_filter = 0;                         // +0x78
    std::int32_t twirl = 0;                                // +0x7c
    std::uint8_t swap = 0;                                 // +0x80
    std::int32_t timer = 0;                                // +0x84 (the sound's)
    std::int32_t frame_id = 0;                             // +0x90 (the animator +0x88's)
    std::uint16_t anim_speed = 0;                          // +0x98
    std::uint16_t anim_timer = 0;                          // +0x9a
    std::uint16_t frame_count = 0;                         // +0x9e
    std::int16_t hitbox_left = 0, hitbox_top = 0;          // +0xa8, +0xaa
    std::int16_t hitbox_right = 0, hitbox_bottom = 0;      // +0xac, +0xae
    std::int32_t pass_through = 0;                         // +0xb0
    std::int16_t vel_override = 0;                         // +0xb4
};

struct SpringPlayer {
    std::int32_t x = 0, y = 0;            // +0x8, +0xc
    std::int32_t vel_x = 0, vel_y = 0;    // +0x18, +0x1c
    std::int32_t rotation = 0;            // +0x30
    std::int32_t ground_vel = 0;          // +0x34
    std::int32_t tile_mode = 0;           // +0x48
    std::int32_t on_ground = 0;           // +0x50
    std::uint8_t direction = 0;           // +0x56
    std::uint8_t collision_plane = 0;     // +0x59
    std::uint8_t collision_mode = 0;      // +0x5a
    std::int8_t shield = 0;               // +0xe8
    StateSlot state;                      // +0xf0
    std::uint16_t animation = 0;          // +0x144
    std::uint16_t ani_frames = 0;         // +0x190
    std::uint16_t prev_animation = 0;     // +0x194
    std::int32_t field_1d4 = 0, field_1d8 = 0;  // +0x1d4, +0x1d8
    std::int32_t jump_offset = 0;         // +0x214
    std::int32_t control_lock = 0;        // +0x2a4
    std::int32_t field_2c0 = 0;           // +0x2c0
    std::int32_t super = 0;               // +0x36c
};

struct SpringContext {
    bool in_editor = false;         // SceneInfo +0x2c == 1
    std::uint8_t draw_group_low = 0, draw_group_high = 0;  // Zone static +0x25e, +0x25f
    std::uint8_t floor_mode = 0;    // scene +0x4c34ac (2: gravity turned)
    std::int32_t tile_mode = 0;     // scene +0x4c34a8
    std::uint16_t sfx_spring = 0;   // static +0x6
    bool screen_wrap = false;       // 0x1b1110
};

namespace detail {
inline std::int32_t add32(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)+static_cast<std::uint32_t>(b));
}
inline std::int32_t neg32(std::int32_t a) { return static_cast<std::int32_t>(0u-static_cast<std::uint32_t>(a)); }
inline std::int32_t abs32(std::int32_t a) { return a<0 ? neg32(a) : a; }
/** The high word of a 16.16 value replaced. */
inline std::int32_t with_high(std::int32_t v, std::int16_t high) {
    return static_cast<std::int32_t>((static_cast<std::uint32_t>(v)&0xffffu)|(static_cast<std::uint32_t>(static_cast<std::uint16_t>(high)) << 16));
}
inline bool carried(const SpringPlayer& p) {
    return p.state.callback==kStateCarried||p.state.callback==kStateCarried2;
}
/** The animation the launch keeps (+0x194): 5, 9, 11 or 13, else 5. */
inline std::uint16_t kept_animation(std::uint16_t a) {
    if ((static_cast<std::uint16_t>(a-5)&0xfff9)==0&&a!=7) return a;
    return a==0xd ? a : 5;
}
/** The spring's part of a launch: the tile mode, upright, the spring animating, the sound, the plane swap. */
template <class Engine>
inline void finish(SpringEntity& e, SpringPlayer& p, const SpringContext& c, Engine& engine) {
    p.tile_mode = c.tile_mode;
    e.anim_speed = 0x80;
    e.anim_timer = 0;
    e.frame_id = 1;
    p.rotation = c.tile_mode==1 ? 0 : 0x100;
    if (e.timer==0) {
        engine.play_sfx(c.sfx_spring);
        e.timer = 8;
    }
    if (e.swap!=0) p.collision_plane = static_cast<std::uint8_t>(e.swap-1);
}
/** The twirl or spring animation of a vertical or diagonal launch (forced, frame 0). */
template <class Engine>
inline void launch_animation(const SpringEntity& e, SpringPlayer& p, Engine& engine) {
    std::uint16_t anim;
    if (e.twirl!=0) anim = p.super!=0 ? 0x10 : (p.direction==0 ? 0x1c : 0x38);
    else anim = 0x11;
    engine.set_player_animation(p, p.ani_frames, anim);
}
}  // namespace detail

/** 0x1f7e70: Create. Engine: set_animation(frames, anim) (the animator +0x88, forced, frame 0). */
template <class Engine>
inline void create(SpringEntity& e, std::uint64_t data, std::uint16_t frames, const SpringContext& c, Engine& engine) {
    using namespace detail;
    e.draw_fx = 1;
    if (c.in_editor) return;
    e.type %= 6;
    std::uint32_t anim = static_cast<std::uint32_t>(e.type);
    if (data!=0) {
        e.flip_flag = static_cast<std::uint8_t>(static_cast<std::uint32_t>(data) >> 8);
        e.type = static_cast<std::uint8_t>(data);
        anim = static_cast<std::uint8_t>(data);
    }
    engine.set_animation(frames, static_cast<std::uint16_t>(anim));
    e.anim_speed = 0;
    e.active = 4;
    e.update_range_x = 0x600000;
    e.update_range_y = 0x600000;
    e.visible = 1;
    e.draw_group = (e.plane_filter!=0&&((e.plane_filter-1)&2)) ? c.draw_group_high : c.draw_group_low;
    const std::int32_t t = e.type;
    switch (t >> 1) {
        case 0:
            e.direction = static_cast<std::uint8_t>(e.flip_flag);
            if (e.vel_override>0) e.vel_y = with_high(e.vel_y, e.vel_override);
            else e.vel_y = (t&1) ? 0x100000 : 0xa0000;
            if (e.direction==0) e.vel_y = neg32(e.vel_y);
            e.hitbox_left = -16, e.hitbox_top = -8, e.hitbox_right = 16, e.hitbox_bottom = 8;
            state_set(e.state, kStateVertical, 0);
            break;
        case 1:
            e.direction = static_cast<std::uint8_t>(e.flip_flag);
            if (e.vel_override>0) e.vel_x = with_high(e.vel_x, e.vel_override);
            else e.vel_x = (t&1) ? 0x100000 : 0xa0000;
            if (e.direction!=0) e.vel_x = neg32(e.vel_x);
            e.hitbox_left = -8, e.hitbox_top = -16, e.hitbox_right = 8, e.hitbox_bottom = 16;
            state_set(e.state, kStateHorizontal, 0);
            break;
        case 2:
            e.direction = static_cast<std::uint8_t>(e.flip_flag);
            if (e.vel_override>0) {
                e.vel_x = with_high(e.vel_x, e.vel_override);
                e.vel_y = with_high(e.vel_y, e.vel_override);
            } else if (t&1) {
                e.vel_x = e.vel_y = 0xb4000;
            } else {
                e.vel_x = e.vel_y = 0x74000;
            }
            if (e.direction<2) e.vel_y = neg32(e.vel_y);
            if (e.direction&1) e.vel_x = neg32(e.vel_x);
            e.hitbox_left = -12, e.hitbox_top = -12, e.hitbox_right = 12, e.hitbox_bottom = 12;
            state_set(e.state, kStateDiagonal, 0);
            break;
        default: break;
    }
    if (c.screen_wrap) e.active = 2;
}

/** Whether the player is on the spring's plane (planeFilter) and the spring takes players (+0x4c). */
inline bool reaches(const SpringEntity& e, const SpringPlayer& p) {
    if (e.plane_filter!=0&&p.collision_plane!=((e.plane_filter-1)&1)) return false;
    return e.interaction!=0;
}

/**
 * 0x1f8fd0: State_Vertical. Engine: for_each_player(f) (the active players), check_box(p, hitbox) (0x1dfe20: the
 * side), check_platform(p, hitbox) (0x1dfab0: 0 or 1), check_touch(p, hitbox) (0x1dff50: 0 or 1),
 * set_player_animation(p, frames, anim) (forced, frame 0), play_sfx.
 */
template <class Engine>
inline void state_vertical(SpringEntity& e, const SpringContext& c, Engine& engine) {
    using namespace detail;
    Hitbox box{e.hitbox_left, static_cast<std::int16_t>(e.hitbox_top-1), e.hitbox_right, e.hitbox_bottom};
    const bool reversed = c.floor_mode==2;
    if (e.direction==0||reversed) {
        const bool up = e.direction==0;
        engine.for_each_player([&](SpringPlayer& p) {
            if (!reaches(e, p)) return;
            bool platform;
            if (e.type==0xff) {
                platform = up ? p.vel_y< -0x50000 : p.vel_y>0x50000;
                if (!platform) platform = e.pass_through!=0;
            } else {
                platform = e.type==0xfe||e.pass_through!=0;
            }
            const int want = up ? 1 : 4;
            int r = platform ? (engine.check_platform(p, box) ? want : 0) : engine.check_box(p, box);
            if (r==0) {
                if (p.on_ground==0) return;
                if (up ? p.vel_y<0 : p.vel_y>0) return;
                Hitbox face = up ? Hitbox{e.hitbox_left, static_cast<std::int16_t>(e.hitbox_top-8), e.hitbox_right, e.hitbox_top}
                                 : Hitbox{e.hitbox_left, e.hitbox_bottom, e.hitbox_right, static_cast<std::int16_t>(e.hitbox_bottom+8)};
                r = engine.check_touch(p, face) ? want : 0;
            }
            if (r!=want) return;
            p.prev_animation = kept_animation(p.animation);
            std::uint64_t next;
            if (carried(p)) {
                next = kStateCarried;
            } else {
                if (p.animation==0xf) p.y = up ? add32(p.y, neg32(p.jump_offset)) : add32(p.y, p.jump_offset);
                if (!up||c.floor_mode==0) launch_animation(e, p, engine);
                next = kStateAir;
            }
            state_set(p.state, next, 0);
            p.field_2c0 = 0;
            p.on_ground = 0;
            p.vel_y = e.vel_y;
            finish(e, p, c, engine);
        });
    } else {
        engine.for_each_player([&](SpringPlayer& p) {
            if (!reaches(e, p)) return;
            bool hit = false;
            if (p.on_ground!=0) {
                Hitbox face{e.hitbox_left, e.hitbox_bottom, e.hitbox_right, static_cast<std::int16_t>(e.hitbox_bottom+8)};
                hit = engine.check_touch(p, face);
            }
            if (!hit&&engine.check_box(p, box)!=4) return;
            if (p.animation==0xf&&c.floor_mode==2) p.y = add32(p.y, p.jump_offset);
            state_set(p.state, carried(p) ? kStateCarried : kStateAir, 0);
            p.field_2c0 = 0;
            p.on_ground = 0;
            p.vel_y = e.vel_y;
            finish(e, p, c, engine);
        });
    }
}

/** 0x1f8b50: State_Horizontal. Engine as for state_vertical. */
template <class Engine>
inline void state_horizontal(SpringEntity& e, const SpringContext& c, Engine& engine) {
    using namespace detail;
    const bool left = e.direction!=0;
    bool touched = false;  // kept across the players, as the original's register
    engine.for_each_player([&](SpringPlayer& p) {
        if (!reaches(e, p)) return;
        bool hit = false;
        if (p.on_ground!=0&&p.vel_x==0) {
            Hitbox face = left ? Hitbox{static_cast<std::int16_t>(e.hitbox_left-8), e.hitbox_top, e.hitbox_left, e.hitbox_bottom}
                               : Hitbox{e.hitbox_right, e.hitbox_top, static_cast<std::int16_t>(e.hitbox_right+8), e.hitbox_bottom};
            if (engine.check_touch(p, face)) {
                touched = true;
                hit = true;
            }
        }
        if (!hit&&!touched) {
            Hitbox box{e.hitbox_left, e.hitbox_top, e.hitbox_right, e.hitbox_bottom};
            if (engine.check_box(p, box)!=(left ? 2 : 3)) return;
        }
        if (e.on_ground!=0&&p.on_ground!=1) return;
        p.vel_x = e.vel_x;
        p.ground_vel = p.collision_mode==2 ? neg32(e.vel_x) : e.vel_x;
        if (p.state.callback!=kStateRoll&&!carried(p))
            state_set(p.state, p.on_ground==1 ? kStateGround : kStateAir, 0);
        if ((static_cast<std::uint16_t>(p.animation-9)&0xfff9)!=0) p.animation = 5;
        p.control_lock = 0x10;
        p.field_1d4 = 0;
        p.field_1d8 = 0;
        p.direction = left ? 1 : 0;
        p.tile_mode = c.tile_mode;
        e.anim_speed = 0x80;
        e.anim_timer = 0;
        e.frame_id = 1;
        p.rotation = c.tile_mode==1 ? 0 : 0x100;
        if (e.timer==0) {
            engine.play_sfx(c.sfx_spring);
            e.timer = 8;
        }
        if (e.swap!=0) p.collision_plane = static_cast<std::uint8_t>(e.swap-1);
    });
}

/** 0x1f8790: State_Diagonal. Engine as for state_vertical. */
template <class Engine>
inline void state_diagonal(SpringEntity& e, const SpringContext& c, Engine& engine) {
    using namespace detail;
    engine.for_each_player([&](SpringPlayer& p) {
        if (!reaches(e, p)) return;
        Hitbox box{e.hitbox_left, e.hitbox_top, e.hitbox_right, e.hitbox_bottom};
        if (!engine.check_touch(p, box)) return;
        if (p.animation==0xf) {
            if (c.floor_mode==0) {
                if (e.vel_y<0) p.y = add32(p.y, neg32(p.jump_offset));
            } else if (c.floor_mode==2) {
                if (e.vel_y>0) p.y = add32(p.y, p.jump_offset);
            }
        }
        if (p.on_ground!=1&&p.vel_y<0&&abs32(p.vel_x)<=neg32(p.vel_y)) return;
        if (carried(p)) {
            state_set(p.state, kStateCarried, 0);
        } else {
            state_set(p.state, kStateAir, 0);
            if ((static_cast<std::uint16_t>(p.animation-9)&0xfff9)!=0) p.animation = 5;
        }
        if (e.direction<2&&!carried(p)) {
            p.prev_animation = kept_animation(p.animation);
            launch_animation(e, p, engine);
        }
        p.field_2c0 = 0;
        p.direction = e.direction&1;
        p.on_ground = 0;
        p.vel_x = e.vel_x;
        p.vel_y = e.vel_y;
        p.tile_mode = c.tile_mode;
        if (p.shield>=5) p.vel_x = add32(p.vel_x, p.vel_x/8);
        e.anim_speed = 0x80;
        e.anim_timer = 0;
        e.frame_id = 1;
        p.rotation = c.tile_mode==1 ? 0 : 0x100;
        if (e.timer==0) {
            engine.play_sfx(c.sfx_spring);
            e.timer = 8;
        }
        if (e.swap!=0) p.collision_plane = static_cast<std::uint8_t>(e.swap-1);
    });
}

/** 0x1f98d0: Update. Engine: process_animation(e) (the animator +0x88; the core reads its frame and count after),
 * and the states'. */
template <class Engine>
inline void update(SpringEntity& e, const SpringContext& c, Engine& engine) {
    if (e.timer>0) --e.timer;
    if (e.state.callback!=0) {
        if (e.state.timer!=0) --e.state.timer;
        if (e.state.callback==kStateVertical) state_vertical(e, c, engine);
        else if (e.state.callback==kStateHorizontal) state_horizontal(e, c, engine);
        else if (e.state.callback==kStateDiagonal) state_diagonal(e, c, engine);
    }
    engine.process_animation(e);
    if (e.frame_id==static_cast<std::int32_t>(e.frame_count)-1) e.anim_speed = 0;
}

}  // namespace s3k_spring
