// Sonic 3 & Knuckles (Sonic Origins): the BreakableWall object as a wall (data 0): a block of a stage layer's tiles
// that breaks into falling tile pieces (BreakableWall data 1, see collapsing_platform.hpp) when a player hits it the
// right way. Reconstructed: the side wall (type 0, HCZ's), the floor (type 1, AIZ's), the break and the pieces, the
// debug draw, the static's zone flags.
//
// Portable core reconstructed from the behaviour of SonicOrigins.exe. BreakableWall has entity size 0xd8 and static
// size 0x148 (0x143db4910: class +0, the TicMark animator +8, the frames +0x28, the break sound +0x12c, the Far Plane
// layer +0x12e, the Scratch layer +0x130, the zone flags +0x134, +0x138, +0x13c and their setup flag +0x140). The
// wall's fields (Serialize 0x18bea0): type +0x80 (uint8), onlyKnux +0x84, onlyMighty +0x88, targetLayer.id +0x9a (0 the
// Zone's FG Low, 2 its Platform layer, else FG High), size +0x8c (a Vector2, whole tiles once created), reverseX
// +0xc8, reverseY +0xcc, repeat +0xd0, topOffset +0xd1, unbreakableThrowingHammer +0x94; and the hitbox +0xb0, its
// start +0xb8, the wrap flag +0xc0, the layer's draw group +0xc4.
//   0x18a570  Create, data 0 in game: its start, gravity 0x3800; hidden, flipping; the wrap flag at or above the
//             ScreenWrap's +0x78 x 1.5; in bounds (4) with a 128 px range; the layer by targetLayer (0: the Zone's
//             +0x242 with group +0x25e; 2: +0x248 with +0x25f + 1; else +0x244 with +0x25f), drawn in that group
//             (with the wrap flag in the layer's own); the size's whole parts; the states by type (0 0x18ce70 with
//             0x18c8e0, default 2 x 4 tiles; 1 State_Floor 0x18cb80, 2 x 2; 2 and 3 0x18c110, 4 0x18c140, 2 wide;
//             5 State_Ceiling 0x18c2f0, 2 x 2, all four drawn by 0x18c5f0; 6 0x18c320 with 0x18c350, 2 x 8); the
//             hitbox the size's halves, its top topOffset higher
//   0x18ce70  State_Wall: visible in debug mode or with the wrap flag, then the wall 0x18add0
//   0x18add0  the wall: unless unbreakableThrowingHammer or onlyKnux, a thrown hammer touching it breaks it from the
//             hammer's side (the pieces, the sound, the wall gone). Then each player that may (as the floor, without
//             the animations) and is no sidekick, with no hammer break: touching it (Player_CheckCollisionTouch
//             0x1dff50) breaks it from the player's side when rolling on the ground at 4.5 px or faster, with a
//             shield value of 5 or more, a fire shield dashing (the shield entity's animation 2), as super Sonic, as
//             Knuckles or as Amy with her hammer (animation 0x46 or 0x47); gliding Knuckles (animation 0x47) loses a
//             quarter of his glide and x speed and below 3 px drops (animation 0x48, State_GlideDrop 0x1e8fc0),
//             sliding (0x4a) loses a quarter too. Any other player is boxed (Player_CheckCollisionBox) and marks the
//             side in +0x21c (bit 0 top, bit 1 bottom) or +0x218 (bit 0 left, bit 1 right of it).
//   0x18c8e0  State_DrawWall: as the floor's draw
//   0x18cb80  State_Floor: visible in debug mode only (DebugMode +0x2230 exactly 1), then the floor 0x18bbb0
//   0x18bbb0  the floor: unless unbreakableThrowingHammer or onlyKnux, a thrown hammer touching it (0x9d600) breaks
//             it for its thrower (the entity in the hammer's +0x90). Then each player: the box (Player_CheckCollision
//             Box 0x1dfe20) from below (side 4) does nothing else; otherwise, with no hammer break and the static's
//             +0x138, the box again: landing on top (side 1) a player that may (onlyMighty: Mighty, onlyKnux:
//             Knuckles, else anyone; a shield value of 5 or more also past onlyMighty) breaks it when it rolls or
//             jumps (animation 0xf), drop-dashes (Sonic or Amy, animation 0x46), hammer-drops (Mighty), with the
//             static's +0x134 only falling or standing, else also as Knuckles and not with +0x1e0 set off the
//             floor and ceiling modes (the mode before the box); or with a shield value of 5 or more; never a
//             sidekick. A player that may not breaks nothing (a third box). Breaking: off the ground, the break
//             (0x189b80), then the y speed -3 px (hammer-dropping Mighty: the speed before, less 1 px).
//   0x189b80  the break: the pieces (0x189d50, from the bottom middle), the sound, a combo score (0x1e1ba0) unless
//             the static's +0x134 or +0x13c is set, the wall gone (ResetEntity)
//   0x189d50  the pieces: a BreakableWall (data 1) per tile at its centre (rows and columns reversed by reverseY
//             and reverseX), its tile from the layer, the Zone's +0x261; flung by its angle from the break point
//             (0: the right edge, 1: the left, 2: the bottom, 3: the top, the centre's x or y): ATan2, Sin256,
//             Cos256 and the distance, scaled by mode and (for 2) by the zone's kind (+0x13c); then the tile cleared
//   0x18c5f0  its draw (types 1 to 5): with the wrap flag only in debug mode; the outline in 0xe0e0e0 and the
//             TicMarks at its corners (directions 0, 1, 3, 2)
//   0x18ceb0  StaticUpdate: once the Zone's timer (+0x14c) reaches 2, the zone flags: +0x134 in CNZ and AIZ, +0x138
//             outside LBZ, +0x13c the kind: 2 CNZ and LBZ, 1 AIZ, 3 MGZ, 4 ICZ, else 0
//   0x18c020  StageLoad: Global/TicMark.bin, the sound (LedgeBreak3 from the scene's +0x4c3404 of 4), the Far Plane
//             and Scratch layers, the zone flags again
//   0x189b10  StaticLoad: the static cleared, no frames, no sound
// Not reconstructed: the other wall types' states (0x18c110, 0x18c140, 0x18c2f0, 0x18c320) and draw (0x18c350); the
// engine's run_state decides.
#pragma once

