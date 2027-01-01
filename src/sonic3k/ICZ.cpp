// Sonic 3 & Knuckles for the RSDKv5U engine.
#include "RawGlue.hpp"
#include "EntityLayout.hpp"

#include "icz_intro.hpp"
#include "icz_setup.hpp"

namespace s3k {

namespace {

using namespace s3k_raw;
namespace ic = s3k_icz;

RawGlue w;

uint8 Id(Cls c) { return static_cast<uint8>(w.id(c)); }

/** The background's own lines: the two layers of the mountain seen from the caves stand still up and down but for the screen's part. */
void Lines(ScanlineInfo *lines, int layer, int below)
{
    if (TileLayer *l = RSDK.GetTileLayer(static_cast<uint16>(layer)))
        RSDK.ProcessParallax(l);
    ic::far_lines(ScreenInfo->position.y, ScreenInfo->size.y, below,
                  [&](int i, int32 y) { lines[i].position.y = (lines[i].position.y & 0xffff) | y; });
}
void PlainLines(ScanlineInfo *)
{
    if (TileLayer *l = RSDK.GetTileLayer(0))
        RSDK.ProcessParallax(l);
}
void NearLines(ScanlineInfo *lines) { Lines(lines, 1, ic::kNearBelow); }
void FarLines(ScanlineInfo *lines) { Lines(lines, 0, ic::kFarBelow); }

} // namespace

void RawGlue::layer_scanline(int i, std::uint64_t callback)
{
    if (TileLayer *layer = RSDK.GetTileLayer(static_cast<uint16>(i)))
        layer->scanlineCallback = callback == ic::kScanNear ? NearLines : callback == ic::kScanFar ? FarLines : PlainLines;
}

bool ICZ_RunStep(uint8 *sequence, std::uint64_t step, bool &done)
{
    if (!ic::is_snow_step(step))
        return false;
    done = ic::snow_step(step, Ent{ sequence }, w);
    return true;
}

void ICZ_Register()
{
    RegisterRaw<0x60>(
        kICZSetup, "S3K_ICZSetup", 0x478, nullptr,
        [] {
            if (Zone)
                ic::setup_static_update(w);
        },
        nullptr, nullptr, [] { ic::setup_stage_load(w); }, nullptr, [](ObjectRaw *object) { KeepHeader(object, ic::setup_static_load); });
    RegisterRaw<0x90>(
        kBGSwitch, "BGSwitch", 0xb0, [] { ic::switch_update(RawSelf(), w); }, nullptr, nullptr, [](void *) { ic::switch_create(RawSelf(), w); },
        [] { ic::switch_stage_load(w); },
        [] {
            const uint8 id = Id(kBGSwitch);
            RSDK.SetEditableVar(VAR_VECTOR2, "size", id, ic::kSwitchSize);
            RSDK.SetEditableVar(VAR_UINT8, "bgID", id, ic::kSwitchShows);
        },
        [](ObjectRaw *object) { KeepHeader(object, ic::switch_static_load); });
    RegisterRaw<0x108>(
        kICZ1Intro, "S3K_ICZ1Intro", 0x28, [] { ic::intro_update(RawSelf(), w); }, nullptr, [] { ic::intro_draw(RawSelf(), w); },
        [](void *data) { ic::intro_create(RawSelf(), static_cast<int>(reinterpret_cast<std::intptr_t>(data)), w); }, [] { ic::intro_stage_load(w); },
        [] {
            const uint8 id = Id(kICZ1Intro);
            RSDK.SetEditableVar(VAR_ENUM, "type", id, ic::kIntroType);
            RSDK.SetEditableVar(VAR_VECTOR2, "activationSize", id, ic::kIntroSize);
            RSDK.SetEditableVar(VAR_INT32, "parameter1", id, ic::kIntroParam);
            RSDK.SetEditableVar(VAR_INT32, "parameter2", id, ic::kIntroParam2);
        },
        [](ObjectRaw *object) { KeepHeader(object, ic::intro_static_load); });
}

} // namespace s3k
