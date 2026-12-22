// Sonic 3 & Knuckles Ring: the engine glue around the reconstructed core (tools/sonic3k/ring.hpp).
//
// The stage's rings, still or moving (linear, circular, track, path), are collected by the active players that
// touch them on their plane: the ring count with its extra lives at each 100, the ring sound panned left and right
// in turn, a sparkle where the ring was; a lightning shield draws them in. All placed rings show the Zone's ring
// frame (Zone.cpp counts it).
//
// A hurt player's rings scatter (Ring_LoseRings, Ring_LoseHyperRings), fall and bounce off the tiles and are
// collected again after 64 frames; a ring a lightning shield drew in falls the same way when the shield goes.
//
// Stand-ins: S3K's ring style (4: 3K_Global/Ring.bin, one sparkle); the StageLoad's DebugMode entry and the
// scene's remove-all-rings flag are left out (the extra life's jingle is the Music object's); the game mode is
// never competition and there are no missions; gravity is always down (as for the players); the lost rings bounce
// off the Spikes, not yet off Platforms or Bridges (those classes are not here).
#include "Objects.hpp"

#include <deque>
#include <utility>

#include "EntityLayout.hpp"
#include "ring.hpp"

namespace s3k {

ObjectRing *Ring = nullptr;

namespace {

namespace sr = s3k_ring;
using s3k_layout::load;
using s3k_layout::store;

constexpr std::size_t kAnimator = 0xb8;

Animator *AnimatorOf(uint8 *e) { return reinterpret_cast<Animator *>(e + kAnimator); }

/** The animator's fields the core keeps (frame, animation, speed, frame count), from the entity. */
void LoadAnimator(sr::RingEntity &r, uint8 *e)
{
    const Animator *a = AnimatorOf(e);
    r.frame_id     = a->frameID;
    r.animation_id = a->animationID;
    r.anim_speed   = a->speed;
    r.frame_count  = a->frameCount;
}

sr::RingContext Context()
{
    sr::RingContext c;
    if (Zone) {
        c.ring_frame = Zone->ringFrame;
        c.zone_timer = Zone->timer;
        c.zone_25e   = Zone->drawGroups[2];
        c.zone_25f   = Zone->drawGroups[3];
    }
    c.ring_style    = 4;
    c.scene_seconds = SceneInfo->seconds;
    c.scene_minutes = SceneInfo->minutes;
    c.pan_left      = Ring->panLeft;
    c.hitbox_left   = Ring->hitbox.left;
    c.hitbox_top    = Ring->hitbox.top;
    c.hitbox_right  = Ring->hitbox.right;
    c.hitbox_bottom = Ring->hitbox.bottom;
    c.screen_x      = ScreenInfo->position.x;
    c.screen_y      = ScreenInfo->position.y;
    c.clip_x2       = ScreenInfo->clipBound_X2;
    c.clip_y2       = ScreenInfo->clipBound_Y2;
    c.gravity       = 0;
    if (Zone) {
        c.collision_layers = Zone->fgLayers;
        c.auto_scroll      = Zone->autoScrollSpeed;
    }
    return c;
}

/** The engine side of the core: the players and the rings it touches, loaded once and stored at the end. */
struct Glue {
    std::deque<std::pair<uint8 *, sr::RingPlayer>> players;
    std::deque<std::pair<uint8 *, sr::RingEntity>> rings; // the scene's ring first, then the sparkles made
    std::deque<uint8 *> resets;

    Glue() = default; // with no ring of its own (the ring loss)
    Glue(uint8 *self, sr::RingEntity **out)
    {
        rings.emplace_back(self, sr::RingEntity());
        load(rings.back().second, self);
        *out = &rings.back().second;
    }
    uint8 *entity_of(const sr::RingEntity &r)
    {
        for (auto &k : rings)
            if (&k.second == &r)
                return k.first;
        return nullptr;
    }
    uint8 *entity_of(const sr::RingPlayer &p)
    {
        for (auto &k : players)
            if (&k.second == &p)
                return k.first;
        return nullptr;
    }
    sr::RingPlayer &player(uint8 *e)
    {
        for (auto &k : players)
            if (k.first == e)
                return k.second;
        players.emplace_back(e, sr::RingPlayer());
        load(players.back().second, e);
        return players.back().second;
    }
    void finish(sr::RingContext &c)
    {
        for (auto &k : players)
            store(k.second, k.first);
        for (auto &k : rings) {
            bool gone = false;
            for (uint8 *r : resets)
                gone |= r == k.first;
            if (!gone)
                store(k.second, k.first);
            else // a reset entity keeps only the group the core gave it after the reset (the collected ring's 0x8000)
                std::memcpy(k.first + s3k_layout::host(0x3c), &k.second.group, sizeof(k.second.group));
        }
        Ring->panLeft = c.pan_left;
    }

