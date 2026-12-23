// Sonic 3 & Knuckles Platform: the engine glue around the reconstructed core (tools/sonic3k/platform.hpp).
//
// The platforms the players stand on: Create places them by type, Update runs their state and collision and carries
// their children, Draw draws them (and a swing's chain). Reconstructed are the fixed (type 0) and the linear (type 2,
// AIZ's floating platforms) states and the platform collision (collision 0, from above only); the other types are
// placed as the original places them but stand still, the other collisions do nothing.
//
// Stand-ins: the sprites of AIZ's folder (3K_AIZ/Platform.bin; the original takes the zone's folder from the Zone
// static +0x894's table); the Zone's +0x88c (it clears the push masks) is 0; the scene's floor is down (+0x4c34ac 0,
// the tile mode +0x4c34a8 1); no ScreenWrap and no draw hook; a player moves with the platform by a plain add (the
// classic path of 0x2d61d0, without its tile-checked move); type 23 (ICZ's chains) is a fixed platform.
#include "Objects.hpp"

#include <cstring>

#include "EntityLayout.hpp"
#include "platform.hpp"

namespace s3k {

ObjectPlatform *Platform = nullptr;

namespace {

namespace pl = s3k_platform;

pl::PlatformStatic platformStatic;

// The animator +0xd0 (its frame 8 bytes in), laid out as the Player's.
Animator *AnimatorOf(uint8 *e) { return reinterpret_cast<Animator *>(e + 0xd0 + 8 - offsetof(Animator, frameID)); }

// The generated adapters skip the hitbox (+0xc8).
void Load(pl::PlatformEntity &e, const uint8 *raw)
{
    s3k_layout::load(e, raw);
    std::memcpy(&e.hitbox, raw + 0xc8, sizeof(e.hitbox));
}

void Store(const pl::PlatformEntity &e, uint8 *raw)
{
    s3k_layout::store(e, raw);
    std::memcpy(raw + 0xc8, &e.hitbox, sizeof(e.hitbox));
}

pl::PlatformStatic &Static()
{
    platformStatic.class_id = Platform ? Platform->classID : 0;
    return platformStatic;
}

pl::PlatformContext Context()
{
    pl::PlatformContext c;
    if (Zone) {
        c.zone_25e   = Zone->drawGroups[2]; // +0x25e
        c.zone_25f   = Zone->drawGroups[3]; // +0x25f
        c.zone_260   = Zone->drawGroups[4]; // +0x260
        c.zone_timer = Zone->timer;         // +0x14c
    }
    c.scene_4c34a8   = 1;
    c.floor_mode     = 0;
    c.in_editor      = SceneInfo->inEditor;
    c.entity_slot    = static_cast<std::uint16_t>(SceneInfo->entitySlot);
    c.scene_state    = static_cast<std::uint8_t>(SceneInfo->state);
    c.item_box_class = ItemBox ? ItemBox->classID : 0;
    c.spikes_class   = Spikes ? Spikes->classID : 0;
    return c;
}

struct PlayerRef {
    uint8 *raw;
    pl::PlatformPlayer f;
};

/** The engine side of the core: the platform is stored before each engine call that reads it and loaded after; a
 * player is loaded when the core meets it, stored and loaded around the engine's checks, stored at the end. */
struct Glue {
    uint8 *self;
    pl::PlatformEntity *core;
    pl::PlatformStatic *s;
    const pl::PlatformContext *c;
    pl::ChildEntity kids[4];
    uint8 *kidRaw[4] = {};
    int nkid = 0;

