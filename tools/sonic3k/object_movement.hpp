#pragma once
// Sonic Origins engine (RSDK) ProcessObjectMovement, reconstructed from the behaviour of
// SonicOrigins.exe:
//   0x0dfcc0 ProcessObjectMovement (API +0x440): setup, then one of the passes below, then the
//            velocity from the ground speed (on the ground) or the ground speed from vx (in the air)
//   0x0de180 the path-grip pass (on the ground; the Find*Position sensors 0x0e1a10..0x0e20a0)
//   0x0e2c70 SetPathGripSensors (sensor positions around the path position by collision mode)
//   0x0ded90 the air pass for tile collision mode 1 (down) and 0x0df510 for the other modes (up),
//            both with the *Collision sensors 0x0e22e0..0x0e2900
// Engine globals written here: the collision entity 0x143363150, the outer hitbox 0x143363158, the
// inner hitbox 0x143363160, the air step shift 0x143363168, the collision tolerance 0x14336316c and
// the sensor offset 0x143363170. Read: the low and high tolerance 0x142856570 / 0x142856574 and
// the cosine and sine tables 0x143c77450 / 0x143c77050 (int32[256], 256 = 1.0).
#include <cstdint>

#include "collision_sensors.hpp"

namespace s3k_movement {

using s3k_collision::CollisionEntity;
using s3k_collision::CollisionSensor;
using s3k_collision::CollisionWorld;

struct Hitbox {
    std::int16_t left = 0, top = 0, right = 0, bottom = 0;
};

struct MovementEntity {
    std::int32_t x = 0, y = 0;             // +0x8, +0xc
    std::int32_t vx = 0, vy = 0;           // +0x18, +0x1c
    std::int32_t angle = 0;                // +0x28
    std::int32_t ground_vel = 0;           // +0x34
    std::int32_t tile_collisions = 0;      // +0x48 (0 none, 1 down, other: up)
    std::int32_t on_ground = 0;            // +0x50
    std::uint8_t collision_layers = 0;     // +0x58
    std::uint8_t collision_plane = 0;      // +0x59
    std::uint8_t collision_mode = 0;       // +0x5a (0 floor, 1 left wall, 2 roof, 3 right wall)
};

struct MovementWorld {
    CollisionWorld collision;              // layers, masks, info, minimum distance, angle tolerances
    const std::int32_t* cos256 = nullptr;  // 0x143c77450
    const std::int32_t* sin256 = nullptr;  // 0x143c77050
    std::int32_t low_tolerance = 0;        // 0x142856570
    std::int32_t high_tolerance = 0;       // 0x142856574
    // Engine state set by process_object_movement.
    Hitbox outer, inner;                   // 0x143363158, 0x143363160
    std::int32_t air_shift = 0;            // 0x143363168
    std::int32_t offset = 0;               // 0x143363170
    CollisionEntity view;                  // what the sensors see of the entity
};

namespace detail {

using s3k_collision::detail::abs32;
using s3k_collision::detail::fixed;
using s3k_collision::detail::wrap;

inline std::int32_t add(std::int32_t a, std::int64_t b) { return wrap(static_cast<std::int64_t>(a)+b); }
inline std::int32_t mul(std::int32_t a, std::int32_t b) { return wrap(static_cast<std::int64_t>(a)*b); }
inline std::int32_t neg(std::int32_t a) { return wrap(-static_cast<std::int64_t>(a)); }
inline void move(CollisionSensor& s, std::int32_t dx, std::int32_t dy) { s.x = add(s.x, dx); s.y = add(s.y, dy); }

struct PathSensors {
    CollisionSensor s[4];
    std::int32_t x = 0, y = 0;             // the path position (sensor 4)
};

// Leaving the path: airborne in the default mode, velocity from the ground speed along the angle,
// vy clamped to +-16px.
inline void fall_off(const MovementWorld& w, MovementEntity& e, std::uint8_t mode) {
    e.on_ground = 0;
    e.collision_mode = mode;
    e.vx = mul(w.cos256[e.angle], e.ground_vel)>>8;
    e.vy = mul(w.sin256[e.angle], e.ground_vel)>>8;
    if (e.vy<-0x100000) e.vy = -0x100000;
    if (e.vy>0x100000) e.vy = 0x100000;
}

// The ground speed on landing, by the surface angle (air pass down).
inline std::int32_t landing_speed_down(std::int32_t a, std::int32_t vx, std::int32_t vy) {
    if (a<0x80) {
        if (a<0x10) return vx;
        if (a<0x20) { const std::int32_t h = vy>>1; return abs32(vx)<=abs32(h) ? h : vx; }
        return abs32(vx)>abs32(vy) ? vx : vy;
    }
    if (a>0xf0) return vx;
    if (a>0xe0) { const std::int32_t h = vy>>1; return abs32(vx)<=abs32(h) ? neg(h) : vx; }
    return abs32(vx)>abs32(vy) ? vx : neg(vy);
}

// The ground speed on landing on a roof (air pass up).
inline std::int32_t landing_speed_up(std::int32_t a, std::int32_t vx, std::int32_t vy) {
    if (a<0x80) {
        if (a>0x70) return neg(vx);
        if (a>0x60) { const std::int32_t h = vy>>1; return abs32(vx)<=abs32(h) ? h : neg(vx); }
        return abs32(vx)>abs32(vy) ? neg(vx) : vy;
    }
    if (a<0x90) return neg(vx);
    if (a<0xa0) { const std::int32_t h = vy>>1; return abs32(vx)<=abs32(h) ? neg(h) : neg(vx); }
    return abs32(vx)>abs32(vy) ? neg(vx) : neg(vy);
}

inline std::int32_t clamp_speed(std::int32_t v) {
    if (v<-0x180000) return -0x180000;
    return v>0x180000 ? 0x180000 : v;
}

// The six air sensors: 0 right wall (moving right), 1 left wall (moving left), 2/3 floor at the
// left / right edge, 4/5 roof at the left / right edge, with a state each for the walls, the
// floor pair and the roof pair (0 off, 1 active, 2 hit, 3 wall handled).
struct AirSensors {
    CollisionSensor s[6];
    std::uint8_t right = 0, left = 0, down = 0, up = 0;
};

inline void reposition_air(const MovementWorld& w, AirSensors& a, std::int32_t x) {
    a.s[2].x = a.s[4].x = add(x, fixed(w.outer.left+1));
    a.s[3].x = a.s[5].x = add(x, fixed(w.outer.right-2));
}

// The stepped sweep shared by both air passes: at most 2^shift per step along the larger axis.
inline void air_sweep(const MovementWorld& w, MovementEntity& e, AirSensors& a) {
    const CollisionWorld& cw = w.collision;
    const std::int32_t vx = e.vx, vy = e.vy;
    std::int32_t m = abs32(vx);
    if (m<=abs32(vy)) m = abs32(vy);
    std::int32_t count = (m>>(w.air_shift&31))+1;
    std::int32_t step_x = 0, step_y = 0, rem_x = vx, rem_y = vy;
    if (count>0) {
        step_x = vx/count;
        step_y = vy/count;
        rem_y = add(vy, -static_cast<std::int64_t>(mul(count-1, step_y)));
        rem_x = add(vx, -static_cast<std::int64_t>(mul(count-1, step_x)));
    }
    while (count>0) {
        const bool full = count>=2;
        const std::int32_t dy = full ? step_y : rem_y;
        std::int32_t dx = full ? step_x : rem_x;
        step_y = dy;
        step_x = dx;
        --count;
        if (a.right==1) {
            move(a.s[0], dx, dy);
            s3k_collision::lwall_collision(cw, a.s[0]);
            if (a.s[0].collided==1) a.right = 2;
        }
        if (a.left==1) {
            move(a.s[1], dx, dy);
            s3k_collision::rwall_collision(cw, a.s[1]);
            if (a.s[1].collided==1) a.left = 2;
        }
        if (a.right==2) {
            dx = step_x = rem_x = 0;
            e.vx = 0;
            e.ground_vel = 0;
            e.x = add(a.s[0].x, -static_cast<std::int64_t>(fixed(w.outer.right)));
            a.right = 3;
            reposition_air(w, a, e.x);
        }
        if (a.left==2) {
            dx = step_x = rem_x = 0;
            e.vx = 0;
            e.ground_vel = 0;
            e.x = add(add(a.s[1].x, -static_cast<std::int64_t>(fixed(w.outer.left))), 0x10000);
            a.left = 3;
            reposition_air(w, a, e.x);
        }
        if (a.down==1) {
            for (int i = 2; i<4; ++i)
                if (a.s[i].collided==0) { move(a.s[i], dx, dy); s3k_collision::floor_collision(cw, a.s[i]); }
            if (a.s[2].collided==1||a.s[3].collided==1) { a.down = 2; count = 0; }
        }
        if (a.up==1) {
            for (int i = 4; i<6; ++i)
                if (a.s[i].collided==0) { move(a.s[i], dx, dy); s3k_collision::roof_collision(cw, a.s[i]); }
            if (a.s[4].collided==1||a.s[5].collided==1) { a.up = 2; count = 0; }
        }
    }
}

// The sensors common to both air passes: the walls at the sensor offset, the floor and roof pairs
// just inside the hitbox's sides.
inline void air_setup(const MovementWorld& w, const MovementEntity& e, AirSensors& a, std::int32_t wall_y) {
    if (e.vx>=0) {
        a.right = 1;
        a.s[0].x = add(e.x, fixed(w.outer.right));
        a.s[0].y = wall_y;
    }
    if (e.vx<=0) {
        a.left = 1;
        a.s[1].x = add(add(e.x, -0x10000), fixed(w.outer.left));
        a.s[1].y = wall_y;
    }
    reposition_air(w, a, e.x);
}

inline std::int32_t top_y(const MovementWorld& w, const MovementEntity& e) {
    return add(add(e.y, -0x10000), fixed(w.outer.top));
}

}  // namespace detail

// 0x0e2c70: the three path sensors across the hitbox's inner width at its bottom (rotated by the
// collision mode), and the wall sensor (3) ahead in the moving direction at the sensor offset.
inline void set_path_grip_sensors(const MovementWorld& w, const MovementEntity& e, detail::PathSensors& p) {
    using namespace detail;
    CollisionSensor* s = p.s;
    const std::int32_t bottom = fixed(w.outer.bottom);
    const std::int32_t in_left = add(fixed(w.inner.left), -0x10000), in_right = fixed(w.inner.right);
    switch (e.collision_mode) {
    case 0:
        s[0].y = s[1].y = s[2].y = add(p.y, bottom);
        s[3].y = add(p.y, w.offset);
        s[1].x = p.x;
        s[0].x = add(in_left, p.x);
        s[2].x = add(in_right, p.x);
        s[3].x = e.ground_vel>0 ? add(fixed(w.outer.right), p.x) : add(add(fixed(w.outer.left), -0x10000), p.x);
        break;
    case 1:
        s[3].x = p.x;
        s[0].x = s[1].x = s[2].x = add(bottom, p.x);
        s[1].y = p.y;
        s[0].y = add(in_left, p.y);
        s[2].y = add(in_right, p.y);
        s[3].y = e.ground_vel>0 ? add(add(p.y, -static_cast<std::int64_t>(fixed(w.outer.right))), -0x10000)
                                : add(p.y, -static_cast<std::int64_t>(fixed(w.outer.left)));
        break;
    case 2:
        s[3].y = add(p.y, -static_cast<std::int64_t>(w.offset));
        s[0].y = s[1].y = s[2].y = add(add(p.y, -static_cast<std::int64_t>(bottom)), -0x10000);
        s[1].x = p.x;
        s[0].x = add(in_left, p.x);
        s[2].x = add(in_right, p.x);
        s[3].x = e.ground_vel>0 ? add(add(p.x, -static_cast<std::int64_t>(fixed(w.outer.right))), -0x10000)
                                : add(p.x, -static_cast<std::int64_t>(fixed(w.outer.left)));
        break;
    case 3:
        s[3].x = p.x;
        s[0].x = s[1].x = s[2].x = add(add(p.x, -static_cast<std::int64_t>(bottom)), -0x10000);
        s[1].y = p.y;
        s[0].y = add(in_left, p.y);
        s[2].y = add(in_right, p.y);
        s[3].y = e.ground_vel>0 ? add(fixed(w.outer.right), p.y) : add(add(fixed(w.outer.left), -0x10000), p.y);
        break;
    default:
        break;
    }
}

// 0x0de180: follows the path in steps of at most 4px (the ground speed along the angle), finding
// the surface with the three path sensors and stopping at a wall with sensor 3. The collision
// mode turns at the angle thresholds; without any surface the entity falls off.
inline void path_grip(MovementWorld& w, MovementEntity& e) {
    using namespace detail;
    using namespace s3k_collision;
    const CollisionWorld& cw = w.collision;
    PathSensors p;
    CollisionSensor* s = p.s;
    p.x = e.x;
    p.y = e.y;
    s[0].angle = s[1].angle = s[2].angle = static_cast<std::uint8_t>(e.angle);
    s[3].collided = 0;
    set_path_grip_sensors(w, e, p);
    std::int32_t pick = 0;
    std::uint8_t dl = s[0].angle;
    const std::int32_t speed = abs32(e.ground_vel);
    std::int32_t check = speed>>18;
    const std::int32_t rem = speed&0x3ffff;
    std::uint8_t mode = 0;
    while (check>-1) {
        const std::int32_t c = w.cos256[e.angle], sn = w.sin256[e.angle];
        std::int32_t vx, vy;
        if (check>=1) {
            vx = mul(c, 1<<10);
            vy = mul(sn, 1<<10);
            --check;
        } else {
            vx = mul(c, rem)>>8;
            vy = mul(sn, rem)>>8;
            check = -1;
        }
        const std::int32_t gv = e.ground_vel;
        if (gv<0) { vx = neg(vx); vy = neg(vy); }
        s[0].collided = s[1].collided = s[2].collided = 0;
        p.x = add(p.x, vx);
        p.y = add(p.y, vy);
        mode = e.collision_mode;
        switch (mode) {
        case 0: {
            move(s[3], vx, vy);
            if (gv>0) {
                lwall_collision(cw, s[3]);
                if (s[3].collided==1) { s[2].x = add(s[3].x, -0x20000); vx = 0; check = -1; }
            } else if (gv<0) {
                rwall_collision(cw, s[3]);
                if (s[3].collided==1) { s[0].x = add(s[3].x, 0x20000); vx = 0; check = -1; }
            }
            for (int i = 0; i<3; ++i) { move(s[i], vx, vy); find_floor_position(cw, s[i]); }
            auto better = [&](int i, int cur) {
                return s[i].y<s[cur].y||(s[i].y==s[cur].y&&static_cast<std::uint8_t>(s[i].angle-8)>0xf0);
            };
            pick = -1;
            if (s[0].collided==1) {
                pick = 0;
                if (s[1].collided==1&&better(1, 0)) pick = 1;
            } else if (s[1].collided==1) {
                pick = 1;
            }
            if (pick>=0) {
                if (s[2].collided==1&&better(2, pick)) pick = 2;
            } else if (s[2].collided==1) {
                pick = 2;
            }
            if (pick>=0) {
                const std::int32_t py = s[pick].y;
                dl = s[pick].angle;
                s[0].y = s[1].y = s[2].y = py;
                p.x = s[1].x;
                p.y = add(py, -static_cast<std::int64_t>(fixed(w.outer.bottom)));
                s[0].angle = s[1].angle = s[2].angle = dl;
            } else {
                dl = s[0].angle;
                check = -1;
            }
            if (static_cast<std::uint8_t>(dl+0x7f)<=0x5c) e.collision_mode = 1;
            if (static_cast<std::uint8_t>(dl-0x23)<=0x5c) e.collision_mode = 3;
            break;
        }
        case 1: {
            move(s[3], vx, vy);
            if (gv>0) roof_collision(cw, s[3]);
            else if (gv<0) floor_collision(cw, s[3]);
            if (s[3].collided==1) { vy = 0; check = -1; }
            for (int i = 0; i<3; ++i) { move(s[i], vx, vy); find_lwall_position(cw, s[i]); }
            pick = -1;
            if (s[0].collided==1) {
                pick = 0;
                if (s[1].collided==1&&s[1].x<s[0].x) pick = 1;
            } else if (s[1].collided==1) {
                pick = 1;
            }
            if (pick>=0) {
                if (s[2].collided==1&&s[2].x<s[pick].x) pick = 2;
            } else if (s[2].collided==1) {
                pick = 2;
            }
            if (pick>=0) {
                const std::int32_t px = s[pick].x;
                dl = s[pick].angle;
                s[0].x = s[1].x = s[2].x = px;
                p.y = s[1].y;
                p.x = add(px, -static_cast<std::int64_t>(fixed(w.outer.bottom)));
                s[0].angle = s[1].angle = s[2].angle = dl;
            } else {
                dl = s[0].angle;
                check = -1;
            }
            if (dl>0xe2) e.collision_mode = 0;
            if (dl<0x9e) e.collision_mode = 2;
            break;
        }
        case 2: {
            move(s[3], vx, vy);
            if (gv>0) {
                rwall_collision(cw, s[3]);
                if (s[3].collided==1) s[2].x = add(s[3].x, 0x20000);
            } else if (gv<0) {
                lwall_collision(cw, s[3]);
                if (s[3].collided==1) s[0].x = add(s[3].x, -0x20000);
            }
            if (s[3].collided==1) { vx = 0; check = -1; }
            for (int i = 0; i<3; ++i) { move(s[i], vx, vy); find_roof_position(cw, s[i]); }
            pick = -1;
            if (s[0].collided==1) {
                pick = 0;
                if (s[1].collided==1&&s[1].y>s[0].y) pick = 1;
            } else if (s[1].collided==1) {
                pick = 1;
            }
            if (pick>=0) {
                if (s[2].collided==1&&s[2].y>s[pick].y) pick = 2;
            } else if (s[2].collided==1) {
                pick = 2;
            }
            if (pick>=0) {
                const std::int32_t py = s[pick].y;
                dl = s[pick].angle;
                s[0].y = s[1].y = s[2].y = py;
                p.x = s[1].x;
                p.y = add(py, fixed(w.outer.bottom+1));
                s[0].angle = s[1].angle = s[2].angle = dl;
            } else {
                dl = s[0].angle;
                check = -1;
            }
            if (dl>0xa2) e.collision_mode = 1;
            if (dl<0x5e) e.collision_mode = 3;
            break;
        }
        case 3: {
            move(s[3], vx, vy);
            if (gv>0) floor_collision(cw, s[3]);
            else if (gv<0) roof_collision(cw, s[3]);
            if (s[3].collided==1) { vy = 0; check = -1; }
            for (int i = 0; i<3; ++i) { move(s[i], vx, vy); find_rwall_position(cw, s[i]); }
            pick = -1;
            if (s[0].collided==1) {
                pick = 0;
                if (s[1].collided==1&&s[1].x>s[0].x) pick = 1;
            } else if (s[1].collided==1) {
                pick = 1;
            }
            if (pick>=0) {
                if (s[2].collided==1&&s[2].x>s[pick].x) pick = 2;
            } else if (s[2].collided==1) {
                pick = 2;
            }
            if (pick>=0) {
                const std::int32_t px = s[pick].x;
                dl = s[pick].angle;
                s[0].x = s[1].x = s[2].x = px;
                p.y = s[1].y;
                p.x = add(px, fixed(w.outer.bottom+1));
                s[0].angle = s[1].angle = s[2].angle = dl;
            } else {
                dl = s[0].angle;
                check = -1;
            }
            if (dl<0x1e) e.collision_mode = 0;
            if (dl>0x62) e.collision_mode = 2;
            break;
        }
        default:
            break;
        }
        if (s[3].collided==1) {
            if (pick>-1) e.angle = dl;
            break;
        }
        if (pick>-1) {
            e.angle = dl;
            set_path_grip_sensors(w, e, p);
            dl = s[0].angle;
        }
    }

    // The mode of the last step decides; without a surface in that step the entity falls off.
    const bool none = s[0].collided==0&&s[1].collided==0&&s[2].collided==0;
    const std::int32_t air_angle = e.tile_collisions!=1 ? 0x80 : 0;
    const std::uint8_t air_mode = e.tile_collisions!=1 ? 2 : 0;
    const bool wall = s[3].collided==1;
    switch (mode) {
    case 0:
        if (none) {
            fall_off(w, e, air_mode);
            e.ground_vel = e.vx;
            e.angle = air_angle;
        } else {
            e.angle = dl;
        }
        if (wall) {
            if (e.ground_vel>0) e.x = add(s[3].x, -static_cast<std::int64_t>(fixed(w.outer.right)));
            else if (e.ground_vel<0) e.x = add(add(s[3].x, -static_cast<std::int64_t>(fixed(w.outer.left))), 0x10000);
            e.vx = 0;
            e.ground_vel = 0;
            if (none) e.y = add(e.y, e.vy);
            else e.y = p.y;
        } else if (none) {
            e.x = add(e.x, e.vx);
            e.y = add(e.y, e.vy);
        } else {
            e.x = p.x;
            e.y = p.y;
        }
        break;
    case 1:
    case 3:
        if (none) {
            fall_off(w, e, air_mode);
            e.ground_vel = e.vx;
            e.angle = air_angle;
        } else {
            e.angle = dl;
        }
        if (wall) {
            if (mode==1) {
                if (e.ground_vel>0) e.y = add(s[3].y, fixed(w.outer.right+1));
                else if (e.ground_vel<0) e.y = add(s[3].y, fixed(w.outer.left));
            } else {
                if (e.ground_vel>0) e.y = add(s[3].y, -static_cast<std::int64_t>(fixed(w.outer.right)));
                else if (e.ground_vel<0)
                    e.y = add(add(s[3].y, -static_cast<std::int64_t>(fixed(w.outer.left))), 0x10000);
            }
            e.ground_vel = 0;
            e.vy = 0;
            e.on_ground = 0;
            e.x = p.x;
        } else {
            e.y = p.y;
            e.x = p.x;
        }
        break;
    case 2:
        if (none) {
            fall_off(w, e, air_mode);
            e.angle = air_angle;
        } else {
            e.angle = dl;
        }
        if (wall) {
            if (e.ground_vel>0) e.x = add(s[3].x, fixed(w.outer.right));
            else if (e.ground_vel<0) e.x = add(s[3].x, fixed(w.outer.left));
            if (none) e.vx = 0;
            e.ground_vel = 0;
        } else {
            e.x = p.x;
            if (none) e.ground_vel = e.vx;
        }
        e.y = p.y;
        break;
    default:
        break;
    }
}

// 0x0ded90: the air pass for tile collision mode 1. Walls stop the horizontal motion; a floor
// hit lands (angle, collision mode at steep angles, ground speed from the velocity); a roof hit
// may land on a steep ceiling, otherwise it stops the upward motion.
inline void air_collision_down(MovementWorld& w, MovementEntity& e) {
    using namespace detail;
    AirSensors a;
    air_setup(w, e, a, add(e.y, w.offset));
    if (e.vy>=0) {
        a.down = 1;
        a.s[2].y = a.s[3].y = add(e.y, fixed(w.outer.bottom));
    }
    if (abs32(e.vx)>0x10000||e.vy<0) {
        a.up = 1;
        a.s[4].y = a.s[5].y = top_y(w, e);
    }
    air_sweep(w, e, a);
    if (a.right<2&&a.left<2) e.x = add(e.x, e.vx);
    if (a.up<2&&a.down<2) { e.y = add(e.y, e.vy); return; }
    if (a.down==2) {
        e.on_ground = 1;
        int pick = -1;
        if (a.s[2].collided==1) pick = (a.s[3].collided==1&&a.s[2].y>=a.s[3].y) ? 3 : 2;
        else if (a.s[3].collided==1) pick = 3;
        if (pick>=0) {
            e.y = add(a.s[pick].y, -static_cast<std::int64_t>(fixed(w.outer.bottom)));
            e.angle = a.s[pick].angle;
        }
        if (static_cast<std::uint32_t>(e.angle-0xa1)<=0x3c&&e.collision_mode!=1) {
            e.collision_mode = 1;
            e.x = add(e.x, -0x40000);
        }
        if (static_cast<std::uint32_t>(e.angle-0x23)<=0x3c&&e.collision_mode!=3) {
            e.collision_mode = 3;
            e.x = add(e.x, 0x40000);
        }
        const std::int32_t gv = clamp_speed(landing_speed_down(e.angle, e.vx, e.vy));
        e.ground_vel = gv;
        e.vx = gv;
        e.vy = 0;
    }
    if (a.up==2) {
        int pick = -1;
        if (a.s[4].collided==1) pick = (a.s[5].collided==1&&a.s[4].y<=a.s[5].y) ? 5 : 4;
        else if (a.s[5].collided==1) pick = 5;
        std::uint8_t cl = a.down;
        if (pick>=0) {
            e.y = add(add(a.s[pick].y, -static_cast<std::int64_t>(fixed(w.outer.top))), 0x10000);
            cl = a.s[pick].angle;
        }
        if (static_cast<std::uint8_t>(cl-0x40)<=0x21) {
            if (e.vy<neg(abs32(e.vx))) {
                e.on_ground = 1;
                e.angle = cl;
                e.collision_mode = 3;
                e.x = add(e.x, 0x40000);
                e.y = add(e.y, -0x20000);
                e.ground_vel = e.angle>0x60 ? e.vy>>1 : e.vy;
            }
        } else if (static_cast<std::uint8_t>(cl+0x61)<=0x21) {
            if (e.vy<neg(abs32(e.vx))) {
                e.on_ground = 1;
                e.angle = cl;
                e.collision_mode = 1;
                e.x = add(e.x, -0x40000);
                e.y = add(e.y, -0x20000);
                const std::int32_t v = neg(e.vy);
                e.ground_vel = e.angle<0xa0 ? v>>1 : v;
            }
        }
        if (e.vy<0) e.vy = 0;
    }
}

// 0x0df510: the air pass for the other tile collision modes (gravity upward): the mirror image,
// landing on the roof sensors and stopping at the floor sensors.
inline void air_collision_up(MovementWorld& w, MovementEntity& e) {
    using namespace detail;
    AirSensors a;
    air_setup(w, e, a, add(e.y, -static_cast<std::int64_t>(w.offset)));
    if (e.vy<=0) {
        a.up = 1;
        a.s[4].y = a.s[5].y = top_y(w, e);
    }
    if (abs32(e.vx)>0x10000||e.vy>0) {
        a.down = 1;
        a.s[2].y = a.s[3].y = add(e.y, fixed(w.outer.bottom));
    }
    air_sweep(w, e, a);
    if (a.right<2&&a.left<2) e.x = add(e.x, e.vx);
    if (a.up<2&&a.down<2) { e.y = add(e.y, e.vy); return; }
    if (a.up==2) {
        e.on_ground = 1;
        int pick = -1;
        if (a.s[4].collided==1) pick = (a.s[5].collided==1&&a.s[4].y<=a.s[5].y) ? 5 : 4;
        else if (a.s[5].collided==1) pick = 5;
        if (pick>=0) {
            e.y = add(add(a.s[pick].y, -static_cast<std::int64_t>(fixed(w.outer.top))), 0x10000);
            e.angle = a.s[pick].angle;
        }
        if (static_cast<std::uint32_t>(e.angle-0xa3)<=0x3c&&e.collision_mode!=1) {
            e.collision_mode = 1;
            e.x = add(e.x, -0x40000);
        }
        if (static_cast<std::uint32_t>(e.angle-0x21)<=0x3c&&e.collision_mode!=3) {
            e.collision_mode = 3;
            e.x = add(e.x, 0x40000);
        }
        const std::int32_t gv = clamp_speed(landing_speed_up(e.angle, e.vx, e.vy));
        e.ground_vel = gv;
        e.vx = gv;
        e.vy = 0;
    }
    if (a.down==2) {
        int pick = -1;
        if (a.s[2].collided==1) pick = (a.s[3].collided==1&&a.s[2].y>=a.s[3].y) ? 3 : 2;
        else if (a.s[3].collided==1) pick = 3;
        std::uint8_t cl = a.down;
        if (pick>=0) {
            e.y = add(a.s[pick].y, -static_cast<std::int64_t>(fixed(w.outer.bottom)));
            cl = a.s[pick].angle;
        }
        if (static_cast<std::uint8_t>(cl-0x1f)<=0x21) {
            if (e.vy>abs32(e.vx)) {
                e.on_ground = 1;
                e.angle = cl;
                e.collision_mode = 3;
                e.x = add(e.x, 0x40000);
                e.y = add(e.y, -0x20000);
                e.ground_vel = e.angle<0x20 ? e.vy>>1 : e.vy;
            }
        } else if (static_cast<std::uint8_t>(cl+0x40)<=0x21) {
            if (e.vy>abs32(e.vx)) {
                e.on_ground = 1;
                e.angle = cl;
                e.collision_mode = 1;
                e.x = add(e.x, -0x40000);
                e.y = add(e.y, -0x20000);
                const std::int32_t v = neg(e.vy);
                e.ground_vel = e.angle>0xe0 ? v>>1 : v;
            }
        }
        if (e.vy>0) e.vy = 0;
    }
}

// 0x0dfcc0: ProcessObjectMovement(entity, outer hitbox, inner hitbox).
inline void process_object_movement(MovementWorld& w, MovementEntity& e, const Hitbox* outer, const Hitbox* inner) {
    using namespace detail;
    if (outer==nullptr||inner==nullptr) return;
    if (e.tile_collisions==0) {
        e.x = add(e.x, e.vx);
        e.y = add(e.y, e.vy);
        return;
    }
    e.angle &= 0xff;
    w.collision.tolerance = (abs32(e.ground_vel)>=0x60000||e.angle!=0) ? w.high_tolerance : w.low_tolerance;
    w.outer = *outer;
    w.inner = *inner;
    w.air_shift = outer->bottom>=14 ? 19 : 17;
    w.view.tile_collisions = e.tile_collisions;
    w.view.collision_layers = e.collision_layers;
    w.view.collision_plane = e.collision_plane;
    w.collision.entity = &w.view;
    if (e.on_ground==0) {
        w.offset = 0;
        if (e.tile_collisions==1) air_collision_down(w, e);
        else air_collision_up(w, e);
    } else {
        if (e.tile_collisions==1) w.offset = e.angle==0 ? 0x80000 : 0;
        else w.offset = e.angle==0x80 ? 0x80000 : 0;
        path_grip(w, e);
    }
    if (e.on_ground==1) {
        e.vx = mul(w.cos256[e.angle&0xff], e.ground_vel)>>8;
        e.vy = mul(w.sin256[e.angle&0xff], e.ground_vel)>>8;
    } else {
        e.ground_vel = e.vx;
    }
}

}  // namespace s3k_movement
