#pragma once
// Sonic 3 & Knuckles (Origins) Player: State_BubbleBounce (0x1e66a0), reconstructed from the
// behaviour of SonicOrigins.exe. Action_DblJumpSonic (player_abilities.hpp) dives down with the
// bubble shield and switches here; on landing the player bounces off.
//
// Engine requirements (template parameter):
//   void air_control(BubblePlayer&);                                     // 0x1deb50
//   std::int32_t sin256(std::int32_t angle); std::int32_t cos256(std::int32_t angle);   // API +0x158/+0x160
//   void set_animation(T&, std::uint16_t ani_frames, std::uint16_t animation, bool force, std::int32_t frame);
//   std::uint16_t entity_slot(BubblePlayer&);                             // API +0x40
//   ShieldEntity& shield_at(std::uint16_t slot);                           // API +0x38
//   std::int32_t play_sfx(std::uint16_t sfx);                              // API +0x4d0 (loop 0, priority 0xff)
#include <cstdint>
#include "player_abilities.hpp"

namespace s3k_player {

constexpr std::uint64_t kShieldBubbleBounce = 0x1f36f0;   // Shield State_BubbleBounce

struct BubbleCamera {
    std::int32_t field_b8 = 0;         // camera +0xb8 (set to 32px)
    std::int32_t field_bc = 0;         // camera +0xbc (set to 1)
};

struct BubblePlayer {
    std::int32_t vx = 0, vy = 0;       // +0x18, +0x1c
    std::int32_t angle = 0;            // +0x28
    std::int32_t ground_speed = 0;     // +0x34
    std::int32_t on_ground = 0;        // +0x50
    std::uint8_t collision_mode = 0;   // +0x5a
    std::uint8_t shield = 0;           // +0xe8 (2: bubble)
    StateSlot state;                   // +0xf0
    BubbleCamera* camera = nullptr;    // +0x130
    std::int32_t frame_id = 0;         // +0x140
    std::uint16_t animation = 0;       // +0x144
    std::uint16_t anim_speed = 0;      // +0x148
    std::uint16_t ani_frames = 0;      // +0x190
    std::int32_t invincibility = 0;    // +0x1c4
    std::int32_t underwater = 0;       // +0x1dc
    std::int32_t super_state = 0;      // +0x1f4 (2: super)
    std::int32_t field_2a4 = 0;        // +0x2a4
    std::int32_t apply_jump_cap = 0;   // +0x2c0
    std::int32_t ability_flag = 0;     // +0x2c4
};

struct BubbleScene {
    std::uint8_t floor_mode = 0;       // scene +0x4c34ac
    std::int32_t scene_4c34dc = 0;     // scene +0x4c34dc (nonzero: the shield's second animator)
    std::uint16_t shield_slot_base = 0;   // Player static +0x1174
    std::uint16_t shield_frames = 0;   // Shield static (0x143db5a70) +4
    std::uint16_t sfx_bounce = 0;      // Shield static +0x10
};

// 0x1e66a0: State_BubbleBounce.
template <class Engine>
inline void state_bubble_bounce(BubblePlayer& p, const BubbleScene& s, Engine& e) {
    if (p.shield!=2||p.invincibility!=0||p.super_state==2) {   // the bubble is gone: plain State_Air
        state_set(p.state, kStateAir);
        return;
    }
    if (p.on_ground==0) {   // diving
        e.air_control(p);
        if (p.vy<0) p.field_2a4 = 0;
        return;
    }
    // Landed: bounce off along the surface normal, 7.5px (4px underwater) plus the ground speed.
    p.field_2a4 = 0;
    p.on_ground = 0;
    const std::int32_t bounce = p.underwater!=1 ? 0x78000 : 0x40000;
    p.vx = rs_mul(e.sin256(p.angle), bounce);
    p.vx = rs_add(rs_mul(e.cos256(p.angle), p.ground_speed), p.vx)>>8;
    p.vy = rs_mul(e.sin256(p.angle), p.ground_speed);
    p.vy = rs_sub(p.vy, rs_mul(e.cos256(p.angle), bounce))>>8;
    if (p.camera) {
        p.camera->field_bc = 1;
        p.camera->field_b8 = 0x200000;
    }
    e.set_animation(p, p.ani_frames, kAnimJump, false, 0);
    const std::int32_t gs = p.ground_speed<0 ? rs_sub(0, p.ground_speed) : p.ground_speed;
    p.anim_speed = static_cast<std::uint16_t>(rs_mul(gs, 0xf0)/0x60000+0x30);
    ShieldEntity& shield = e.shield_at(static_cast<std::uint16_t>(s.shield_slot_base+e.entity_slot(p)));
    AbilityAnimator& shown = s.scene_4c34dc!=0 ? shield.anim2 : shield.anim;
    AbilityAnimator& cleared = s.scene_4c34dc!=0 ? shield.anim : shield.anim2;
    e.set_animation(shown, s.shield_frames, 10, true, 0);
    e.set_animation(cleared, 0xffff, 0, true, 0);
    state_set(shield.state, kShieldBubbleBounce);
    if (p.anim_speed>0xf0) p.anim_speed = 0xf0;
    p.angle = s.floor_mode<<6;
    p.collision_mode = s.floor_mode;
    p.apply_jump_cap = 1;
    p.ability_flag = 1;
    e.play_sfx(s.sfx_bounce);
    state_set(p.state, kStateAir);
}

}  // namespace s3k_player