#include <cstdint>

#include "collapsing_platform.hpp"

namespace s3k_breakable_wall {

using s3k_collapsing_platform::Hitbox;
using s3k_collapsing_platform::PieceEntity;
using s3k_player::StateSlot;
using s3k_player::state_run;
using s3k_player::state_set;

constexpr std::uint64_t kStateWall = 0x18ce70, kDrawWall = 0x18c8e0, kStateFloor = 0x18cb80, kDrawFloor = 0x18c5f0,
                        kState2 = 0x18c110, kState4 = 0x18c140, kStateCeiling = 0x18c2f0, kState6 = 0x18c320,
                        kDraw6 = 0x18c350;
constexpr std::uint64_t kHammerDrop = 0x1e7c10;   // Player_State_MightyHammerDrop
constexpr std::uint64_t kGlideDrop = 0x1e8fc0;    // Player_State_GlideDrop

struct WallEntity {
    std::int32_t x = 0, y = 0;                             // +0x8, +0xc
    std::int32_t update_range_x = 0, update_range_y = 0;   // +0x20, +0x24
    std::uint8_t active = 0;                               // +0x54
    std::uint8_t direction = 0;                            // +0x56
    std::uint8_t draw_group = 0;                           // +0x57
    std::uint8_t draw_fx = 0;                              // +0x5b
    std::uint8_t visible = 0;                              // +0x5d
    StateSlot state;                                       // +0x60
    StateSlot draw_state;                                  // +0x70
    std::uint8_t type = 0;                                 // +0x80
    std::int32_t only_knux = 0;                            // +0x84
    std::int32_t only_mighty = 0;                          // +0x88
    std::int32_t size_x = 0, size_y = 0;                   // +0x8c, +0x90
    std::int32_t no_hammer = 0;                            // +0x94
    std::uint16_t layer = 0;                               // +0x9a
    std::int32_t gravity = 0;                              // +0xac
    Hitbox hitbox;                                         // +0xb0
    std::int32_t start_x = 0, start_y = 0;                 // +0xb8, +0xbc
    std::int32_t wrap_flag = 0;                            // +0xc0
    std::uint8_t layer_group = 0;                          // +0xc4
    std::int32_t reverse_x = 0, reverse_y = 0;             // +0xc8, +0xcc
    std::uint8_t repeat = 0;                               // +0xd0
    std::int8_t top_offset = 0;                            // +0xd1
};

/** The fields of a player the floor reads and writes. */
struct WallPlayer {
    std::int32_t x = 0;                  // +0x8
    std::int32_t vel_x = 0, vel_y = 0;   // +0x18, +0x1c
    std::int32_t ground_vel = 0;         // +0x34
    std::int32_t on_ground = 0;          // +0x50
    std::uint8_t collision_mode = 0;     // +0x5a
    std::int8_t shield = 0;              // +0xe8
    StateSlot state;                     // +0xf0
    std::uint16_t animation = 0;         // +0x144
    std::uint16_t ani_frames = 0;        // +0x190
    std::int32_t character = 0;          // +0x1a8
    std::int32_t field_1e0 = 0;          // +0x1e0
    std::int32_t super_state = 0;        // +0x1f4 (2: super)
    std::int32_t sidekick = 0;           // +0x20c
    std::int32_t pushing = 0;            // +0x218 (bit 0: a wall on its right, bit 1: on its left)
    std::int32_t standing = 0;           // +0x21c (bit 0: on a floor, bit 1: under a ceiling)
    std::int32_t ability_speed = 0;      // +0x244 (glide speed)
};

struct WallStatic {
    std::uint16_t class_id = 0;    // +0
    std::uint16_t frames = 0;      // +0x28
    std::uint16_t sfx = 0;         // +0x12c
    std::uint16_t far_plane = 0;   // +0x12e
    std::uint16_t scratch = 0;     // +0x130
    std::int32_t no_score = 0;     // +0x134: CNZ and AIZ
    std::int32_t floors = 0;       // +0x138: outside LBZ
    std::int32_t kind = 0;         // +0x13c
    std::int32_t zone_set = 0;     // +0x140
};

struct WallContext {
    std::uint8_t zone_25e = 0, zone_25f = 0, zone_261 = 0;          // the Zone's draw groups
    std::uint16_t zone_242 = 0, zone_244 = 0, zone_248 = 0;         // its FG Low, FG High and Platform layers
    std::int32_t zone_timer = 0;                                     // its +0x14c
    std::int32_t scene_4c3404 = 0;                                   // the scene's +0x4c3404
    std::uint8_t debug_flag = 0;                                     // DebugMode +0x2230
    std::uint16_t shield_slot_base = 0;                              // Player static +0x1174
    bool has_wrap = false;                                           // a ScreenWrap static with an entity
    std::int32_t wrap_78 = 0;                                        // that entity's +0x78
};

namespace detail {
inline std::int32_t add(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)+static_cast<std::uint32_t>(b));
}
inline std::int32_t sub(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)-static_cast<std::uint32_t>(b));
}
inline std::int32_t mul(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)*static_cast<std::uint32_t>(b));
}
inline std::int32_t shl(std::int32_t v, int n) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(v) << n);
}
// |a - b| as the original takes it: a - b, or b - a when that is negative.
inline std::int32_t dist(std::int32_t a, std::int32_t b) {
    const std::int32_t d = sub(a, b);
    return d<0 ? sub(b, a) : d;
}
}  // namespace detail

