// Sonic 3 & Knuckles (Sonic Origins): the WaterfallPlatform object: a ledge in AIZ's waterfalls that comes out of
// the water and goes back in, on a beat of the zone's timer; it is solid for the players while its sprite frame
// has a hitbox 1.
//
// Portable core reconstructed from the behaviour of SonicOrigins.exe (entity 0xc8 bytes, static 0x143db7af0:
// aniFrames +0x4, the splash sound +0x6; Update 0x27a770, Create 0x27a780, Draw 0x27a760 are the wrappers):
//   0x27a7b0  Create: outside the editor active in bounds, visible, 128 px range across and 64 down, the zone's
//             low draw group (+0x25e), its start, State_Init, the ledge animator +0x80 on animation 0 and the
//             splash animator +0xa0 on animation 2 (both forced, frame 0); in the editor nothing
//   0x27ac80  State_Init: visible, active, the ledge set to the last frame of animation 1 when the beat
//             (timer - frequencyOffset - 1) % frequency has reached outTime, else of animation 0, then State_Idle
//   0x27ab70  State_Idle: both animators run; on the beat's first frame (remainder 0) the ledge starts animation 0
//             again with the splash sound at its position (unless already on 0); on animation 0, from its loop
//             frame on, once the remainder reaches outTime it starts animation 1
//   0x27ad50  Update: the state (the runner 0x1ad8f0), then, when the ledge frame's hitbox 1 is not empty, the box
//             check (Player_CheckCollisionBox 0x1dfe20) of every active player against it; back to its start in
//             State_Init, hidden and active in bounds once it and its start are both off screen
//   0x27a880  Draw: the ledge, and the splash on animation 0 from its loop frame on or on frame 0 of animation 1
//   0x27aaa0  StageLoad (the zone folder's WaterfallPlatform.bin, Stage/Splash3.wav) and 0x27aa20 Serialize
//             (frequency +0x60, frequencyOffset +0x64, outTime +0x68) are the engine's.
// The state names the two states store into the debug slot 0x142e8c1d0 are left out, as are the editor
// (0x27a970, 0x27a900). A frequency of 0 (or -1 with the timer term at INT32_MIN) faults in the original's
// division; the core takes the remainder as 0 there.
#pragma once

#include <cstdint>

#include "player_state_air.hpp"

