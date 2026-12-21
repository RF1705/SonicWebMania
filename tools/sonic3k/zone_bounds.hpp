// Sonic 3 & Knuckles (Sonic Origins): the players' bounds, run by the Zone object's update.
//
// Portable core reconstructed from SonicOrigins.exe:
//   0x1fd520  Zone Update (the thunk 0x1fc890 passes the entity): the Zone entity in slot 12 handles the
//             players' bounds before its state slot runs; any other runs only the slot
//   0x200860  the players' bounds: each active player is kept inside the Zone static's player bounds that are
//             in force, and dies below the death bound
//
// Per player, by its entity slot (a sidekick uses player 0's bounds), with the hitbox of its animator (frame
// hitbox 0, or the engine's empty default hitbox):
// - left (Zone +0x1e0 in force): once the hitbox's left edge is at or past the bound (+0x190), the player is
//   put against it; on the ground a ground speed below the scroll speed (+0x220) becomes it, as both speeds,
//   and the push counter (+0x1d8) is cleared (with +0x218 set the player is killed, crushed by the scroll);
//   in the air an x speed below it becomes it and the ground speed 0. A sidekick is only put back while within
//   its speed plus a pixel of the bound, less the scroll speed (it may come in from beyond).
// - right (+0x1f0, bound +0x1a0) the same, mirrored, without the crush.
// - top (+0x200, bound +0x1b0): at most 20 px above the bound, the y speed cleared.
// - death: unless dead (State_Death 0x1e7ac0, State_DeathHold 0x1e7bf0), in a tube (PlayerState_Tubing 0x210ae0)
//   or already dying (+0x2fc), with a normal floor (scene +0x4c34ac 0) a player below the larger of the bottom (+0x1c0) and the
//   death bound (+0x1d0) dies (+0x2fc 1) and the bottom bound is no longer in force; with reversed gravity (2)
//   one above the smaller of the top bound and the death bound dies and the top bound is no longer in force.
// - bottom (+0x210, bound +0x1c0): at most 20 px below the bound, the y speed cleared, on the ground.
#pragma once

#include <cstdint>

namespace s3k_zone_bounds {

constexpr std::uint64_t kStateDeath = 0x1e7ac0;
constexpr std::uint64_t kStateDeathHold = 0x1e7bf0;
constexpr std::uint64_t kStateTubing = 0x210ae0;
constexpr std::uint16_t kZoneSlot = 12;

inline std::int32_t add32(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)+static_cast<std::uint32_t>(b));
}
inline std::int32_t sub32(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)-static_cast<std::uint32_t>(b));
}
inline std::int32_t abs32(std::int32_t v) {return v<0 ? sub32(0, v) : v;}
inline std::int32_t px(std::int32_t v) {return static_cast<std::int32_t>(static_cast<std::uint32_t>(v)<<16);}

/** A hitbox as the engine gives it. */
struct BoundsHitbox {
    std::int16_t left = 0, top = 0, right = 0, bottom = 0;
};

/** The player fields the bounds use. */
struct ZonePlayer {
    std::int32_t x = 0, y = 0;         // +0x8, +0xc
    std::int32_t vx = 0, vy = 0;       // +0x18, +0x1c
    std::int32_t ground_vel = 0;       // +0x34
    std::int32_t on_ground = 0;        // +0x50
    std::uint64_t state = 0;           // +0xf0
    std::int32_t push = 0;             // +0x1d8
    std::int32_t sidekick = 0;         // +0x20c
    std::int32_t crushable = 0;        // +0x218 (killed when the left bound pushes it on the ground)
    std::uint8_t death_type = 0;       // +0x2fc
};

/** The Zone static's part the bounds use (0x143db5ce0, +0x190..+0x223). */
struct ZoneStatic {
    std::int32_t player_l[4] = {}, player_r[4] = {}, player_t[4] = {}, player_b[4] = {};   // +0x190..+0x1cc
    std::int32_t death[4] = {};                                                            // +0x1d0
    std::int32_t active_l[4] = {}, active_r[4] = {}, active_t[4] = {}, active_b[4] = {};   // +0x1e0..+0x21c
    std::int32_t scroll_speed = 0;                                                         // +0x220
};

