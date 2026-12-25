// Sonic 3 & Knuckles: the players carried from Angel Island Act 1 into the burning jungle (3K_AIZ2), the engine
// glue around the reconstructed core (tools/sonic3k/act_transfer.hpp), and S3K_AIZSetup's part that starts it.
//
// Act 1's S3K_AIZFire stores the act's players and companions 12032 px to the left (0x1ffd80) before it loads the
// next scene; the first StaticUpdate of that scene's S3K_AIZSetup (0x276e50) takes them over (0x276ab0): the players
// as they were, the camera and the bounds, the time, the checkpoint's stats, the burnt jungle's layers, palette and
// animated tiles, and the S3K_AIZFire that burns the jungle (its states in AIZFire.cpp).
//
// The kept copies are whole engine entities (CopyEntity), here outside the scene's globals: 288 of them, made the
// first time the act is stored.
//
// Stand-ins: of the store's classes there are no SignPost, Capsule, SuperFlicky, SuperSparkle or ImageTrail here
// (none stored, none made again); S3K_AIZSetup runs only the takeover's part of its StaticUpdate (its title card,
// the act's music and the takeover), the rest of its 1339 instructions (the zone's intro, its palettes and
// deformations) is not reconstructed; the Zone static's +0x224 is kept here.
#include "Objects.hpp"

#include <set>
#include <type_traits>
#include <vector>

#include "EntityLayout.hpp"
#include "EntityViews.hpp"
#include "SceneGlobals.hpp"
#include "act_transfer.hpp"
#include "aiz_fire_burn.hpp"

namespace s3k {

ObjectS3K_AIZSetup *S3K_AIZSetup = nullptr;

SceneGlobals &S3K_SceneGlobals()
{
    static SceneGlobals globals;
    return globals;
}

namespace {

namespace at = s3k_act_transfer;
using s3k_layout::host;

// The kept entities: more than an engine entity (sizeof(EntityBase), not known here) each.
constexpr std::size_t kKeptStride = 0x1000;
std::vector<uint8> keptEntities;
uint8 *Kept(int index)
{
    if (keptEntities.empty())
        keptEntities.assign(at::kMaxStored * kKeptStride, 0);
    return keptEntities.data() + static_cast<std::size_t>(index) * kKeptStride;
}

int32 zone224 = 0; // the Zone static's +0x224 (the restore's mode)

void Report(const char *what)
{
    static std::set<const char *> reported;
    if (reported.insert(what).second)
        RSDK.PrintLog(PRINT_NORMAL, "[Sonic 3 & Knuckles] act transfer: %s is not reconstructed yet", what);
}

uint16 ClassOf(at::Kind kind)
{
    switch (kind) {
        case at::kPlayer: return Player ? Player->classID : static_cast<uint16>(TYPE_BLANK);
        case at::kShield: return Shield ? Shield->classID : static_cast<uint16>(TYPE_BLANK);
        case at::kInvincibleStars: return InvincibleStars ? InvincibleStars->classID : static_cast<uint16>(TYPE_BLANK);
        case at::kItemBox: return ItemBox ? ItemBox->classID : static_cast<uint16>(TYPE_BLANK);
        case at::kAnimals: return Animals ? Animals->classID : static_cast<uint16>(TYPE_BLANK);
        default: return TYPE_BLANK; // SignPost, Capsule, SuperFlicky, SuperSparkle, ImageTrail: none here
    }
}

/** The engine side of the three routines, on views of the entities (EntityViews.hpp). */
struct Glue : EntityViews {
    // --- the store (0x1ffd80) ---
    template <class F> void for_each_active(at::Kind kind, F f)
    {
        each(ClassOf(kind), true, [&](uint8 *b) {
            if constexpr (std::is_invocable_v<F, at::TrailEntity &>)
                return f(view<at::TrailEntity>(b));
            else
                return f(view<at::StoreEntity>(b));
        });
    }
    template <class E> std::uint16_t slot_of(E &e) { return static_cast<std::uint16_t>(RSDK.GetEntitySlot(raw(&e))); }
    template <class E> void copy_out(int index, E &e)
    {
        flush();
        RSDK.CopyEntity(Kept(index), raw(&e), false);
    }
    at::Position cameraPos;
    at::Position *camera_of(at::StoreEntity &e)
    {
        uint8 *camera = nullptr;
        std::memcpy(&camera, raw(&e) + 0x130, sizeof(camera));
        if (!camera)
            return nullptr;
        std::memcpy(&cameraPos.x, camera + host(0x8), sizeof(int32));
        std::memcpy(&cameraPos.y, camera + host(0xc), sizeof(int32));
        return &cameraPos;
    }
    at::LeadPlayer &lead() { return view<at::LeadPlayer>(reinterpret_cast<uint8 *>(RSDK.GetEntity(0))); }
    bool has_flicky() { return false; }
    std::int16_t flicky_4() { return 0; }

