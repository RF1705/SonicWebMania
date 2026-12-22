// Sonic 3 & Knuckles (Sonic Origins): the players' colours, copied by the Zone object's stage load.
//
// Portable core reconstructed from SonicOrigins.exe: in the Zone's stage load, at 0x1fee2c..0x1fee86 (after the
// stage's draw groups and before the act's palette setup 0x140a58d94), the stage kind (scene +0x4c3400) picks a
// block of the global palette that goes to bank 0 from index 0 with CopyPalette (API +0x290; source bank, source
// index, destination bank, destination index, count):
//   kinds 0 and 1: bank 7 from 0x00, 0x40 colours        kind 3: bank 6 from 0x00, 0x80 colours
//   kind 2: bank 7 from 0x40, 0x40 colours               kinds 4 and 5: bank 7 from 0x80, 0x60 colours
// Any other kind (as unsigned, above 5) copies nothing. For Sonic 3 & Knuckles' stages (kind 4) that is the global
// palette's rows 8..13 (Sonic's colours in row 8, then Tails', Knuckles' and the others') into rows 0..5, which the
// players' sprites are drawn with; the stage's own palette has no rows there.
#pragma once

#include <cstdint>

namespace s3k_zone_palette {

struct PaletteCopy {
    std::uint8_t source_bank = 0, source_index = 0, count = 0;   // to bank 0 from index 0
};

/** The global palette block for the stage kind (scene +0x4c3400), or false for none. */
inline bool player_palette(std::int32_t stage_kind, PaletteCopy& copy) {
    switch (static_cast<std::uint32_t>(stage_kind)) {
    case 0: case 1: copy = {7, 0x00, 0x40}; return true;
    case 2: copy = {7, 0x40, 0x40}; return true;
    case 3: copy = {6, 0x00, 0x80}; return true;
    case 4: case 5: copy = {7, 0x80, 0x60}; return true;
    default: return false;
    }
}

}  // namespace s3k_zone_palette
