// Synthetic checks of player_sprites.hpp: the players' sprite sets by stage kind and character.
#include "player_sprites.hpp"

#include <cassert>
#include <cstring>
#include <iostream>

using namespace s3k_player_sprites;

namespace {

bool is(const SpriteLoads& s, int i, const char* path, std::uint16_t offset) {
    return i<s.count && std::strcmp(s.loads[i].path, path)==0 && s.loads[i].static_offset==offset;
}

void test_sonic3k() {
    for (int kind = 4; kind<=6; ++kind) {
        auto s = player_sprites(kind, 1);
        assert(s.count==2 && is(s, 0, "3K_Players/Sonic.bin", kSonic) && is(s, 1, "3K_Players/SuperSonic.bin", kSuperSonic));
        assert(s.set_36c && s.value_36c==0);
        s = player_sprites(kind, 2);
        assert(s.count==2 && is(s, 0, "3K_Players/Tails.bin", kTails) && is(s, 1, "3K_Players/TailSprite.bin", kTailSprite));
        s = player_sprites(kind, 4);
        assert(s.count==1 && is(s, 0, "3K_Players/Knux.bin", kKnuckles) && s.set_36c && s.value_36c==0);
        s = player_sprites(kind, 8);
        assert(s.count==1 && is(s, 0, "3K_Players/Amy.bin", kAmy));
        s = player_sprites(kind, 11);   // a scene's mask (Sonic, Tails and character 8) is no character: Sonic's
        assert(s.count==2 && is(s, 0, "3K_Players/Sonic.bin", kSonic));
    }
}

void test_classic_kinds() {
    for (int kind = 0; kind<=1; ++kind) {
        auto s = player_sprites(kind, 1);
        assert(s.count==2 && is(s, 0, "S1_Players/Sonic.bin", kSonic) && is(s, 1, "S1_Players/SuperSonic.bin", kSuperSonic));
        s = player_sprites(kind, 2);
        assert(s.count==2 && is(s, 0, "S2_Players/Tails.bin", kTails) && is(s, 1, "S2_Players/TailSprite.bin", kTailSprite));
        assert(is(player_sprites(kind, 4), 0, "3K_Players/Knux.bin", kKnuckles));
        assert(is(player_sprites(kind, 8), 0, "3K_Players/Amy.bin", kAmy));
    }
    auto s = player_sprites(2, 0);
    assert(s.count==2 && is(s, 0, "S2_Players/Sonic.bin", kSonic) && is(s, 1, "S2_Players/SuperSonic.bin", kSuperSonic));
    assert(is(player_sprites(2, 2), 0, "S2_Players/Tails.bin", kTails));
    assert(is(player_sprites(2, 4), 0, "3K_Players/Knux.bin", kKnuckles));
}

void test_mania_kind() {
    auto s = player_sprites(3, 1);
    assert(s.count==2 && is(s, 0, "SM_Players/Sonic.bin", kSonic) && is(s, 1, "SM_Players/SuperSonic.bin", kSuperSonic));
    assert(s.set_36c && s.value_36c==1);
    s = player_sprites(3, 2);
    assert(s.count==2 && is(s, 0, "SM_Players/Tails.bin", kTails) && is(s, 1, "SM_Players/TailSprite.bin", kTailSprite));
    s = player_sprites(3, 4);
    assert(s.count==1 && is(s, 0, "SM_Players/Knux.bin", kKnuckles) && s.value_36c==1);
    s = player_sprites(3, 8);   // Amy's, then Sonic's
    assert(s.count==3 && is(s, 0, "SM_Players/Amy.bin", kAmy) && is(s, 1, "SM_Players/Sonic.bin", kSonic)
           && is(s, 2, "SM_Players/SuperSonic.bin", kSuperSonic));
}

void test_other_kinds() {
    for (int kind : {7, 8, -1, 0x7fffffff}) {
        const auto s = player_sprites(kind, 4);
        assert(s.count==0 && !s.set_36c);
    }
}

}  // namespace

int main() {
    test_sonic3k();
    test_classic_kinds();
    test_mania_kind();
    test_other_kinds();
    std::cout << "player sprites: ok\n";
}
