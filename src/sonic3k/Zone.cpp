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

// The zone's timer (static +0x14c), as the zone update 0x1401ff770 counts it: every frame, kept to 15 bits.
// The cameras' bounds step with it.
void Zone_StaticUpdate(void) { Zone->timer = (Zone->timer + 1) & 0x7fff; }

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

    // Stand-in for the original's bounds (its stage load is not reconstructed): the whole foreground for
    // every screen's camera, and the same for the players (16.16); the BoundsMarker objects narrow them.
    // The left and right player bounds in force, the top and bottom not, the death bound at the bottom.
    TileLayer *layer   = low < LAYER_COUNT ? RSDK.GetTileLayer(low) : nullptr;
    const int32 width  = layer ? layer->width << 4 : 0x7fff;
    const int32 height = layer ? layer->height << 4 : 0x7fff;
    Zone->timer        = 0;
    for (int32 i = 0; i < 4; ++i) {
        Zone->cameraBoundsL[i] = 0;
        Zone->cameraBoundsR[i] = width;
        Zone->cameraBoundsT[i] = 0;
        Zone->cameraBoundsB[i] = height;
        Zone->playerBoundsL[i] = 0;
        Zone->playerBoundsR[i] = width << 16;
        Zone->playerBoundsT[i] = 0;
        Zone->playerBoundsB[i] = height << 16;
        Zone->deathBoundary[i] = height << 16;
        Zone->playerBoundActiveL[i] = 1;
        Zone->playerBoundActiveR[i] = 1;
        Zone->playerBoundActiveT[i] = 0;
        Zone->playerBoundActiveB[i] = 0;
    }
    Zone->fgLayer   = low < LAYER_COUNT ? low : 0;
    Zone->drawGroup = 2; // stand-in: the original's value comes from its stage load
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
