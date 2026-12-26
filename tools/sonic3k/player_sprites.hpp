// Sonic 3 & Knuckles (Sonic Origins): the players' sprite sets, loaded for each player as it is placed.
//
// Portable core reconstructed from SonicOrigins.exe: 0x1e50a0 takes a Player entity and loads the sprite sets of
// its character (+0x1a8) with LoadSpriteAnimation (API +0x378, scope 2: the stage) into the Player static
// (0x143db5958): Sonic +0x123c, super Sonic +0x123e, Tails +0x1240, his tails +0x1242, Knuckles +0x1244, Amy
// +0x1246; it sets the entity's +0x36c (1 for Sonic Mania's sprites, else 0). The stage kind (scene +0x4c3400)
// picks the folder:
//   kinds 0, 1 (Sonic 1): Sonic and super Sonic from S1_Players, Tails from S2_Players, Knuckles and Amy from
//                         3K_Players
//   kind 2 (Sonic 2):     Sonic, super Sonic and Tails from S2_Players, Knuckles and Amy from 3K_Players
//   kinds 4..6 (Sonic 3 & Knuckles): everything from 3K_Players
//   kind 3 (Mania):       everything from SM_Players; Amy loads Sonic's and super Sonic's sets after hers
//   any other kind (as unsigned, above 6) loads nothing and leaves +0x36c.
// Characters 2 (Tails), 4 (Knuckles) and 8 (Amy) have their own sets; any other value loads Sonic's.
// It is called by the players' placement 0x1e3700 for the leader and the sidekick and by the competition setup.
#pragma once

#include <cstdint>

namespace s3k_player_sprites {

/** The Player static offsets the sets are stored at. */
enum : std::uint16_t {
    kSonic = 0x123c, kSuperSonic = 0x123e, kTails = 0x1240, kTailSprite = 0x1242, kKnuckles = 0x1244, kAmy = 0x1246
};

struct SpriteLoad {
    const char* path = nullptr;    // for LoadSpriteAnimation, scope 2
    std::uint16_t static_offset = 0;
};

struct SpriteLoads {
    SpriteLoad loads[3];
    int count = 0;
    bool set_36c = false;          // whether the entity's +0x36c is written
    std::int32_t value_36c = 0;
    void add(const char* path, std::uint16_t offset) { loads[count++] = {path, offset}; }
};

/** 0x1e50a0: the sets for @p character (+0x1a8) on the stage kind @p stage_kind (scene +0x4c3400), in order. */
inline SpriteLoads player_sprites(std::int32_t stage_kind, std::int32_t character) {
    SpriteLoads s;
    const std::uint32_t kind = static_cast<std::uint32_t>(stage_kind);
    if (kind>6) return s;
    s.set_36c = true;
    if (kind==3) {
        s.value_36c = 1;
        if (character==2) {
            s.add("SM_Players/Tails.bin", kTails);
            s.add("SM_Players/TailSprite.bin", kTailSprite);
        } else if (character==4) {
            s.add("SM_Players/Knux.bin", kKnuckles);
        } else {
            if (character==8) s.add("SM_Players/Amy.bin", kAmy);
            s.add("SM_Players/Sonic.bin", kSonic);
            s.add("SM_Players/SuperSonic.bin", kSuperSonic);
        }
        return s;
    }
    if (character==4) {
        s.add("3K_Players/Knux.bin", kKnuckles);
    } else if (character==8) {
        s.add("3K_Players/Amy.bin", kAmy);
    } else if (character==2) {
        if (kind>=4) {
            s.add("3K_Players/Tails.bin", kTails);
            s.add("3K_Players/TailSprite.bin", kTailSprite);
        } else {
            s.add("S2_Players/Tails.bin", kTails);
            s.add("S2_Players/TailSprite.bin", kTailSprite);
        }
    } else if (kind>=4) {
        s.add("3K_Players/Sonic.bin", kSonic);
        s.add("3K_Players/SuperSonic.bin", kSuperSonic);
    } else if (kind==2) {
        s.add("S2_Players/Sonic.bin", kSonic);
        s.add("S2_Players/SuperSonic.bin", kSuperSonic);
    } else {
        s.add("S1_Players/Sonic.bin", kSonic);
        s.add("S1_Players/SuperSonic.bin", kSuperSonic);
    }
    return s;
}

}  // namespace s3k_player_sprites
