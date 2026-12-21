// Synthetic checks of fx_ani_tiles.hpp: the AIZ1 scene's three FXAniTiles, the editor, disable and the paths.
#include "fx_ani_tiles.hpp"
#include <cassert>
#include <iostream>
#include <string>
#include <vector>
using namespace s3k_fx_ani_tiles;

namespace {
struct Eng {
    std::vector<std::string> calls;
    void set_animation(std::uint16_t frames, std::uint16_t anim, bool force, std::int32_t frame) {
        calls.push_back("anim " + std::to_string(frames) + " " + std::to_string(anim) + " " + std::to_string(force) + " " +
                        std::to_string(frame));
    }
    void process_animation() {calls.push_back("process");}
    void draw_tiles(std::uint16_t tile) {calls.push_back("tiles " + std::to_string(tile));}
};
}  // namespace

int main() {
    // AIZ1: (aniID, frameID, tileID) = (0, 0, 704), (1, 0, 701), (2, 0, 707), all animated.
    const std::uint32_t rows[3][3] = {{0, 0, 704}, {1, 0, 701}, {2, 0, 707}};
    for (auto& row : rows) {
        AniTiles t;
        t.ani_id = row[0];
        t.frame_id = static_cast<std::int32_t>(row[1]);
        t.tile_id = row[2];
        t.animate = 1;
        Eng e;
        create(t, false, 7, e);
        assert(t.active == kActiveNormal && t.animate == 1);
        assert(e.calls.size() == 1 && e.calls[0] == "anim 7 " + std::to_string(row[0]) + " 1 0");
        for (int frame = 0; frame < 3; ++frame) update(t, e);
        assert(e.calls.size() == 7 && e.calls[1] == "process" && e.calls[2] == "tiles " + std::to_string(row[2]));
    }
    {   // The editor animates every placed object and sets no animation.
        AniTiles t;
        Eng e;
        create(t, true, 7, e);
        assert(t.animate == 1 && t.active == 0 && e.calls.empty());
    }
    {   // Not animated: the tiles keep the set frame; disabled: nothing is drawn.
        AniTiles t;
        t.tile_id = 0x12345;
        Eng e;
        update(t, e);
        assert(e.calls.size() == 1 && e.calls[0] == "tiles " + std::to_string(0x2345));
        t.disable = 1;
        t.animate = 1;
        e.calls.clear();
        update(t, e);
        assert(e.calls.size() == 1 && e.calls[0] == "process");
    }
    assert(sprite_path("3K_AIZ", false, 0) == "3K_AIZ/AniTiles.bin");
    assert(sprite_path("3K_LRZ", true, 0) == "3K_LRZ/AniTiles1.bin");
    assert(sprite_path("3K_LRZ", true, 1) == "3K_LRZ/AniTiles2.bin");
    std::cout << "fx_ani_tiles: all checks pass\n";
}
