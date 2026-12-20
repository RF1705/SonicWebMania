#pragma once
// Sonic 3 & Knuckles (Sonic Origins) player physics values, reconstructed from the behaviour of
// SonicOrigins.exe:
//   0x1e5670 Player_UpdatePhysicsState(player)   (20 callers)
// It copies one row of the character's physics table into the player's movement fields, chosen by
// underwater, super form and speed shoes (or the competition rows in game mode 3), with the gravity,
// and adjusts them for slow-down (+0x1c8 negative) and the +0x1e8 flag.
//
// The tables live in the Player static: the class's static initialiser (0x1d8270, reached from
// 0x1d7f2e) fills them with the constants below. Sonic at Player static +0x4, Tails +0x164,
// Knuckles +0x2c4, Amy +0x624; each 8 rows of 8 values (row = underwater | super << 1 | shoes << 2),
// followed by 3 competition rows (+0x100: normal, shoes, slow-down). Every other character uses
// Sonic's. Values are 16.16 fixed point.
#include <cstdint>
#include <initializer_list>

namespace s3k_player_physics {

// top speed, acceleration, friction, air acceleration, +0x230, deceleration, roll friction (row: +0x238),
// jump strength, jump cap
using Row = std::int32_t[8];

struct Table {
    Row rows[8];
    Row competition[3];
};

constexpr Table SONIC = {{
    {0x60000, 0xc00, 0x1800, 0x600, 0x8000, 0x600, 0x68000, -0x40000},
    {0x30000, 0x600, 0xc00, 0x300, 0x4000, 0x300, 0x38000, -0x20000},
    {0xa0000, 0x3000, 0x6000, 0x1800, 0x10000, 0x600, 0x80000, -0x40000},
    {0x50000, 0x1800, 0x3000, 0xc00, 0x8000, 0x300, 0x38000, -0x20000},
    {0xc0000, 0x1800, 0x3000, 0xc00, 0x8000, 0x600, 0x68000, -0x40000},
    {0x60000, 0xc00, 0x1800, 0x600, 0x4000, 0x300, 0x38000, -0x20000},
    {0xc0000, 0x1800, 0x3000, 0xc00, 0x8000, 0x600, 0x80000, -0x40000},
    {0x60000, 0xc00, 0x1800, 0x600, 0x4000, 0x300, 0x38000, -0x20000},
}, {
    {0x60000, 0x1000, 0x1800, 0x600, 0x2000, 0x600, 0x68000, -0x40000},
    {0xc0000, 0x1800, 0x1800, 0x600, 0x8000, 0x600, 0x68000, -0x40000},
    {0x30000, 0x800, 0x1800, 0x600, 0x2000, 0x600, 0x68000, -0x40000},
}};

constexpr Table TAILS = {{
    {0x60000, 0xc00, 0x1800, 0x600, 0x8000, 0x600, 0x68000, -0x40000},
    {0x30000, 0x600, 0xc00, 0x300, 0x4000, 0x300, 0x38000, -0x20000},
    {0xa0000, 0x3000, 0x6000, 0x1800, 0x10000, 0x600, 0x80000, -0x40000},
    {0x50000, 0x1800, 0x3000, 0xc00, 0x8000, 0x300, 0x38000, -0x20000},
    {0xc0000, 0x1800, 0x3000, 0xc00, 0x8000, 0x600, 0x68000, -0x40000},
    {0x60000, 0xc00, 0x1800, 0x600, 0x4000, 0x300, 0x38000, -0x20000},
    {0xc0000, 0x1800, 0x3000, 0xc00, 0x8000, 0x600, 0x80000, -0x40000},
    {0x60000, 0xc00, 0x1800, 0x600, 0x4000, 0x300, 0x38000, -0x20000},
}, {
    {0x4c000, 0x1c00, 0x1800, 0x600, 0x7000, 0x600, 0x68000, -0x40000},
    {0xc0000, 0x1800, 0x1800, 0x600, 0x8000, 0x600, 0x68000, -0x40000},
    {0x30000, 0x800, 0x1800, 0x600, 0x2000, 0x600, 0x68000, -0x40000},
}};

constexpr Table KNUCKLES = {{
    {0x60000, 0xc00, 0x1800, 0x600, 0x8000, 0x600, 0x60000, -0x40000},
    {0x30000, 0x600, 0xc00, 0x300, 0x4000, 0x300, 0x30000, -0x20000},
    {0xa0000, 0x3000, 0x6000, 0x1800, 0x10000, 0x600, 0x60000, -0x40000},
    {0x50000, 0x1800, 0x3000, 0xc00, 0x8000, 0x300, 0x30000, -0x20000},
    {0xc0000, 0x1800, 0x3000, 0xc00, 0x8000, 0x600, 0x60000, -0x40000},
    {0x60000, 0xc00, 0x1800, 0x600, 0x4000, 0x300, 0x30000, -0x20000},
    {0xc0000, 0x1800, 0x3000, 0xc00, 0x8000, 0x600, 0x60000, -0x40000},
    {0x60000, 0xc00, 0x1800, 0x600, 0x8000, 0x300, 0x30000, -0x20000},   // 0x8000, unlike the others
}, {
    {0x58000, 0x1000, 0x1800, 0x600, 0x10d88, 0x600, 0x60000, -0x40000},
    {0xc0000, 0x1800, 0x1800, 0x600, 0x8000, 0x600, 0x60000, -0x40000},
    {0x30000, 0x800, 0x1800, 0x600, 0x2000, 0x600, 0x60000, -0x40000},
}};

constexpr Table AMY = {{
    {0x60000, 0xc00, 0x1800, 0x600, 0x8000, 0x600, 0x68000, -0x40000},
    {0x30000, 0x600, 0xc00, 0x300, 0x4000, 0x300, 0x38000, -0x20000},
    {0xa0000, 0x3000, 0x6000, 0x1800, 0x10000, 0x600, 0x80000, -0x40000},
    {0x50000, 0x1800, 0x3000, 0xc00, 0x8000, 0x300, 0x38000, -0x20000},
    {0xc0000, 0x1800, 0x3000, 0xc00, 0x8000, 0x600, 0x68000, -0x40000},
    {0x60000, 0xc00, 0x1800, 0x600, 0x4000, 0x300, 0x38000, -0x20000},
    {0xc0000, 0x1800, 0x3000, 0xc00, 0x8000, 0x600, 0x80000, -0x40000},
    {0x60000, 0xc00, 0x1800, 0x600, 0x4000, 0x300, 0x38000, -0x20000},
}, {
    {0x58000, 0x1000, 0x1800, 0x600, 0x10d88, 0x600, 0x68000, -0x40000},
    {0xc0000, 0x1800, 0x1800, 0x600, 0x8000, 0x600, 0x68000, -0x40000},
    {0x30000, 0x800, 0x1800, 0x600, 0x2000, 0x600, 0x68000, -0x40000},
}};

struct PhysicsPlayer {
    std::int32_t character_id = 0;      // +0x1a8 (1 Sonic, 2 Tails, 4 Knuckles, 8 Amy)
    std::int32_t speed_shoes = 0;       // +0x1c8 (positive: speed shoes, negative: slowed down)
    std::int32_t underwater = 0;        // +0x1dc
    std::int32_t field_1e8 = 0;         // +0x1e8 (1: everything a little slower)
    std::int32_t super_state = 0;       // +0x1f4 (2: super form)
    std::int32_t top_speed = 0;         // +0x220
    std::int32_t acceleration = 0;      // +0x224
    std::int32_t friction = 0;          // +0x228
    std::int32_t air_acceleration = 0;  // +0x22c
    std::int32_t field_230 = 0;         // +0x230
    std::int32_t deceleration = 0;      // +0x234
    std::int32_t roll_friction = 0;     // +0x238
    std::int32_t roll_deceleration = 0; // +0x23c
    std::int32_t gravity = 0;           // +0x240
    std::int32_t jump_strength = 0;     // +0x248
    std::int32_t jump_cap = 0;          // +0x24c
};

struct PhysicsContext {
    std::int32_t game_mode = 0;         // scene +0 (3: competition)
    std::uint8_t floor_mode = 0;        // scene +0x4c34ac (1 and 2: gravity reversed)
    std::uint8_t scene_flags = 0;       // scene +0x4c33f0 (bit 3: competition uses the normal rows)
};

// The four tables as the Player static holds them (filled by 0x1d8270).
struct Tables {
    const Table* sonic = &SONIC;
    const Table* tails = &TAILS;
    const Table* knuckles = &KNUCKLES;
    const Table* amy = &AMY;
};

inline const Table& table_for(std::int32_t character, const Tables& t) {
    return character==2 ? *t.tails : character==4 ? *t.knuckles : character==8 ? *t.amy : *t.sonic;
}

namespace detail {
// (int)((float)v * f), truncating as cvttss2si does; out of range gives INT32_MIN like the instruction.
inline std::int32_t scale(std::int32_t v, float f) {
    const float x = static_cast<float>(v)*f;
    if (!(x>=-2147483648.0f && x<2147483648.0f)) return INT32_MIN;
    return static_cast<std::int32_t>(x);
}

inline void load(PhysicsPlayer& p, const Row& r) {
    p.top_speed = r[0];
    p.acceleration = r[1];
    p.friction = r[1];
    p.air_acceleration = r[2];
    p.field_230 = r[3];
    p.deceleration = r[4];
    p.roll_friction = r[5];
    p.jump_strength = r[6];
    p.jump_cap = r[7];
    p.roll_deceleration = 0x2000;
}

inline void scale_all(PhysicsPlayer& p, float f) {
    for (std::int32_t* v : {&p.top_speed, &p.acceleration, &p.friction, &p.air_acceleration, &p.field_230,
                            &p.deceleration, &p.roll_friction, &p.jump_strength, &p.jump_cap, &p.roll_deceleration,
                            &p.gravity})
        *v = scale(*v, f);
}
}  // namespace detail

// 0x1e5670
inline void update_physics_state(PhysicsPlayer& p, const PhysicsContext& c, const Tables& tables = Tables()) {
    const Table& t = table_for(p.character_id, tables);
    const std::int32_t shoes = p.speed_shoes;
    if (c.game_mode==3) {   // competition
        p.gravity = 0x3800;
        if (c.scene_flags&8) {
            detail::load(p, t.rows[0]);
            if (shoes>0) detail::scale_all(p, 1.25f);
            else if (shoes<0) detail::scale_all(p, 0.75f);
        } else {
            detail::load(p, t.competition[shoes>0 ? 1 : shoes<0 ? 2 : 0]);
            detail::scale_all(p, 1.5f);
        }
        return;
    }
    std::int32_t row = 0;
    if (p.underwater) {
        row = 1;
        p.gravity = shoes<0 ? 0x2000 : 0x1000;
    } else {
        p.gravity = shoes>=0 ? 0x3800 : 0x5800;
    }
    int friction_shift = 0;
    if (p.super_state==2) {
        row |= 2;
        friction_shift = 2;
    }
    if (shoes>0) {
        row |= 4;
        friction_shift = 1;
    }
    if (static_cast<std::uint8_t>(c.floor_mode-1)<=1) p.gravity = -p.gravity;
    const Row& r = t.rows[row];
    detail::load(p, r);
    p.friction = r[1]>>friction_shift;
    if (shoes<0) {   // slowed down: half speed (friction, jump strength and cap stay)
        p.top_speed >>= 1;
        p.acceleration >>= 1;
        p.air_acceleration >>= 1;
        p.field_230 >>= 1;
        p.deceleration >>= 1;
        p.roll_friction >>= 1;
    }
    if (p.field_1e8==1) {
        p.top_speed -= p.top_speed>>3;
        p.acceleration -= p.acceleration>>4;
        p.air_acceleration -= p.air_acceleration>>4;
        p.jump_strength -= p.jump_strength>>3;
        p.jump_cap -= p.jump_cap>>3;
    }
}

}  // namespace s3k_player_physics
