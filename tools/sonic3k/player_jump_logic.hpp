#pragma once
// Sonic 3 & Knuckles (Origins) Player: jump start, routine 0x1ddbb0 of SonicOrigins.exe
// (called by State_Ground when jump is pressed). 16.16 fixed point, 256-step angles.
//
// Engine requirements (template parameter), in addition to those of player_state_air.hpp:
//   std::int32_t sin256(std::int32_t angle); std::int32_t cos256(std::int32_t angle);
//   void set_animation(JumpPlayer&, std::uint16_t ani_frames, std::uint16_t animation,
//                      bool force, std::int32_t frame);
//   void play_sfx(std::uint16_t sfx);   // API +0x4d0 with loop 0 and priority 0xff
#include <cstdint>
#include "player_state_air.hpp"
namespace s3k_player {

constexpr std::uint64_t kStateAir = 0x1e63a0;   // State_Air
constexpr std::uint64_t kStateRoll = 0x1eba50;  // State_Roll

struct JumpPlayer {
    std::int32_t y = 0;                // +0xc position y (16.16)
    std::int32_t vx = 0, vy = 0;       // +0x18, +0x1c
    std::int32_t angle = 0;            // +0x28
    std::int32_t ground_speed = 0;     // +0x34
    std::int32_t on_ground = 0;        // +0x50
    std::uint8_t collision_mode = 0;   // +0x5a
    std::uint8_t field_5e = 0;         // +0x5e, nonzero keeps the jump sound
    std::int32_t field_78 = 0, field_7c = 0;   // +0x78 (cleared as one 64-bit store)
    StateSlot state;                   // +0xf0
    bool has_linked = false;           // +0x130 non-null
    std::int32_t linked_b8 = 0, linked_bc = 0;   // linked entity +0xb8 / +0xbc
    std::int32_t frame_id = 0;         // +0x140 animator frame
    std::uint16_t animation = 0;       // +0x144
    std::uint16_t anim_speed = 0;      // +0x148
    std::uint16_t ani_frames = 0;      // +0x190
    std::int32_t character_id = 0;     // +0x1a8 (2 = Tails: fixed jump animation speed)
    std::int32_t field_1cc = 0;        // +0x1cc, nonzero keeps the jump sound
    std::int32_t skid_timer = 0;       // +0x1d4
    std::int32_t jumping = 0;          // +0x1f0, set to 1 by the jump
    std::int32_t field_20c = 0;        // +0x20c, nonzero (with +0x5e and +0x1cc zero) mutes it
    std::int32_t jump_offset = 0;      // +0x214 added to y when jumping off a floor
    std::int32_t jump_strength = 0;    // +0x248
    std::int32_t control_lock = 0;     // +0x2a4
    std::int32_t apply_jump_cap = 0;   // +0x2c0
    std::int32_t jump_ability = 0;     // +0x2c4 (Gravityfalse clears it)
};

inline std::int32_t jump_mul(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)*static_cast<std::uint32_t>(b));
}

// Animation speed for the jump: Tails 0x78, others 0x30 + |ground speed| * 0xf0 / 0x60000, below 0xf0.
inline std::uint16_t jump_animation_speed(std::int32_t ground_speed, std::int32_t character_id) {
    if (character_id==2) return 0x78;
    const std::int32_t a = ground_speed<0 ? jump_mul(ground_speed, -1) : ground_speed;   // abs, INT_MIN stays
    const std::int32_t q = jump_mul(a, 0xf0)/0x60000;   // signed division truncates toward zero
    const std::uint16_t s = static_cast<std::uint16_t>(q+0x30);
    return s<0xf0 ? s : std::uint16_t(0xf0);
}

// 0x1ddbb0: jump off the current surface. floor_mode is scene +0x4c34ac, sfx_jump the id at
// Player static +0x124c.
template <class Engine>
inline void jump_start(JumpPlayer& p, std::uint8_t floor_mode, std::uint16_t sfx_jump, Engine& engine) {
    const std::int32_t strength = p.jump_strength;
    p.control_lock = 0;
    p.on_ground = 0;
    p.field_78 = 0;p.field_7c = 0;
    if (p.collision_mode==0&&p.state.callback!=kStateRoll)   // standing on a floor, not rolling
        p.y = static_cast<std::int32_t>(static_cast<std::uint32_t>(p.y)+static_cast<std::uint32_t>(p.jump_offset));
    // Velocity: jump strength along the surface normal plus the ground speed along the surface.
    p.vx = jump_mul(engine.sin256(p.angle), strength);
    p.vx = static_cast<std::int32_t>(static_cast<std::uint32_t>(jump_mul(engine.cos256(p.angle), p.ground_speed))+static_cast<std::uint32_t>(p.vx))>>8;
    p.vy = jump_mul(engine.sin256(p.angle), p.ground_speed);
    p.vy = static_cast<std::int32_t>(static_cast<std::uint32_t>(p.vy)-static_cast<std::uint32_t>(jump_mul(engine.cos256(p.angle), strength)))>>8;
    if (p.has_linked) {p.linked_bc = 1;p.linked_b8 = 0x200000;}
    engine.set_animation(p, p.ani_frames, kAnimJump, false, 0);
    p.anim_speed = jump_animation_speed(p.ground_speed, p.character_id);
    p.angle = static_cast<std::int32_t>(floor_mode)<<6;
    p.collision_mode = floor_mode;
    p.skid_timer = 0;
    p.apply_jump_cap = 1;
    p.jump_ability = 1;
    if (p.field_20c==0||p.field_5e!=0||p.field_1cc!=0) engine.play_sfx(sfx_jump);
    state_set(p.state, kStateAir);
    p.jumping = 1;
}

}  // namespace s3k_player
