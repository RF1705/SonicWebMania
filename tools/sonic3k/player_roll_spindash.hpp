#pragma once
// Sonic 3 & Knuckles (Origins) Player: State_Roll (0x1eba50), roll movement (0x1deef0) and
// State_Spindash (0x1ebb40), reconstructed from the behaviour of SonicOrigins.exe.
// Calls into routines verified elsewhere (rotation smoothing, jump start, roll start, leaving
// the ground) go through the Engine, like the engine API calls.
//
// Engine requirements (template parameter), as used by each function below:
//   std::int32_t sin256(std::int32_t angle);
//   void set_animation(T&, std::uint16_t ani_frames, std::uint16_t animation, bool force, std::int32_t frame);
//   void smooth_rotation(RollStatePlayer&); void roll_movement(RollStatePlayer&);
//   void jump_start(RollStatePlayer&); void leave_ground(RollMovePlayer&);   // 0x1e5010
//   void roll_start(SpindashPlayer&);                                       // 0x1de460
//   void process_animation(SpindashPlayer&);                               // API +0x3c8
//   template <class F> void for_each_entity(std::uint16_t class_id, F f);  // API +0x18; f(state, parent)
//   SpindashDust& spawn_spindash_dust(SpindashPlayer&, std::uint16_t class_id, std::int32_t x, std::int32_t y);
//   std::int32_t play_sfx(std::uint16_t sfx);   // API +0x4d0 (loop 0, priority 0xff), returns the channel
//   void stop_sfx(std::uint16_t sfx);           // API +0x4d8
//   void set_channel_attributes(std::int32_t channel, float volume, float pan, float speed);  // API +0x4e8
//   float spindash_pitch(std::int32_t charge_count);   // Player static float table +0x1128
#include <cstdint>
#include "player_state_air.hpp"
namespace s3k_player {

constexpr std::uint64_t kStateTubeRoll = 0x1ec680;     // State_TubeRoll
constexpr std::uint64_t kDustSpinDash = 0x1c77d0;      // Dust State_SpinDash
constexpr std::uint64_t kCameraFollowY = 0x1c2560;     // Camera State_FollowY

inline std::int32_t rs_add(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)+static_cast<std::uint32_t>(b));
}
inline std::int32_t rs_sub(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)-static_cast<std::uint32_t>(b));
}
inline std::int32_t rs_mul(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)*static_cast<std::uint32_t>(b));
}
// cvttss2si: truncate toward zero, 0x80000000 when out of range.
inline std::int32_t rs_truncate(float f) {
    if (!(f>=-2147483648.0f&&f<2147483648.0f)) return static_cast<std::int32_t>(0x80000000u);
    return static_cast<std::int32_t>(f);
}

// ---------------------------------------------------------------- State_Roll
struct RollStatePlayer {
    std::int32_t ground_speed = 0;     // +0x34
    std::int32_t on_ground = 0;        // +0x50
    StateSlot state;                   // +0xf0
    StateSlot gravity_state;           // +0x120
    std::uint16_t anim_speed = 0;      // +0x148
    std::int32_t character_id = 0;     // +0x1a8
    std::int32_t jump_press = 0;       // +0x2b8
    std::int32_t apply_jump_cap = 0;   // +0x2c0
};

// Rolling animation speed: Tails 0x78, others 0x30 + |speed|*0xf0/0x60000, at most 0xf0.
inline std::uint16_t roll_animation_speed(std::int32_t ground_speed, std::int32_t character_id) {
    if (character_id==2) return 0x78;
    const std::int32_t a = ground_speed<0 ? rs_sub(0, ground_speed) : ground_speed;
    const std::uint16_t s = static_cast<std::uint16_t>(rs_mul(a, 0xf0)/0x60000+0x30);
    return s<=0xf0 ? s : std::uint16_t(0xf0);
}

// 0x1eba50: State_Roll.
template <class Engine>
inline void state_roll(RollStatePlayer& p, Engine& engine) {
    engine.smooth_rotation(p);
    engine.roll_movement(p);
    p.apply_jump_cap = 0;
    if (p.on_ground==0) {
        state_set(p.state, kStateAir);
        state_set(p.gravity_state, kGravityTrue);
        return;
    }
    p.anim_speed = roll_animation_speed(p.ground_speed, p.character_id);
    state_set(p.gravity_state, kGravityFalse);
    if (p.jump_press==1) engine.jump_start(p);
}