// 0x18a570 for data 0 in game (the editor's and the pieces' Create are collapsing_platform.hpp's piece_create).
template <class Engine>
inline void create(WallEntity& e, const WallContext& c, Engine& eng) {
    using namespace detail;
    e.start_x = e.x;
    e.start_y = e.y;
    e.gravity = 0x3800;
    e.visible = 0;
    e.draw_fx |= 1;
    if (c.has_wrap&&e.y<=add(c.wrap_78/2, c.wrap_78)) e.wrap_flag = 1;
    e.active = 4;
    e.update_range_x = 0x800000;
    e.update_range_y = 0x800000;
    std::uint8_t group;
    if (e.layer==0) {
        e.layer = c.zone_242;
        group = c.zone_25e;
    } else if (e.layer==2) {
        e.layer = c.zone_248;
        group = static_cast<std::uint8_t>(c.zone_25f+1);
    } else {
        e.layer = c.zone_244;
        group = c.zone_25f;
    }
    e.layer_group = group;
    e.draw_group = e.wrap_flag!=0 ? eng.layer_draw_group(e.layer) : group;
    e.size_x = static_cast<std::int16_t>(static_cast<std::uint32_t>(e.size_x) >> 16);
    e.size_y = static_cast<std::int16_t>(static_cast<std::uint32_t>(e.size_y) >> 16);
    auto states = [&](std::uint64_t st, std::uint64_t draw) {
        state_set(e.state, st);
        state_set(e.draw_state, draw);
    };
    auto size = [&](std::int32_t w, std::int32_t h) {
        if (e.size_x!=0) return;
        e.size_x = w;
        if (h) e.size_y = h;
    };
    switch (e.type) {
        case 0: states(kStateWall, kDrawWall); size(2, 4); break;
        case 1: size(2, 2); states(kStateFloor, kDrawFloor); break;
        case 2:
        case 3: size(2, 0); states(kState2, kDrawFloor); break;
        case 4: size(2, 0); states(kState4, kDrawFloor); break;
        case 5: size(2, 2); states(kStateCeiling, kDrawFloor); break;
        case 6: size(2, 8); states(kState6, kDraw6); break;
        default: break;
    }
    const std::uint16_t w = static_cast<std::uint16_t>(static_cast<std::uint16_t>(e.size_x) << 3);
    const std::uint16_t h = static_cast<std::uint16_t>(static_cast<std::uint16_t>(e.size_y) << 3);
    e.hitbox.right = static_cast<std::int16_t>(w);
    e.hitbox.left = static_cast<std::int16_t>(-w);
    e.hitbox.bottom = static_cast<std::int16_t>(h);
    e.hitbox.top = static_cast<std::int16_t>(static_cast<std::uint16_t>(e.top_offset)-h);
}

