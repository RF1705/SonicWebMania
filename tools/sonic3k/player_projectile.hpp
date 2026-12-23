// Sonic 3 & Knuckles (Sonic Origins): Player_ProjectileHurt (0x1de0f0), what a badnik's shot does to a player it
// touches: it bounces off a player who is protected, else it hurts the player.
//
// Portable core reconstructed from the behaviour of SonicOrigins.exe. The caller checks the touch first
// (Player_CheckCollisionTouch 0x1dff50 with the shot's hitbox). The shot bounces away (returns 1) when:
//   - the player has the fire, lightning or bubble shield (+0xe8 2..4);
//   - the player is character 4 in the animations 0x47, 0x49 or 0x4a;
//   - the player is character 2 in the animations 0x4b..0x4e, with the shot above (below with the gravity turned,
//     scene +0x4c34ac 2; on any other value of it at all heights);
//   - or the player's Shield entity (the slot Player static +0x1174 plus the player id +0x196, API +0x38) is in the
//     insta-shield's attack (its state +0x68 0x1f3ac0).
// The bounce: the angle from the shot to the player (ATan2 +0x198), the shot's speeds -Cos256 << 11 and -Sin256 << 11
// (+0x160, +0x158) of it, so 4 px a frame away; its interaction (+0x4c) cleared.
// Otherwise (returns 0) a player not hurt, dead or drowning (+0xf0), invincible (+0x1c4) or blinking (+0x1cc) gets
// an x speed of 2 px a frame away from the shot (left when not past it) and is hurt (Player_Hurt 0x1e3360).
#pragma once

#include <cstdint>

namespace s3k_player_projectile {

constexpr std::uint64_t kStateHurt = 0x1eaa20, kStateDeath = 0x1e7ac0, kStateDrown = 0x1e7f80,
                        kInstaShield = 0x1f3ac0;

struct ProjPlayer {
    std::int32_t x = 0, y = 0;            // +0x8, +0xc
    std::int32_t vel_x = 0;               // +0x18
    std::uint8_t shield = 0;              // +0xe8
    std::uint64_t state = 0;              // +0xf0
    std::uint16_t animation = 0;          // +0x144
    std::uint16_t player_id = 0;          // +0x196
    std::int32_t character = 0;           // +0x1a8
    std::int32_t invincible_timer = 0;    // +0x1c4
    std::int32_t blink_timer = 0;         // +0x1cc
};

struct Projectile {
    std::int32_t x = 0, y = 0;            // +0x8, +0xc
    std::int32_t vel_x = 0, vel_y = 0;    // +0x18, +0x1c
    std::int32_t interaction = 0;         // +0x4c
};

struct ProjContext {
    std::uint16_t player_count = 0;       // Player static +0x1174
    std::uint8_t gravity = 0;             // scene +0x4c34ac
};

namespace detail {
inline std::int32_t sub(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)-static_cast<std::uint32_t>(b));
}
inline std::int32_t away(std::int32_t v) {   // -v << 11
    return static_cast<std::int32_t>((0u-static_cast<std::uint32_t>(v))<<11);
}
}  // namespace detail

/** 0x1de0f0. Engine: entity_state(slot) (a pointer to the state +0x68 of the entity in the slot, or null),
 * atan2(x, y), cos256(angle), sin256(angle), hurt(p) (Player_Hurt with 0). Returns whether the shot bounced. */
template <class Engine>
inline bool projectile_hurt(ProjPlayer& p, Projectile& b, const ProjContext& c, Engine& engine) {
    const std::uint64_t* shield_state = engine.entity_state(static_cast<std::uint16_t>(c.player_count+p.player_id));
    const std::uint16_t a = p.animation;
    const bool curled = p.character==4&&(static_cast<std::uint16_t>(a-0x47)==0||static_cast<std::uint16_t>(a-0x47)==2||a==0x4a);
    bool tails = p.character==2&&(a==0x4b||a==0x4c||a==0x4d||a==0x4e);
    if (c.gravity==0) {
        if (p.y<=b.y) tails = false;
    } else if (c.gravity==2) {
        if (p.y>=b.y) tails = false;
    }
    const bool bounce = static_cast<std::uint8_t>(p.shield-2)<=2||curled||tails||
                        (shield_state!=nullptr&&*shield_state==kInstaShield);
    if (bounce) {
        const std::int32_t angle = engine.atan2(detail::sub(p.x, b.x), detail::sub(p.y, b.y));
        b.vel_x = detail::away(engine.cos256(angle));
        b.vel_y = detail::away(engine.sin256(angle));
        b.interaction = 0;
        return true;
    }
    if (p.state!=kStateHurt&&p.state!=kStateDeath&&p.state!=kStateDrown&&p.invincible_timer==0&&p.blink_timer==0) {
        p.vel_x = p.x<=b.x ? -0x20000 : 0x20000;
        engine.hurt(p);
    }
    return false;
}

}  // namespace s3k_player_projectile