// The bounds of one player (0x200860's loop body). i: its entity slot, 0 for a sidekick (0 to 3).
inline void handle_player(ZonePlayer& p, int i, const BoundsHitbox& box, ZoneStatic& z, std::uint8_t floor_mode) {
    if (z.active_l[i]==1) {
        const std::int32_t off = sub32(0, px(box.left));
        if (p.sidekick==0||sub32(p.x, off)>sub32(sub32(sub32(z.player_l[i], z.scroll_speed), abs32(p.vx)), 0x10000)) {
            if (sub32(p.x, off)<=z.player_l[i]) {
                p.x = add32(z.player_l[i], off);
                if (p.on_ground==1) {
                    if (p.ground_vel<z.scroll_speed) {
                        p.vx = z.scroll_speed;
                        p.ground_vel = z.scroll_speed;
                        p.push = 0;
                        if (p.crushable!=0) p.death_type = 1;
                    }
                } else if (p.vx<z.scroll_speed) {
                    p.vx = z.scroll_speed;
                    p.ground_vel = 0;
                }
            }
        }
    }
    if (z.active_r[i]==1) {
        const std::int32_t off = px(box.right);
        if (p.sidekick==0||add32(p.x, off)<add32(add32(sub32(z.player_r[i], z.scroll_speed), 0x10000), abs32(p.vx))) {
            if (add32(p.x, off)>=z.player_r[i]) {
                p.x = sub32(z.player_r[i], off);
                if (p.on_ground==1) {
                    if (p.ground_vel>z.scroll_speed) {
                        p.vx = z.scroll_speed;
                        p.ground_vel = z.scroll_speed;
                        p.push = 0;
                    }
                } else if (p.vx>z.scroll_speed) {
                    p.vx = z.scroll_speed;
                    p.ground_vel = 0;
                }
            }
        }
    }
    if (z.active_t[i]==1&&sub32(p.y, 0x140000)<z.player_t[i]) {
        p.y = add32(z.player_t[i], 0x140000);
        p.vy = 0;
    }
    if (p.state!=kStateDeathHold&&p.state!=kStateDeath&&p.death_type==0&&p.state!=kStateTubing) {
        if (floor_mode==0) {
            const std::int32_t limit = z.player_b[i]>z.death[i] ? z.player_b[i] : z.death[i];
            if (p.y>limit) {
                p.death_type = 1;
                z.active_b[i] = 0;
            }
        } else if (floor_mode==2) {
            const std::int32_t limit = z.player_t[i]<z.death[i] ? z.player_t[i] : z.death[i];
            if (p.y<limit) {
                p.death_type = 1;
                z.active_t[i] = 0;
            }
        }
    }
    if (z.active_b[i]==1&&add32(p.y, 0x140000)>z.player_b[i]) {
        p.y = sub32(z.player_b[i], 0x140000);
        p.vy = 0;
        p.on_ground = 1;
    }
}

// 0x200860: every active player (the engine's loop), with its slot and hitbox from the engine.
//   Engine: for_each_active_player(f(ZonePlayer&)), slot_of(ZonePlayer&) -> uint16,
//           hitbox_of(ZonePlayer&) -> BoundsHitbox (frame hitbox 0, or the empty default)
template <class Engine>
inline void handle_bounds(ZoneStatic& z, std::uint8_t floor_mode, Engine& e) {
    e.for_each_active_player([&](ZonePlayer& p) {
        const int i = p.sidekick==0 ? e.slot_of(p) : 0;
        const BoundsHitbox box = e.hitbox_of(p);
        handle_player(p, i, box, z, floor_mode);
    });
}

}  // namespace s3k_zone_bounds
