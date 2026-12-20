#pragma once
// Sonic 3 & Knuckles (Origins) Camera object, reconstructed from the behaviour of SonicOrigins.exe:
// Create 0x1c1c80, LateUpdate 0x1c1e40, StaticUpdate 0x1c2720, StageLoad 0x1c20c0 (registered with no
// Update and no Draw), the screen placement 0x1c1820 and its zone-bounds variant 0x1c1b30, the moving
// bounds 0x1c2770 (horizontal) and 0x1c29b0 (vertical), ShakeScreen 0x1c1f30, SetTargetEntity 0x1c2000
// and the states State_Center 0x1c2170, State_FollowX 0x1c21d0, State_FollowXY 0x1c2280,
// State_FollowY 0x1c2560 and State_MapView 0x1c2630 (their debug names). The object descends from
// Sonic Mania's Camera, with its own layout and the S3K follow speeds.
//
// Positions and the camera's own bounds (+0xf4..+0x100) are in pixels on the screen side and in
// 16.16 fixed point on the entity side, as in the original.
//
// Engine requirements (template parameter):
//   void run_state(CameraEntity&, std::uint64_t callback);           // a state of the slot +0x60
//   void add_camera(CameraEntity&, std::int32_t x, std::int32_t y);    // API +0xe8 (&center, x, y, false)
//   std::int32_t screen_count();                                       // API +0xf0 (12): the screens in use
//   void reset_entity_slot(std::uint16_t slot, std::uint16_t class_id, std::int32_t data);   // API +0x68
#include <cstdint>
#include "player_state_air.hpp"

namespace s3k_camera {

using s3k_player::StateSlot;
using s3k_player::state_set;

constexpr std::uint64_t kStateCenter = 0x1c2170;   // State_Center
constexpr std::uint64_t kStateFollowX = 0x1c21d0;  // State_FollowX
constexpr std::uint64_t kStateFollowXY = 0x1c2280; // State_FollowXY
constexpr std::uint64_t kStateFollowY = 0x1c2560;  // State_FollowY
constexpr std::uint64_t kStateMapView = 0x1c2630;  // State_MapView
constexpr std::uint16_t kCameraSlot = 0x3c;        // the first camera's entity slot (one per screen)

inline std::int32_t add32(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)+static_cast<std::uint32_t>(b));
}
inline std::int32_t sub32(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)-static_cast<std::uint32_t>(b));
}
inline std::int32_t neg32(std::int32_t a) {return sub32(0, a);}
// The integer part of a 16.16 position (the high word, signed).
inline std::int32_t pixel(std::int32_t v) {return static_cast<std::int16_t>(static_cast<std::uint32_t>(v)>>16);}
// The position with its integer part replaced (the high word written alone).
inline std::int32_t with_pixel(std::int32_t v, std::int32_t px) {
    return static_cast<std::int32_t>((static_cast<std::uint32_t>(v)&0xffffu)|(static_cast<std::uint32_t>(px)<<16));
}

/** The entity a camera follows (+0x70), usually a player. */
struct CameraTarget {
    std::int32_t x = 0, y = 0;         // +0x8, +0xc
    std::int32_t vx = 0, vy = 0;       // +0x18, +0x1c
    std::uint16_t class_id = 0;        // +0x3e
};

struct CameraEntity {
    std::int32_t x = 0, y = 0;         // +0x8, +0xc
    std::int32_t vx = 0, vy = 0;       // +0x18, +0x1c (the last update's movement)
    std::uint8_t active = 0;           // +0x54
    StateSlot state;                   // +0x60
    CameraTarget* target = nullptr;    // +0x70
    std::int32_t screen = 0;           // +0x78
    std::int32_t center_x = 0;         // +0x7c (the engine's camera point, in pixels)
    std::int32_t center_y = 0;         // +0x80
    std::int32_t target_move_x = 0;    // +0x84 (added to the target while following)
    std::int32_t target_move_y = 0;    // +0x88
    std::int32_t last_x = 0, last_y = 0;   // +0x8c, +0x90
    std::int32_t shake_x = 0, shake_y = 0; // +0x94, +0x98 (pixels, the sign flips every update)
    std::int32_t shake_period_x = 0, shake_period_y = 0;   // +0x9c, +0xa0
    std::int32_t shake_timer_x = 0, shake_timer_y = 0;     // +0xa4, +0xa8
    std::int32_t look_x = 0, look_y = 0;   // +0xac, +0xb0 (pixels added to the screen position)
    std::int32_t offset_x = 0;         // +0xb4 (the dead zone left and right)
    std::int32_t offset_y = 0;         // +0xb8 (above and below; eases back to 0)
    std::int32_t offset_y_hold = 0;    // +0xbc (nonzero: offset_y stays)
    std::int32_t center_offset_y = 0;  // +0xc0 (the target's height on the screen, pixels)
    std::int32_t adjust_y = 0;         // +0xc4 (subtracted from the target's y)
    std::int32_t bound_speed_h = 0;    // +0xe4 (how fast the left and right bounds move)
    std::int32_t bound_speed_v = 0;    // +0xe8 (the top and bottom bounds)
    std::int32_t bound_speed_h_reset = 0;  // +0xec
    std::int32_t bound_speed_v_reset = 0;  // +0xf0
    std::int32_t bound_l = 0, bound_r = 0, bound_t = 0, bound_b = 0;   // +0xf4..+0x100 (pixels)
    std::int32_t bound_b_step = 0;     // +0x104 (how fast the bottom bound rises)
};

