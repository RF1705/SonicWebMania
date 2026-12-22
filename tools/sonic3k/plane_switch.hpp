// Sonic 3 & Knuckles (Sonic Origins): the PlaneSwitch object, which switches the players' collision plane and
// draw group as they pass it.
//
// Portable core reconstructed from the behaviour of SonicOrigins.exe (registered at 0x140034d6a, entity 0x90 bytes,
// static 0x143db5900 of 6 bytes, its sprites in +4):
//   0x1d7640  Create (0x1d75f0 reads SceneInfo's entity): the sprite's animation 0 (SetSpriteAnimation +0x388); out
//             of the editor (SceneInfo +0x2c not 1) active in bounds (4), the update range |size * Sin256(angle)
//             << 11| + 32 px wide and |size * Cos256(angle) << 11| + 32 px high, hidden, in the Zone's objects'
//             draw group (+0x262), the angle negated as a byte (+0x6c); with the debug viewer (0x1b1110) active 2
//   0x1d7bc0  Update (0x1d75b0): visible while DebugMode (+0x2230) is 1; for each active Player, then each
//             active entity of the class whose static is 0x143fba2c8 (CompItem): its position turned about the
//             switch and its velocity about the origin by the negated angle (0x1fdf00: by Sin256 and Cos256, of the
//             offsets >> 8); if onPath (+0x68) lets it (0 always, 1 on the ground, 2 in the air, else never) and
//             it is within 24 px across and size * 8 px along (|dx| < 0x180000, |dy| < size << 19), its turned x plus
//             its turned x speed decides the side: left of the switch the plane is flags bit 1 and the draw group
//             the high one if flags bit 0, right of it bit 3 and bit 2. The players' draw groups are the Zone's
//             +0x260 (low) and +0x261 (high), the others' +0x25e + 1 and +0x25f.
//   0x1d7af0  Serialize: flags (+0x60), size (+0x64), angle (+0x28), all int32, and onPath (+0x68, uint8)
//   0x1d7610  Draw (0x1d7780, for DebugMode) and the StageLoad 0x1d7b90 (an obfuscated jump, its sprites) are
//             left to the engine.
// Create and Update end in the debug viewer's hook 0x1b1230, which does nothing without it (0x143fba480,
// 0x143db5048); that is left out.
#pragma once

#include <cstdint>

namespace s3k_plane_switch {

struct PlaneSwitchEntity {
    std::int32_t x = 0, y = 0;                         // +0x8, +0xc
    std::int32_t update_range_x = 0, update_range_y = 0;   // +0x20, +0x24
    std::int32_t angle = 0;                            // +0x28
    std::uint8_t active = 0;                           // +0x54
    std::uint8_t draw_group = 0;                       // +0x57
    std::uint8_t visible = 0;                          // +0x5d
    std::int32_t flags = 0;                            // +0x60
    std::int32_t size = 0;                             // +0x64
    std::uint8_t on_path = 0;                          // +0x68
    std::int32_t neg_angle = 0;                        // +0x6c
};

/** What the switch reads and sets on a passing entity. */
struct Passer {
    std::int32_t x = 0, y = 0;            // +0x8, +0xc
    std::int32_t vel_x = 0, vel_y = 0;    // +0x18, +0x1c
    std::int32_t on_ground = 0;           // +0x50
    std::uint8_t draw_group = 0;          // +0x57
    std::uint8_t collision_plane = 0;     // +0x59
};

struct ZoneGroups {
    std::uint8_t g25e = 0, g25f = 0, g260 = 0, g261 = 0, g262 = 0;   // Zone static +0x25e..+0x262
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
inline std::int32_t distance32(std::int32_t a, std::int32_t b) {
    const std::int32_t d = sub32(a, b);
    return d>=0 ? d : sub32(b, a);
}
inline std::int32_t abs_range(std::int32_t size, std::int32_t trig) {
    const std::int32_t v = static_cast<std::int32_t>(static_cast<std::uint32_t>(mul32(size, trig)) << 11);
    return v<0 ? sub32(0, v) : v;
}

/** 0x1fdf00: @p px, @p py turned about @p cx, @p cy by @p angle (Sin256 and Cos256 of it, the offsets >> 8). */
template <class Engine>
inline void rotate(std::int32_t& px, std::int32_t& py, std::int32_t cx, std::int32_t cy, std::int32_t angle,
                   Engine& engine) {
    const std::int32_t dx = sub32(px, cx) >> 8, dy = sub32(py, cy) >> 8;
    px = add32(add32(mul32(engine.cos256(angle), dx), cx), mul32(dy, engine.sin256(angle)));
    py = add32(sub32(mul32(engine.cos256(angle), dy), mul32(dx, engine.sin256(angle))), cy);
}
}  // namespace detail

/** 0x1d7640, Create (out of the editor; the animation is the engine's). */
template <class Engine>
inline void create(PlaneSwitchEntity& self, const ZoneGroups& zone, Engine& engine) {
    self.active = 4;
    self.update_range_x = detail::add32(detail::abs_range(self.size, engine.sin256(self.angle)), 0x200000);
    self.update_range_y = detail::add32(detail::abs_range(self.size, engine.cos256(self.angle)), 0x200000);
    self.visible = 0;
    self.draw_group = zone.g262;
    self.neg_angle = static_cast<std::uint8_t>(-static_cast<std::uint32_t>(self.angle));
}

/** One passing entity: @p low and @p high are the draw groups it takes. */
template <class Engine>
inline void pass(const PlaneSwitchEntity& self, Passer& p, std::uint8_t low, std::uint8_t high, Engine& engine) {
    std::int32_t px = p.x, py = p.y, vx = p.vel_x, vy = p.vel_y;
    detail::rotate(px, py, self.x, self.y, self.neg_angle, engine);
    detail::rotate(vx, vy, 0, 0, self.neg_angle, engine);
    if (self.on_path==1) {
        if (p.on_ground!=1) return;
    } else if (self.on_path==2) {
        if (p.on_ground!=0) return;
    } else if (self.on_path!=0) {
        return;
    }
    if (detail::distance32(px, self.x)>=0x180000) return;
    if (detail::distance32(py, self.y)>=static_cast<std::int32_t>(static_cast<std::uint32_t>(self.size) << 19)) return;
    if (detail::add32(px, vx)<self.x) {
        p.collision_plane = (self.flags >> 1)&1;
        p.draw_group = (self.flags&1) ? high : low;
    } else {
        p.collision_plane = (self.flags >> 3)&1;
        p.draw_group = (self.flags&4) ? high : low;
    }
}

/** 0x1d7bc0, Update. The engine's for_each_passer(kind, f) calls f(Passer&) for each active entity of the Player
 * class (kind 0), then of the CompItem class (kind 1); a change to the Passer is written back. */
template <class Engine>
inline void update(PlaneSwitchEntity& self, const ZoneGroups& zone, bool debug_mode, Engine& engine) {
    self.visible = debug_mode ? 1 : 0;
    engine.for_each_passer(0, [&](Passer& p) { pass(self, p, zone.g260, zone.g261, engine); });
    engine.for_each_passer(1, [&](Passer& p) {
        pass(self, p, static_cast<std::uint8_t>(zone.g25e+1), zone.g25f, engine);
    });
}

}  // namespace s3k_plane_switch
