// Sonic 3 & Knuckles Zone: the stage's collision layers, for the player.
// Not the original Zone object yet.
#include "Objects.hpp"

namespace s3k {

ObjectZone *Zone = nullptr;

namespace {

void Zone_Update(void) {}
void Zone_LateUpdate(void) {}

void Zone_StaticUpdate(void) {}

void Zone_Draw(void) {}
void Zone_Create(void *data) { (void)data; }

void Zone_StageLoad(void)
{
    Zone->active = ACTIVE_ALWAYS;
    const uint16 low  = RSDK.GetTileLayerID("FG Low");
    const uint16 high = RSDK.GetTileLayerID("FG High");
    Zone->fgLayers    = 0;
    if (low < LAYER_COUNT)
        Zone->fgLayers |= 1 << low;
    if (high < LAYER_COUNT)
        Zone->fgLayers |= 1 << high;
}

void Zone_Serialize(void) {}

} // namespace

void Zone_Register()
{
    RSDK.RegisterObject(reinterpret_cast<void **>(&Zone), "Zone", sizeof(EntityZone), sizeof(ObjectZone), Zone_Update, Zone_LateUpdate,
                        Zone_StaticUpdate, Zone_Draw, Zone_Create, Zone_StageLoad, nullptr, nullptr, Zone_Serialize, nullptr);
}

} // namespace s3k