/** One screen of ScreenInfo (0x142e70190, stride 0x96030): +0x96000 position, +0x96008 size,
 *  +0x96010 center, in pixels. */
struct CameraScreen {
    std::int32_t x = 0, y = 0, w = 0, h = 0, cx = 0, cy = 0;
};

/** The Zone static's camera part (0x143db5ce0): the zone's camera bounds (pixels) and the players'
 *  bounds the camera writes (16.16), per screen. */
struct CameraZone {
    std::int32_t timer = 0;            // +0x14c
    std::int32_t camera_l[4] = {}, camera_r[4] = {}, camera_t[4] = {}, camera_b[4] = {};   // +0x150..+0x18c
    std::int32_t player_l[4] = {}, player_r[4] = {}, player_t[4] = {}, player_b[4] = {};   // +0x190..+0x1cc
};

/** The Camera static (0x143db53c0). */
struct CameraStatic {
    std::uint16_t class_id = 0;        // +0
    std::int32_t max_x = 0, max_y = 0;          // +0x4, +0x8: the follow speed limits now
    std::int32_t default_x = 0, default_y = 0;  // +0xc, +0x10: their usual values
};

/** Controller 1's held directions and A (ControllerInfo 0x142e70198 + 0x90: +0, +0xc, +0x18, +0x24, +0x30). */
struct CameraInput {
    std::int32_t up = 0, down = 0, left = 0, right = 0, a = 0;
};

// The usual horizontal speed limit: 16px, 24px with scene +0x4c33f0 bit 5.
inline std::int32_t default_max_x(std::uint32_t scene_4c33f0) {
    return static_cast<std::int32_t>(((scene_4c33f0&0x20u)|0x40u)<<14);
}

// 0x1c1820: the screen follows the camera, kept inside the camera's own bounds. A bound the screen
// is moving away from gives way: moving left, the right bound is pushed out to a screen's width
// from the left one (and the other way round).
inline void update_screen(CameraEntity& c, CameraScreen& s) {
    s.x = add32(sub32(pixel(c.x), s.cx), c.look_x);
    s.y = add32(sub32(pixel(c.y), c.center_offset_y), c.look_y);
    if (sub32(c.last_x, c.x)>0) {
        if (s.x<c.bound_l) s.x = c.bound_l;
        const std::int32_t right = add32(s.w, c.bound_l);
        if (c.bound_r<right) c.bound_r = right;
        const std::int32_t limit = sub32(c.bound_r, s.w);
        if (s.x>limit) s.x = limit;
    } else {
        const std::int32_t limit = sub32(c.bound_r, s.w);
        if (s.x>limit) s.x = limit;
        if (c.bound_l>limit) c.bound_l = limit;
        if (s.x<c.bound_l) s.x = c.bound_l;
    }
    if (sub32(c.last_y, c.y)>0) {
        if (s.y<c.bound_t) s.y = c.bound_t;
        const std::int32_t bottom = add32(s.h, c.bound_t);
        if (c.bound_b<bottom) c.bound_b = bottom;
        const std::int32_t limit = sub32(c.bound_b, s.h);
        if (s.y>limit) s.y = limit;
    } else {
        const std::int32_t limit = sub32(c.bound_b, s.h);
        if (s.y>limit) s.y = limit;
        if (c.bound_t>limit) c.bound_t = limit;
        if (s.y<c.bound_t) s.y = c.bound_t;
    }
    s.x = add32(s.x, c.shake_x);
    s.y = add32(s.y, c.shake_y);
    c.center_x = add32(s.cx, s.x);
    c.center_y = add32(s.cy, s.y);
}