// ---------------------------------------------------------------- roll movement
struct RollMovePlayer {
    std::int32_t y = 0;                // +0xc
    std::int32_t angle = 0;            // +0x28
    std::int32_t ground_speed = 0;     // +0x34
    std::uint8_t flags = 0;            // +0x56 bit1 picks the forced direction in State_TubeRoll
    std::uint8_t collision_mode = 0;   // +0x5a
    StateSlot state;                   // +0xf0
    std::int32_t frame_id = 0;         // +0x140
    std::uint16_t animation = 0;       // +0x144
    std::uint16_t anim_speed = 0;      // +0x148
    std::uint16_t ani_frames = 0;      // +0x190
    std::int32_t swap_inputs = 0;      // +0x1e4
    std::int32_t jump_offset = 0;      // +0x214
    std::int32_t roll_friction = 0;    // +0x238
    std::int32_t roll_deceleration = 0;   // +0x23c
    std::int32_t input_left = 0;       // +0x2b0
    std::int32_t input_right = 0;      // +0x2b4
};

// 0x1deef0: braking, friction and slope force while rolling; stopping returns to State_Ground.
template <class Engine>
inline void roll_movement(RollMovePlayer& p, std::uint8_t floor_mode, Engine& engine) {
    const std::int32_t start = p.ground_speed;
    const std::uint8_t eff = static_cast<std::uint8_t>((floor_mode<<6)+p.angle);
    const bool swapped = p.swap_inputs==1||floor_mode==2;
    const std::int32_t back = swapped ? p.input_right : p.input_left;
    const std::int32_t fwd = swapped ? p.input_left : p.input_right;
    // Braking against the direction of travel.
    if (fwd==1&&start<0) p.ground_speed = rs_add(p.roll_deceleration, start);
    if (back==1&&p.ground_speed>0) p.ground_speed = rs_sub(p.ground_speed, p.roll_deceleration);
    // Slope force: (sin * 5 << 12) >> 8 downhill, << 10 uphill.
    auto slope = [&](int shift) {
        return static_cast<std::int32_t>(static_cast<std::uint32_t>(rs_mul(engine.sin256(eff), 5))<<shift)>>8;
    };
    std::int32_t gs = p.ground_speed;
    if (gs==0) {
        p.ground_speed = rs_add(gs, slope(12));
    } else if (gs>0) {
        p.ground_speed = rs_sub(gs, p.roll_friction);
        const int shift = engine.sin256(eff)>0 ? 12 : 10;
        p.ground_speed = rs_add(p.ground_speed, slope(shift));
        if (p.ground_speed>0x120000) p.ground_speed = 0x120000;
    } else {
        p.ground_speed = rs_add(gs, p.roll_friction);
        const int shift = engine.sin256(eff)<0 ? 12 : 10;
        p.ground_speed = rs_add(p.ground_speed, slope(shift));
        if (p.ground_speed<-0x120000) p.ground_speed = -0x120000;
    }
    gs = p.ground_speed;
    // Floor or ceiling: rolling stops once the speed reaches zero or turns (State_TubeRoll keeps 4px).
    const auto handle = [&](bool tube, std::int32_t y_sign) {
        if (tube) {
            if (static_cast<std::uint32_t>(gs)+0xffffu<=0x1fffeu)
                p.ground_speed = (p.flags&2)!=0 ? -0x40000 : 0x40000;
            return;
        }
        if (start>0 ? gs>0 : gs<0) return;
        p.ground_speed = 0;
        state_set(p.state, kStateGround);
        engine.set_animation(p, p.ani_frames, kAnimIdle, true, 0);
        p.y = y_sign>0 ? rs_add(p.y, p.jump_offset) : rs_sub(p.y, p.jump_offset);
    };
    if (p.collision_mode==0) handle(p.state.callback==kStateTubeRoll, -1);
    else if (p.collision_mode==2) handle(p.swap_inputs!=1&&p.state.callback==kStateTubeRoll, 1);
    // Walls and ceiling: below 2px the player falls off.
    if (static_cast<std::uint8_t>(eff-0x40)<=0x80&&static_cast<std::uint32_t>(p.ground_speed)+0x1ffffu<=0x3fffeu)
        engine.leave_ground(p);
}

// ---------------------------------------------------------------- State_Spindash
struct SpindashDust {
    StateSlot state;                   // +0x60
    std::uint8_t draw_group = 0;       // +0x57
    std::int32_t frame_id = 0;         // animator +0x80: frame +0x88, animation +0x8c
    std::uint16_t animation = 0;
    std::uint16_t anim_speed = 0;
};

