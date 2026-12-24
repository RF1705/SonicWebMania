// Sonic 3 & Knuckles: the scene's globals the acts share (the original's 0x144000210), as far as the reconstructed
// objects use them. They outlive the load of a scene: Angel Island Act 1 stores its players in them, Act 2 takes the
// players over from them.
#pragma once

#include "act_transfer.hpp"
#include "aiz_fire.hpp"

namespace s3k {

struct SceneGlobals {
    s3k_act_transfer::TransferGlobals transfer; // +0x18.. and the transfer's fields; transfer.mode is +0x4c3410
    s3k_aiz_fire::FireGlobals fire;             // its special (+0x4c3410) is transfer.mode: copied in and out
    std::int32_t field_c3348 = 0;               // +0xc3348
};

/** The one set of scene globals. */
SceneGlobals &S3K_SceneGlobals();

/** 0x1ffd80 for Angel Island Act 1's end: the act's players and their companions stored, moved by -(x, y). */
void ActTransfer_Store(std::int32_t x, std::int32_t y);

} // namespace s3k