// 0x1c1b30: only the horizontal placement, inside the zone's camera bounds (called by other objects).
// The vertical position is left as it is, the shake still added.
inline void update_screen_zone(CameraEntity& c, CameraScreen& s, const CameraZone& z) {
    const int i = c.screen;
    s.x = add32(sub32(pixel(c.x), s.cx), c.look_x);
    if (s.x<z.camera_l[i]) s.x = z.camera_l[i];
    if (add32(s.x, s.w)>z.camera_r[i]) s.x = sub32(z.camera_r[i], s.w);
    s.x = add32(s.x, c.shake_x);
    s.y = add32(s.y, c.shake_y);
    c.center_x = add32(s.cx, s.x);
    c.center_y = add32(s.cy, s.y);
}

// The bounds speed grows by 1 every fourth update of the zone's timer.
inline bool bound_tick(const CameraZone& z) {return z.timer%4==0;}

// 0x1c2770: the left and right bounds move toward the zone's camera bounds: outward at once while the
// screen is past them, inward step by step (faster over time, plus the camera's own movement).
inline void handle_h_bounds(CameraEntity& c, const CameraScreen& s, CameraZone& z) {
    const int i = c.screen;
    std::int32_t l = c.bound_l;
    if (z.camera_l[i]>l) {
        l = s.x>z.camera_l[i] ? z.camera_l[i] : s.x;
        c.bound_l = l;
    }
    if (z.camera_l[i]<l) {
        if (s.x>l) {
            c.bound_speed_h = c.bound_speed_h_reset;
            c.bound_l = z.camera_l[i];
        } else {
            const std::int32_t speed = c.bound_speed_h;
            l = sub32(l, speed);
            c.bound_l = l;
            if (bound_tick(z)) c.bound_speed_h = add32(speed, 1);
            if (c.vx<0) {
                l = add32(l, c.vx>>16);
                c.bound_l = l<z.camera_l[i] ? z.camera_l[i] : l;
            }
        }
    }
    std::int32_t r = c.bound_r;
    if (z.camera_r[i]<r) {
        const std::int32_t edge = add32(s.x, s.w);
        r = edge<z.camera_r[i] ? z.camera_r[i] : edge;
        c.bound_r = r;
    }
    if (z.camera_r[i]>r) {
        if (add32(s.x, s.w)<r) {
            c.bound_speed_h = c.bound_speed_h_reset;
            c.bound_r = z.camera_r[i];
        } else {
            const std::int32_t speed = c.bound_speed_h;
            r = add32(speed, r);
            c.bound_r = r;
            if (bound_tick(z)) c.bound_speed_h = add32(speed, 1);
            if (c.vx>0) {
                r = add32(c.vx>>16, r);
                c.bound_r = r>z.camera_r[i] ? z.camera_r[i] : r;
            }
        }
    }
    z.player_l[i] = static_cast<std::int32_t>(static_cast<std::uint32_t>(c.bound_l)<<16);
    z.player_r[c.screen] = static_cast<std::int32_t>(static_cast<std::uint32_t>(c.bound_r)<<16);
}