    // --- the restore (0x1fd780) ---
    at::RestoreEntity &entity(std::uint16_t slot) { return view<at::RestoreEntity>(reinterpret_cast<uint8 *>(RSDK.GetEntity(slot))); }
    at::RestoreEntity &create()
    {
        flush();
        uint8 *e = reinterpret_cast<uint8 *>(RSDK.CreateEntity(TYPE_BLANK, nullptr, 0, 0));
        return view<at::RestoreEntity>(e);
    }
    at::RestoreEntity &kept(int index) { return view<at::RestoreEntity>(Kept(index)); }
    void copy_player(at::RestoreEntity &e, at::RestoreEntity &s)
    {
        // 0x1708e0: the whole player but the padding (the header's last byte and six gaps), to +0x3ba.
        flush();
        uint8 *d = raw(&e), *b = raw(&s);
        std::memcpy(d, b, host(0x5f));
        static const std::size_t gaps[][2] = { { 0x60, 0xea }, { 0xf0, 0x209 }, { 0x20c, 0x27c }, { 0x280, 0x2a1 },
                                               { 0x2a4, 0x2fd }, { 0x300, 0x374 }, { 0x378, 0x3ba } };
        for (auto &g : gaps)
            std::memcpy(d + g[0], b + g[0], g[1] - g[0]);
        reload();
    }
    void copy_header(at::RestoreEntity &e, at::RestoreEntity &s)
    {
        flush();
        std::memcpy(raw(&e), raw(&s), host(0x5f));
        reload();
    }
    void copy_shield_body(at::RestoreEntity &e, at::RestoreEntity &s)
    {
        flush();
        std::memcpy(raw(&e) + 0x60, raw(&s) + 0x60, 0x25);
        std::memcpy(raw(&e) + 0x88, raw(&s) + 0x88, 0x40);
        reload();
    }
    void copy_entity(at::RestoreEntity &e, at::RestoreEntity &s)
    {
        flush();
        RSDK.CopyEntity(raw(&e), raw(&s), false);
        reload();
    }
    void set_animation(at::RestoreEntity &e, std::uint16_t frames, std::uint16_t anim, bool force, std::int32_t frame)
    {
        flush();
        RSDK.SetSpriteAnimation(frames, anim, reinterpret_cast<Animator *>(raw(&e) + kPlayerAnimator), force, frame);
        reload();
    }
    void set_shield_animation(at::RestoreEntity &e, std::uint16_t frames, std::uint16_t anim, bool force, std::int32_t frame)
    {
        flush();
        RSDK.SetSpriteAnimation(frames, anim, Shield_Animator(raw(&e), 0), force, frame);
        reload();
    }
    void shield_restore(at::RestoreEntity &e)
    {
        flush();
        Shield_Restore(raw(&e));
        reload();
    }
    void signpost_create(at::RestoreEntity &, std::uint8_t) { Report("SignPost (0x1f4600)"); }
    void itembox_create(at::RestoreEntity &e, std::int32_t type)
    {
        flush();
        ItemBox_Setup(raw(&e), type);
        reload();
    }
    void capsule_create(at::RestoreEntity &, std::int32_t *) { Report("Capsule (0x1c2d10)"); }
    void capsule_1c5200(at::RestoreEntity &) {}
    void clear_kept(int bytes)
    {
        flush();
        if (bytes > 0)
            std::memset(Kept(0), 0, static_cast<std::size_t>(bytes));
        reload();
    }
    at::RestorePlayer &player(int slot) { return view<at::RestorePlayer>(reinterpret_cast<uint8 *>(RSDK.GetEntity(slot))); }
    at::RestoreCamera &camera(int slot) { return view<at::RestoreCamera>(reinterpret_cast<uint8 *>(RSDK.GetEntity(slot))); }
    void camera_hook(at::RestoreCamera &) {} // 0x98b20: nothing
    template <class F> void for_each_player(F f)
    {
        each(Player->classID, false, [&](uint8 *b) {
            f(view<at::RestorePlayer>(b));
            return true;
        });
    }

