// Sonic 3 & Knuckles Zone: the stage's collision layers, for the player, and its music.
// Not the original Zone object yet, and the music is a stand-in for the Music object.
#include "Objects.hpp"

namespace s3k {

ObjectZone *Zone = nullptr;

namespace {

/** Stand-in for the Music object: the zone's track, as the game asks for it ("3K/<name>.ogg"). Converted from
 * Sonic Origins' Music03_S3K files into retro/sonic3-origins-audio.rsdk, it loops at Sonic Origins' own loop point. */
struct ZoneMusic {
    const char *folder; ///< The scene's stage folder.
    const char *track;
};
constexpr ZoneMusic kZoneMusic[] = {
    { "3K_AIZ1", "3K/AngelIsland1.ogg" },
    { "3K_AIZ2", "3K/AngelIsland2.ogg" },
};

void PlayZoneMusic()
{
    for (const ZoneMusic &music : kZoneMusic) {
        if (RSDK.CheckSceneFolder(music.folder)) {
            RSDK.PlayStream(music.track, 0, 0, 0, true);
            return;
        }
    }
}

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
    PlayZoneMusic();
}

void Zone_Serialize(void) {}

} // namespace

void Zone_Register()
{
    RSDK.RegisterObject(reinterpret_cast<void **>(&Zone), "Zone", sizeof(EntityZone), sizeof(ObjectZone), Zone_Update, Zone_LateUpdate,
                        Zone_StaticUpdate, Zone_Draw, Zone_Create, Zone_StageLoad, nullptr, nullptr, Zone_Serialize, nullptr);
}

} // namespace s3k