// 0x1c29b0: the same for the top and bottom bounds, with two differences of the original: the top
// bound, when the zone's lies above it, follows the screen or steps by the speed without reaching the
// zone's; and moving up while the top bound comes down moves the bottom bound (not the top one).
inline void handle_v_bounds(CameraEntity& c, const CameraScreen& s, CameraZone& z) {
    const int i = c.screen;
    std::int32_t t = c.bound_t;
    if (z.camera_t[i]>t) {
        t = s.y>t ? s.y : add32(t, c.bound_speed_v);
        c.bound_t = t;
    }
    if (z.camera_t[i]<t) {
        if (s.y>t) {
            c.bound_speed_v = c.bound_speed_v_reset;
            c.bound_t = z.camera_t[i];
        } else {
            const std::int32_t speed = c.bound_speed_v;
            c.bound_t = sub32(t, speed);
            if (bound_tick(z)) c.bound_speed_v = add32(speed, 1);
            if (c.vy<0) {
                const std::int32_t b = add32(c.bound_b, c.vy>>16);
                c.bound_b = b<z.camera_b[i] ? z.camera_b[i] : b;
            }
        }
    }
    std::int32_t b = c.bound_b;
    if (z.camera_b[i]<b) {
        const std::int32_t edge = add32(s.y, s.h);
        if (edge<b) {
            b = edge;
        } else {
            b = sub32(b, c.bound_b_step);
            if (b<=z.camera_b[i]) b = z.camera_b[i];
        }
        c.bound_b = b;
    }
    if (z.camera_b[i]>b) {
        if (add32(s.y, s.h)<b) {
            c.bound_speed_v = c.bound_speed_v_reset;
            c.bound_b = z.camera_b[i];
        } else {
            const std::int32_t speed = c.bound_speed_v;
            b = add32(speed, b);
            c.bound_b = b;
            if (bound_tick(z)) c.bound_speed_v = add32(speed, 1);
            if (c.vy>0) {
                b = add32(c.vy>>16, b);
                c.bound_b = b>z.camera_b[i] ? z.camera_b[i] : b;
            }
        }
    }
    z.player_t[i] = static_cast<std::int32_t>(static_cast<std::uint32_t>(c.bound_t)<<16);
    z.player_b[c.screen] = static_cast<std::int32_t>(static_cast<std::uint32_t>(c.bound_b)<<16);
}

// 0x1c2170: State_Center: on the target, no look, offsets or dead zone, the target at the screen's center.
inline void state_center(CameraEntity& c, const CameraScreen& s) {
    if (!c.target) return;
    c.x = c.target->x;
    c.y = c.target->y;
    c.look_x = c.look_y = 0;
    c.offset_x = c.offset_y = 0;
    c.center_offset_y = s.cy;
}

// One axis of following: toward the target when it is outside the dead zone, at most max a frame.
// Returns whether the camera moved.
inline bool follow_axis(std::int32_t& pos, std::int32_t target, std::int32_t zone, std::int32_t max,
                        std::int32_t extra = 0) {
    if (sub32(target, extra)>add32(pos, zone)) {
        std::int32_t d = sub32(sub32(sub32(target, extra), pos), zone);
        if (d>max) d = max;
        pos = add32(d, pos);
        return true;
    }
    if (sub32(target, extra)<sub32(pos, zone)) {
        std::int32_t d = add32(sub32(sub32(zone, pos), extra), target);
        const std::int32_t low = neg32(max);
        if (d<low) d = low;
        pos = add32(d, pos);
        return true;
    }
    return false;
}

// 0x1c21d0: State_FollowX.
inline void state_follow_x(CameraEntity& c, const CameraScreen& s, CameraZone& z, const CameraStatic& st) {
    if (!c.target) return;
    handle_h_bounds(c, s, z);
    CameraTarget& t = *c.target;
    t.x = add32(t.x, c.target_move_x);
    follow_axis(c.x, t.x, c.offset_x, st.max_x);
    t.x = sub32(t.x, c.target_move_x);
}

// 0x1c2560: State_FollowY.
inline void state_follow_y(CameraEntity& c, const CameraScreen& s, CameraZone& z, const CameraStatic& st) {
    if (!c.target) return;
    handle_v_bounds(c, s, z);
    CameraTarget& t = *c.target;
    t.y = add32(t.y, c.target_move_y);
    follow_axis(c.y, t.y, c.offset_y, st.max_y, c.adjust_y);
    t.y = sub32(t.y, c.target_move_y);
}

// 80% of a screen half (pixels), the distance at which the follow speed catches up fully.
inline std::int32_t catch_up_span(std::int32_t half) {
    return static_cast<std::int32_t>(static_cast<std::int64_t>(static_cast<std::int32_t>(
                                         static_cast<std::uint32_t>(half)*80u))/100);
}
// The ratio of a distance to the span, in 16.16, at most 1.0 (the original's 32-bit division; a span
// of 0, a screen center below 2px, faults there).
inline std::int32_t catch_up_ratio(std::int32_t dist, std::int32_t span) {
    const std::int32_t r = span==0 ? 0 : static_cast<std::int32_t>(static_cast<std::int64_t>(dist)/span);
    return r>0x10000 ? 0x10000 : r;
}
// The speed limit raised by the target's excess speed times the ratio (whole pixels); within 1px of
// the target's speed it becomes that speed.
inline std::int32_t catch_up(std::int32_t max, std::int32_t target_v, std::int32_t ratio) {
    std::int32_t excess = sub32(target_v, max);
    if (excess<0) excess = 0;
    const std::int64_t extra = static_cast<std::int64_t>(excess>>16)*ratio;
    std::int32_t m = add32(max, static_cast<std::int32_t>(static_cast<std::uint32_t>(extra)&0xffff0000u));
    const std::int32_t diff = sub32(target_v, m);
    const std::int32_t gap = diff<0 ? sub32(m, target_v) : diff;
    if (gap<0x10000) m = target_v<0 ? neg32(target_v) : target_v;
    return m;
}