// 0x189d50: a piece per tile, flung from the break point by mode (0 right, 1 left, 2 bottom, 3 top).
template <class Engine>
inline void make_pieces(WallEntity& e, const WallStatic& s, const WallContext& c, Engine& eng, int mode) {
    using namespace detail;
    (void)c;
    const std::int32_t hw = shl(e.size_x, 19), hh = shl(e.size_y, 19);
    const std::int32_t sx0 = add(sub(e.start_x, hw), 0x80000), sy0 = add(sub(e.start_y, hh), 0x80000);
    const std::int32_t px0 = add(sub(e.x, hw), 0x80000), py0 = add(sub(e.y, hh), 0x80000);
    std::int32_t rx = e.x, ry = e.y;
    switch (mode) {
        case 0: rx = add(hw, e.x); break;
        case 1: rx = sub(e.x, hw); break;
        case 2: ry = add(hh, e.y); break;
        case 3: ry = sub(e.y, hh); break;
        default: break;
    }
    std::int32_t py = py0, sy = sy0;
    for (std::int32_t j = 0; j<e.size_y; ++j) {
        std::int32_t px = px0, sx = sx0;
        for (std::int32_t i = 0; i<e.size_x; ++i) {
            std::int32_t tx = sx >> 20, ty = sy >> 20, cx = px, cy = py;
            if (e.reverse_x!=0) {
                tx = sub(add(add(shl(e.size_x, 20), -0x100000), sx0) >> 20, i);
                cx = add(add(shl(e.size_x, 20), shl(sub(0xfff, i), 20)), px0);
            }
            if (e.reverse_y!=0) {
                ty = sub(add(add(shl(e.size_y, 20), -0x100000), sy0) >> 20, j);
                cy = add(add(py0, -0x100000), sub(shl(e.size_y, 20), shl(j, 20)));
            }
            PieceEntity& p = eng.create_piece(e, cx, cy);
            p.tile = eng.get_tile(e.layer, tx, ty);
            p.draw_group = c.zone_261;
            const std::int32_t dx = sub(px, rx), dy = sub(py, ry);
            if (mode==2) {
                const std::int32_t a = eng.atan2(add(dx, dx), dy);
                std::int32_t ym = 3, xm = 0x28, ym2 = 0x28, rm = 3;
                switch (s.kind) {
                    case 1:
                    case 3:
                    case 4:
                        rm = 0x10; ym = 2; xm = 4; ym2 = 0xd;
                        if (s.kind==3) {
                            rm = 3; xm = 0x14; ym2 = 0x14;
                            p.vel_y = add(p.vel_y, shl(static_cast<std::uint16_t>(-2*e.size_y), 16));
                            p.gravity = 0x2000;
                        } else if (s.kind==4) {
                            p.vel_y = add(p.vel_y, shl(static_cast<std::uint16_t>(1-e.size_y), 16));
                            p.gravity = 0x1c00;
                        } else {
                            p.gravity = 0x2000;
                        }
                        break;
                    case 2:
                        rm = 0xa; ym2 = 0xa; ym = 1; xm = 0xa;
                        ry = add(ry, shl(static_cast<std::uint16_t>(e.size_y/2-1), 16));
                        p.gravity = 0x2000;
                        p.vel_y = add(p.vel_y, shl(static_cast<std::uint16_t>(1-e.size_y), 16));
                        p.vel_y = add(p.vel_y, -0x8000);
                        p.update_range_x = shl(p.update_range_x, 2);
                        p.update_range_y = shl(p.update_range_y, 2);
                        break;
                    default: break;
                }
                const std::int32_t ady = dist(py, ry), adx = dist(px, rx);
                p.vel_x = add(p.vel_x, mul(mul(eng.cos256(a), add(mul(ady, rm), mul(adx, 4)) >> 18), xm));
                p.vel_y = add(p.vel_y, mul(mul(eng.sin256(a), add(mul(ady, ym), adx) >> 18), ym2));
                if (e.reverse_x!=0) p.vel_x = sub(0, p.vel_x);
                if (e.reverse_y!=0) p.vel_y = sub(0, p.vel_y);
            } else if (mode==0||mode==1) {
                const std::int32_t a = eng.atan2(add(dx, dx), dy);
                const std::int32_t adx = dist(px, rx);
                const std::int32_t b = adx<=0x80000 ? eng.atan2(dx, dy) : eng.atan2(px<rx ? -0x80000 : 0x80000, dy);
                p.vel_x = mode==0 ? -0x40000 : 0x10000;
                const std::int32_t ady = dist(py, ry);
                p.vel_x = add(p.vel_x, mul(mul(eng.cos256(a), add(sub(hh, ady), mul(adx, 3)) >> 18), 40));
                if (mode==0) {
                    p.vel_y = -0x20000;
                    p.vel_y = add(p.vel_y, mul(mul(eng.sin256(b), add(mul(ady, 3), adx) >> 18), 40));
                } else {
                    p.vel_y = 0x10000;
                    p.vel_y = add(p.vel_y, shl(mul(eng.sin256(b), add(mul(ady, 3), adx) >> 18), 5));
                }
                if (e.reverse_x!=0) p.vel_x = sub(0, p.vel_x);
                if (e.reverse_y!=0) p.vel_y = sub(0, p.vel_y);
                if (mode==0) p.gravity = 0x7000;
            }
            eng.piece_done(p);
            eng.set_tile(e.layer, tx, ty, 0xffff);
            px = add(px, 0x100000);
            sx = add(sx, 0x100000);
        }
        sy = add(sy, 0x100000);
        py = add(py, 0x100000);
    }
}