    template <class F> void for_each_player(F f)
    {
        if (!Player)
            return;
        void *entityPtr = nullptr;
        while (RSDK.GetActiveEntities(Player->classID, &entityPtr)) {
            if (f(player(static_cast<uint8 *>(entityPtr)))) {
                RSDK.BreakForeachLoop();
                break;
            }
        }
    }
    int touch(sr::RingPlayer &p, sr::RingEntity &r)
    {
        uint8 *e = entity_of(r);
        // The touch reads the ring's position (the core may have moved it to its drawn place).
        std::memcpy(e + s3k_layout::host(0x8), &r.x, 4);
        std::memcpy(e + s3k_layout::host(0xc), &r.y, 4);
        return Player_CheckCollisionTouch(entity_of(p), e, &Ring->hitbox) ? 1 : 0;
    }
    bool circle(sr::RingEntity &r, sr::RingPlayer &p)
    {
        uint8 *e = entity_of(r);
        std::memcpy(e + s3k_layout::host(0x8), &r.x, 4);
        std::memcpy(e + s3k_layout::host(0xc), &r.y, 4);
        return RSDK.CheckObjectCollisionTouchCircle(e, 0x500000, entity_of(p), 0x10000);
    }
    sr::RingPlayer &player1() { return player(reinterpret_cast<uint8 *>(RSDK.GetEntity(0))); }
    std::uint64_t player_id(sr::RingPlayer &p) { return reinterpret_cast<std::uintptr_t>(entity_of(p)); }
    sr::RingPlayer &player_of(std::uint64_t id) { return player(reinterpret_cast<uint8 *>(static_cast<std::uintptr_t>(id))); }
    void entity_position(std::uint16_t slot, std::int32_t &x, std::int32_t &y)
    {
        const Entity *e = reinterpret_cast<const Entity *>(RSDK.GetEntity(slot));
        x = e->position.x;
        y = e->position.y;
    }
    std::int32_t rand(std::int32_t lo, std::int32_t hi) { return RSDK.Rand(lo, hi); }
    std::int32_t sin1024(std::int32_t a) { return RSDK.Sin1024(a); }
    std::int32_t cos1024(std::int32_t a) { return RSDK.Cos1024(a); }
    sr::RingEntity &create_ring(std::int32_t x, std::int32_t y)
    {
        uint8 *e = reinterpret_cast<uint8 *>(RSDK.CreateEntity(Ring->classID, nullptr, x, y));
        rings.emplace_back(e, sr::RingEntity());
        load(rings.back().second, e);
        return rings.back().second;
    }
    void set_animation(sr::RingEntity &r, std::uint16_t anim, std::int32_t frame)
    {
        uint8 *e = entity_of(r);
        RSDK.SetSpriteAnimation(Ring->aniFrames, anim, AnimatorOf(e), true, frame);
        LoadAnimator(r, e);
    }
    void process_animation(sr::RingEntity &r)
    {
        uint8 *e = entity_of(r);
        Animator *a    = AnimatorOf(e);
        a->frameID     = r.frame_id;
        a->animationID = r.animation_id;
        a->speed       = r.anim_speed;
        RSDK.ProcessAnimation(a);
        LoadAnimator(r, e);
    }
    void reset(sr::RingEntity &r)
    {
        uint8 *e = entity_of(r);
        RSDK.ResetEntity(e, TYPE_BLANK, nullptr);
        resets.push_back(e);
        r = sr::RingEntity(); // as the entity now is: zeroed
    }
    sr::RingEntity &create_lost_ring(std::int32_t x, std::int32_t y)
    {
        // CreateEntity with data (the position, as the original passes it): Create's lost-ring branch.
        Vector2 pos = { x, y };
        uint8 *e    = reinterpret_cast<uint8 *>(RSDK.CreateEntity(Ring->classID, &pos, x, y));
        rings.emplace_back(e, sr::RingEntity());
        load(rings.back().second, e);
        return rings.back().second;
    }
    std::int32_t sin256(std::int32_t a) { return RSDK.Sin256(a); }
    std::int32_t cos256(std::int32_t a) { return RSDK.Cos256(a); }
    std::int32_t sin512(std::int32_t a) { return RSDK.Sin512(a); }
    // Stand-ins: no Platform or Bridge class yet.
    template <class F> void for_each_platform(F) {}
    template <class F> void for_each_bridge(F) {}
    int platform_side(sr::RingEntity &, int) { return 0; }
    int bridge_touch(const sr::RingBridge &, const sr::Hitbox &, sr::RingEntity &) { return 0; }
    template <class F> void for_each_spike(F f)
    {
        if (!Spikes)
            return;
        void *entityPtr = nullptr;
        while (RSDK.GetActiveEntities(Spikes->classID, &entityPtr))
            f(entityPtr);
    }
    int spike_box(void *spikes, sr::RingEntity &r)
    {
        // CheckObjectCollisionBox with setValues, moving the ring out of the spikes' hitbox (+0x84).
        uint8 *e = entity_of(r);
        std::memcpy(e + s3k_layout::host(0x8), &r.x, 8);
        std::memcpy(e + s3k_layout::host(0x18), &r.vel_x, 8);
        const int side = RSDK.CheckObjectCollisionBox(spikes, reinterpret_cast<Hitbox *>(reinterpret_cast<uint8 *>(spikes) + 0x84), e,
                                                      &Ring->hitbox, true);
        std::memcpy(&r.x, e + s3k_layout::host(0x8), 8);
        std::memcpy(&r.vel_x, e + s3k_layout::host(0x18), 8);
        return side;
    }
    int tile_collision(sr::RingEntity &r, std::uint8_t layers, std::uint8_t mode, std::uint8_t plane, std::int32_t xo,
                       std::int32_t yo)
    {
        // ObjectTileCollision with setPos on the ring as the core has it.
        uint8 *e = entity_of(r);
        std::memcpy(e + s3k_layout::host(0x8), &r.x, 4);
        std::memcpy(e + s3k_layout::host(0xc), &r.y, 4);
        const bool32 hit = RSDK.ObjectTileCollision(e, layers, mode, plane, xo, yo, true);
        std::memcpy(&r.x, e + s3k_layout::host(0x8), 4);
        std::memcpy(&r.y, e + s3k_layout::host(0xc), 4);
        return hit ? 1 : 0;
    }
    void ring_sound(float pan)
    {
        const int32 channel = RSDK.PlaySfx(Ring->sfxRing, false, 0xff);
        RSDK.SetChannelAttributes(channel, 1.0f, pan, 1.0f);
    }
    void jingle_extra_life() { Music_PlayJingle(11); } // 0x1d50a0, the 1up
};

void Ring_Update(void)
{
    uint8 *e = reinterpret_cast<uint8 *>(SceneInfo->entity);
    sr::RingEntity *self = nullptr;
    Glue glue(e, &self);
    sr::RingContext c = Context();
    if (self->state.timer != 0) // the state runner 0x1400ad8f0
        --self->state.timer;
    switch (self->state.callback) {
        case sr::kStateNormal: sr::state_normal(*self, c, glue); break;
        case sr::kStateLinear: sr::state_linear(*self, c, glue); break;
        case sr::kStateCircular: sr::state_circular(*self, c, glue); break;
        case sr::kStateTrack: sr::state_track(*self, c, glue); break;
        case sr::kStatePath: sr::state_path(*self, c, glue); break;
        case sr::kStateAttracted: sr::state_attracted(*self, c, glue); break;
        case sr::kStateSparkle: sr::state_sparkle(*self, glue); break;
        case sr::kStateLost: sr::state_lost(*self, c, glue); break;
        case sr::kStateLostFX: sr::state_lost_fx(*self, glue); break;
        case sr::kStateCombi: sr::state_combi(*self, c, glue); break;
        case sr::kStateMissionWait: sr::state_mission_wait(*self, c, glue); break; // (no missions here)
        default: break;
    }
    glue.finish(c);
}

void Ring_LateUpdate(void) {}
void Ring_StaticUpdate(void) {}

void Ring_Draw(void)
{
    uint8 *e = reinterpret_cast<uint8 *>(SceneInfo->entity);
    EntityRing *entity = reinterpret_cast<EntityRing *>(e);
    sr::RingEntity self;
    load(self, e);
    if (self.draw.timer != 0)
        --self.draw.timer;
    Animator *animator = AnimatorOf(e);
    switch (self.draw.callback) {
        case sr::kDrawNormal: // 0x1ee350
            sr::draw_direction(self);
            entity->direction = self.direction;
            RSDK.DrawSprite(animator, nullptr, false);
            break;
        case sr::kDrawOscillating: { // 0x1ee390: at the drawn position
            sr::draw_direction(self);
            entity->direction = self.direction;
            Vector2 drawPos = { self.draw_x, self.draw_y };
            RSDK.DrawSprite(animator, &drawPos, false);
            break;
        }
        case sr::kDrawSparkle: // 0x1ee3d0: the glow (16 frames on, added) under the first sparkle
            if (self.alpha == 0xe0) {
                animator->frameID += 16;
                entity->inkEffect = INK_ADD;
                RSDK.DrawSprite(animator, nullptr, false);
                animator->frameID -= 16;
                entity->inkEffect = INK_NONE;
            }
            RSDK.DrawSprite(animator, nullptr, false);
            break;
        default: break;
    }
    s3k_layout::store(self, e);
}

void Ring_Create(void *data)
{
    uint8 *e = reinterpret_cast<uint8 *>(SceneInfo->entity);
    sr::RingEntity *self = nullptr;
    Glue glue(e, &self);
    sr::RingContext c = Context();
    sr::create(*self, data != nullptr, c, glue);
    glue.finish(c);
}

void Ring_StageLoad(void)
{
    // As 0x1ef660 for S3K's ring style: the sprites, the hitbox, the sound.
    Ring->aniFrames = RSDK.LoadSpriteAnimation("3K_Global/Ring.bin", SCOPE_STAGE);
    Ring->hitbox    = { -8, -8, 8, 8 };
    Ring->panLeft   = 0;
    Ring->sfxRing   = RSDK.GetSfx("Global/Ring.wav");
}

void Ring_Serialize(void)
{
    // As 0x1ef570: the scene's attributes at their entity offsets.
    const uint8 id = static_cast<uint8>(Ring->classID);
    RSDK.SetEditableVar(VAR_INT32, "type", id, 0x80);
    RSDK.SetEditableVar(VAR_INT32, "planeFilter", id, 0x84);
    RSDK.SetEditableVar(VAR_INT32, "moveType", id, 0xa0);
    RSDK.SetEditableVar(VAR_VECTOR2, "amplitude", id, 0xa4);
    RSDK.SetEditableVar(VAR_INT32, "speed", id, 0xac);
    RSDK.SetEditableVar(VAR_INT32, "angle", id, static_cast<int32>(offsetof(EntityRing, angle))); // +0x28
}

} // namespace

void Ring_LoseRings(int32 x, int32 y, int32 count, uint8 plane, uint8 drawGroup)
{
    if (!Ring)
        return;
    Glue glue;
    sr::RingContext c = Context();
    sr::lose_rings(x, y, count, plane, drawGroup, c, glue);
    glue.finish(c);
}

void Ring_LoseHyperRings(int32 x, int32 y, int32 count, uint8 plane)
{
    if (!Ring)
        return;
    Glue glue;
    sr::RingContext c = Context();
    sr::lose_hyper_rings(x, y, count, plane, glue);
    glue.finish(c);
}

void Ring_GiveRings(uint8 *player, int32 amount, bool32 playSound)
{
    if (!Ring)
        return;
    Glue glue;
    sr::RingContext c = Context();
    sr::give_rings(&glue.player(player), amount, playSound != 0, c, glue);
    glue.finish(c);
}

void Ring_GiveLife(uint8 *player)
{
    if (!Ring)
        return;
    Glue glue;
    sr::RingContext c = Context();
    sr::give_life(&glue.player(player), c, glue);
    glue.finish(c);
}

void Ring_Register()
{
    RSDK.RegisterObject(reinterpret_cast<void **>(&Ring), "Ring", sizeof(EntityRing), sizeof(ObjectRing), Ring_Update,
                        Ring_LateUpdate, Ring_StaticUpdate, Ring_Draw, Ring_Create, Ring_StageLoad, nullptr, nullptr,
                        Ring_Serialize, nullptr);
}

} // namespace s3k
