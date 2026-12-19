#pragma once
// Sonic 3 & Knuckles (Sonic Origins) player object collision wrappers, reconstructed from the
// behaviour of SonicOrigins.exe. Every object checks the player through these game functions,
// which pick the player's hitbox and add the player side effects to the engine checks of
// object_collision.hpp:
//   0x1dff50 Player_CheckCollisionTouch          (player hitbox)
//   0x1dfa70 Player_CheckCollisionTouchDefault   (the default hitbox)
//   0x1dfee0 Player_CheckCollisionTouchHitbox    (an animator hitbox by id, no ghost check)
//   0x1dfe20 Player_CheckCollisionBox            (with 0x1dfcb0, the check on a given player hitbox)
//   0x1dfab0 Player_CheckCollisionPlatform
//   0x1e1ca0 the side handler (landing on an object: collision mode, balance bits)
#include "object_collision.hpp"
#include <cstdint>

namespace s3k_player_collision {

using s3k_object_collision::Hitbox;
using s3k_object_collision::ObjectEntity;
namespace oc = s3k_object_collision;

struct Player {
    ObjectEntity body;                           // the common entity fields (+0x8..+0x5a)
    const ObjectEntity* side_right = nullptr;    // +0x98: object last met on its right side (RIGHT)
    const ObjectEntity* side_left = nullptr;     // +0xa0: on its left side (LEFT)
    const ObjectEntity* side_bottom = nullptr;   // +0xa8: below it (BOTTOM)
    const ObjectEntity* side_top = nullptr;      // +0xb0: standing on it (TOP)
    Hitbox* hitbox_override = nullptr;           // +0x198: replaces the animator's hitbox when set
    std::int32_t field_21c = 0;                  // +0x21c: bit 0 on a platform's top, bit 1 below one (ceiling)
    std::int32_t balance_mask = 0;               // +0x250: bit i set when probe i lies over the object
    std::int32_t sensor[5] = {0, 0, 0, 0, 0};    // +0x254..+0x264: probe x offsets (16.16)
    std::int32_t control_lock = 0;               // +0x2a4
    std::uint8_t box_off = 0;                    // +0x2fc: no box collision while set
    std::int32_t is_ghost = 0;                   // +0x304: no object collision while set
};

struct Context {
    Hitbox* animator_hitbox = nullptr;   // GetHitbox(player animator +0x138, 0) (API +0x3b0); may be null
    Hitbox* default_hitbox = nullptr;    // the static fallback hitbox (0x144000218)
    std::uint8_t floor_mode = 0;         // scene +0x4c34ac (0 floor, 2 ceiling)
};

namespace detail {
using oc::detail::add;
using oc::detail::fixed;
using oc::detail::sub;

// The override, else the animator's hitbox, else the default.
inline Hitbox* player_hitbox(const Player& p, const Context& c) {
    Hitbox* h = p.hitbox_override ? p.hitbox_override : c.animator_hitbox;
    return h ? h : c.default_hitbox;
}

// Probes over the object's x range (mirrored by its direction bit 0) set the balance bits.
inline void mark_balance(Player& p, const ObjectEntity& e, const Hitbox& h) {
    std::int32_t lo, hi;
    if (e.direction&1) {
        lo = sub(e.x, fixed(h.right));
        hi = sub(e.x, fixed(h.left));
    } else {
        lo = add(e.x, fixed(h.left));
        hi = add(e.x, fixed(h.right));
    }
    for (int i = 0; i < 5; ++i) {
        const std::int32_t s = add(p.sensor[i], p.body.x);
        if (s>=lo&&s<=hi) p.balance_mask |= 1<<i;
    }
}
}  // namespace detail

// 0x1e1ca0: the player met the object on `side` (1 top, 2 left, 3 right, 4 bottom). On the top it
// stands on the object: the control lock ends, the collision mode becomes the floor mode and the
// balance bits are marked. Left and right only end the control lock. Returns the side (0 for
// other values). The callers only pass the top.
inline int land_on_object(Player& p, const ObjectEntity& e, const Hitbox& h, std::int32_t side, const Context& c) {
    switch (side) {
    case 1:
        p.control_lock = 0;
        p.body.collision_mode = c.floor_mode;
        detail::mark_balance(p, e, h);
        return 1;
    case 2:
    case 3:
        p.control_lock = 0;
        return side;
    case 4: return 4;
    default: return 0;
    }
}

// 0x1dff50: touch with the player's hitbox (none while a ghost).
inline bool check_touch(const Player& p, const ObjectEntity* e, const Hitbox* h, const Context& c) {
    if (p.is_ghost) return false;
    return oc::check_touch(e, h, &p.body, detail::player_hitbox(p, c));
}

// 0x1dfa70: touch with the default hitbox (none while a ghost).
inline bool check_touch_default(const Player& p, const ObjectEntity* e, const Hitbox* h, const Context& c) {
    if (p.is_ghost) return false;
    return oc::check_touch(e, h, &p.body, c.default_hitbox);
}

// 0x1dfee0: touch with the animator's hitbox of the given id (its second argument, passed to
// GetHitbox; `id_hitbox` is that result, may be null: then the default), ignoring the override and
// the ghost flag.
inline bool check_touch_hitbox(const Player& p, const Hitbox* id_hitbox, const ObjectEntity* e, const Hitbox* h,
                               const Context& c) {
    return oc::check_touch(e, h, &p.body, id_hitbox ? id_hitbox : c.default_hitbox);
}

// 0x1dfcb0: the engine box check with set values 1, then the side's effects: the object is stored
// for the side; standing on it (top in floor mode 0, bottom in floor mode 2) lands the player,
// a left or right hit in floor mode 0 or 2 ends the control lock.
inline int check_box_with(Player& p, const Hitbox* player_box, const ObjectEntity* e, const Hitbox* h,
                          const Context& c) {
    const int side = oc::check_box(e, h, &p.body, player_box, 1);
    switch (side) {
    case oc::TOP:
        if (c.floor_mode==0) land_on_object(p, *e, *h, 1, c);
        p.side_top = e;
        return 1;
    case oc::LEFT:
        if ((c.floor_mode&0xfd)==0) p.control_lock = 0;
        p.side_left = e;
        return 2;
    case oc::RIGHT:
        if ((c.floor_mode&0xfd)==0) p.control_lock = 0;
        p.side_right = e;
        return 3;
    case oc::BOTTOM:
        if (c.floor_mode==2) land_on_object(p, *e, *h, 1, c);
        p.side_bottom = e;
        return 4;
    default: return 0;
    }
}

// 0x1dfe20: the box check on a copy of the player's hitbox, its top 6px lower on the ground.
// None while a ghost or with the box flag set.
inline int check_box(Player& p, const ObjectEntity* e, const Hitbox* h, const Context& c) {
    if (p.is_ghost||p.box_off) return 0;
    Hitbox box = *detail::player_hitbox(p, c);
    if (p.body.on_ground) box.top = static_cast<std::int16_t>(box.top+6);
    return check_box_with(p, &box, e, h, c);
}

// 0x1dfab0: the engine platform check with set values 1 on the player's hitbox (mirrored in place
// and back). On a hit the control lock ends, the collision mode becomes the floor mode, the
// balance bits are marked and, in floor mode 0 for an object not moving down, bit 0 of +0x21c
// is set (floor mode 2: bit 1 for an object not moving up).
inline bool check_platform(Player& p, const ObjectEntity* e, Hitbox* h, const Context& c) {
    if (p.is_ghost) return false;
    if (!oc::check_platform(e, h, &p.body, detail::player_hitbox(p, c), 1)) return false;
    p.control_lock = 0;
    p.body.collision_mode = c.floor_mode;
    detail::mark_balance(p, *e, *h);
    if (c.floor_mode==0) {
        if (e->vy<=0) p.field_21c |= 1;
    } else if (c.floor_mode==2) {
        if (e->vy>=0) p.field_21c |= 2;
    }
    return true;
}

}  // namespace s3k_player_collision
