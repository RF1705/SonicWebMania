#pragma once
// Sonic 3 & Knuckles (Origins) Player: State_TubeRoll (0x1ec680) and State_TubeAirRoll (0x1ec590), reconstructed
// from the behaviour of SonicOrigins.exe. A player in a tube (a cork floor passed from below, the tube objects) rolls
// without jumping: roll movement (0x1deef0, which in State_TubeRoll keeps the player rolling one way) on the ground,
// air control (0x1deb50) and gravity (0x1e31e0) in the air, with the left and right inputs hidden while the control
// lock (+0x2a4) counts down.
//
// Engine requirements (template parameter):
//   void smooth_rotation(TubePlayer&);   // 0x1e5530
//   void roll_movement(TubePlayer&);     // 0x1deef0
//   void air_control(TubePlayer&);       // 0x1deb50
//   void gravity_true(TubePlayer&);      // 0x1e31e0
#include <cstdint>
#include "player_roll_spindash.hpp"
namespace s3k_player {

constexpr std::uint64_t kStateTubeAirRoll = 0x1ec590;   // State_TubeAirRoll

struct TubePlayer {
    std::int32_t ground_speed = 0;     // +0x34
    std::int32_t on_ground = 0;        // +0x50
    StateSlot state;                   // +0xf0
    StateSlot state_110;               // +0x110 (the state to land in)
    bool has_linked = false;           // +0x130 non-null (the camera)
    std::int32_t linked_bc = 0;        // that entity's +0xbc
    std::uint16_t anim_speed = 0;      // +0x148
    std::int32_t character_id = 0;     // +0x1a8
    std::int32_t control_lock = 0;     // +0x2a4
    std::int32_t input_left = 0;       // +0x2b0
    std::int32_t input_right = 0;      // +0x2b4
    std::int32_t apply_jump_cap = 0;   // +0x2c0
    std::int32_t field_2c4 = 0;        // +0x2c4
};

namespace tube_detail {
// The movement with left and right hidden while the control lock runs (it counts down first), then restored.
template <class F> inline void locked(TubePlayer& p, F move) {
    const std::int32_t left = p.input_left, right = p.input_right;
    if (p.control_lock>0) {
        p.input_left = p.input_right = 0;
        --p.control_lock;
    }
    move();
    p.input_left = left;
    p.input_right = right;
}
inline void clear_linked(TubePlayer& p) {
    if (p.has_linked) p.linked_bc = 0;
    p.field_2c4 = 0;
}
}  // namespace tube_detail

// 0x1ec680: State_TubeRoll: the roll movement; off the ground State_TubeAirRoll (and gravity at once), else the
// rolling animation speed (as State_Roll). No jump.
template <class Engine>
inline void state_tube_roll(TubePlayer& p, Engine& engine) {
    engine.smooth_rotation(p);
    tube_detail::locked(p, [&] { engine.roll_movement(p); });
    p.apply_jump_cap = 0;
    if (p.on_ground==0) {
        state_set(p.state, kStateTubeAirRoll);
        engine.gravity_true(p);
        return;
    }
    p.anim_speed = roll_animation_speed(p.ground_speed, p.character_id);
    tube_detail::clear_linked(p);
}

// 0x1ec590: State_TubeAirRoll: air control, State_TubeRoll as the state to land in; in the air gravity, on the
// ground State_TubeRoll.
template <class Engine>
inline void state_tube_air_roll(TubePlayer& p, Engine& engine) {
    engine.smooth_rotation(p);
    tube_detail::locked(p, [&] { engine.air_control(p); });
    p.apply_jump_cap = 0;
    state_set(p.state_110, kStateTubeRoll);
    if (p.on_ground==0) {
        engine.gravity_true(p);
        return;
    }
    state_set(p.state, kStateTubeRoll);
    tube_detail::clear_linked(p);
}

}  // namespace s3k_player