// 0x189b80
template <class Engine, class P>
inline void break_wall(WallEntity& e, const WallStatic& s, const WallContext& c, Engine& eng, P& p) {
    make_pieces(e, s, c, eng, 2);
    eng.play_sfx(s.sfx);
    if (s.no_score==0&&s.kind==0) eng.combo_score(p, e.x, e.y);
    eng.destroy(e);   // leaves a blank entity
}

// 0x18bbb0
template <class Engine>
inline void floor(WallEntity& e, const WallStatic& s, const WallContext& c, Engine& eng) {
    using namespace detail;
    bool hammered = false;
    if (e.no_hammer==0&&e.only_knux==0) {
        int thrower = 0;
        std::int32_t hx = 0;
        if (eng.hammer_check(e, thrower, hx)) {
            auto p = eng.entity(thrower);
            break_wall(e, s, c, eng, p);
            hammered = true;
        }
    }
    eng.for_each_player([&](auto& p) {
        WallPlayer& q = eng.fields(p);
        const std::int32_t vy = q.vel_y;
        const std::uint8_t mode = q.collision_mode;
        if (eng.box(p, e, &e.hitbox)==4) return true;
        if (hammered||s.floors==0) return true;
        if (eng.box(p, e, &e.hitbox)!=1) return true;
        bool may;
        if (e.only_mighty==1&&!(q.character==0x10&&q.animation==0x46))
            may = (e.only_knux==1&&q.character==4)||q.shield>=5;
        else
            may = e.only_knux!=1||q.character==4||(e.only_mighty==1&&q.character==0x10);
        if (!may) {
            eng.box(p, e, &e.hitbox);
            return true;
        }
        int hit = q.animation==0xf;
        if (q.character==1&&q.animation==0x46) hit = 1;
        if (q.character==0x10&&q.state.callback==kHammerDrop) hit = 1;
        if (q.character==8&&q.animation==0x46) hit = 1;
        if (s.no_score!=0) {
            hit &= q.vel_y>=0;
        } else {
            hit |= q.character==4;
            if (q.field_1e0!=0&&mode!=1&&mode!=3) hit = 0;
        }
        const int breaks = q.sidekick==0 ? ((q.shield>=5)|hit) : 0;
        if (breaks!=1) return true;
        q.on_ground = 0;
        break_wall(e, s, c, eng, p);
        q.vel_y = q.character==0x10&&q.state.callback==kHammerDrop ? sub(vy, 0x10000) : -0x30000;
        return true;
    });
}