    template <class F> auto on_self(F f)
    {
        Store(*core, self);
        auto r = f();
        Load(*core, self);
        return r;
    }
    void set_animation(pl::PlatformEntity &, std::uint16_t frames, std::uint16_t anim, bool force, std::int32_t frame)
    {
        on_self([&] {
            RSDK.SetSpriteAnimation(frames, anim, AnimatorOf(self), force, frame);
            return 0;
        });
    }
    int frame_char(pl::PlatformEntity &) { return on_self([&] { return static_cast<int>(RSDK.GetFrameID(AnimatorOf(self))); }); }
    const pl::Hitbox *animation_hitbox(pl::PlatformEntity &, int id)
    {
        static_assert(sizeof(pl::Hitbox) == sizeof(Hitbox), "the hitboxes must match the engine's");
        return on_self([&] { return reinterpret_cast<const pl::Hitbox *>(RSDK.GetHitbox(AnimatorOf(self), static_cast<uint8>(id))); });
    }
    bool get_hitbox(pl::PlatformEntity &e, int id, pl::Hitbox &out)
    {
        const pl::Hitbox *h = animation_hitbox(e, id);
        if (h)
            out = *h;
        return h != nullptr;
    }
    int sin1024(int a) { return RSDK.Sin1024(a); }
    int cos1024(int a) { return RSDK.Cos1024(a); }
    int sin256(int a) { return RSDK.Sin256(a); }
    int slot_of(const pl::PlatformEntity &) { return RSDK.GetEntitySlot(self); }
    pl::ChildEntity &child(int slot)
    {
        const int i  = nkid < 4 ? nkid++ : 3;
        kidRaw[i]    = reinterpret_cast<uint8 *>(RSDK.GetEntity(static_cast<uint16>(slot)));
        s3k_layout::load(kids[i], kidRaw[i]);
        return kids[i];
    }
    void child_done(pl::ChildEntity &k)
    {
        const int i = static_cast<int>(&k - kids);
        s3k_layout::store(k, kidRaw[i]);
        if (nkid > 0 && i == nkid - 1)
            --nkid;
    }
    void hold_item_box(pl::ChildEntity &k, pl::PlatformEntity &)
    {
        const std::uint64_t parent = reinterpret_cast<std::uintptr_t>(self); // +0x128: the platform holding it
        std::memcpy(kidRaw[&k - kids] + 0x128, &parent, sizeof(parent));
    }
    bool screen_wrap() { return false; }
    void draw_hook() {}
    bool sfx_playing(std::uint16_t sfx) { return RSDK.IsSfxPlaying(sfx); }
    void stop_sfx(std::uint16_t sfx) { RSDK.StopSfx(sfx); }
    void process_animation(pl::PlatformEntity &)
    {
        on_self([&] {
            RSDK.ProcessAnimation(AnimatorOf(self));
            return 0;
        });
    }
    void draw_sprite(pl::PlatformEntity &, std::int32_t x, std::int32_t y)
    {
        Store(*core, self);
        Vector2 pos{ x, y };
        RSDK.DrawSprite(AnimatorOf(self), &pos, false);
    }
    void draw_rect(int x, int y, int w, int h, int color, int alpha, int ink, int screen)
    {
        RSDK.DrawRect(x, y, w, h, color, alpha, ink, screen);
    }
    template <class F> void for_each_player(F f)
    {
        if (!Player)
            return;
        void *entityPtr = nullptr;
        while (RSDK.GetActiveEntities(Player->classID, &entityPtr)) {
            PlayerRef p{ reinterpret_cast<uint8 *>(entityPtr), {} };
            s3k_layout::load(p.f, p.raw);
            f(p);
            s3k_layout::store(p.f, p.raw);
        }
    }
    pl::PlatformPlayer &fields(PlayerRef &p) { return p.f; }
    std::uint32_t player_slot(PlayerRef &p) { return static_cast<std::uint16_t>(RSDK.GetEntitySlot(p.raw)); }
    int check_platform(PlayerRef &p, pl::PlatformEntity &, const pl::Hitbox *h)
    {
        if (!h)
            return 0;
        Hitbox box = { h->left, h->top, h->right, h->bottom };
        s3k_layout::store(p.f, p.raw);
        const int r = on_self([&] { return Player_CheckCollisionPlatform(p.raw, self, &box) ? 1 : 0; });
        s3k_layout::load(p.f, p.raw);
        return r;
    }
    // 0x2d61d0's classic path: the position plus the move.
    void move_player(PlayerRef &p, std::int32_t dx, std::int32_t dy)
    {
        p.f.x = static_cast<std::int32_t>(static_cast<std::uint32_t>(p.f.x) + static_cast<std::uint32_t>(dx));
        p.f.y = static_cast<std::int32_t>(static_cast<std::uint32_t>(p.f.y) + static_cast<std::uint32_t>(dy));
    }
    void run_state(pl::PlatformEntity &e, std::uint64_t cb)
    {
        switch (cb) {
            case pl::kStateFixed: pl::state_fixed(e, *this); break;
            case pl::kStateLinear: pl::state_linear(e, *c, *this); break;
            case pl::kCollisionPlatform: pl::collision_platform(e, *s, *c, *this); break;
            default: break; // the states and collisions not reconstructed
        }
    }
};

void Platform_Update(void)
{
    uint8 *e = reinterpret_cast<uint8 *>(SceneInfo->entity);
    pl::PlatformEntity self;
    Load(self, e);
    const pl::PlatformContext c = Context();
    Glue glue{ e, &self, &Static(), &c, {} };
    pl::update(self, *glue.s, c, glue);
    Store(self, e);
}

void Platform_StaticUpdate(void)
{
    const pl::PlatformContext c = Context();
    Glue glue{ nullptr, nullptr, &Static(), &c, {} };
    pl::static_update(*glue.s, c, glue);
}

void Platform_Draw(void)
{
    uint8 *e = reinterpret_cast<uint8 *>(SceneInfo->entity);
    pl::PlatformEntity self;
    Load(self, e);
    const pl::PlatformContext c = Context();
    Glue glue{ e, &self, &Static(), &c, {} };
    pl::draw(self, *glue.s, c, glue);
    Store(self, e);
}

void Platform_Create(void *)
{
    uint8 *e = reinterpret_cast<uint8 *>(SceneInfo->entity);
    pl::PlatformEntity self;
    Load(self, e);
    const pl::PlatformContext c = Context();
    Glue glue{ e, &self, &Static(), &c, {} };
    pl::create(self, *glue.s, c, glue);
    Store(self, e);
}

void Platform_StageLoad(void)
{
    // As 0x1aa700 for AIZ: the sprites and the sounds.
    pl::PlatformStatic &s = Static();
    s.frames              = RSDK.LoadSpriteAnimation("3K_AIZ/Platform.bin", SCOPE_STAGE);
    RSDK.GetSfx("Stage/Clacker.wav");
    RSDK.GetSfx("Stage/Clang.wav");
    RSDK.GetSfx("Global/Push.wav");
    RSDK.GetSfx("Stage/Clack3.wav");
    RSDK.GetSfx("Stage/Extend.wav");
    RSDK.GetSfx("Stage/Retract.wav");
    s.sfx_pulley = RSDK.GetSfx("Stage/Pulley.wav");
    RSDK.GetSfx("Stage/Impact4.wav");
    RSDK.GetSfx("Stage/Impact5.wav");
}

void Platform_Serialize(void)
{
    // As 0x1aa580.
    const uint8 id = static_cast<uint8>(Platform->classID);
    RSDK.SetEditableVar(VAR_INT32, "type", id, 0x80);
    RSDK.SetEditableVar(VAR_VECTOR2, "amplitude", id, 0x84);
    RSDK.SetEditableVar(VAR_INT32, "speed", id, 0x8c);
    RSDK.SetEditableVar(VAR_BOOL, "hasTension", id, 0x90);
    RSDK.SetEditableVar(VAR_INT8, "frameID", id, 0x94);
    RSDK.SetEditableVar(VAR_UINT8, "collision", id, 0x95);
    RSDK.SetEditableVar(VAR_VECTOR2, "tileOrigin", id, 0x98);
    RSDK.SetEditableVar(VAR_INT32, "childCount", id, 0xf0);
    RSDK.SetEditableVar(VAR_INT32, "angle", id, offsetof(Entity, angle)); // +0x28
    RSDK.SetEditableVar(VAR_UINT8, "chainDir", id, 0xf4);
}

void Platform_StaticLoad(void *)
{
    platformStatic        = pl::PlatformStatic{};
    platformStatic.frames = 0xffff;
}

} // namespace

void Platform_Register()
{
    RSDK.RegisterObject(reinterpret_cast<void **>(&Platform), "Platform", sizeof(EntityPlatform), sizeof(ObjectPlatform),
                        Platform_Update, nullptr, Platform_StaticUpdate, Platform_Draw, Platform_Create, Platform_StageLoad,
                        nullptr, nullptr, Platform_Serialize, Platform_StaticLoad);
}

} // namespace s3k
