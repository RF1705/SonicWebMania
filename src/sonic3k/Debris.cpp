// Sonic 3 & Knuckles Debris: the engine glue around the reconstructed core (tools/sonic3k/debris.hpp).
//
// The pieces of broken things (here the AIZRockPile's): moving with their speed, falling by their gravity,
// animating, gone at their animation's end frame (id 0x39), when their timer runs out or off screen.
//
// A Saruder's body (type 3) runs the Saruder's follow state (Saruder_DebrisFollow), a piece of jungle the fire
// throws (type 3 too) the fire's State_Mini (S3K_AIZFire_PieceMini), FireBreath's bombs, flashes and flames (type 3)
// their states (FireBreath_RunPiece); FireBreath's pieces (type 2) move as the rock piles'.
//
// Stand-ins: only the moving type (2) and the Saruder's follow are run; the fragments (type 0, 0x1c6530) and
// type 1 (0x1c69d0) have no caller here and do nothing. The players are not checked (the hurting pieces, +0x120, are not made here). The
// sprites are the creator's (Debris' own StageLoad, 0x1c6250, is not needed by the rock piles).
#include "Objects.hpp"

#include "EntityLayout.hpp"
#include "debris.hpp"
#include "aiz_fire_burn.hpp"
#include "saruder.hpp"

namespace s3k {

ObjectDebris *Debris = nullptr;

namespace {

namespace db = s3k_debris;
using s3k_layout::load;
using s3k_layout::store;

// The animators +0x70, +0x90 and +0xb0 (each frame 8 bytes in), laid out as the Player's.
Animator *AnimatorAt(uint8 *e, std::size_t off) { return reinterpret_cast<Animator *>(e + off + 8 - offsetof(Animator, frameID)); }

db::DebrisContext Context()
{
    db::DebrisContext c;
    c.in_editor  = SceneInfo->inEditor != 0;
    c.draw_group = Zone ? Zone->drawGroups[3] : 0; // +0x25f
    c.screen_wrap = false;                          // no ScreenWrap object here
    return c;
}

struct Glue {
    uint8 *self;
    db::DebrisEntity *core;
    bool gone = false;

    void clear_animators(db::DebrisEntity &)
    {
        RSDK.SetSpriteAnimation(0xffff, 0, AnimatorAt(self, 0x90), true, 0);
        RSDK.SetSpriteAnimation(0xffff, 0, AnimatorAt(self, 0xb0), true, 0);
    }
    void process_animation(db::DebrisEntity &) { RSDK.ProcessAnimation(AnimatorAt(self, 0x70)); }
    int frame_id(db::DebrisEntity &) { return RSDK.GetFrameID(AnimatorAt(self, 0x70)); }
    void destroy(db::DebrisEntity &)
    {
        RSDK.ResetEntity(self, TYPE_BLANK, nullptr);
        gone = true;
    }
    bool run_state(db::DebrisEntity &e, std::uint64_t callback)
    {
        if (callback == s3k_saruder::kStateDebrisFollow) { // a Saruder's body
            store(e, self);
            Saruder_DebrisFollow(self);
            load(e, self);
        }
        bool fireBreath = false;
        store(e, self);
        const bool fireGone = FireBreath_RunPiece(self, callback, &fireBreath);
        if (fireBreath) { // a FireBreath's bomb, flash or flame
            if (fireGone) {
                gone = true;
                return false;
            }
            load(e, self);
            return true;
        }
        if (callback == s3k_aiz_burn::kStateMini) { // a piece of jungle the fire throws
            store(e, self);
            if (S3K_AIZFire_PieceMini(self)) {
                gone = true;
                return false;
            }
            load(e, self);
        }
        return true;
    }
    void check_players(db::DebrisEntity &) {}
    bool on_screen(db::DebrisEntity &e)
    {
        store(e, self); // the check reads the entity's moved position
        Entity *s = reinterpret_cast<Entity *>(self);
        return RSDK.CheckOnScreen(s, &s->updateRange) != 0;
    }
    int layer_height() { return 0; }
};

void Debris_Update(void)
{
    uint8 *e = reinterpret_cast<uint8 *>(SceneInfo->entity);
    db::DebrisEntity self;
    load(self, e);
    Glue glue{ e, &self };
    db::update(self, Context(), glue);
    if (!glue.gone)
        store(self, e);
}

void Debris_LateUpdate(void) {}

void Debris_StaticUpdate(void) {}

void Debris_Draw(void)
{
    // The draw slot 0x1c6390: the animators that have sprites, at the position.
    uint8 *e = reinterpret_cast<uint8 *>(SceneInfo->entity);
    for (std::size_t off : { std::size_t(0x70), std::size_t(0x90), std::size_t(0xb0) }) {
        Animator *a = AnimatorAt(e, off);
        if (a->frames)
            RSDK.DrawSprite(a, nullptr, false);
    }
}

void Debris_Create(void *data)
{
    uint8 *e = reinterpret_cast<uint8 *>(SceneInfo->entity);
    db::DebrisEntity self;
    load(self, e);
    Glue glue{ e, &self };
    db::create(self, static_cast<std::uint64_t>(reinterpret_cast<std::uintptr_t>(data)), Context(), glue);
    store(self, e);
}

} // namespace

void Debris_Register()
{
    RSDK.RegisterObject(reinterpret_cast<void **>(&Debris), "Debris", sizeof(EntityDebris), sizeof(ObjectDebris),
                        Debris_Update, Debris_LateUpdate, Debris_StaticUpdate, Debris_Draw, Debris_Create, nullptr,
                        nullptr, nullptr, nullptr, nullptr);
}

} // namespace s3k