// 0x18cb80
template <class Engine>
inline void state_floor(WallEntity& e, const WallStatic& s, const WallContext& c, Engine& eng) {
    e.visible = c.debug_flag==1 ? 1 : 0;
    floor(e, s, c, eng);
}

// 0x18add0: the wall. A thrown hammer breaks it from its side; a player that may (as the floor's, without the
// animations) and touches it breaks it from its side when rolling on the ground at 4.5 px or faster, with a shield
// value of 5 or more or a dashing fire shield, as super Sonic, as Knuckles or as Amy with her hammer, never a sidekick;
// gliding Knuckles slows down (and drops below 3 px). Any other player is boxed and marks the side it pushes on.
template <class Engine>
inline void wall(WallEntity& e, const WallStatic& s, const WallContext& c, Engine& eng) {
    using namespace detail;
    bool hammered = false;
    if (e.no_hammer==0&&e.only_knux==0) {
        int thrower = 0;
        std::int32_t hx = 0;
        if (eng.hammer_check(e, thrower, hx)) {
            make_pieces(e, s, c, eng, hx>e.x ? 1 : 0);
            eng.play_sfx(s.sfx);
            eng.destroy(e);
            hammered = true;
        }
    }
    eng.for_each_player([&](auto& p) {
        WallPlayer& q = eng.fields(p);
        bool may;
        if (e.only_mighty==1&&q.character!=0x10)
            may = e.only_knux==1&&q.character==4;
        else
            may = e.only_knux!=1||q.character==4||(e.only_mighty==1&&q.character==0x10);
        if (!may) {
            eng.box(p, e, &e.hitbox);
            return true;
        }
        const int rolling = q.on_ground==1&&q.animation==0xf;
        const std::int32_t speed = q.ground_vel<0 ? sub(0, q.ground_vel) : q.ground_vel;
        int strong = speed>=0x48000 ? rolling : 0;
        strong |= q.shield>=5;
        if (q.shield==3) {
            const std::uint16_t slot = static_cast<std::uint16_t>(c.shield_slot_base+eng.slot(p));
            if (eng.shield_animation(slot)==2) strong = 1;
        }
        int hit = q.character==1&&q.super_state==2;
        if (q.character==4) hit = 1;
        hit |= strong;
        if (q.character==8) {
            if (q.animation==0x46) hit = 1;
            hit |= q.animation==0x47;
        }
        if (!hammered&&(q.sidekick==0 ? hit : 0)==1) {
            if (!eng.touch(p, e, &e.hitbox)) return true;
            make_pieces(e, s, c, eng, q.x>e.x ? 1 : 0);
            eng.play_sfx(s.sfx);
            eng.destroy(e);
            if (q.character!=4) return true;
            if (q.animation==0x47) {
                q.ability_speed = sub(q.ability_speed, q.ability_speed >> 2);
                q.vel_x = sub(q.vel_x, q.vel_x >> 2);
                const std::int32_t v = q.vel_x<0 ? sub(0, q.vel_x) : q.vel_x;
                if (v>0x30000) return true;
                eng.set_animation(p, q.ani_frames, 0x48);
                state_set(q.state, kGlideDrop);
            } else if (q.animation==0x4a) {
                q.ability_speed = sub(q.ability_speed, q.ability_speed >> 2);
                q.vel_x = sub(q.vel_x, q.vel_x >> 2);
            }
            return true;
        }
        switch (eng.box(p, e, &e.hitbox)) {
            case 1: q.standing |= 1; break;
            case 2: q.pushing |= 1; break;
            case 3: q.pushing |= 2; break;
            case 4: q.standing |= 2; break;
            default: break;
        }
        return true;
    });
}

