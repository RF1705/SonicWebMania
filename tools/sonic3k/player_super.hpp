#pragma once
// Sonic 3 & Knuckles (Sonic Origins) super form handling, reconstructed from the behaviour of
// SonicOrigins.exe:
//   0x1df7d0 Player_HandleSuperForm(player), called every frame by Player_Update
//   0x1ece50 Sonic, 0x1ed1d0 Tails, 0x1ecc60 Knuckles, 0x1ecae0 Amy: the super palette cycles
//            (player, unused, apply): with apply 0 they advance the cycle, otherwise they write the
//            current colours into the palette
// The super state +0x1f4: 2 super, 3 turning back (one frame), 4 fading back to normal, 0 normal.
// The palette position +0x208 (a signed byte) runs over the colour tables, +0x204 times it and
// +0x3a8 selects the hyper colours (Sonic) and ends the cycle with the fade.
//
// Engine calls: the entity iteration (API +0x18), SetSpriteAnimation (+0x388), SetPaletteEntry
// (+0x278: bank, index, colour), the shield restore 0x1e3040, the physics 0x1e5670 (player_physics.hpp)
// and the music: 0x1d5820 (resets the music entity slots 0x28..0x2f) and 0x1d4d00 (a fade with a speed).
#include <cstdint>
#include "player_state_air.hpp"