namespace s3k_waterfall_platform {

using s3k_player::StateSlot;
using s3k_player::state_set;

constexpr std::uint64_t kStateInit = 0x27ac80, kStateIdle = 0x27ab70;

/** The animator fields the core reads (the engine's SetSpriteAnimation and ProcessAnimation write them), at these
 * offsets in an animator. */
struct AnimatorView {
    std::int32_t frame_id = 0;       // at +0x8
    std::uint16_t animation_id = 0;  // at +0xc
    std::uint16_t frame_count = 0;   // at +0x16
    std::uint8_t loop_index = 0;     // at +0x18
};

struct WaterfallEntity {
    std::int32_t x = 0, y = 0;                             // +0x8, +0xc
    std::int32_t update_range_x = 0, update_range_y = 0;   // +0x20, +0x24
    std::uint8_t active = 0;                               // +0x54
    std::uint8_t draw_group = 0;                           // +0x57
    std::uint8_t visible = 0;                              // +0x5d
    std::int32_t frequency = 0;                            // +0x60
    std::int32_t frequency_offset = 0;                     // +0x64
    std::int32_t out_time = 0;                             // +0x68
    StateSlot state;                                       // +0x70
    AnimatorView ledge;                                    // the ledge animator at +0x80 (the glue's)
    AnimatorView splash;                                   // the splash animator at +0xa0 (the glue's)
    std::int32_t start_x = 0, start_y = 0;                 // +0xc0, +0xc4
};

struct WaterfallContext {
    bool in_editor = false;         // SceneInfo +0x2c != 0
    std::int32_t timer = 0;         // Zone static +0x14c
    std::uint8_t draw_group = 0;    // Zone static +0x25e
    std::uint16_t ani_frames = 0;   // static +0x4
    std::uint16_t sfx_splash = 0;   // static +0x6 (Stage/Splash3.wav)
};

/** A hitbox as the engine's GetHitbox returns it. */
struct Box {
    std::int16_t left = 0, top = 0, right = 0, bottom = 0;
};

enum Which : int { LEDGE = 0, SPLASH = 1 };

/** The beat's remainder: (timer - frequencyOffset - 1) % frequency, 32-bit wrapping, signed. */
inline std::int32_t beat(const WaterfallEntity& e, const WaterfallContext& c) {
    const std::int32_t n = static_cast<std::int32_t>(static_cast<std::uint32_t>(c.timer)
                                                     -static_cast<std::uint32_t>(e.frequency_offset)-1u);
    if (e.frequency==0||(e.frequency==-1&&n==INT32_MIN)) return 0;   // a fault in the original
    return n%e.frequency;
}

/**
 * 0x27a7b0: Create. Engine: set_animation(e, which, frames, anim, frame) (forced; it writes the animator's view).
 */
template <class Engine>
inline void create(WaterfallEntity& e, const WaterfallContext& c, Engine& engine) {
    if (c.in_editor) return;
    e.active = 4;
    e.visible = 1;
    e.update_range_x = 0x800000;
    e.update_range_y = 0x800000/2;
    e.draw_group = c.draw_group;
    e.start_x = e.x;
    e.start_y = e.y;
    state_set(e.state, kStateInit, 0);
    engine.set_animation(e, LEDGE, c.ani_frames, 0, 0);
    engine.set_animation(e, SPLASH, c.ani_frames, 2, 0);
}

/** 0x27ac80: State_Init. */
template <class Engine>
inline void state_init(WaterfallEntity& e, const WaterfallContext& c, Engine& engine) {
    e.visible = 1;
    e.active = 2;
    const std::uint16_t anim = beat(e, c)>=e.out_time ? 1 : 0;
    engine.set_animation(e, LEDGE, c.ani_frames, anim, 0);
    engine.set_animation(e, LEDGE, c.ani_frames, anim, static_cast<std::int32_t>(e.ledge.frame_count)-1);
    state_set(e.state, kStateIdle, 0);
}

/** 0x27ab70: State_Idle. Engine: process_animation(e, which), play_sfx(sfx, x, y) (0x187d70: at a position,
 * no loop, priority 0xff). */
template <class Engine>
inline void state_idle(WaterfallEntity& e, const WaterfallContext& c, Engine& engine) {
    engine.process_animation(e, LEDGE);
    engine.process_animation(e, SPLASH);
    const std::int32_t rem = beat(e, c);
    if (rem==0&&e.ledge.animation_id!=0) {
        engine.set_animation(e, LEDGE, c.ani_frames, 0, 0);
        engine.play_sfx(c.sfx_splash, e.x, e.y);
    }
    if (e.ledge.animation_id!=0) return;
    if (e.ledge.frame_id>=static_cast<std::int32_t>(e.ledge.loop_index)&&rem>=e.out_time)
        engine.set_animation(e, LEDGE, c.ani_frames, 1, 0);
}

/**
 * 0x27ad50: Update. Engine: run_state(e, callback) (a callback that is neither state), hitbox(e) (GetHitbox of
 * the ledge animator, 1), for_each_player(f) (the active players), check_box(p, box) (Player_CheckCollisionBox
 * against the entity, its result unused), on_screen(x, y, range_x, range_y) (CheckOnScreen of the entity at its
 * position, then CheckPosOnScreen of its start, with its range).
 */
template <class Engine>
inline void update(WaterfallEntity& e, const WaterfallContext& c, Engine& engine) {
    if (e.state.timer!=0) --e.state.timer;
    if (e.state.callback==kStateInit) state_init(e, c, engine);
    else if (e.state.callback==kStateIdle) state_idle(e, c, engine);
    else if (e.state.callback!=0) engine.run_state(e, e.state.callback);
    const Box box = engine.hitbox(e);
    if (box.left!=0||box.top!=0||box.right!=0||box.bottom!=0)
        engine.for_each_player([&](auto& p) { engine.check_box(p, box); });
    if (e.active!=2) return;
    if (engine.on_screen(e.x, e.y, e.update_range_x, e.update_range_y)) return;
    if (engine.on_screen(e.start_x, e.start_y, e.update_range_x, e.update_range_y)) return;
    e.x = e.start_x;
    e.y = e.start_y;
    state_set(e.state, kStateInit, 0);
    e.visible = 0;
    e.active = 4;
}

/** 0x27a880: Draw: true when the splash is drawn after the ledge. */
inline bool draw_splash(const WaterfallEntity& e) {
    if (e.ledge.animation_id==0) return e.ledge.frame_id>=static_cast<std::int32_t>(e.ledge.loop_index);
    return e.ledge.animation_id==1&&e.ledge.frame_id==0;
}

}  // namespace s3k_waterfall_platform