// 0x18ce70: State_Wall, visible in debug mode or with the wrap flag.
template <class Engine>
inline void state_wall(WallEntity& e, const WallStatic& s, const WallContext& c, Engine& eng) {
    e.visible = c.debug_flag==1||e.wrap_flag!=0 ? 1 : 0;
    wall(e, s, c, eng);
}

// 0x18c5f0 (and State_DrawWall 0x18c8e0, the same)
template <class Engine>
inline void draw_floor(WallEntity& e, const WallContext& c, Engine& eng) {
    using namespace detail;
    if (e.wrap_flag!=0&&c.debug_flag==0) return;
    const std::int32_t x0 = sub(e.x, shl(e.size_x, 19)), y0 = sub(e.y, shl(e.size_y, 19));
    const std::int32_t w = shl(e.size_x, 20), h = shl(e.size_y, 20);
    const std::int32_t xl = sub(x0, 0x10000), yt = sub(y0, 0x10000);
    eng.draw_line(xl, yt, add(x0, w), yt, 0xe0e0e0, 0, 0, false);
    eng.draw_line(xl, add(y0, h), add(x0, w), add(y0, h), 0xe0e0e0, 0, 0, false);
    eng.draw_line(xl, yt, xl, add(y0, h), 0xe0e0e0, 0, 0, false);
    eng.draw_line(add(x0, w), yt, add(x0, w), add(y0, h), 0xe0e0e0, 0, 0, false);
    const std::uint8_t dir = e.direction;
    std::int32_t x = x0, y = y0;
    e.direction = 0;
    eng.draw_tic(e, x, y);
    x = add(x, w);
    e.direction = 1;
    eng.draw_tic(e, x, y);
    y = add(y, h);
    e.direction = 3;
    eng.draw_tic(e, x, y);
    x = sub(x, w);
    e.direction = 2;
    eng.draw_tic(e, x, y);
    e.direction = dir;
}

// 0x18ceb0
template <class Engine>
inline void static_update(WallStatic& s, const WallContext& c, Engine& eng) {
    if (s.zone_set!=0||c.zone_timer<2) return;
    s.no_score = eng.in_folder("3K_CNZ")||eng.in_folder("3K_AIZ1")||eng.in_folder("3K_AIZ2") ? 1 : 0;
    s.floors = eng.in_folder("3K_LBZ1")||eng.in_folder("3K_LBZ2") ? 0 : 1;
    if (eng.in_folder("3K_CNZ")||eng.in_folder("3K_LBZ1")||eng.in_folder("3K_LBZ2")) s.kind = 2;
    else if (eng.in_folder("3K_AIZ1")||eng.in_folder("3K_AIZ2")) s.kind = 1;
    else if (eng.in_folder("3K_MGZ")) s.kind = 3;
    else if (eng.in_folder("3K_ICZ1")||eng.in_folder("3K_ICZ2")) s.kind = 4;
    else s.kind = 0;
    s.zone_set = 1;
}

// 0x18c020
template <class Engine>
inline void stage_load(WallStatic& s, const WallContext& c, Engine& eng) {
    s.frames = eng.load_frames("Global/TicMark.bin");
    eng.set_tic_animation(s.frames);
    s.sfx = eng.get_sfx(c.scene_4c3404>=4 ? "Stage/LedgeBreak3.wav" : "Stage/LedgeBreak.wav");
    s.far_plane = eng.layer_id("Far Plane");
    s.scratch = eng.layer_id("Scratch");
    s.zone_set = 0;
}

// 0x189b10
inline void static_load(WallStatic& s) {
    s = WallStatic{};
    s.frames = 0xffff;
    s.sfx = 0xffff;
}

}  // namespace s3k_breakable_wall