namespace s3k_player_super {

using s3k_player::StateSlot;
using s3k_player::state_set;

constexpr std::uint64_t ABILITY_SONIC = 0x1dbdc0, ABILITY_TAILS = 0x1dc370, ABILITY_KNUCKLES = 0x1dbb80,
                        ABILITY_AMY = 0x1db9d0;
constexpr float MUSIC_FADE_SPEED = 0.0175f;   // 0x140ab1c58

struct SuperPlayer {
    std::int32_t rings = 0;               // +0xd0
    std::uint8_t shield = 0;              // +0xe8
    std::int32_t frame = 0;               // +0x140 animator frame
    std::uint16_t animation = 0;          // +0x144 (animator at +0x138)
    std::uint16_t sprite_set = 0;         // +0x190
    std::int32_t character_id = 0;        // +0x1a8
    std::int32_t invincibility = 0;       // +0x1c4
    std::int32_t field_1e8 = 0;           // +0x1e8
    std::int32_t super_state = 0;         // +0x1f4
    std::int32_t ring_timer = 0;          // +0x1f8, a ring every 60 frames
    std::int32_t palette_timer = 0;       // +0x204
    std::int8_t palette_pos = 0;          // +0x208
    StateSlot ability;                    // +0x2c8
    std::int32_t field_3a4 = 0;           // +0x3a4
    std::int32_t hyper = 0;               // +0x3a8
};

// The palette data in the Player static: colour tables and the palette indices they go to.
struct SuperPalettes {
    const std::int32_t* sonic[2] = {};       // +0xbd8, +0xbe0 (banks 0 and 1)
    const std::int32_t* sonic_hyper[2] = {}; // +0xbe8, +0xbf0
    const std::int32_t* tails[2] = {};       // +0xcd0, +0xcd8
    const std::int32_t* knuckles[2] = {};    // +0xe70, +0xe78
    const std::int32_t* amy[2] = {};         // +0x1118, +0x1120
    std::uint8_t sonic_index[3] = {};        // +0x784, +0x788, +0x78c (low bytes)
    std::uint8_t tails_index[4] = {};        // +0x79c, +0x7a0, +0x7a4, +0x7a8
    std::uint8_t knuckles_index[3] = {};     // +0x7b4, +0x7b8, +0x7bc
    std::uint8_t amy_index[5] = {};          // +0x7cc..+0x7dc
};

struct SuperContext {
    std::uint16_t player_class = 0;       // Player static +0
    std::uint16_t sprite_sonic = 0;       // Player static +0x123c
    std::int32_t settings_3c = 0;         // settings +0x3c (0: the super form ends at once)
    std::uint64_t qword_9120 = 0;         // 0x143fb9120
    std::uint64_t qword_9178 = 0;         // 0x143fb9178
    std::int32_t music_258 = 0;           // music static (0x143db5848) +0x258
    bool second_bank = false;             // the object at 0x143db5258 exists with +0x4d4 clear
    bool tails_extra = false;             // the object at 0x143fb8e68 exists with +0x78 set
    SuperPalettes palettes;
};

namespace detail {
inline std::int8_t add8(std::int8_t a, int b) {
    return static_cast<std::int8_t>(static_cast<std::uint8_t>(static_cast<std::uint8_t>(a)+static_cast<std::uint8_t>(b)));
}
inline void end_cycle(SuperPlayer& p) {
    p.palette_pos = 0;
    p.super_state = 0;
    p.hyper = 0;
}
template <class E>
void write3(E& e, int bank, const std::uint8_t* index, const std::int32_t* colours, int pos) {
    for (int k = 0; k<3; ++k) e.set_palette(bank, index[k], colours[pos+k]);
}
}  // namespace detail

// 0x1ece50
template <class E>
void palette_sonic(SuperPlayer& p, const SuperContext& c, E& e, bool apply) {
    using namespace detail;
    if (!apply) {
        if (p.super_state==2) {
            const int limit = p.palette_pos<0x12 ? 2 : p.hyper!=0 ? 5 : 7;
            if (++p.palette_timer<limit) return;
            p.palette_timer = 0;
            p.palette_pos = add8(p.palette_pos, 3);
            if (p.palette_pos<(p.hyper!=0 ? 0x36 : 0x1e)) return;
            p.palette_pos = 0x12;
        } else if (p.super_state==4) {
            if (++p.palette_timer<4) return;
            p.palette_pos = add8(p.palette_pos, -3);
            p.palette_timer = 0;
            if (p.palette_pos>0) {
                if (p.hyper!=0 && p.palette_pos>=0x12) p.palette_pos = 0x12;
                return;
            }
            end_cycle(p);
        }
        return;
    }
    const SuperPalettes& t = c.palettes;
    const std::int32_t* const* colours = p.hyper!=0 ? t.sonic_hyper : t.sonic;
    write3(e, 0, t.sonic_index, colours[0], p.palette_pos);
    if (c.second_bank) write3(e, 1, t.sonic_index, colours[1], p.palette_pos);
}

// 0x1ed1d0
template <class E>
void palette_tails(SuperPlayer& p, const SuperContext& c, E& e, bool apply) {
    using namespace detail;
    const int d = c.tails_extra ? 1 : 0;
    if (!apply) {
        ++p.palette_timer;
        if (p.super_state==2) {
            if (p.palette_timer<(d^1)*4+8) return;
            p.palette_timer = 0;
            p.palette_pos = add8(p.palette_pos, d+3);
            if (p.palette_pos<(d ? 0x18 : 0x12)) return;
            p.palette_pos = 0;
            if (d) p.palette_timer = -16;
        } else {
            if (p.palette_timer<8) return;
            p.palette_timer = 0;
            p.palette_pos = add8(p.palette_pos, -3-d);
            if (p.palette_pos>0) return;
            end_cycle(p);
        }
        return;
    }
    const SuperPalettes& t = c.palettes;
    write3(e, 0, t.tails_index, t.tails[0], p.palette_pos);
    if (c.second_bank) write3(e, 1, t.tails_index, t.tails[1], p.palette_pos);
    if (c.tails_extra) e.set_palette(0, t.tails_index[3], t.tails[0][p.palette_pos+3]);
}

// 0x1ecc60
template <class E>
void palette_knuckles(SuperPlayer& p, const SuperContext& c, E& e, bool apply) {
    using namespace detail;
    if (!apply) {
        ++p.palette_timer;
        if (p.super_state==2) {
            if (p.palette_timer<3) return;
            p.palette_pos = add8(p.palette_pos, 3);
            p.palette_timer = 0;
            if (p.palette_pos<0x21) return;
            p.palette_pos = 3;
            p.palette_timer = -9;
        } else {
            if (p.palette_timer<8) return;
            p.palette_pos = add8(p.palette_pos, -6);
            p.palette_timer = 0;
            if (p.palette_pos>0) return;
            end_cycle(p);
        }
        return;
    }
    const SuperPalettes& t = c.palettes;
    write3(e, 0, t.knuckles_index, t.knuckles[0], p.palette_pos);
    if (c.second_bank) write3(e, 1, t.knuckles_index, t.knuckles[1], p.palette_pos);
}

// 0x1ecae0
template <class E>
void palette_amy(SuperPlayer& p, const SuperContext& c, E& e, bool apply) {
    using namespace detail;
    if (!apply) {
        ++p.palette_timer;
        if (p.super_state==2) {
            if (p.palette_timer<7) return;
            p.palette_pos = add8(p.palette_pos, 5);
            p.palette_timer = 0;
            if (p.palette_pos<0x37) return;
            p.palette_pos = 5;
            p.palette_timer = -5;
        } else {
            if (p.palette_timer<8) return;
            p.palette_pos = add8(p.palette_pos, -10);
            p.palette_timer = 0;
            if (p.palette_pos>0) return;
            end_cycle(p);
        }
        return;
    }
    const SuperPalettes& t = c.palettes;
    for (int k = 0; k<5; ++k) {   // both banks per entry
        e.set_palette(0, t.amy_index[k], t.amy[0][p.palette_pos+k]);
        if (c.second_bank) e.set_palette(1, t.amy_index[k], t.amy[1][p.palette_pos+k]);
    }
}

// 0x1df7d0
template <class E>
void handle_super_form(SuperPlayer& p, SuperContext& c, E& e) {
    if (p.super_state!=0) {
        switch (p.character_id) {
        case 1: palette_sonic(p, c, e, false); break;
        case 2: palette_tails(p, c, e, false); break;
        case 4: palette_knuckles(p, c, e, false); break;
        case 8: palette_amy(p, c, e, false); break;
        default: break;
        }
    }
    if (p.super_state==2) {
        if (c.settings_3c!=0) {   // super: a ring a second, invincible meanwhile
            --p.ring_timer;
            p.invincibility = 60;
            if (p.ring_timer>0) return;
            --p.rings;
            p.ring_timer = 60;
            if (p.rings>0) return;
            p.rings = 0;
            p.super_state = 3;
        } else if (c.qword_9120==0) {
            p.super_state = 3;
        }
    }
    if (p.super_state!=3) return;

    // turning back
    p.field_3a4 = 0;
    switch (p.character_id) {
    case 1: state_set(p.ability, ABILITY_SONIC); break;
    case 2: state_set(p.ability, ABILITY_TAILS); break;
    case 4: state_set(p.ability, ABILITY_KNUCKLES); break;
    case 8: state_set(p.ability, ABILITY_AMY); break;
    default: break;
    }
    bool nobody_super = true;
    e.for_each_player(c.player_class, [&](const SuperPlayer& o) { nobody_super = o.super_state!=2 ? nobody_super : false; });
    if (c.qword_9120==0 && c.qword_9178==0 && nobody_super && c.settings_3c!=0 && c.music_258<0) {
        e.reset_music_slots();
        e.music_fade(MUSIC_FADE_SPEED);
    }
    if (p.character_id==1 && p.field_1e8==0) {
        p.sprite_set = c.sprite_sonic;
        if (p.animation==0) p.frame = 0;
        e.set_animation(p.sprite_set, p.animation, p, true, p.frame);
    }
    p.invincibility = 0;
    if (p.shield!=0) e.restore_shield(p);
    p.super_state = 4;
    e.update_physics(p);
}

}  // namespace s3k_player_super
