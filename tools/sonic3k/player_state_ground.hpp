#pragma once
// Sonic 3 & Knuckles (Origins) Player: State_Ground (0x1ea160) and the roll start 0x1de460.
// Reconstructed from the behaviour of SonicOrigins.exe. State_Ground is a dispatcher: the
// routines it calls are reached through the Engine so an integration can pass its own player
// object to the verified cores (player_ground_logic.hpp, player_jump_logic.hpp) and to the
// ground animation selection 0x1e0e00, which is not reconstructed yet.
//
// Engine requirements (template parameter):
//   void smooth_rotation(P&);    // 0x1e5530, player_ground_logic.hpp
//   void ground_movement(P&);    // 0x1dec10, player_ground_logic.hpp
//   void ground_animation(P&);   // 0x1e0e00
//   void jump_start(P&);         // 0x1ddbb0, player_jump_logic.hpp (sets p.jumping)
//   void roll_start(P&);         // 0x1de460, roll_start() below
//   void set_animation(P&, std::uint16_t ani_frames, std::uint16_t animation, bool force, std::int32_t frame);
//   void play_sfx(std::uint16_t sfx);
#include <cstdint>
#include "player_state_air.hpp"
namespace s3k_player {

constexpr std::uint64_t kStateCrouch = 0x1e74e0;   // State_Crouch
constexpr std::uint64_t kStateLookUp = 0x1eb2f0;   // State_LookUp
constexpr std::uint64_t kStateRollCb = 0x1eba50;   // State_Roll
constexpr std::uint64_t kStateAirCb = 0x1e63a0;    // State_Air

struct GroundStatePlayer {
    std::int32_t angle = 0;            // +0x28
    std::int32_t ground_speed = 0;     // +0x34
    std::int32_t on_ground = 0;        // +0x50
    std::uint8_t collision_mode = 0;   // +0x5a
    StateSlot state;                   // +0xf0
    StateSlot gravity_state;           // +0x120
    std::int32_t frame_id = 0;         // +0x140
    std::uint16_t animation = 0;       // +0x144
    std::uint16_t anim_speed = 0;      // +0x148
    std::uint16_t ani_frames = 0;      // +0x190
    std::int32_t field_1ac = 0, field_1b0 = 0;   // +0x1ac (cleared as one 64-bit store)
    std::int32_t push = 0;             // +0x1d8 counts frames pushing against a wall while stopped
    std::int32_t swap_inputs = 0;      // +0x1e4
    std::int32_t jumping = 0;          // +0x1f0
    std::int32_t field_36c = 0, field_370 = 0;   // +0x36c/+0x370 both zero: ground animation runs
    std::int32_t input_up = 0;         // +0x2a8
    std::int32_t input_down = 0;       // +0x2ac
    std::int32_t input_left = 0;       // +0x2b0
    std::int32_t input_right = 0;      // +0x2b4
    std::int32_t jump_press = 0;       // +0x2b8
};

inline std::int32_t ground_abs(std::int32_t v) {
    return v<0 ? static_cast<std::int32_t>(0u-static_cast<std::uint32_t>(v)) : v;
}

// Is the surface flat enough to look up or crouch? Angle window per floor mode.
inline bool ground_level_for_floor(std::int32_t angle, std::uint8_t floor_mode) {
    const std::uint32_t a = static_cast<std::uint32_t>(angle);
    switch (floor_mode) {
    case 0: return a-0x20u>0xc0u;   // within 0x20 of 0 (0..0x1f, 0xe1..0xff)
    case 1: return a-0x21u<=0x3eu;
    case 2: return a-0x61u<=0x3eu;
    case 3: return a-0xa1u<=0x3eu;
    default: return false;
    }
}

// 0x1ea160: State_Ground. floor_mode is scene +0x4c34ac, sfx_roll the id at Player static +0x124e.
template <class P, class Engine>
inline void state_ground(P& p, std::uint8_t floor_mode, std::uint16_t sfx_roll, Engine& engine) {
    if (p.on_ground==0) {   // left the ground: airborne state and gravity
        state_set(p.state, kStateAirCb);
        state_set(p.gravity_state, kGravityTrue);
        return;
    }
    // Push counter: grows while holding toward a wall at a standstill.
    const std::int32_t gs = p.ground_speed;
    if (gs==0) {
        if (p.input_left==1) --p.push;
        else if (p.input_right==1) ++p.push;
        else p.push = 0;
    } else if ((p.input_left==0&&p.input_right==0)||ground_abs(gs)>0x10000) {
        p.push = 0;
    }
    if (p.collision_mode!=floor_mode) p.push = 0;
    engine.smooth_rotation(p);
    engine.ground_movement(p);
    state_set(p.gravity_state, kGravityFalse);
    if (p.field_370==0&&p.field_36c==0) engine.ground_animation(p);

    if (p.jump_press==1) {
        if (p.state.callback!=kStateGround) return;
        engine.jump_start(p);
        if (p.jumping==0) {p.field_1ac = 0;p.field_1b0 = 0;}
        return;
    }
    const std::int32_t speed = p.ground_speed;   // after the movement
    const std::uint64_t st = p.state.callback;
    if (ground_abs(speed)>=(st==kStateCrouch ? 0x20000 : 0x10000)) {
        // Moving: holding down alone starts a roll.
        if (p.input_left==0&&p.input_right==0&&p.input_down==1&&st==kStateGround) {
            engine.roll_start(p);
            engine.play_sfx(sfx_roll);
        }
        return;
    }
    if (st!=kStateGround) return;
    if (!(p.swap_inputs!=0&&p.angle==0x80)) {
        if (p.collision_mode!=floor_mode||!ground_level_for_floor(p.angle, floor_mode)) return;
    }
    std::uint64_t next;
    if (p.input_up!=0&&speed==0) {
        engine.set_animation(p, p.ani_frames, kAnimLookUp, true, 1);
        next = kStateLookUp;
    } else if (p.input_down!=0&&ground_abs(speed)<0x10000) {
        engine.set_animation(p, p.ani_frames, kAnimCrouch, true, 1);
        next = kStateCrouch;
    } else {
        return;
    }
    p.field_1ac = 0;p.field_1b0 = 0;
    state_set(p.state, next);
}

struct RollPlayer {
    std::int32_t x = 0, y = 0;         // +0x8, +0xc (16.16)
    std::uint8_t collision_mode = 0;   // +0x5a
    StateSlot state;                   // +0xf0
    bool has_linked = false;           // +0x130 non-null
    std::int32_t linked_c4 = 0;        // linked entity +0xc4
    std::int32_t frame_id = 0;         // +0x140
    std::uint16_t animation = 0;       // +0x144
    std::uint16_t anim_speed = 0;      // +0x148
    std::uint16_t ani_frames = 0;      // +0x190
    std::int32_t push = 0;             // +0x1d8
    std::int32_t jump_offset = 0;      // +0x214
};

// 0x1de460: roll start. The ball is lower than the standing sprite: the position moves by the
// jump offset toward the surface (collision mode 0 floor, 1 right wall, 2 ceiling, 3 left wall).
template <class Engine>
inline void roll_start(RollPlayer& p, Engine& engine) {
    engine.set_animation(p, p.ani_frames, kAnimJump, false, 0);
    const auto add = [](std::int32_t a, std::int32_t b) {
        return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)+static_cast<std::uint32_t>(b));
    };
    const std::int32_t off = p.jump_offset;
    switch (p.collision_mode) {
    case 0: p.y = add(p.y, off);if (p.has_linked) p.linked_c4 = off;break;
    case 1: p.x = add(p.x, off);break;
    case 2:
        p.y = add(p.y, static_cast<std::int32_t>(0u-static_cast<std::uint32_t>(off)));
        if (p.has_linked) p.linked_c4 = static_cast<std::int32_t>(0u-static_cast<std::uint32_t>(off));
        break;
    case 3: p.x = add(p.x, static_cast<std::int32_t>(0u-static_cast<std::uint32_t>(off)));break;
    default: break;
    }
    p.push = 0;
    state_set(p.state, kStateRollCb);
}

}  // namespace s3k_player
