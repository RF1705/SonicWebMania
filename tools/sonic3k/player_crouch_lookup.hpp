#pragma once
// Sonic 3 & Knuckles (Origins) Player: State_Crouch (0x1e74e0) and State_LookUp (0x1eb2f0),
// reconstructed from the behaviour of SonicOrigins.exe. Calls into routines covered elsewhere
// (ground movement 0x1dec10, jump start 0x1ddbb0, State_Ground 0x1ea160) go through the Engine.
//
// Engine requirements (template parameter):
//   void set_animation(T&, std::uint16_t ani_frames, std::uint16_t animation, bool force, std::int32_t frame);
//   void ground_movement(CrouchPlayer&);   // 0x1dec10
//   void jump_start(CrouchPlayer&);        // 0x1ddbb0
//   void state_ground(CrouchPlayer&);      // 0x1ea160, called directly when standing up
//   void run_state(CrouchPlayer&, std::uint64_t callback);   // slot runner 0x1400ad8f0
//   SpindashDust& spawn_spindash_dust(CrouchPlayer&, std::uint16_t class_id, std::int32_t x, std::int32_t y);
//   std::int32_t play_sfx(std::uint16_t sfx);   // API +0x4d0 (loop 0, priority 0xff)
#include <cstdint>
#include "player_roll_spindash.hpp"
namespace s3k_player {

constexpr std::uint64_t kStateCrouch = 0x1e74e0;   // State_Crouch
constexpr std::uint64_t kStateLookUp = 0x1eb2f0;   // State_LookUp

struct CrouchPlayer {
    std::int32_t x = 0, y = 0;         // +0x8, +0xc
    std::int32_t rotation = 0;         // +0x30
    std::int32_t ground_speed = 0;     // +0x34
    std::uint8_t draw_group = 0;       // +0x57
    StateSlot state;                   // +0xf0
    StateSlot air_state;               // +0x100
    StateSlot gravity_state;           // +0x120
    bool has_linked = false;           // +0x130 non-null (the camera)
    std::int32_t camera_offset = 0;    // camera +0xb0 (vertical look offset)
    std::int32_t frame_id = 0;         // +0x140
    std::uint16_t animation = 0;       // +0x144
    std::uint16_t anim_speed = 0;      // +0x148
    std::uint16_t ani_frames = 0;      // +0x190
    std::int32_t look_timer = 0;       // +0x1ac
    std::int32_t charge = 0;           // +0x1b4
    std::int32_t charge_count = 0;     // +0x1b8
    std::int32_t swap_inputs = 0;      // +0x1e4
    std::int32_t input_up = 0;         // +0x2a8
    std::int32_t input_down = 0;       // +0x2ac
    std::int32_t input_left = 0;       // +0x2b0
    std::int32_t input_right = 0;      // +0x2b4
    std::int32_t jump_press = 0;       // +0x2b8
    StateSlot up_jump;                 // +0x2d8, run instead of the jump when looking up
    std::int32_t field_36c = 0;        // +0x36c (nonzero: animated stand-up)
};

struct CrouchScene {
    std::uint8_t floor_mode = 0;       // scene +0x4c34ac
    std::int16_t look_delay = 0;       // Player static +0x12c4 (State_LookUp)
    std::int16_t look_limit = 0;       // Player static +0x12c6 (State_LookUp)
    std::uint16_t sfx_charge = 0;      // Player static +0x1250
    std::uint16_t dust_class = 0;      // Dust static +0
    std::uint16_t dust_frames = 0;     // Dust static +4
};

// Shared start of both states: +0x30 = 0x80 when the inputs are swapped (+0x1e4 == 1).
inline void crouch_lookup_common(CrouchPlayer& p) {
    if (p.swap_inputs==1) p.rotation = 0x80;
}

// Camera pan: +2 per update toward +limit (down) or -limit (up); swapped inputs or floor mode 2 reverse it.
inline void crouch_lookup_pan(CrouchPlayer& p, std::uint8_t floor_mode, std::int32_t limit, bool look_down) {
    if (!p.has_linked) return;
    const bool normal = p.swap_inputs==0&&floor_mode!=2;
    if (normal==look_down) {
        if (p.camera_offset<limit) p.camera_offset = rs_add(p.camera_offset, 2);
    } else {
        if (p.camera_offset>-limit) p.camera_offset = rs_sub(p.camera_offset, 2);
    }
}

// Standing up when the button is released.
template <class Engine>
inline void crouch_lookup_release(CrouchPlayer& p, std::uint16_t anim_speed, bool any_input, Engine& engine) {
    if (p.field_36c!=0) {   // the crouch / look animation runs back, State_Ground once it is done or on input
        p.anim_speed = anim_speed;
        if (p.frame_id==0||any_input) state_set(p.state, kStateGround);
        return;
    }
    state_set(p.state, kStateGround);
    engine.set_animation(p, p.ani_frames, kAnimIdle, true, 0);
    engine.state_ground(p);
}

// 0x1e74e0: State_Crouch.
template <class Engine>
inline void state_crouch(CrouchPlayer& p, const CrouchScene& scene, Engine& engine) {
    crouch_lookup_common(p);
    p.input_left = 0;
    p.input_right = 0;
    engine.ground_movement(p);
    state_set(p.gravity_state, kGravityFalse);
    state_set(p.air_state, kStateAir);
    if (p.input_down!=1) {
        if (p.field_36c!=0) {
            crouch_lookup_release(p, 0x80, p.input_left!=0||p.input_right!=0, engine);
            if (p.jump_press==1) engine.jump_start(p);
            return;
        }
        crouch_lookup_release(p, 0x80, false, engine);
        return;
    }
    engine.set_animation(p, p.ani_frames, kAnimCrouch, false, 1);
    if (p.frame_id==4) p.anim_speed = 0;   // hold the last crouch frame
    if (p.look_timer<0x3c) ++p.look_timer;
    else crouch_lookup_pan(p, scene.floor_mode, 0x60, true);
    if (p.jump_press!=1) return;
    // Spindash start: dust cloud, Spindash animation, charge cleared, charge sound, speed 0.
    SpindashDust& d = engine.spawn_spindash_dust(p, scene.dust_class, p.x, p.y);
    engine.set_animation(d, scene.dust_frames, 1, true, 0);
    state_set(d.state, kDustSpinDash);
    d.draw_group = p.draw_group;
    engine.set_animation(p, p.ani_frames, kAnimSpindash, true, 0);
    state_set(p.state, kStateSpindash);
    p.charge = 0;
    p.charge_count = 0;
    engine.play_sfx(scene.sfx_charge);
    p.ground_speed = 0;
}

// 0x1eb2f0: State_LookUp.
template <class Engine>
inline void state_lookup(CrouchPlayer& p, const CrouchScene& scene, Engine& engine) {
    crouch_lookup_common(p);
    state_set(p.gravity_state, kGravityFalse);
    state_set(p.air_state, kStateAir);
    if (p.input_up!=1) {
        if (p.field_36c!=0) {
            engine.ground_movement(p);
            p.anim_speed = 0x40;
            if (p.jump_press==1) {engine.jump_start(p);return;}
            crouch_lookup_release(p, 0x40, p.input_left==1||p.input_right==1, engine);
            return;
        }
        crouch_lookup_release(p, 0x40, false, engine);
        return;
    }
    engine.set_animation(p, p.ani_frames, kAnimLookUp, false, 1);
    p.input_left = 0;
    p.input_right = 0;
    engine.ground_movement(p);
    if (p.frame_id==5) p.anim_speed = 0;   // hold the last look-up frame
    if (p.look_timer<scene.look_delay) ++p.look_timer;
    else crouch_lookup_pan(p, scene.floor_mode, scene.look_limit, false);
    if (p.jump_press!=1) return;
    if (p.up_jump.callback!=0) state_run(p.up_jump, p, engine);   // e.g. a character's up + jump move
    else engine.jump_start(p);
}

}  // namespace s3k_player
