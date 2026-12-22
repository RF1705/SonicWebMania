// Sonic 3 & Knuckles Zone: the stage's collision layers, for the player, its bounds and its music.
// Not the original Zone object yet, apart from the players' bounds (tools/sonic3k/zone_bounds.hpp), the players'
// colours its stage load copies from the global palette (tools/sonic3k/zone_palette.hpp) and the fade out that
// reloads the act after a death (tools/sonic3k/player_death.hpp); the music is a stand-in for the Music
// object.
#include "Objects.hpp"

#include <ctime>

#include "EntityLayout.hpp"
#include "player_death.hpp"
#include "zone_bounds.hpp"
#include "zone_palette.hpp"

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
namespace pd = s3k_player_death;

// Stand-in for the scene's fields the fade touches (+0x18, +0x4c3410, +0x4c34f8..+0x4c3508): with +0x4c34f8 0, as
// in a normal game, a reload is the same scene again.
pd::FadeScene fadeScene;

/** The leader's state for the fade: GetEntity(0)'s state slot. */
struct FadeGlue {
    std::uint64_t leader_state()
    {
        std::uint64_t callback = 0;
        std::memcpy(&callback, static_cast<const uint8 *>(RSDK.GetEntity(0)) + 0xf0, 8);
        return callback;
    }
    void set_scene(const char *category, const char *scene) { RSDK.SetScene(category, scene); }
    void load_scene() { RSDK.LoadScene(); }
    void fill_screen(std::int32_t colour, std::int32_t r, std::int32_t g, std::int32_t b) { RSDK.FillScreen(colour, r, g, b); }
};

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

// As 0x1fd520: the Zone entity in slot 12 keeps the players inside their bounds (0x200860), then any Zone entity
// runs its state slot (+0x60). Of its states only the fade out (State_Fade 0x1ff640) is reconstructed.
void Zone_Update(void)
{
    uint8 *e = reinterpret_cast<uint8 *>(SceneInfo->entity);
    if (SceneInfo->entitySlot == zb::kZoneSlot && Player && Zone) {
        zb::ZoneStatic z = LoadBounds();
        BoundsGlue glue;
        zb::handle_bounds(z, 0, glue); // scene +0x4c34ac: a normal floor
        StoreBounds(z);
    }
    pd::ZoneFade fade;
    s3k_layout::load(fade, e);
    if (fade.state.timer != 0) // the state runner 0x1400ad8f0
        --fade.state.timer;
    FadeGlue glue;
    switch (fade.state.callback) {
        case 0: break;
        case pd::kZoneStateFade: pd::state_fade(fade, fadeScene, glue); break;
        default: break; // the Zone's other states are not reconstructed
    }
    s3k_layout::store(fade, e);
}
void Zone_LateUpdate(void) {}

// The zone's timer (static +0x14c), as the zone update 0x1401ff770 counts it: every frame, kept to 15 bits.
// The cameras' bounds step with it.
// With it the rings' frame (+0x148): with S3K's rings (ring style 4) one of 8 every fourth frame.
void Zone_StaticUpdate(void)
{
    Zone->timer = (Zone->timer + 1) & 0x7fff;
    if (!(Zone->timer & 3))
        Zone->ringFrame = (Zone->ringFrame + 1) & 7;
}

// The Zone's draw slot (+0x70): of its draws only Draw_Fade 0x1fcd50.
void Zone_Draw(void)
{
    pd::ZoneFade fade;
    s3k_layout::load(fade, reinterpret_cast<uint8 *>(SceneInfo->entity));
    FadeGlue glue;
    if (fade.draw.callback == pd::kZoneDrawFade)
        pd::draw_fade(fade, glue);
}
void Zone_Create(void *data)
{
    (void)data;
    // Stand-in for the original create: the entity the stage load puts in slot 12 always updates.
    RSDK_THIS(Zone);
    self->active = ACTIVE_ALWAYS;
    fadeScene    = {};
}

void Zone_StageLoad(void)
{
    Zone->active = ACTIVE_ALWAYS;
    // As the original's stage load (0x1fee2c): the players' colours, the global palette's block for the stage
    // kind, into bank 0 from index 0 (an S3K stage, kind 4: bank 7's rows 8..13, Sonic's first).
    s3k_zone_palette::PaletteCopy colours;
    if (s3k_zone_palette::player_palette(4, colours))
        RSDK.CopyPalette(colours.source_bank, colours.source_index, 0, 0, colours.count);
    Zone->randSeed = static_cast<int32>(std::time(nullptr)); // 0x1fee88: the seed of the explosions' offsets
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
    Zone->ringFrame    = 0;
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
    // As the original's stage load (0x1fef08): the draw groups +0x25c..+0x262.
    static const uint8 kDrawGroups[7] = { 0, 6, 2, 8, 4, 12, 14 };
    std::memcpy(Zone->drawGroups, kDrawGroups, sizeof(kDrawGroups));
    // As the original's slot 12 (0x1fd520 handles the bounds only there): the Zone entity, after the players.
    RSDK.ResetEntitySlot(zb::kZoneSlot, Zone->classID, nullptr);
    PlayZoneMusic();
}

void Zone_Serialize(void) {}

} // namespace

void Zone_StartFadeOut(int32 speed, int32 colour)
{
    uint8 *e = static_cast<uint8 *>(RSDK.GetEntity(zb::kZoneSlot));
    pd::ZoneFade fade;
    s3k_layout::load(fade, e);
    pd::start_fade_out(fade, fadeScene, speed, colour);
    s3k_layout::store(fade, e);
}

void Zone_Register()
{
    RSDK.RegisterObject(reinterpret_cast<void **>(&Zone), "Zone", sizeof(EntityZone), sizeof(ObjectZone), Zone_Update, Zone_LateUpdate,
                        Zone_StaticUpdate, Zone_Draw, Zone_Create, Zone_StageLoad, nullptr, nullptr, Zone_Serialize, nullptr);
}

} // namespace s3k
