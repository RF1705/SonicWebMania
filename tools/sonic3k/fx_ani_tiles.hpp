// Sonic 3 & Knuckles (Sonic Origins): the FXAniTiles object, the stage's animated tiles.
//
// Portable core reconstructed from the behaviour of SonicOrigins.exe (registered at 0x1400303aa, entity 0x98
// bytes, static 0x143db47a8: +0 the class id, +4 the animation file):
//   0x186e20  Create (0x186cf0 reads SceneInfo's entity): in the editor only animate (+0x8c) is set; otherwise the
//             entity is active (+0x54 2, ACTIVE_NORMAL) and its animator (+0x60) gets animation aniID (+0x80) at
//             frame frameID (+0x84), forced (SetSpriteAnimation, API +0x388)
//   0x187120  Update (0x186dc0): with animate the animator runs (ProcessAnimation, API +0x3c8); unless disable
//             (+0x90) its frame is drawn into the stage's tiles from tileID (+0x88) on (DrawDynamicAniTiles,
//             API +0x318)
//   0x187000  StageLoad: the animation file "<zone folder>/AniTiles.bin", with the act's digit ("AniTiles1.bin",
//             "AniTiles2.bin") when the Zone static's +0x898 is set; the zone folder is the first string of the
//             zone table's entry (0x140b60df0, 0x6c bytes each) at the Zone static's +0x894, the act its +4
//   0x186f10  Serialize: aniID, frameID, tileID (UINT32 +0x80, +0x84, +0x88), animate, disable (BOOL +0x8c,
//             +0x90), controlFlag (INT32 +0x94, not read by the object)
// The editor's load (0x186ee0) and draw (0x186d50, 0x186e80) show an editor icon.
#pragma once

#include <cstdint>
#include <string>

namespace s3k_fx_ani_tiles {

/** The entity's fields the object uses. */
struct AniTiles {
    std::uint8_t active = 0;            // +0x54
    std::uint32_t ani_id = 0;           // +0x80
    std::int32_t frame_id = 0;          // +0x84
    std::uint32_t tile_id = 0;          // +0x88
    std::int32_t animate = 0;           // +0x8c
    std::int32_t disable = 0;           // +0x90
    std::int32_t control_flag = 0;      // +0x94
};

constexpr std::uint8_t kActiveNormal = 2;

// 0x186e20. The engine: set_animation(frames, animation, force, frame) on the entity's animator (+0x60).
template <class Engine>
inline void create(AniTiles& t, bool in_editor, std::uint16_t ani_frames, Engine& engine) {
    if (in_editor) {
        t.animate = 1;
        return;
    }
    t.active = kActiveNormal;
    engine.set_animation(ani_frames, static_cast<std::uint16_t>(t.ani_id), true, t.frame_id);
}

// 0x187120. The engine: process_animation() and draw_tiles(tile) on the entity's animator.
template <class Engine>
inline void update(const AniTiles& t, Engine& engine) {
    if (t.animate!=0) engine.process_animation();
    if (t.disable==0) engine.draw_tiles(static_cast<std::uint16_t>(t.tile_id));
}

// 0x187000: the animation file's path, from the zone table entry's folder.
inline std::string sprite_path(const std::string& zone_folder, bool per_act, std::int32_t act) {
    std::string path = zone_folder+"/AniTiles";
    if (per_act) path += static_cast<char>(static_cast<std::uint8_t>(act)+0x31);
    return path+".bin";
}

}  // namespace s3k_fx_ani_tiles
