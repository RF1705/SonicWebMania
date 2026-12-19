#pragma once
// Sonic 3 & Knuckles (Origins) Player: the jump-ability triggers that State_Air runs from the
// ability slot +0x2c8 (Action_DblJumpSonic 0x1dbdc0, Action_DblJumpTails 0x1dc370,
// Action_DblJumpKnux 0x1dbb80, Action_DblJumpAmy 0x1db9d0), reconstructed from the behaviour
// of SonicOrigins.exe. They decide whether a jump press in the air starts the character's move
// (shield moves, insta-shield and drop dash, flying, gliding, hammer drop) and set up its state;
// the states themselves (State_Fly, State_Glide*, State_DropDash, ...) are separate routines.
//
// Engine requirements (template parameter):
//   void set_animation(T&, std::uint16_t ani_frames, std::uint16_t animation, bool force, std::int32_t frame);
//   std::int32_t play_sfx(std::uint16_t sfx);   void stop_sfx(std::uint16_t sfx);
//   std::uint16_t entity_slot(AbilityPlayer&);               // API +0x40
//   std::int32_t character_at(std::uint16_t slot);           // API +0x38, entity +0x1a8
//   ShieldEntity& shield_at(std::uint16_t slot);             // API +0x38
//   void reset_entity(ShieldEntity&, std::uint16_t class_id, AbilityPlayer& data);   // API +0x60
//   void report_stat(std::int32_t id, std::int32_t a, std::int32_t b, std::int32_t c);   // API +0x608 (optional)
//   void super_dash(AbilityPlayer&);      // 0x1dd9f0
//   void try_transform(AbilityPlayer&);   // 0x1de520 (player, 0, 0)
#include <cstdint>
#include "player_roll_spindash.hpp"
namespace s3k_player {

constexpr std::uint64_t kInputAIFollow = 0x1e3a90;      // Input_AI_Follow (sidekick input)
constexpr std::uint64_t kGravityNull = 0x1e31d0;        // Gravitynull
constexpr std::uint64_t kStateBubbleBounce = 0x1e66a0;  // State_BubbleBounce
constexpr std::uint64_t kStateDropDash = 0x1e7c20;      // State_DropDash
constexpr std::uint64_t kStateFly = 0x1e80b0;           // State_Fly
constexpr std::uint64_t kStateGlideLeft = 0x1e9290;     // State_GlideLeft
constexpr std::uint64_t kStateGlideRight = 0x1e9930;    // State_GlideRight
constexpr std::uint64_t kStateHammerDrop = 0x1ea5e0;    // Amy's hammer drop (no debug name)
constexpr std::uint64_t kShieldBubbleBounce = 0x1f3820; // Shield State_BubbleBounce
constexpr std::uint64_t kShieldFireDash = 0x1f3a10;     // Shield State_FireDash
constexpr std::uint64_t kShieldInsta = 0x1f3ac0;        // Shield State_Insta
constexpr std::uint64_t kShieldLightning = 0x1f3c40;    // Shield State_LightningSparks

struct AbilityAnimator {
    std::int32_t frame_id = 0;         // animator +8
    std::uint16_t animation = 0;       // animator +0xc
    std::uint16_t anim_speed = 0;      // animator +0x10
};

struct ShieldEntity {
    std::int32_t field_2c = 0;         // +0x2c
    std::uint16_t class_id = 0;        // +0x3e
    std::uint8_t flags = 0;            // +0x56
    std::uint8_t field_5c = 0;         // +0x5c
    StateSlot state;                   // +0x68
    AbilityAnimator anim;              // +0x88 (animation +0x94)
    AbilityAnimator anim2;             // +0xa8
};

struct AbilityPlayer {
    std::int32_t vx = 0, vy = 0;       // +0x18, +0x1c
    std::uint8_t flags = 0;            // +0x56 bit0 = facing left
    std::uint8_t shield = 0;           // +0xe8: 0 none, 1 blue, 2 bubble, 3 fire, 4 lightning
    StateSlot state;                   // +0xf0
    StateSlot air_state;               // +0x100
    StateSlot landing_state;           // +0x110
    StateSlot gravity_state;           // +0x120
    bool has_linked = false;           // +0x130 non-null (the camera)
    StateSlot linked_state;            // camera +0x60
    std::int32_t frame_id = 0;         // +0x140
    std::uint16_t animation = 0;       // +0x144
    std::uint16_t anim_speed = 0;      // +0x148
    std::uint16_t ani_frames = 0;      // +0x190
    std::int32_t field_1ac = 0, field_1b0 = 0;   // +0x1ac, +0x1b0
    std::int32_t invincibility = 0;    // +0x1c4
    std::int32_t camera_lag = 0;       // +0x1d0
    std::int32_t field_1dc = 0;        // +0x1dc (Tails: other fly animation)
    std::int32_t swap_inputs = 0;      // +0x1e4
    std::int32_t field_1f4 = 0;        // +0x1f4
    std::int32_t field_20c = 0;        // +0x20c
    std::int32_t ability_speed = 0;    // +0x244 (glide / fly speed)
    std::uint64_t input_callback = 0;  // +0x290
    std::int32_t input_up = 0;         // +0x2a8
    std::int32_t jump_press = 0;       // +0x2b8
    std::int32_t jump_hold = 0;        // +0x2bc
    std::int32_t ability_timer = 0;    // +0x2c4 (1: ability ready; 2 and up: drop dash charge)
    std::int32_t field_36c = 0;        // +0x36c
    std::int32_t field_3a4 = 0;        // +0x3a4 (super dash available)
    std::int32_t hammer_timer = 0;     // +0x3b4
    std::uint8_t hammer_flag = 0;      // +0x3b8
};

struct AbilityScene {
    std::uint8_t floor_mode = 0;       // scene +0x4c34ac
    std::int32_t scene_0 = 0;          // scene +0 (1: the sidekick cannot use abilities)
    std::uint32_t flags_c2cb4 = 0;     // scene +0xc2cb4 (bit 3 insta-shield, bit 4 no drop dash)
    std::int32_t scene_4c34dc = 0;     // scene +0x4c34dc
    std::int32_t zone_220 = 0;         // Zone static +0x220
    bool stat_hook = false;            // API +0x608 present
    std::int32_t transform_button = 0; // controller state +0x64 (controller table 0x142e70198, stride 0x90)
    std::uint16_t shield_slot_base = 0;   // Player static +0x1174
    std::uint16_t sfx_drop_dash = 0;      // Player static +0x1258
    std::uint16_t sfx_hammer = 0;         // Player static +0x128a
    std::uint16_t shield_class = 0;       // Shield static +0
    std::uint16_t shield_frames = 0;      // Shield static +4
    std::uint16_t sfx_insta = 0, sfx_bubble = 0, sfx_fire = 0, sfx_lightning = 0;   // Shield static +0xe..+0x14
};

// 2 (drop dash allowed) unless scene bit 4 is set.
inline std::int32_t ability_rearm(const AbilityScene& s) {return (~(s.flags_c2cb4>>3))&2;}

// Up held with a shield (bit 2 of the shield type ignored for Sonic) blocks the move, unless
// +0x20c is set or +0x1f4 is 2.
inline bool ability_blocked(const AbilityPlayer& p, std::uint8_t shield_mask) {
    return (p.shield&shield_mask)!=0&&p.field_20c==0&&p.input_up!=0&&p.field_1f4!=2;
}

// The sidekick (AI input) needs up held, and none in scene mode 1.
inline bool ability_ai_allows(const AbilityPlayer& p, const AbilityScene& s, bool up_nonzero) {
    if (p.input_callback!=kInputAIFollow) return true;
    return (up_nonzero ? p.input_up!=0 : p.input_up==1)&&s.scene_0!=1;
}

template <class Engine>
inline void ability_stat(const AbilityScene& s, std::int32_t character, std::int32_t id, std::int32_t a,
                         std::int32_t b, Engine& engine) {
    if (engine.character_at(0)==character&&s.stat_hook) engine.report_stat(id, a, b, 0);
}

// 0x1dc370: Tails starts flying.
template <class Engine>
inline void action_dbljump_tails(AbilityPlayer& p, const AbilityScene& s, Engine& engine) {
    if (!(p.jump_press==1&&p.ability_timer==1&&ability_ai_allows(p, s, false))) {
        if (s.transform_button==1) engine.try_transform(p);
        return;
    }
    if (p.swap_inputs==1) return;
    ability_stat(s, 2, 0x8e, 0, 1, engine);
    p.ability_speed = 0x800;
    p.ability_timer = 0;
    p.field_1ac = p.field_1b0 = 0;
    engine.set_animation(p, p.ani_frames, p.field_1dc!=0 ? 0x50 : 0x4b, false, 0);
    state_set(p.state, kStateFly);
    state_set(p.gravity_state, kGravityNull);
    state_set(p.landing_state, 0);
    state_set(p.air_state, 0);
}

// 0x1dbb80: Knuckles starts gliding (only on floor modes 0 and 2).
template <class Engine>
inline void action_dbljump_knux(AbilityPlayer& p, const AbilityScene& s, Engine& engine) {
    if (!(p.jump_press==1&&p.ability_timer==1&&ability_ai_allows(p, s, false))) {
        if (s.transform_button==1) engine.try_transform(p);
        return;
    }
    if (p.swap_inputs==1) return;
    p.ability_speed = 0x40000;
    p.ability_timer = 0;
    ability_stat(s, 4, 0xa5, 1, 0, engine);
    if (s.floor_mode==0||s.floor_mode==2) {
        bool left = (p.flags&1)!=0;
        if (s.floor_mode==0) {   // +2px downward; a remaining rise is cut to 0
            p.vy = rs_add(p.vy, 0x20000);
            if (p.vy<0) p.vy = 0;
        } else {
            p.vy = rs_add(p.vy, -0x20000);
            if (p.vy>0) p.vy = 0;
            left = !left;
        }
        if (left) {
            state_set(p.state, kStateGlideLeft);
            state_set(p.gravity_state, kGravityNull);
            p.vx = -0x40000;
            p.field_1ac = 0x100;
        } else {
            state_set(p.state, kStateGlideRight);
            state_set(p.gravity_state, kGravityNull);
            p.vx = 0x40000;
            p.field_1ac = p.field_1b0 = 0;
        }
    }
    state_set(p.landing_state, 0);
    state_set(p.air_state, 0);
    engine.set_animation(p, p.ani_frames, 0x47, false, p.field_36c!=0 ? 6 : 2);
}

// 0x1db9d0: Amy's hammer drop.
template <class Engine>
inline void action_dbljump_amy(AbilityPlayer& p, const AbilityScene& s, Engine& engine) {
    if (ability_blocked(p, 0xff)) return;
    if (!(p.jump_press!=0&&p.ability_timer!=0&&ability_ai_allows(p, s, true))) {
        if (s.transform_button!=0) engine.try_transform(p);
        return;
    }
    ability_stat(s, 8, 0xa5, 0, 1, engine);
    engine.play_sfx(s.sfx_hammer);
    p.hammer_timer = 0;   // 0x1e36b0
    engine.stop_sfx(s.sfx_drop_dash);
    p.hammer_flag = static_cast<std::uint8_t>((~(s.flags_c2cb4>>4))&1);
    const std::int32_t frame = p.frame_id;   // the animation changes, the animator position stays
    const std::uint16_t speed = p.anim_speed;
    engine.set_animation(p, p.ani_frames, 0x46, false, 0);
    p.frame_id = frame;
    p.anim_speed = speed;
    state_set(p.state, kStateHammerDrop);
    state_set(p.landing_state, 0);
}

// 0x1dbdc0: Sonic: shield moves, insta-shield, super dash and the drop dash charge.
template <class Engine>
inline void action_dbljump_sonic(AbilityPlayer& p, const AbilityScene& s, Engine& engine) {
    if (ability_blocked(p, 0xfb)) return;
    const std::int32_t a = p.ability_timer;
    if (a!=1) {   // drop dash: charges while jump is held, State_DropDash after 21 updates
        if (a<=1||p.jump_hold!=1) return;
        p.ability_timer = rs_add(a, 1);
        if (p.ability_timer<=0x15) return;
        state_set(p.state, kStateDropDash);
        state_set(p.landing_state, 0);
        state_set(p.air_state, 0);
        engine.set_animation(p, p.ani_frames, 0x46, false, 0);
        engine.play_sfx(s.sfx_drop_dash);
        return;
    }
    if (!ability_ai_allows(p, s, false)) return;
    if (p.jump_press==0) {
        if (s.transform_button!=0) engine.try_transform(p);
        return;
    }
    if (p.field_3a4!=0&&p.jump_hold!=0) {
        engine.super_dash(p);
        p.ability_timer = ability_rearm(s);
        return;
    }
    const std::uint16_t slot = engine.entity_slot(p);
    ShieldEntity& shield = engine.shield_at(static_cast<std::uint16_t>(s.shield_slot_base+slot));
    const std::int32_t inv = p.invincibility;
    if (inv!=0&&!(shield.class_id==s.shield_class&&shield.anim.animation==0xb)) {
        if ((s.flags_c2cb4&0x10)==0) p.ability_timer = 2;
        return;
    }
    switch (static_cast<std::int8_t>(p.shield)) {
    case 0:
        if ((s.flags_c2cb4&8)!=0) {   // insta-shield
            if (inv<=0) p.invincibility = -8;
            else if (inv<8) p.invincibility = 8;
            engine.play_sfx(s.sfx_insta);
            engine.reset_entity(shield, s.shield_class, p);
            if (s.scene_4c34dc!=0) {
                shield.field_5c = 3;
                shield.field_2c = 0x100;
            }
            engine.set_animation(shield.anim, s.shield_frames, 0xb, true, 0);
            state_set(shield.state, kShieldInsta);
        }
        p.ability_timer = ability_rearm(s);
        return;
    case 1:
        p.ability_timer = ability_rearm(s);
        return;
    case 2:   // bubble bounce: straight down at 8px
        if (s.floor_mode==0||s.floor_mode==2) {
            p.vy = s.floor_mode==0 ? 0x80000 : -0x80000;
            if (s.scene_4c34dc==1) p.vx >>= 1;
            else p.vx = 0;
        }
        state_set(p.state, kStateBubbleBounce);
        state_set(p.landing_state, 0);
        state_set(p.air_state, 0);
        engine.set_animation(shield.anim2, s.shield_frames, 7, true, 0);
        engine.set_animation(shield.anim, s.shield_frames, 8, true, 0);
        state_set(shield.state, kShieldBubbleBounce);
        engine.play_sfx(s.sfx_bubble);
        return;
    case 3: {   // fire dash: 8px forward, no fall
        p.ability_timer = 0;
        const bool left = (p.flags&1)!=0;
        if (s.floor_mode==0) p.vx = left ? -0x80000 : 0x80000;
        else if (s.floor_mode==2) p.vx = left ? 0x80000 : -0x80000;
        p.vy = 0;
        engine.set_animation(shield.anim, s.shield_frames, 2, true, 0);
        state_set(shield.state, kShieldFireDash);
        shield.flags = p.flags;
        if (p.has_linked&&s.zone_220==0) {
            p.camera_lag = 0xf;
            if (p.linked_state.callback!=0) state_set(p.linked_state, kCameraFollowY);
        }
        engine.play_sfx(s.sfx_fire);
        return;
    }
    case 4:   // lightning jump: 5.5px up
        p.vy = (p.swap_inputs==1||s.floor_mode==2) ? 0x58000 : -0x58000;
        p.ability_timer = 0;
        state_set(shield.state, kShieldLightning);
        engine.play_sfx(s.sfx_lightning);
        return;
    default:
        return;
    }
}

}  // namespace s3k_player
