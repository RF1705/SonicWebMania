// Sonic 3 & Knuckles Zone: the stage's collision layers, for the player, its bounds and its music.
// Not the original Zone object yet, apart from the players' bounds (tools/sonic3k/zone_bounds.hpp), and the
// music is a stand-in for the Music object.
#include "Objects.hpp"

#include "EntityLayout.hpp"
#include "zone_bounds.hpp"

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

namespace zb = s3k_zone_bounds;

zb::ZoneStatic LoadBounds()
{
    zb::ZoneStatic z;
    for (int i = 0; i < 4; ++i) {
        z.player_l[i] = Zone->playerBoundsL[i];
        z.player_r[i] = Zone->playerBoundsR[i];
        z.player_t[i] = Zone->playerBoundsT[i];
        z.player_b[i] = Zone->playerBoundsB[i];
        z.death[i]    = Zone->deathBoundary[i];
        z.active_l[i] = Zone->playerBoundActiveL[i];
        z.active_r[i] = Zone->playerBoundActiveR[i];
        z.active_t[i] = Zone->playerBoundActiveT[i];
        z.active_b[i] = Zone->playerBoundActiveB[i];
    }
    z.scroll_speed = Zone->autoScrollSpeed;
    return z;
}
void StoreBounds(const zb::ZoneStatic &z)
{
    for (int i = 0; i < 4; ++i) {
        Zone->playerBoundActiveB[i] = z.active_b[i];
        Zone->playerBoundActiveT[i] = z.active_t[i];
    }
}

/** The players as the bounds see them: each active player in turn, loaded and stored around its turn. */
struct BoundsGlue {
    uint8 *current = nullptr;
    template <class F> void for_each_active_player(F f)
    {
        void *entity = nullptr;
        while (RSDK.GetActiveEntities(Player->classID, &entity)) {
            current = static_cast<uint8 *>(entity);
            zb::ZonePlayer p;
            s3k_layout::load(p, current);
            f(p);
            s3k_layout::store(p, current);
        }
        current = nullptr;
    }
    std::uint16_t slot_of(zb::ZonePlayer &) { return static_cast<std::uint16_t>(RSDK.GetEntitySlot(current)); }
    zb::BoundsHitbox hitbox_of(zb::ZonePlayer &)
    {
        // Frame hitbox 0 of the body animator, or the engine's empty default.
        zb::BoundsHitbox box;
        if (const Hitbox *h = RSDK.GetHitbox(reinterpret_cast<Animator *>(current + kPlayerAnimator), 0)) {
            box.left   = h->left;
            box.top    = h->top;
            box.right  = h->right;
            box.bottom = h->bottom;
        }
        return box;
    }
};

// As 0x1fd520: the Zone entity in slot 12 keeps the players inside their bounds (0x200860). Its state slot
// and the rest of the zone update are not reconstructed.
void Zone_Update(void)
{
    if (SceneInfo->entitySlot != zb::kZoneSlot || !Player || !Zone)
        return;
    zb::ZoneStatic z = LoadBounds();
    BoundsGlue glue;
    zb::handle_bounds(z, 0, glue); // scene +0x4c34ac: a normal floor
    StoreBounds(z);
}
void Zone_LateUpdate(void) {}

// The zone's timer (static +0x14c), as the zone update 0x1401ff770 counts it: every frame, kept to 15 bits.
// The cameras' bounds step with it.
void Zone_StaticUpdate(void) { Zone->timer = (Zone->timer + 1) & 0x7fff; }

void Zone_Draw(void) {}
void Zone_Create(void *data)
{
    (void)data;
    // Stand-in for the original create: the entity the stage load puts in slot 12 always updates.
    RSDK_THIS(Zone);
    self->active = ACTIVE_ALWAYS;
}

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
    Zone->autoScrollSpeed = 0;
    Zone->fgLayer   = low < LAYER_COUNT ? low : 0;
    Zone->drawGroup = 2; // stand-in: the original's value comes from its stage load
    // As the original's slot 12 (0x1fd520 handles the bounds only there): the Zone entity, after the players.
    RSDK.ResetEntitySlot(zb::kZoneSlot, Zone->classID, nullptr);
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
