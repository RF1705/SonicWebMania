// Sonic 3 & Knuckles Cyclone (Rhinobot): the engine glue around the reconstructed core (tools/sonic3k/cyclone.hpp).
//
// It runs to and fro, skidding at the end of each run with a huff of dust, turns at edges, walls and steep slopes,
// and charges at a player in front of it. A player touching it breaks it with an attack (Player_CheckBadnikBreak:
// an animal, an explosion and the points), else is hurt.
//
// Stand-ins: the sprites of AIZ's folder (3K_AIZ/Cyclone.bin; the original takes the zone's folder from the Zone
// static +0x894's table); no debug mode list (0x1c6c70) and no super forms' class list (0x1fd460); not the special
// mode +0x4c3510 4.
#include "Objects.hpp"

#include <cstring>
#include <deque>
#include <utility>

#include "EntityLayout.hpp"
#include "cyclone.hpp"

namespace s3k {

ObjectCyclone *Cyclone = nullptr;

namespace {

namespace cy = s3k_cyclone;
using s3k_layout::load;
using s3k_layout::store;

cy::CycloneStatic cycloneStatic;

// The animators: the body at +0xa8 (frame +0xb0), the dust at +0xc8 (frame +0xd0).
Animator *AnimatorOf(uint8 *e, int which)
{
    return reinterpret_cast<Animator *>(e + (which == cy::kBody ? 0xb0 : 0xd0) - offsetof(Animator, frameID));
}

cy::CycloneStatic &Static()
{
    cycloneStatic.class_id = Cyclone ? Cyclone->classID : 0;
    return cycloneStatic;
}

cy::CycloneContext Context()
{
    cy::CycloneContext c;
    if (Zone) {
        c.collision_layers = Zone->fgLayers;      // +0x240
        c.zone_25e         = Zone->drawGroups[2]; // +0x25e
    }
    c.fg_low  = RSDK.GetTileLayerID("FG Low");  // Zone static +0x242
    c.fg_high = RSDK.GetTileLayerID("FG High"); // Zone static +0x244
    return c;
}

struct PlayerPos {
    std::int32_t x, y;
    uint8 *raw;
};
struct Pos {
    std::int32_t x, y;
};

/** The engine side of the core: the Cyclone is stored before and loaded after each engine call on it, while it is
 * still a Cyclone (a break resets it). */
struct Glue {
    uint8 *self;
    cy::CycloneEntity *core;