// 0x1c2280: State_FollowXY: both axes; while the speed limits are at their usual values, a target
// faster than them raises them in proportion to how far it is ahead (up to 80% of a screen half).
// A move clears the camera's fraction of a pixel on that axis.
inline void state_follow_xy(CameraEntity& c, const CameraScreen& s, CameraZone& z, const CameraStatic& st) {
    if (!c.target) return;
    handle_h_bounds(c, s, z);
    handle_v_bounds(c, s, z);
    CameraTarget& t = *c.target;
    std::int32_t max_x = st.max_x, max_y = st.max_y;
    if (st.max_x==st.default_x&&st.max_y==st.default_y) {
        std::int32_t dx = sub32(sub32(t.x, c.x), c.offset_x);
        if (dx<0) dx = add32(sub32(c.x, t.x), c.offset_x);
        std::int32_t dy = sub32(sub32(sub32(t.y, c.y), c.offset_y), c.adjust_y);
        if (dy<0) dy = add32(add32(sub32(c.y, t.y), c.offset_y), c.adjust_y);
        const std::int32_t rx = catch_up_ratio(dx, catch_up_span(s.cx));
        const std::int32_t ry = catch_up_ratio(dy, catch_up_span(s.cy));
        max_x = catch_up(st.max_x, t.vx, rx);
        max_y = catch_up(st.max_y, t.vy, ry);
    }
    t.x = add32(t.x, c.target_move_x);
    t.y = add32(t.y, c.target_move_y);
    if (follow_axis(c.x, t.x, c.offset_x, max_x)) c.x = with_pixel(0, pixel(c.x));
    if (follow_axis(c.y, t.y, c.offset_y, max_y, c.adjust_y)) c.y = with_pixel(0, pixel(c.y));
    t.x = sub32(t.x, c.target_move_x);
    t.y = sub32(t.y, c.target_move_y);
}

// 0x1c2630: State_MapView: controller 1 moves the camera 4px a frame (16px with A held), the screen
// center kept inside the zone's right and bottom camera bounds and the screen's center.
inline void state_map_view(CameraEntity& c, const CameraScreen& s, const CameraZone& z, const CameraInput& in) {
    const std::int32_t speed = in.a==1 ? 0x100000 : 0x40000;
    if (in.up==1) c.y = sub32(c.y, speed);
    else if (in.down==1) c.y = add32(c.y, speed);
    if (in.left==1) c.x = sub32(c.x, speed);
    else if (in.right==1) c.x = add32(c.x, speed);
    const int i = c.screen;
    if (pixel(c.x)<s.cx) {
        c.x = with_pixel(c.x, s.cx);
    } else if (pixel(c.x)>sub32(z.camera_r[i], s.cx)) {
        c.x = with_pixel(c.x, sub32(z.camera_r[i], s.cx));
    }
    if (pixel(c.y)<s.cy) {
        c.y = with_pixel(c.y, s.cy);
    } else if (pixel(c.y)>sub32(z.camera_b[i], s.cy)) {
        c.y = with_pixel(c.y, sub32(z.camera_b[i], s.cy));
    }
}

// The camera's part of ShakeScreen 0x1c1f30 (for the first camera on the screen): the shake starts
// at minus the amplitude, each axis with its period.
inline void shake(CameraEntity& c, std::int32_t x, std::int32_t y, std::int32_t period_x, std::int32_t period_y) {
    c.shake_x = neg32(x);
    c.shake_y = neg32(y);
    c.shake_period_x = c.shake_timer_x = period_x;
    c.shake_period_y = c.shake_timer_y = period_y;
}

// The camera's part of SetTargetEntity 0x1c2000 (for the first camera on the screen).
inline void set_target(CameraEntity& c, CameraTarget* target) {
    c.target = target;
    c.x = target->x;
    c.y = target->y;
}

