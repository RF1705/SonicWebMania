// Sonic 3 & Knuckles (Sonic Origins): the ScoreBonus object: the points a destroyed badnik leaves, rising and gone.
//
// Portable core reconstructed from the behaviour of SonicOrigins.exe (entity 0x88 bytes, static 0x143db5a18 of 6
// bytes):
//   0x1f2d10  Create (through 0x1f2c30): animation 0 (forced, frame 0); outside the editor active 2, visible, in the
//             Zone's draw group +0x25e, flipped (drawFX bit 0, direction 1) in mode +0x4c3510 3; 3 px a frame up,
//             the timer (+0x60) 0x18. Its maker sets the animator's frame (+0x70) to the combo.
//   0x1f2c50  Update: with Mania's rings (style 3) 2 px a frame up and gone after the timer; with S3K's (4..6) up
//             with 0x1800 gravity, gone when it starts falling; else nothing.
//   0x1f2df0  StageLoad: ScoreBonus.bin of S1 (styles 0, 1), S2 (2), Global (3) or 3K (4, 5); 6 and others none.
//   0x10f600  Draw: the animator at its position.
#pragma once

#include <cstdint>

namespace s3k_score_bonus {

struct ScoreBonusEntity {
    std::int32_t y = 0;              // +0xc
    std::int32_t vel_y = 0;          // +0x1c
    std::uint8_t active = 0;         // +0x54
    std::uint8_t direction = 0;      // +0x56
    std::uint8_t draw_group = 0;     // +0x57
    std::uint8_t draw_fx = 0;        // +0x5b
    std::uint8_t visible = 0;        // +0x5d
    std::int32_t timer = 0;          // +0x60
};

struct ScoreBonusContext {
    std::int32_t in_editor = 0;      // SceneInfo +0x2c
    std::uint8_t zone_25e = 0;       // Zone static +0x25e
    std::int32_t mode_3510 = 0;      // scene +0x4c3510
    std::int32_t ring_style = 4;     // scene +0x4c3404
};

namespace detail {
inline std::int32_t add(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)+static_cast<std::uint32_t>(b));
}
}  // namespace detail

/** 0x1f2d10. Engine: set_animation(e, anim, force, frame). */
template <class Engine>
inline void create(ScoreBonusEntity& e, const ScoreBonusContext& c, Engine& engine) {
    engine.set_animation(e, 0, true, 0);
    if (c.in_editor==1) return;
    e.active = 2;
    e.visible = 1;
    e.draw_group = c.zone_25e;
    if (c.mode_3510==3) {
        e.draw_fx |= 1;
        e.direction = 1;
    }
    e.vel_y = -0x30000;
    e.timer = 0x18;
}

/** 0x1f2c50. Engine: reset(e) (API +0x60). */
template <class Engine>
inline void update(ScoreBonusEntity& e, const ScoreBonusContext& c, Engine& engine) {
    if (c.ring_style==3) {
        e.y = detail::add(e.y, -0x20000);
        e.timer = detail::add(e.timer, -1);
        if (e.timer==0) engine.reset(e);
        return;
    }
    if (static_cast<std::uint32_t>(c.ring_style)-4u>2u) return;
    if (e.vel_y>0) {
        engine.reset(e);
        return;
    }
    e.y = detail::add(e.y, e.vel_y);
    e.vel_y = detail::add(e.vel_y, 0x1800);
}

/** 0x1f2df0: the sprites by ring style (stage scope), or none. */
inline const char* sprites(std::int32_t ring_style) {
    switch (ring_style) {
        case 0: case 1: return "S1_Global/ScoreBonus.bin";
        case 2: return "S2_Global/ScoreBonus.bin";
        case 3: return "Global/ScoreBonus.bin";
        case 4: case 5: return "3K_Global/ScoreBonus.bin";
        default: return nullptr;
    }
}

}  // namespace s3k_score_bonus