struct SpindashPlayer {
    std::int32_t x = 0, y = 0;         // +0x8, +0xc
    std::int32_t angle = 0;            // +0x28
    std::int32_t ground_speed = 0;     // +0x34
    std::int32_t on_ground = 0;        // +0x50
    std::uint8_t flags = 0;            // +0x56 bit0 = facing left
    std::uint8_t draw_group = 0;       // +0x57
    StateSlot state;                   // +0xf0
    StateSlot air_state;               // +0x100
    bool has_linked = false;           // +0x130 non-null (the camera)
    StateSlot linked_state;            // camera +0x60
    std::int32_t frame_id = 0;         // +0x140
    std::uint16_t animation = 0;       // +0x144
    std::uint16_t anim_speed = 0;      // +0x148
    std::uint16_t ani_frames = 0;      // +0x190
    std::int32_t charge = 0;           // +0x1b4 (16.16 speed added on release, halved)
    std::int32_t charge_count = 0;     // +0x1b8 (up to 12, selects the charge pitch)
    std::int32_t camera_lag = 0;       // +0x1d0
    std::int32_t field_1e0 = 0;        // +0x1e0 nonzero skips the start-up check
    std::int32_t field_1f4 = 0;        // +0x1f4 (2: faster release)
    std::int32_t input_down = 0;       // +0x2ac
    std::int32_t jump_press = 0;       // +0x2b8
};

struct SpindashScene {
    std::int32_t zone_220 = 0;         // Zone static +0x220 (nonzero: no camera lag)
    std::int32_t scene_0 = 0;          // scene +0 (3 with bit 3 of +0x4c33f0 clear: release * 1.5)
    std::uint8_t scene_4c33f0 = 0;
    std::uint16_t sfx_charge = 0;      // Player static +0x1250
    std::uint16_t sfx_release = 0;     // Player static +0x1252
    std::uint16_t dust_class = 0;      // Dust static +0
    std::uint16_t dust_frames = 0;     // Dust static +4
};

// 0x1ebb40: State_Spindash.
template <class Engine>
inline void state_spindash(SpindashPlayer& p, const SpindashScene& scene, Engine& engine) {
    if (p.on_ground!=0&&p.field_1e0==0) {
        state_set(p.air_state, kStateAir);
        if (p.angle>=0x20) {
            state_set(p.state, kStateGround);   // too steep to spindash
        } else {
            bool found = false;   // one spindash dust per player
            engine.for_each_entity(scene.dust_class, [&](std::uint64_t state, const void* parent) {
                if (state==kDustSpinDash&&parent==&p) found = true;
            });
            if (!found) {
                SpindashDust& d = engine.spawn_spindash_dust(p, scene.dust_class, p.x, p.y);
                engine.set_animation(d, scene.dust_frames, 1, true, 0);
                state_set(d.state, kDustSpinDash);
                d.draw_group = p.draw_group;
                p.ground_speed = 0;
            }
        }
    } else if (p.jump_press==1) {   // charge
        const std::int32_t c = rs_add(p.charge, 0x20000);
        p.charge = c>0x90000 ? 0x90000 : c;
        if (p.charge_count<12) ++p.charge_count;
        engine.set_animation(p, p.ani_frames, kAnimSpindash, true, 0);
        const std::int32_t channel = engine.play_sfx(scene.sfx_charge);
        engine.set_channel_attributes(channel, 1.0f, 0.0f, engine.spindash_pitch(p.charge_count));
    } else {   // the charge decays by 1/32 per update
        p.charge = rs_sub(p.charge, p.charge>>5);
    }
    if (p.input_down!=0) return;

    // Release: roll off with 8px (11px with +0x1f4 = 2) plus half the charge.
    engine.set_animation(p, p.ani_frames, kAnimJump, false, 0);
    engine.process_animation(p);
    if (p.has_linked&&scene.zone_220==0) {
        p.camera_lag = 0xf;
        state_set(p.linked_state, kCameraFollowY);
    }
    std::int32_t speed = static_cast<std::int32_t>((static_cast<std::uint32_t>(p.charge)>>1)&0x7fff8000u);
    speed = rs_add(speed, p.field_1f4==2 ? 0xb0000 : 0x80000);
    if (p.flags&1) speed = rs_sub(0, speed);
    p.ground_speed = speed;
    if (scene.scene_0==3&&(scene.scene_4c33f0&8)==0)
        p.ground_speed = rs_truncate(static_cast<float>(p.ground_speed)*1.5f);
    engine.stop_sfx(scene.sfx_charge);
    engine.play_sfx(scene.sfx_release);
    engine.roll_start(p);
}

}  // namespace s3k_player