// One axis of the shake: the sign flips every update; from the positive side the timer runs, and when
// it ends the amplitude drops by a pixel.
inline void shake_axis(std::int32_t& v, std::int32_t& timer, std::int32_t period) {
    const std::int32_t old = v;
    if (old==0) return;
    v = neg32(old);
    if (old>0) {
        timer = sub32(timer, 1);
        if (timer<=0) {
            timer = period;
            v = add32(neg32(old), 1);
        }
    }
}

// 0x1c1e40: LateUpdate: the state (the slot runner 0x1400ad8f0), the movement, the screen, the shake,
// and the vertical offset easing back by an eighth a frame unless held.
template <class Engine>
inline void late_update(CameraEntity& c, CameraScreen& s, Engine& e) {
    c.last_x = c.x;
    c.last_y = c.y;
    if (c.state.timer!=0) --c.state.timer;
    if (c.state.callback!=0) e.run_state(c, c.state.callback);
    c.vx = sub32(c.x, c.last_x);
    c.vy = sub32(c.y, c.last_y);
    update_screen(c, s);
    shake_axis(c.shake_x, c.shake_timer_x, c.shake_period_x);
    shake_axis(c.shake_y, c.shake_timer_y, c.shake_period_y);
    if (c.offset_y_hold==0) {
        const std::int32_t v = sub32(c.offset_y, c.offset_y>>3);
        c.offset_y = v<0 ? 0 : v;
    }
}

// 0x1c1c80: Create (data: the screen). Outside the editor: the dead zone 8px, the target 104px from
// the top, the engine's camera point for the screen (unless already active normally), the bounds
// speeds 3 and 2, and active normally. Unless scene +0x4c3410 is set: the bounds from the zone's
// camera bounds, the position from the target and State_FollowXY for a player (State_Center for
// anything else, State_MapView without a target). With scene +0x4c3410 set only the Camera static's
// speed limits change (8px and 4px).
template <class Engine>
inline void create(CameraEntity& c, std::int32_t data, const CameraScreen* screens, const CameraZone& z,
                   CameraStatic& st, bool in_editor, std::int32_t scene_4c3410, bool has_player_class,
                   std::uint16_t player_class, Engine& e) {
    if (in_editor) return;
    const bool was_normal = c.active==2;
    c.offset_x = 0x80000;
    c.center_offset_y = 0x68;
    if (!was_normal) {
        c.screen = data;
        const CameraScreen& s = screens[data];
        e.add_camera(c, static_cast<std::int32_t>(static_cast<std::uint32_t>(s.cx)<<16),
                     static_cast<std::int32_t>(static_cast<std::uint32_t>(s.cy)<<16));
    }
    c.bound_speed_h = 3;
    c.bound_speed_v = 2;
    c.bound_speed_h_reset = 3;
    c.bound_speed_v_reset = 2;
    c.bound_b_step = 2;
    c.active = 2;
    if (scene_4c3410!=0) {
        st.max_x = 0x80000;
        st.max_y = 0x40000;
        return;
    }
    const int i = c.screen;
    c.bound_l = z.camera_l[i];
    c.bound_r = z.camera_r[i];
    c.bound_t = z.camera_t[i];
    c.bound_b = z.camera_b[i];
    if (!c.target) {
        state_set(c.state, kStateMapView);
        return;
    }
    c.x = c.target->x;
    c.y = c.target->y;
    state_set(c.state, has_player_class&&c.target->class_id==player_class ? kStateFollowXY : kStateCenter);
}

// 0x1c20c0: StageLoad: a camera for every screen in use (slots 60 on, data its screen), and the
// speed limits: horizontally 16px (24px with scene +0x4c33f0 bit 5), vertically 24px.
template <class Engine>
inline void stage_load(CameraStatic& st, std::uint32_t scene_4c33f0, Engine& e) {
    for (std::int32_t i = 0; i<e.screen_count(); ++i)
        e.reset_entity_slot(static_cast<std::uint16_t>(kCameraSlot+i), st.class_id, i);
    const std::int32_t x = default_max_x(scene_4c33f0);
    st.max_x = x;
    st.default_x = x;
    st.max_y = 0x180000;
    st.default_y = 0x180000;
}

// 0x1c2720: StaticUpdate: lowered speed limits recover (0.25px a frame horizontally, 0.5px vertically).
inline void static_update(CameraStatic& st, std::uint32_t scene_4c33f0) {
    if (st.max_x<default_max_x(scene_4c33f0)) st.max_x = add32(st.max_x, 0x4000);
    if (st.max_y<0x180000) st.max_y = add32(st.max_y, 0x8000);
}

}  // namespace s3k_camera