    bool alive() const { return Cyclone && reinterpret_cast<Entity *>(self)->classID == Cyclone->classID; }
    template <class F> auto on_self(F f)
    {
        if (alive())
            store(*core, self);
        auto r = f();
        if (alive())
            load(*core, self);
        return r;
    }
    void set_animation(cy::CycloneEntity &, std::uint16_t frames, int which, std::uint16_t anim, bool force, std::int32_t frame)
    {
        on_self([&] {
            RSDK.SetSpriteAnimation(frames, anim, AnimatorOf(self, which), force, frame);
            return 0;
        });
    }
    void process_animation(cy::CycloneEntity &, int which)
    {
        on_self([&] {
            RSDK.ProcessAnimation(AnimatorOf(self, which));
            return 0;
        });
    }
    int tile_grip(cy::CycloneEntity &, std::uint8_t layers, std::uint8_t mode, std::uint8_t plane, std::int32_t xo, std::int32_t yo,
                  std::int32_t tolerance)
    {
        return on_self([&] { return RSDK.ObjectTileGrip(self, layers, mode, plane, xo, yo, tolerance) ? 1 : 0; });
    }
    int tile_collision(cy::CycloneEntity &, std::uint8_t layers, std::uint8_t mode, std::uint8_t plane, std::int32_t xo,
                       std::int32_t yo, bool set_pos)
    {
        return on_self([&] { return RSDK.ObjectTileCollision(self, layers, mode, plane, xo, yo, set_pos) ? 1 : 0; });
    }
    std::uint16_t get_tile(std::uint16_t layer, std::int32_t tx, std::int32_t ty) { return RSDK.GetTile(layer, tx, ty); }
    std::uint8_t tile_angle(std::uint16_t tile, std::uint8_t plane, std::uint8_t mode)
    {
        return static_cast<std::uint8_t>(RSDK.GetTileAngle(tile, plane, mode));
    }
    template <class F> void for_each_player(F f)
    {
        if (!Player)
            return;
        void *entityPtr = nullptr;
        while (RSDK.GetActiveEntities(Player->classID, &entityPtr)) {
            const Entity *p = reinterpret_cast<const Entity *>(entityPtr);
            PlayerPos pos{ p->position.x, p->position.y, reinterpret_cast<uint8 *>(entityPtr) };
            f(pos);
        }
    }
    Pos player_position(std::uint16_t slot)
    {
        const Entity *p = reinterpret_cast<const Entity *>(RSDK.GetEntity(slot));
        return { p->position.x, p->position.y };
    }
    int badnik_touch(PlayerPos &p, cy::CycloneEntity &, const cy::Hitbox &h)
    {
        Hitbox box = { h.left, h.top, h.right, h.bottom };
        return on_self([&] { return Player_CheckBadnikTouch(p.raw, self, &box) ? 1 : 0; });
    }
    void badnik_break(PlayerPos &p, cy::CycloneEntity &, std::int32_t destroy)
    {
        on_self([&] { return Player_CheckBadnikBreak(p.raw, self, destroy); });
    }
    bool on_screen(const cy::CycloneEntity &)
    {
        return on_self([&] { return RSDK.CheckOnScreen(self, nullptr) != 0; });
    }
    bool pos_on_screen(std::int32_t x, std::int32_t y, std::int32_t rx, std::int32_t ry)
    {
        Vector2 pos = { x, y }, range = { rx, ry };
        return RSDK.CheckPosOnScreen(&pos, &range) != 0;
    }
    void play_sfx(std::uint16_t sfx) { RSDK.PlaySfx(sfx, false, 0xff); }
    void reset(cy::CycloneEntity &) { RSDK.ResetEntity(self, TYPE_BLANK, nullptr); }
    void draw_sprite(const cy::CycloneEntity &, int which, bool has_pos, std::int32_t x, std::int32_t y)
    {
        Vector2 pos = { x, y };
        RSDK.DrawSprite(AnimatorOf(self, which), has_pos ? &pos : nullptr, false);
    }
    void run_state(std::uint64_t) {}
};

void Cyclone_Update(void)
{
    uint8 *e = reinterpret_cast<uint8 *>(SceneInfo->entity);
    cy::CycloneEntity self;
    load(self, e);
    Glue glue{ e, &self };
    cy::update(self, Static(), Context(), glue);
    if (glue.alive())
        store(self, e);
}

void Cyclone_Draw(void)
{
    uint8 *e = reinterpret_cast<uint8 *>(SceneInfo->entity);
    cy::CycloneEntity self;
    load(self, e);
    Glue glue{ e, &self };
    cy::draw(self, glue);
}

void Cyclone_Create(void *)
{
    uint8 *e = reinterpret_cast<uint8 *>(SceneInfo->entity);
    cy::CycloneEntity self;
    load(self, e);
    Glue glue{ e, &self };
    cy::create(self, Static(), Context(), glue);
    store(self, e);
}

struct LoadGlue {
    std::uint16_t load_zone_frames(const char *) { return RSDK.LoadSpriteAnimation("3K_AIZ/Cyclone.bin", SCOPE_STAGE); }
    std::uint16_t get_sfx(const char *path) { return RSDK.GetSfx(path); }
    void debug_add(std::uint16_t) {}
    void badnik_class(std::uint16_t, int, int, int) {}
};

void Cyclone_StageLoad(void)
{
    LoadGlue glue;
    cy::stage_load(Static(), glue);
}

void Cyclone_Serialize(void)
{
    // As 0x27cc90.
    RSDK.SetEditableVar(VAR_UINT8, "direction", static_cast<uint8>(Cyclone->classID), offsetof(Entity, direction));
}

void Cyclone_StaticLoad(void *) { cy::static_init(cycloneStatic); } // 0x1078f0

} // namespace

void Cyclone_Register()
{
    RSDK.RegisterObject(reinterpret_cast<void **>(&Cyclone), "Cyclone", sizeof(EntityCyclone), sizeof(ObjectCyclone), Cyclone_Update,
                        nullptr, nullptr, Cyclone_Draw, Cyclone_Create, Cyclone_StageLoad, nullptr, nullptr, Cyclone_Serialize,
                        Cyclone_StaticLoad);
}

} // namespace s3k
