// Synthetic checks of zone_palette.hpp: the players' colours by stage kind.
#include "zone_palette.hpp"

#include <cassert>
#include <iostream>

using namespace s3k_zone_palette;

int main() {
    PaletteCopy c;
    assert(player_palette(4, c) && c.source_bank==7 && c.source_index==0x80 && c.count==0x60);   // S3K: Sonic's row 8
    assert(player_palette(5, c) && c.source_bank==7 && c.source_index==0x80 && c.count==0x60);
    assert(player_palette(0, c) && c.source_bank==7 && c.source_index==0 && c.count==0x40);
    assert(player_palette(1, c) && c.source_bank==7 && c.source_index==0 && c.count==0x40);
    assert(player_palette(2, c) && c.source_bank==7 && c.source_index==0x40 && c.count==0x40);
    assert(player_palette(3, c) && c.source_bank==6 && c.source_index==0 && c.count==0x80);
    assert(!player_palette(6, c) && !player_palette(-1, c));
    std::cout << "zone palette: all checks pass\n";
}