    // --- the takeover (0x276ab0) ---
    void tile_layer_group(int layer, int group)
    {
        if (TileLayer *l = RSDK.GetTileLayer(static_cast<uint16>(layer)))
            l->drawGroup[0] = static_cast<uint8>(group);
    }
    void copy_palette(int srcBank, int srcIndex, int dstBank, int dstIndex, int count)
    {
        RSDK.CopyPalette(static_cast<uint8>(srcBank), static_cast<uint8>(srcIndex), static_cast<uint8>(dstBank),
                         static_cast<uint8>(dstIndex), static_cast<uint8>(count));
    }
    void setup_animation(std::uint16_t frames, std::uint16_t anim, bool force, std::int32_t frame)
    {
        RSDK.SetSpriteAnimation(frames, anim, &S3K_AIZSetup->aniTiles, force, frame);
    }
    void draw_ani_tiles(int tile) { RSDK.DrawDynamicAniTiles(&S3K_AIZSetup->aniTiles, static_cast<uint16>(tile)); }
    at::LeadPlayer *lead_entity() { return &lead(); }
    template <class F> void for_each_player_layers(F f)
    {
        each(Player->classID, false, [&](uint8 *b) {
            f(view<at::TakeoverLayers>(b));
            return true;
        });
    }
    void shield_restore_layers(at::TakeoverLayers &p)
    {
        flush();
        Shield_Restore(raw(&p));
        reload();
    }
    template <class F> void for_each_title_card(F f)
    {
        each(TitleCard ? TitleCard->classID : static_cast<uint16>(TYPE_BLANK), false, [&](uint8 *b) {
            f(b[0x84]);
            return true;
        });
    }
    template <class F> void for_each_looking_player(F f)
    {
        each(Player->classID, false, [&](uint8 *b) {
            f(view<at::TakeoverPlayer>(b));
            return true;
        });
    }
    void player_animation(at::TakeoverPlayer &p, std::uint16_t frames, std::uint16_t anim, bool force, std::int32_t frame)
    {
        flush();
        RSDK.SetSpriteAnimation(frames, anim, reinterpret_cast<Animator *>(raw(&p) + kPlayerAnimator), force, frame);
        reload();
    }
    struct Fire {
        s3k_player::StateSlot *state;
        std::uint8_t *active;
    };
    s3k_aiz_burn::BurnEntity blankFire;
    Fire create_fire(std::int32_t x, std::int32_t y)
    {
        flush();
        if (!S3K_AIZFire)
            return { &blankFire.state, &blankFire.active };
        uint8 *e = reinterpret_cast<uint8 *>(RSDK.CreateEntity(S3K_AIZFire->classID, nullptr, x, y));
        s3k_aiz_burn::BurnEntity &f = view<s3k_aiz_burn::BurnEntity>(e);
        return { &f.state, &f.active };
    }
};

/** The Zone static's part the restore reads and writes (screen 0's), written back after. */
struct ZoneLink {
    at::RestoreZone zone;
    ZoneLink()
    {
        zone.camera_l  = Zone->cameraBoundsL[0];
        zone.camera_r  = Zone->cameraBoundsR[0];
        zone.camera_t  = Zone->cameraBoundsT[0];
        zone.camera_b  = Zone->cameraBoundsB[0];
        zone.player_l  = Zone->playerBoundsL[0];
        zone.player_r  = Zone->playerBoundsR[0];
        zone.player_t  = Zone->playerBoundsT[0];
        zone.player_b  = Zone->playerBoundsB[0];
        zone.death     = Zone->deathBoundary[0];
        zone.right_on  = Zone->playerBoundActiveR[0];
        zone.field_224 = zone224;
        zone.group_25e = Zone->drawGroups[2];
        zone.group_260 = Zone->drawGroups[4];
    }
    void write()
    {
        Zone->cameraBoundsL[0]      = zone.camera_l;
        Zone->cameraBoundsR[0]      = zone.camera_r;
        Zone->cameraBoundsT[0]      = zone.camera_t;
        Zone->cameraBoundsB[0]      = zone.camera_b;
        Zone->playerBoundsL[0]      = zone.player_l;
        Zone->playerBoundsR[0]      = zone.player_r;
        Zone->playerBoundsT[0]      = zone.player_t;
        Zone->playerBoundsB[0]      = zone.player_b;
        Zone->deathBoundary[0]      = zone.death;
        Zone->playerBoundActiveR[0] = zone.right_on;
        zone224                     = zone.field_224;
    }
};

at::RestoreContext Context(ZoneLink &link)
{
    at::RestoreContext c;
    c.player_class   = Player->classID;
    c.shield_class   = Shield ? Shield->classID : 0xffff;
    c.signpost_class = 0xffff; // no SignPost class here
    c.itembox_class  = ItemBox ? ItemBox->classID : 0xffff;
    c.capsule_class  = 0xffff; // no Capsule class here
    c.shield_frames  = Shield ? Shield->aniFrames : 0;
    c.zone           = &link.zone;
    static int32 noCamera[2];
    c.camera_max_x = Camera ? &Camera->maxX : &noCamera[0];
    c.camera_max_y = Camera ? &Camera->maxY : &noCamera[1];
    Player_SavedStats(&c.lives, &c.score, &c.shield);
    return c;
}

/** 0x276ab0: Angel Island Act 2 takes the players over. */
void AIZ2Takeover()
{
    SceneGlobals &g = S3K_SceneGlobals();
    ZoneLink link;
    at::RestoreContext c = Context(link);
    at::TakeoverState t;
    t.time[0]        = static_cast<std::uint8_t>(g.fire.minutes);
    t.time[1]        = static_cast<std::uint8_t>(g.fire.seconds);
    t.time[2]        = static_cast<std::uint8_t>(g.fire.centi);
    t.starpost_time  = StarPost_StoredTime();
    t.scene_minutes  = &SceneInfo->minutes;
    t.scene_seconds  = &SceneInfo->seconds;
    t.scene_centi    = &SceneInfo->milliseconds;
    t.starpost_stats = StarPost_Stats();
    t.setup_c9c      = &S3K_AIZSetup->c9c;
    t.zone_240       = Zone->fgLayers;
    t.fx_ani_frames  = FXAniTiles ? FXAniTiles->aniFrames : 0;
    Glue glue;
    at::aiz2_takeover(g.transfer, c, t, glue);
    glue.drop();
    link.write();
}

void S3K_AIZSetup_Update(void) {}
void S3K_AIZSetup_LateUpdate(void) {}

void S3K_AIZSetup_StaticUpdate(void)
{
    // 0x276e50, its first frame's takeover part: after Act 1's end (the scene's +0x4c3418) the title cards are
    // held back (+0x84) and the act's music set; with the players stored (+0x4c3410 2) they are taken over.
    if (S3K_AIZSetup->initDone)
        return;
    SceneGlobals &g = S3K_SceneGlobals();
    if (g.fire.aiz_flag == 1) {
        if (TitleCard) {
            void *entityPtr = nullptr;
            while (RSDK.GetAllEntities(TitleCard->classID, &entityPtr))
                reinterpret_cast<uint8 *>(entityPtr)[0x84] = 0;
        }
        Music_SetTrack(0, s3k_aiz_burn::kAct2Music, s3k_aiz_burn::kAct2Loop);
        if (g.transfer.mode == 2)
            AIZ2Takeover();
    }
    S3K_AIZSetup->initDone = 1;
}

void S3K_AIZSetup_Draw(void) {}
void S3K_AIZSetup_Create(void *) {}
void S3K_AIZSetup_StageLoad(void) { S3K_AIZSetup->initDone = 0; }

} // namespace

void ActTransfer_Store(std::int32_t x, std::int32_t y)
{
    SceneGlobals &g = S3K_SceneGlobals();
    at::StoreScreen screen;
    screen.x = ScreenInfo[0].position.x;
    screen.y = ScreenInfo[0].position.y;
    screen.w = ScreenInfo[0].size.x;
    screen.h = ScreenInfo[0].size.y;
    Glue glue;
    at::store(g.transfer, x, y, Zone ? Zone->timer : 0, screen, glue);
    glue.drop();
}

void S3K_AIZSetup_Register()
{
    RSDK.RegisterObject(reinterpret_cast<void **>(&S3K_AIZSetup), "S3K_AIZSetup", sizeof(EntityS3K_AIZSetup),
                        sizeof(ObjectS3K_AIZSetup), S3K_AIZSetup_Update, S3K_AIZSetup_LateUpdate,
                        S3K_AIZSetup_StaticUpdate, S3K_AIZSetup_Draw, S3K_AIZSetup_Create, S3K_AIZSetup_StageLoad,
                        nullptr, nullptr, nullptr, nullptr);
}

} // namespace s3k
