// Sonic 3 & Knuckles Player: the engine glue around the reconstructed cores (tools/sonic3k).
//
// The Player entity has the original's layout (Objects.hpp). Each core declares the fields it uses as a
// small struct; EntityLayout.hpp (generated) copies them from and to the entity at their original
// offsets. A core runs on its struct; whatever it calls (another core, an engine function) is reached
// through the Glue below, which writes the struct back to the entity first and reads it again after, so
// every core always sees the entity as the original would.
//
// The states are identified by their original addresses, as the slots of the original hold them, and
// run by Dispatch(). A state no core implements yet is reported once in the log, never skipped silently.
//
// Not reconstructed yet, so stand-ins here (each marked "Stand-in"): Player_StageLoad (0x1e5b90),
// Player_Draw, the dust entities, the shield, the
// super transformation and the gravity flip of debug mode. The music is the Music object's.
#include "Objects.hpp"

#include "EntityLayout.hpp"
#include "player_abilities.hpp"
#include "player_air_logic.hpp"
#include "player_bubble_bounce.hpp"
#include "player_climb.hpp"
#include "player_crouch_lookup.hpp"
#include "player_create.hpp"
#include "player_death.hpp"
#include "player_drop_dash.hpp"
#include "player_fly.hpp"
#include "player_hurt.hpp"
#include "player_object_collision.hpp"
#include "player_ground_animation.hpp"
#include "player_ground_logic.hpp"
#include "player_hammer.hpp"
#include "player_input.hpp"
#include "player_jump_logic.hpp"
#include "player_late_update.hpp"
#include "player_physics.hpp"
#include "player_roll_spindash.hpp"
#include "player_tube_roll.hpp"
#include "player_state_air.hpp"
#include "player_state_ground.hpp"
#include "player_sprites.hpp"
#include "player_update.hpp"

#include <deque>
#include <set>
#include <tuple>
#include <utility>
#include <type_traits>

namespace s3k {

ObjectPlayer *Player = nullptr;

namespace {

namespace sp = s3k_player;
using s3k_layout::load;
using s3k_layout::store;

// Original state addresses not named by the cores' headers.
constexpr std::uint64_t kInputP1 = 0x1e42a0;

constexpr std::size_t kAnimator = kPlayerAnimator;
static_assert(offsetof(Animator, animationID) - offsetof(Animator, frameID) == 4 && offsetof(Animator, speed) - offsetof(Animator, frameID) == 8,
              "the animator must match the original's");
// Tails' tail animator +0x158 (frame +0x160), laid out the same way.
constexpr std::size_t kTailAnimator = 0x160 - offsetof(Animator, frameID);
constexpr std::size_t kGravity2c4 = 0x2c4; // cleared by Gravityfalse
constexpr std::size_t kCamera = 0x130;     // the player's camera: a pointer (player 1's, else null)

// Scene +0xc2cb4, Origins' options: 8 (bit 3, the insta-shield; bit 4 clear, the drop dash), the value
// the scene's reset 0x1403a8710 sets.
constexpr std::uint32_t kSceneOptions = 8;
// Zone static +0x1b0 / +0x1c0, the players' top and bottom bounds, by entity slot (players are in 0 to 3);
// none without a Zone.
constexpr std::int32_t kNoTopBound = -0x7fffffff - 1, kNoBottomBound = 0x7fffffff;
std::int32_t ZoneTop(int32 slot) { return Zone ? Zone->playerBoundsT[slot & 3] : kNoTopBound; }
std::int32_t ZoneBottom(int32 slot) { return Zone ? Zone->playerBoundsB[slot & 3] : kNoBottomBound; }

namespace pd = s3k_player_death;

// The death's scene, statics and globals (s3k_player_death::DeathContext). Stand-ins, as nothing else has them
// yet: a normal game (scene +0 0), no save slot, no GameOver, Dust or Water class. They outlive the reload of the
// act a death starts: the lives, score and next-life score (Player static +0x1230..+0x1238) the players start
// the act with again.
pd::DeathContext NewGame()
{
    pd::DeathContext c;
    c.saved_lives = 3;
    c.save_slot   = -1;
    return c;
}
pd::DeathContext death = NewGame();
// Player static +0x122c: the flags and the shield a player is made with (the act transfer's restore sets them).
int32 savedFlags = 0;
// Stand-in for the GameOver class: its class id, never an entity's.
constexpr std::uint16_t kGameOverStandIn = 0xffff;

/** The fields State_Fly reads of the leading player (GetEntity(0)). */
struct FlyLeader {
    sp::StateSlot state;    // +0xf0
    std::int32_t field_1e8; // +0x1e8
    std::int32_t field_30c; // +0x30c
};

/** The spindash charge's pitch per charge count (Player static +0x1128, written by 0x1dab50): 2^(n/12). */
constexpr float kSpindashPitch[13] = { 1.0f,       1.0614005f, 1.1255310f, 1.1926451f, 1.2630343f, 1.3370349f, 1.4150375f,
                                       1.4974997f, 1.5849625f, 1.6780719f, 1.7776076f, 1.8845228f, 2.0f };

int Sin256(int angle) { return RSDK.Sin256(angle); }
int Cos256(int angle) { return RSDK.Cos256(angle); }

// --- The player's camera (+0x130) ---
// The cores name the camera's fields they use as fields of their own (has_linked, linked_state, camera_offset,
// ...; not in the player entity) or as a small struct behind a pointer (camera). CameraLink fills them from the
// camera entity while a core runs, and writes back what the core changed, byte by byte, so that a change made in
// between by another core (a state the core runs) is kept.
#define S3K_HAS_MEMBER(name)                                                                                                   \
    template <class T, class = void> struct Has_##name : std::false_type {};                                                   \
    template <class T> struct Has_##name<T, std::void_t<decltype(std::declval<T &>().name)>> : std::true_type {};
S3K_HAS_MEMBER(air)
S3K_HAS_MEMBER(has_linked)
S3K_HAS_MEMBER(has_camera)
S3K_HAS_MEMBER(linked_state)
S3K_HAS_MEMBER(camera_state)
S3K_HAS_MEMBER(linked_b8)
S3K_HAS_MEMBER(linked_bc)
S3K_HAS_MEMBER(linked_c4)
S3K_HAS_MEMBER(camera_bc)
S3K_HAS_MEMBER(camera_offset)
S3K_HAS_MEMBER(camera_screen)
S3K_HAS_MEMBER(camera)
#undef S3K_HAS_MEMBER

// The camera entity's fields the players use (s3k_camera::CameraEntity): its state slot +0x60, the screen +0x78,
// the vertical look offset +0xb0, the vertical dead zone +0xb8 and its hold +0xbc, the target's lift +0xc4.
constexpr std::size_t kCamState = 0x60, kCamScreen = 0x78, kCamLook = 0xb0, kCamB8 = 0xb8, kCamBc = 0xbc, kCamC4 = 0xc4;

template <class T> void CamGet(T &v, const uint8 *cam, std::size_t at) { std::memcpy(&v, cam + at, sizeof(v)); }
template <class T> void CamPut(const T &v, uint8 *cam, std::size_t at) { std::memcpy(cam + at, &v, sizeof(v)); }
void CamGet(sp::StateSlot &v, const uint8 *cam, std::size_t at)
{
    CamGet(v.callback, cam, at);
    CamGet(v.timer, cam, at + 8);
    CamGet(v.priority, cam, at + 0xf);
}
void CamPut(const sp::StateSlot &v, uint8 *cam, std::size_t at)
{
    CamPut(v.callback, cam, at);
    CamPut(v.timer, cam, at + 8);
    CamPut(v.priority, cam, at + 0xf);
}
void CamGet(s3k_player_update::UpdateCamera &c, const uint8 *cam, std::size_t)
{
    CamGet(c.state, cam, kCamState);
    CamGet(c.look_offset, cam, kCamLook);
}
void CamPut(const s3k_player_update::UpdateCamera &c, uint8 *cam, std::size_t)
{
    CamPut(c.state, cam, kCamState);
    CamPut(c.look_offset, cam, kCamLook);
}
void CamGet(s3k_player_late_update::LateCamera &c, const uint8 *cam, std::size_t)
{
    CamGet(c.state, cam, kCamState);
    CamGet(c.field_c4, cam, kCamC4);
}
void CamPut(const s3k_player_late_update::LateCamera &c, uint8 *cam, std::size_t)
{
    CamPut(c.state, cam, kCamState);
    CamPut(c.field_c4, cam, kCamC4);
}
void CamGet(pd::DeathCamera &c, const uint8 *cam, std::size_t)
{
    std::memcpy(&c.y, cam + s3k_layout::host(0xc), 4);
    CamGet(c.screen, cam, kCamScreen);
    CamGet(c.offset_y, cam, 0x88);
}
void CamPut(const pd::DeathCamera &c, uint8 *cam, std::size_t)
{
    std::memcpy(cam + s3k_layout::host(0xc), &c.y, 4);
    CamPut(c.screen, cam, kCamScreen);
    CamPut(c.offset_y, cam, 0x88);
}
void CamGet(sp::BubbleCamera &c, const uint8 *cam, std::size_t)
{
    CamGet(c.field_b8, cam, kCamB8);
    CamGet(c.field_bc, cam, kCamBc);
}
void CamPut(const sp::BubbleCamera &c, uint8 *cam, std::size_t)
{
    CamPut(c.field_b8, cam, kCamB8);
    CamPut(c.field_bc, cam, kCamBc);
}

template <class P> class CameraLink
{
public:
    CameraLink(P &p, uint8 *player) : p_(p)
    {
        std::memcpy(&cam_, player + kCamera, sizeof(cam_));
        if (cam_)
            std::memcpy(snap_, cam_, sizeof(snap_));
        Read(p_);
    }
    ~CameraLink()
    {
        if (!cam_)
            return;
        uint8 after[kCameraEntitySize];
        std::memcpy(after, snap_, sizeof(after));
        Write(p_, after);
        for (std::size_t i = 0; i < sizeof(after); ++i) {
            if (after[i] != snap_[i])
                cam_[i] = after[i];
        }
    }
    CameraLink(const CameraLink &)            = delete;
    CameraLink &operator=(const CameraLink &) = delete;

private:
    template <class Q> void Read(Q &q)
    {
        if constexpr (Has_air<Q>::value)
            Read(q.air);
        if constexpr (Has_has_linked<Q>::value)
            q.has_linked = cam_ != nullptr;
        if constexpr (Has_has_camera<Q>::value)
            q.has_camera = cam_ != nullptr;
        if constexpr (Has_camera<Q>::value)
            q.camera = nullptr;
        if (!cam_)
            return;
        if constexpr (Has_linked_state<Q>::value)
            CamGet(q.linked_state, cam_, kCamState);
        if constexpr (Has_camera_state<Q>::value)
            CamGet(q.camera_state, cam_, kCamState);
        if constexpr (Has_camera_screen<Q>::value)
            CamGet(q.camera_screen, cam_, kCamScreen);
        if constexpr (Has_camera_offset<Q>::value)
            CamGet(q.camera_offset, cam_, kCamLook);
        if constexpr (Has_linked_b8<Q>::value)
            CamGet(q.linked_b8, cam_, kCamB8);
        if constexpr (Has_linked_bc<Q>::value)
            CamGet(q.linked_bc, cam_, kCamBc);
        if constexpr (Has_camera_bc<Q>::value)
            CamGet(q.camera_bc, cam_, kCamBc);
        if constexpr (Has_linked_c4<Q>::value)
            CamGet(q.linked_c4, cam_, kCamC4);
        if constexpr (Has_camera<Q>::value) {
            using Linked = std::remove_pointer_t<decltype(q.camera)>;
            Linked &linked = std::get<Linked>(linked_);
            CamGet(linked, cam_, 0);
            q.camera = &linked;
        }
    }
    template <class Q> void Write(const Q &q, uint8 *cam)
    {
        if constexpr (Has_air<Q>::value)
            Write(q.air, cam);
        if constexpr (Has_linked_state<Q>::value)
            CamPut(q.linked_state, cam, kCamState);
        if constexpr (Has_camera_state<Q>::value)
            CamPut(q.camera_state, cam, kCamState);
        if constexpr (Has_camera_screen<Q>::value)
            CamPut(q.camera_screen, cam, kCamScreen);
        if constexpr (Has_camera_offset<Q>::value)
            CamPut(q.camera_offset, cam, kCamLook);
        if constexpr (Has_linked_b8<Q>::value)
            CamPut(q.linked_b8, cam, kCamB8);
        if constexpr (Has_linked_bc<Q>::value)
            CamPut(q.linked_bc, cam, kCamBc);
        if constexpr (Has_camera_bc<Q>::value)
            CamPut(q.camera_bc, cam, kCamBc);
        if constexpr (Has_linked_c4<Q>::value)
            CamPut(q.linked_c4, cam, kCamC4);
        if constexpr (Has_camera<Q>::value) {
            if (q.camera)
                CamPut(*q.camera, cam, 0);
        }
    }

    P &p_;
    uint8 *cam_ = nullptr;
    uint8 snap_[kCameraEntitySize];
    std::tuple<s3k_player_update::UpdateCamera, s3k_player_late_update::LateCamera, sp::BubbleCamera, pd::DeathCamera> linked_;
};

/** The engine side of every core: the entity, the scene's values, and what the cores call. */
struct Glue {
    EntityPlayer *self;
    uint8 *e;

    // Scene values (the original's scene and statics); the defaults of a normal stage.
    uint8 floorMode   = 0; // scene +0x4c34ac: 0 floor, 2 reversed gravity
    int32 tileMode    = 1; // scene +0x4c34a8: the player's tile collision mode (1: down)
    int32 gameMode    = 0; // scene +0: 0 normal, 3 competition
    sp::GroundContext ground;
    sp::Trig trig{ Sin256, Cos256 };
    sp::StateSlot scratchSlot; // a dust entity's state slot, until the Dust class exists
    sp::SpindashDust scratchDust;

    explicit Glue(EntityPlayer *player) : self(player), e(reinterpret_cast<uint8 *>(player)) { ground.floor_mode = floorMode; }

    Animator *animator() { return reinterpret_cast<Animator *>(e + kAnimator); }
    Animator *tailAnimator() { return reinterpret_cast<Animator *>(e + kTailAnimator); }

    /** Runs @p f on the entity as core struct @p To, keeping @p from (another core's struct) in step. */
    template <class To, class From, class F> void as(From &from, F f)
    {
        store(from, e);
        To to;
        load(to, e);
        {
            CameraLink<To> link(to, e);
            f(to);
        }
        store(to, e);
        load(from, e);
    }
    /** Runs @p f on the entity itself (an engine call), keeping @p p in step. */
    template <class P, class F> auto onEntity(P &p, F f)
    {
        store(p, e);
        auto result = f();
        load(p, e);
        return result;
    }

    // --- Animation (SetSpriteAnimation, API +0x388; ProcessAnimation, +0x3c8) ---
    template <class P> void set_animation(P &p, std::uint16_t frames, std::uint16_t anim, bool force, std::int32_t frame)
    {
        onEntity(p, [&] {
            RSDK.SetSpriteAnimation(frames, anim, animator(), force, frame);
            return 0;
        });
    }
    template <class P> void set_animation(std::uint16_t frames, std::uint16_t anim, P &p, bool force, std::int32_t frame)
    {
        set_animation(p, frames, anim, force, frame);
    }
    template <class P> void set_animation(P &p, std::uint16_t frames, std::uint16_t anim) { set_animation(p, frames, anim, true, 0); }
    void set_animation(sp::SpindashDust &, std::uint16_t, std::uint16_t, bool, std::int32_t) {} // Stand-in: no Dust class yet.
    template <class P> void set_tail_animation(P &p, std::uint16_t frames, int anim)
    {
        onEntity(p, [&] {
            RSDK.SetSpriteAnimation(frames, static_cast<uint16>(anim), tailAnimator(), false, 0);
            return 0;
        });
    }
    template <class P> void process_tail_animation(P &p)
    {
        onEntity(p, [&] {
            RSDK.ProcessAnimation(tailAnimator());
            return 0;
        });
    }
    template <class P> void process_animation(P &p)
    {
        onEntity(p, [&] {
            RSDK.ProcessAnimation(animator());
            return 0;
        });
    }

    // --- Sound (no music or sound effects in this game's pack: Sonic Origins keeps them apart) ---
    std::int32_t play_sfx(std::uint16_t sfx) { return RSDK.PlaySfx(sfx, 0, 0xff); }
    void stop_sfx(std::uint16_t sfx) { RSDK.StopSfx(sfx); }
    void set_channel_attributes(std::int32_t channel, float volume, float pan, float speed)
    {
        if (channel >= 0)
            RSDK.SetChannelAttributes(static_cast<uint8>(channel), volume, pan, speed);
    }
    float spindash_pitch(std::int32_t count) { return kSpindashPitch[count < 0 ? 0 : count > 12 ? 12 : count]; }
    void music(int track, int transition) { Music_JingleFadeOut(track, transition); } // 0x1d6e70

    void clear_time() { SceneInfo->timeEnabled = false; }

    // --- Maths ---
    std::int32_t atan2(std::int32_t x, std::int32_t y) { return RSDK.ATan2(x, y); }
    std::int32_t sin256(std::int32_t angle) { return RSDK.Sin256(angle); }
    std::int32_t cos256(std::int32_t angle) { return RSDK.Cos256(angle); }

    // --- The other cores ---
    template <class P> void smooth_rotation(P &p)
    {
        as<sp::GroundPlayer>(p, [&](sp::GroundPlayer &g) { sp::smooth_rotation(g, ground); });
    }
    template <class P> void ground_movement(P &p)
    {
        as<sp::GroundPlayer>(p, [&](sp::GroundPlayer &g) { sp::ground_movement(g, ground, trig); });
    }
    template <class P> void leave_ground(P &p)
    {
        as<sp::GroundPlayer>(p, [&](sp::GroundPlayer &g) { sp::leave_ground(g, ground, trig); });
    }
    template <class P> void ground_animation(P &p)
    {
        sp::GroundAnimScene scene;
        scene.floor_mode = floorMode;
        scene.sfx_skid   = Player->sfxSkid;
        as<sp::GroundAnimPlayer>(p, [&](sp::GroundAnimPlayer &a) { sp::ground_animation(a, scene, *this); });
    }
    template <class P> void jump_start(P &p)
    {
        as<sp::JumpPlayer>(p, [&](sp::JumpPlayer &j) { sp::jump_start(j, floorMode, Player->sfxJump, *this); });
    }
    template <class P> void roll_start(P &p)
    {
        as<sp::RollPlayer>(p, [&](sp::RollPlayer &r) { sp::roll_start(r, *this); });
    }
    template <class P> void roll_movement(P &p)
    {
        as<sp::RollMovePlayer>(p, [&](sp::RollMovePlayer &m) { sp::roll_movement(m, floorMode, *this); });
    }
    template <class P> void state_ground(P &p)
    {
        as<sp::GroundStatePlayer>(p, [&](sp::GroundStatePlayer &g) { sp::state_ground(g, floorMode, Player->sfxRoll, *this); });
    }
    template <class P> void update_physics(P &p)
    {
        s3k_player_physics::PhysicsContext context;
        context.game_mode  = gameMode;
        context.floor_mode = floorMode;
        as<s3k_player_physics::PhysicsPlayer>(p, [&](s3k_player_physics::PhysicsPlayer &f) { s3k_player_physics::update_physics_state(f, context); });
    }
    template <class P> std::int16_t hitbox_bottom(P &p)
    {
        return onEntity(p, [&] { return Player_HitboxBottom(e); });
    }
    template <class P> void restore_shield(P &p)
    {
        FlushShields();
        onEntity(p, [&] {
            Shield_Restore(e);
            return 0;
        });
    }
    template <class P> void try_transform(P &) {}  // Stand-in: the super transformation 0x1de520 needs the emeralds.
    void flip_gravity() {}                         // Stand-in: debug mode's gravity flip 0x1db770.
    // The player's shield entity, as LateUpdate reads it (an insta-shield ends on landing).
    s3k_player_late_update::LateShield lateShield;
    uint8 *lateShieldEntity = nullptr;
    s3k_player_late_update::LateShield &shield(std::uint16_t slot)
    {
        FlushShields();
        lateShieldEntity = reinterpret_cast<uint8 *>(RSDK.GetEntity(slot));
        load(lateShield, lateShieldEntity);
        return lateShield;
    }
    void set_shield_animation(std::uint16_t frames, int anim, s3k_player_late_update::LateShield &, bool force, int frame)
    {
        RSDK.SetSpriteAnimation(frames, static_cast<uint16>(anim), Shield_Animator(lateShieldEntity, 0), force, frame);
        load(lateShield, lateShieldEntity);
    }
    template <class P> void super_form(P &) {}     // The super form (player_super.hpp) needs the emeralds: not yet.
    bool hammer_allowed() { return false; }        // Amy's super hammer: not yet.
    void hammer_queue() {}

    // --- The abilities (player_abilities.hpp and the states they start) ---
    template <class P> void air_control(P &p)
    {
        as<sp::AirPlayer>(p, [&](sp::AirPlayer &a) { sp::air_control(a, floorMode); });
    }
    template <class P> void gravity_true(P &p)
    {
        as<sp::AirPlayer>(p, [&](sp::AirPlayer &a) { sp::air_update(a, floorMode); });
    }
    std::int32_t character_at(std::uint16_t slot)
    {
        std::int32_t character = 0;
        std::memcpy(&character, reinterpret_cast<uint8 *>(RSDK.GetEntity(slot)) + 0x1a8, 4);
        return character;
    }
    // The shield entities the abilities set up (the Shield object's, in the slot after the players): loaded when
    // first asked for, their animators the entity's own, stored before any other engine call on them and at the end.
    std::deque<std::pair<uint8 *, sp::ShieldEntity>> shields;
    ~Glue() { FlushShields(); }
    void FlushShields()
    {
        for (auto &k : shields)
            store(k.second, k.first);
        shields.clear();
    }
    static void LoadShield(sp::ShieldEntity &s, uint8 *entity)
    {
        load(s, entity);
        for (int i = 0; i < 2; ++i) {
            const Animator *an     = Shield_Animator(entity, i);
            sp::AbilityAnimator &a = i ? s.anim2 : s.anim;
            a.frame_id             = an->frameID;
            a.animation            = static_cast<std::uint16_t>(an->animationID);
            a.anim_speed           = static_cast<std::uint16_t>(an->speed);
        }
    }
    sp::ShieldEntity &shield_at(std::uint16_t slot)
    {
        uint8 *entity = reinterpret_cast<uint8 *>(RSDK.GetEntity(slot));
        for (auto &k : shields)
            if (k.first == entity)
                return k.second;
        shields.emplace_back(entity, sp::ShieldEntity());
        LoadShield(shields.back().second, entity);
        return shields.back().second;
    }
    template <class P> void reset_entity(sp::ShieldEntity &s, std::uint16_t classID, P &p)
    {
        for (auto &k : shields) {
            if (&k.second != &s)
                continue;
            onEntity(p, [&] {
                RSDK.ResetEntity(k.first, classID, e);
                return 0;
            });
            LoadShield(s, k.first);
        }
    }
    void report_stat(std::int32_t, std::int32_t, std::int32_t, std::int32_t) {} // API +0x608: Origins' statistics.
    template <class P> void super_dash(P &) {} // Stand-in: the super dash 0x1dd9f0 needs the super form.
    void camera_shake(std::int32_t screen, int x, int y, int periodX, int periodY) { Camera_ShakeScreen(screen, x, y, periodX, periodY); }
    std::int32_t cos512(std::int32_t angle) { return RSDK.Cos512(angle); }
    FlyLeader flyLeader;
    FlyLeader &leader_entity(std::uint16_t slot)
    {
        const uint8 *leader = reinterpret_cast<const uint8 *>(RSDK.GetEntity(slot));
        s3k_layout::detail::load_slot(flyLeader.state, leader + 0xf0);
        std::memcpy(&flyLeader.field_1e8, leader + 0x1e8, 4);
        std::memcpy(&flyLeader.field_30c, leader + 0x30c, 4);
        return flyLeader;
    }
    template <class P> void carry(P &, FlyLeader &) {} // Stand-in: carrying (0x1db2d0) needs a second player.
    template <class P>
    std::int32_t tile_collision(P &p, std::uint8_t layers, std::uint8_t mode, std::uint8_t plane, std::int32_t xo, std::int32_t yo, bool setPos)
    {
        return onEntity(p, [&] { return RSDK.ObjectTileCollision(e, layers, mode, plane, xo, yo, setPos) ? 1 : 0; });
    }
    template <class P> sp::Hitbox get_hitbox(P &p, std::uint8_t id)
    {
        sp::Hitbox box;
        const Hitbox *engine = onEntity(p, [&] { return RSDK.GetHitbox(animator(), id); });
        if (engine)
            box = { engine->left, engine->top, engine->right, engine->bottom };
        return box;
    }
    // Stand-in for the collision-checked move 0x2d61d0: ProcessObjectMovement with (vx, vy) as the velocity.
    template <class P> void move_with_hitbox(P &p, const sp::Hitbox &outer, const sp::Hitbox &inner, std::int32_t vx, std::int32_t vy)
    {
        onEntity(p, [&] {
            const Vector2 velocity = self->velocity;
            const int32 onGround   = self->onGround;
            Hitbox o{ outer.left, outer.top, outer.right, outer.bottom }, i{ inner.left, inner.top, inner.right, inner.bottom };
            self->velocity.x = vx;
            self->velocity.y = vy;
            RSDK.ProcessObjectMovement(e, &o, &i);
            self->velocity = velocity;
            self->onGround = onGround;
            return 0;
        });
    }
    const sp::Hitbox *hitbox(sp::DropDashPlayer &p, std::uint8_t id)
    {
        static_assert(sizeof(sp::Hitbox) == sizeof(Hitbox), "the hitboxes must match the engine's");
        static const sp::Hitbox kNone{};
        const Hitbox *box = onEntity(p, [&] { return RSDK.GetHitbox(animator(), id); });
        return box ? reinterpret_cast<const sp::Hitbox *>(box) : &kNone;
    }
    void set_animation(sp::AbilityAnimator &a, std::uint16_t frames, std::uint16_t anim, bool force, std::int32_t frame)
    {
        for (auto &k : shields) {
            if (&a != &k.second.anim && &a != &k.second.anim2)
                continue;
            Animator *an = Shield_Animator(k.first, &a == &k.second.anim ? 0 : 1);
            an->frameID  = a.frame_id;
            RSDK.SetSpriteAnimation(frames, anim, an, force, frame);
            a.frame_id   = an->frameID;
            a.animation  = static_cast<std::uint16_t>(an->animationID);
            a.anim_speed = static_cast<std::uint16_t>(an->speed);
        }
    }
    sp::DropDashDust scratchDropDust;
    sp::DropDashDust &spawn_dust(sp::DropDashPlayer &, std::uint16_t, std::int32_t, std::int32_t) { return scratchDropDust = {}, scratchDropDust; }
    void set_dust_animation(sp::DropDashDust &, std::uint16_t, std::uint16_t, bool, std::int32_t) {}

    // --- Dust (Stand-in: no Dust class yet, so its state goes nowhere) ---
    template <class P> sp::StateSlot &spawn_dust(P &, std::uint16_t, std::int32_t, std::int32_t) { return scratchSlot = {}, scratchSlot; }
    template <class P> sp::SpindashDust &spawn_spindash_dust(P &, std::uint16_t, std::int32_t, std::int32_t)
    {
        scratchDust = {};
        return scratchDust;
    }
    template <class F> void for_each_entity(std::uint16_t, F) {}

    // --- Tiles and movement ---
    template <class P>
    std::int32_t tile_grip(P &p, std::uint8_t layers, std::uint8_t mode, std::uint8_t plane, std::int32_t xo, std::int32_t yo, std::int32_t tolerance)
    {
        return onEntity(p, [&] { return RSDK.ObjectTileGrip(e, layers, mode, plane, xo, yo, tolerance); });
    }
    template <class P> bool tile_collision(P &p, std::uint16_t layers, std::int32_t xo, std::int32_t yo)
    {
        return onEntity(p, [&] { return RSDK.ObjectTileCollision(e, layers, self->collisionMode, self->collisionPlane, xo, yo, false) != 0; });
    }
    template <class P> void move(P &p, std::int32_t dx, std::int32_t dy)
    {
        onEntity(p, [&] {
            self->position.x += dx;
            self->position.y += dy;
            return 0;
        });
    }
    template <class P> const s3k_player_update::Hitbox *hitbox(P &p, std::uint8_t id)
    {
        static const s3k_player_update::Hitbox kNone{};
        const Hitbox *box = onEntity(p, [&] { return RSDK.GetHitbox(animator(), id); });
        return box ? reinterpret_cast<const s3k_player_update::Hitbox *>(box) : &kNone;
    }
    template <class P> void process_movement(P &p, const s3k_player_update::Hitbox *outer, const s3k_player_update::Hitbox *inner, bool)
    {
        static_assert(sizeof(s3k_player_update::Hitbox) == sizeof(Hitbox), "the hitboxes must match the engine's");
        onEntity(p, [&] {
            RSDK.ProcessObjectMovement(e, reinterpret_cast<Hitbox *>(const_cast<s3k_player_update::Hitbox *>(outer)),
                                       reinterpret_cast<Hitbox *>(const_cast<s3k_player_update::Hitbox *>(inner)));
            return 0;
        });
    }
    s3k_player_update::TileLayer &tile_layer(std::uint16_t)
    {
        static s3k_player_update::TileLayer none;
        return none; // Only reached with the Zone's moving collision layers, which this logic has none of yet.
    }

    // --- Entities and input ---
    std::uint16_t entity_class(std::uint16_t slot) { return static_cast<EntityPlayer *>(RSDK.GetEntity(slot))->classID; }
    template <class F> void for_each_player(std::uint16_t classID, F f)
    {
        EntityPlayer *other = nullptr;
        while (RSDK.GetAllEntities(classID, reinterpret_cast<void **>(&other))) {
            if (other == self && updating) { // this player as Player_Update holds it now, not as last stored
                f(*updating);
                continue;
            }
            s3k_player_update::UpdatePlayer p;
            load(p, reinterpret_cast<uint8 *>(other));
            f(p);
        }
    }
    const s3k_player_update::UpdatePlayer *updating = nullptr; // set while Player_Update runs
    template <class P> std::uint16_t entity_slot(P &) { return static_cast<std::uint16_t>(RSDK.GetEntitySlot(self)); }
    void reset_entity(std::uint16_t slot)
    {
        FlushShields();
        RSDK.ResetEntitySlot(slot, 0, nullptr);
    }
    void assign_input(std::uint8_t controller, std::int32_t device) { RSDK.AssignInputSlotToDevice(controller, static_cast<uint32>(device)); }
    void assign_controller(std::uint8_t controller, std::int32_t device) { assign_input(controller, device); }
    bool controller_connected(std::uint8_t) { return true; }
    void api_b0(bool) {}
    void api_b0(int) {} // API +0xb0 with 3 when the leader dies: not identified yet.
    template <class P> bool in_range(P &p)
    {
        return onEntity(p, [&] { return RSDK.CheckOnScreen(self, &self->updateRange) != 0; });
    }
    void clear_210(std::uint16_t slot)
    {
        EntityPlayer *leader = static_cast<EntityPlayer *>(RSDK.GetEntity(slot));
        if (leader->classID == Player->classID)
            std::memset(reinterpret_cast<uint8 *>(leader) + 0x210, 0, 4);
    }
    void copy_frame(std::uint16_t, std::uint16_t, std::int32_t, std::uint16_t, std::int32_t) {} // Only with scene +0xc2cb4 bit 2.

    // --- The death (player_death.hpp) ---
    /** The values of this frame in the death's context; the rest of it is kept (see NewGame). */
    void RefreshDeathContext()
    {
        death.game_mode       = gameMode;
        death.floor_mode      = floorMode;
        death.options         = static_cast<std::uint8_t>(kSceneOptions);
        death.player_class    = Player->classID;
        death.field_1218      = Player->offscreenTimer;
        death.game_over_class = kGameOverStandIn;
        death.zone_228        = 0; // Zone static +0x228: its stage load is not reconstructed
        death.zone_draw_group = Zone ? Zone->drawGroups[5] : 0; // Zone static +0x261
        death.list_pos        = SceneInfo->listPos;
        death.screen_y        = ScreenInfo->position.y;
        death.screen_h        = ScreenInfo->size.y;
        death.vs_hook         = false;
        death.bounds_markers  = false;
        death.water_level     = Water_Level();
        death.water_level_init = Water_TargetLevel();
    }
    bool has_stats() { return false; } // API +0x608: Origins' statistics, none here
    void stats(int, int, int, int) {}
    void mission_failed() {}           // 0x1fd360, only with scene +0x4c3510 4 (Origins' missions)
    pd::DeathDust scratchDeathDust;    // Stand-in: no Dust class yet.
    pd::DeathDust &create_dust(std::uint16_t, int, std::int32_t, std::int32_t) { return scratchDeathDust = {}, scratchDeathDust; }
    std::uint64_t dust_ref(pd::DeathDust &) { return 0; }
    std::uint64_t leader_state()
    {
        std::uint64_t callback = 0;
        std::memcpy(&callback, static_cast<const uint8 *>(RSDK.GetEntity(0)) + 0xf0, 8);
        return callback;
    }
    void leader_position(std::int32_t &x, std::int32_t &y)
    {
        const EntityPlayer *leader = static_cast<const EntityPlayer *>(RSDK.GetEntity(0));
        x = leader->position.x;
        y = leader->position.y;
    }
    void remove_entity_class(int slot) { static_cast<EntityPlayer *>(RSDK.GetEntity(static_cast<uint16>(slot)))->classID = 0; }
    void camera_follow_self(pd::DeathCamera &)
    {
        // The camera's target (+0x70) becomes the camera itself: it stays where it is.
        uint8 *camera = nullptr;
        std::memcpy(&camera, e + kCamera, sizeof(camera));
        if (camera)
            std::memcpy(camera + 0x70, &camera, sizeof(camera));
    }
    void reset_entity(std::uint16_t slot, std::uint16_t classID, int data)
    {
        if (classID != kGameOverStandIn) {
            RSDK.ResetEntitySlot(slot, classID, reinterpret_cast<void *>(static_cast<intptr_t>(data)));
            return;
        }
        // Stand-in for the GameOver object: a new game, the act again from its start.
        death.saved_lives            = 3;
        death.saved_score            = 0;
        death.saved_score_extra_life = 0;
        Zone_StartFadeOut(16, 0);
    }
    void reset_entity_slot(std::uint16_t slot, std::uint16_t classID, int data) { reset_entity(slot, classID, data); }
    void set_game_over_player(std::uint32_t) {}
    pd::DeathSave *save_ram() { return nullptr; } // Stand-in: no SaveGame class yet, so no save RAM.
    void save_file() {}
    void music_fade_out(float speed) { Music_FadeOut(speed); } // 0x1d4e30 (the reload starts the zone's track again)
    void restart_fade()           // 0x1fded0: API +0x618 (not identified), the fade out, the music's fade
    {
        Zone_StartFadeOut(16, 0);
        music_fade_out(pd::kMusicFadeSpeed);
    }
    template <class P> void competition_reset(P &) {} // 0x1de2c0, competition only
    void vs_lost(std::uint16_t) {}                    // 0x313310, with the global 0x143fba480 only
    template <class P> void bounds_apply_all(P &) {}  // 0x1bfb40: the context says no BoundsMarker static here
    template <class F> void for_each_water(F f)
    {
        void *water = nullptr;
        while (Water && RSDK.GetAllEntities(Water->classID, &water)) f(static_cast<uint8 *>(water)[0x80], static_cast<uint8 *>(water));
    }
    void water_reset(uint8 *) // Stand-in: the height trigger 0x1ba310 is not reconstructed.
    {
        static bool reported = false;
        if (!reported)
            RSDK.PrintLog(PRINT_NORMAL, "[Sonic 3 & Knuckles] Water height trigger 0x1ba310 is not reconstructed yet");
        reported = true;
    }

    // --- State slots ---
    void Dispatch(std::uint64_t callback);
    template <class P> void run_state(P &p, std::uint64_t callback)
    {
        store(p, e);
        Dispatch(callback);
        load(p, e);
    }
    template <class P> void run_state(std::uint64_t callback, P *owner)
    {
        if (!owner)
            return; // The Music static's slot +0x288: nothing sets it here.
        run_state(*owner, callback);
    }
};

void ReportMissingState(std::uint64_t callback)
{
    static std::set<std::uint64_t> reported;
    if (reported.insert(callback).second)
        RSDK.PrintLog(PRINT_NORMAL, "[Sonic 3 & Knuckles] Player state 0x%llx is not reconstructed yet", static_cast<unsigned long long>(callback));
}

template <class P, class F> void RunCore(uint8 *e, F f)
{
    P p;
    load(p, e);
    {
        CameraLink<P> link(p, e);
        f(p);
    }
    store(p, e);
}

void Glue::Dispatch(std::uint64_t callback)
{
    switch (callback) {
        case kInputP1:
        case s3k_player_input::STATE_INPUT_PARKED: {
            s3k_player_input::InputContext context;
            context.buttons      = reinterpret_cast<const std::int32_t(*)[36]>(ControllerInfo);
            context.sticks       = reinterpret_cast<const std::int32_t(*)[18]>(AnalogStickInfoL);
            context.game_mode    = gameMode;
            context.floor_mode   = floorMode;
            context.player_class = Player->classID;
            context.idle_timer   = &Player->idleTimer;
            context.flag_12cc    = &Player->flag12cc;
            context.debug_flag   = &Player->debugFlag;
            RunCore<s3k_player_input::InputPlayer>(e, [&](s3k_player_input::InputPlayer &p) {
                if (callback == kInputP1)
                    s3k_player_input::input_p1(p, context, *this);
                else
                    s3k_player_input::input_parked(p, context, *this);
            });
            break;
        }
        case s3k_water::kPlayerRunOnWater: // 0x1b8d50, the Water object's
            if (Water)
                RunCore<s3k_water::RunPlayer>(e, [&](s3k_water::RunPlayer &p) { s3k_water::state_run_on_water(p, Water->body, *this); });
            break;
        case sp::kStateGround:
            RunCore<sp::GroundStatePlayer>(e, [&](sp::GroundStatePlayer &p) { sp::state_ground(p, floorMode, Player->sfxRoll, *this); });
            break;
        case sp::kStateAir: RunCore<sp::AirStatePlayer>(e, [&](sp::AirStatePlayer &p) { sp::state_air(p, tileMode, floorMode, *this); }); break;
        case sp::kStateRoll: RunCore<sp::RollStatePlayer>(e, [&](sp::RollStatePlayer &p) { sp::state_roll(p, *this); }); break;
        case sp::kStateTubeRoll: RunCore<sp::TubePlayer>(e, [&](sp::TubePlayer &p) { sp::state_tube_roll(p, *this); }); break;
        case sp::kStateTubeAirRoll: RunCore<sp::TubePlayer>(e, [&](sp::TubePlayer &p) { sp::state_tube_air_roll(p, *this); }); break;
        case sp::kStateSpindash: {
            sp::SpindashScene scene;
            scene.scene_0     = gameMode;
            scene.sfx_charge  = Player->sfxCharge;
            scene.sfx_release = Player->sfxRelease;
            RunCore<sp::SpindashPlayer>(e, [&](sp::SpindashPlayer &p) { sp::state_spindash(p, scene, *this); });
            break;
        }
        case sp::kStateCrouch:
        case sp::kStateLookUp: {
            sp::CrouchScene scene;
            scene.floor_mode = floorMode;
            scene.look_delay = 0x3c; // Player static +0x12c4, written by its stage load 0x1e5b90
            scene.look_limit = 0x60; // Player static +0x12c6
            scene.sfx_charge = Player->sfxCharge;
            RunCore<sp::CrouchPlayer>(e, [&](sp::CrouchPlayer &p) {
                if (callback == sp::kStateCrouch)
                    sp::state_crouch(p, scene, *this);
                else
                    sp::state_lookup(p, scene, *this);
            });
            break;
        }
        case s3k_player_create::ABILITY_SONIC:
        case s3k_player_create::ABILITY_TAILS:
        case s3k_player_create::ABILITY_KNUCKLES:
        case s3k_player_create::ABILITY_AMY: {
            sp::AbilityScene scene;
            scene.floor_mode       = floorMode;
            scene.scene_0          = gameMode;
            scene.flags_c2cb4      = kSceneOptions;
            scene.shield_slot_base = kPlayerCount;
            scene.sfx_drop_dash    = Player->sfxDropDash;
            scene.sfx_hammer       = Player->sfxHammerJump;
            scene.shield_class     = Shield->classID;
            scene.shield_frames    = Shield->aniFrames;
            scene.sfx_insta        = Shield->sfxInstaShield;
            scene.sfx_bubble       = Shield->sfxBubbleBounce;
            scene.sfx_fire         = Shield->sfxFireDash;
            scene.sfx_lightning    = Shield->sfxLightningJump;
            // The transform press: +0x64 of the player's controller state (index +0x2a0, stride 0x90).
            std::int32_t controller = 0;
            std::memcpy(&controller, e + 0x2a0, 4);
            if (controller >= 0 && controller < PLAYER_COUNT + 1)
                scene.transform_button = reinterpret_cast<const std::int32_t(*)[36]>(ControllerInfo)[controller][25];
            RunCore<sp::AbilityPlayer>(e, [&](sp::AbilityPlayer &p) {
                switch (callback) {
                    case s3k_player_create::ABILITY_SONIC: sp::action_dbljump_sonic(p, scene, *this); break;
                    case s3k_player_create::ABILITY_TAILS: sp::action_dbljump_tails(p, scene, *this); break;
                    case s3k_player_create::ABILITY_KNUCKLES: sp::action_dbljump_knux(p, scene, *this); break;
                    default: sp::action_dbljump_amy(p, scene, *this); break;
                }
            });
            break;
        }
        case sp::kStateDropDash: {
            sp::DropDashScene scene;
            scene.floor_mode        = floorMode;
            scene.sfx_charge        = Player->sfxDropDash;
            scene.sfx_release       = Player->sfxRelease;
            scene.sfx_release_super = Player->sfxPeelRelease;
            RunCore<sp::DropDashPlayer>(e, [&](sp::DropDashPlayer &p) { sp::state_drop_dash(p, scene, *this); });
            break;
        }
        case sp::kStateBubbleBounce: {
            sp::BubbleScene scene;
            scene.floor_mode       = floorMode;
            scene.shield_slot_base = kPlayerCount;
            scene.shield_frames    = Shield->aniFrames;
            scene.sfx_bounce       = Shield->sfxBubbleBounce;
            RunCore<sp::BubblePlayer>(e, [&](sp::BubblePlayer &p) { sp::state_bubble_bounce(p, scene, *this); });
            break;
        }
        case sp::kStateFly: {
            sp::FlyScene scene;
            scene.floor_mode = floorMode;
            scene.scene_0    = gameMode;
            scene.slot       = static_cast<std::uint16_t>(RSDK.GetEntitySlot(self) & 3);
            for (int i = 0; i < 4; ++i) {
                scene.bounds_top[i]    = ZoneTop(i);
                scene.bounds_bottom[i] = ZoneBottom(i);
            }
            RunCore<sp::FlyPlayer>(e, [&](sp::FlyPlayer &p) { sp::state_fly(p, scene, *this); });
            break;
        }
        case sp::kStateGlideLeft:
        case sp::kStateGlideRight:
        case sp::kStateGlideDrop:
        case sp::kStateGlideSlide: {
            sp::GlideScene scene;
            scene.floor_mode     = floorMode;
            scene.bounds_top     = ZoneTop(RSDK.GetEntitySlot(self));
            scene.bounds_bottom  = ZoneBottom(RSDK.GetEntitySlot(self));
            scene.sfx_charge     = Player->sfxCharge;
            scene.sfx_grab       = Player->sfxGrab;
            scene.sfx_land       = Player->sfxLand;
            scene.sfx_slide      = Player->sfxSlide;
            scene.sfx_super_grab = Player->sfxEarthquake;
            RunCore<sp::GlidePlayer>(e, [&](sp::GlidePlayer &p) {
                switch (callback) {
                    case sp::kStateGlideLeft: sp::glide_state(p, scene, false, *this); break;
                    case sp::kStateGlideRight: sp::glide_state(p, scene, true, *this); break;
                    case sp::kStateGlideDrop: sp::state_glide_drop(p, scene, *this); break;
                    default: sp::state_glide_slide(p, scene, *this); break;
                }
            });
            break;
        }
        case sp::kStateClimb:
        case sp::kStateLedgePullup: {
            sp::ClimbScene scene;
            scene.floor_mode    = floorMode;
            scene.scene_4c34a8  = tileMode;
            scene.bounds_top    = ZoneTop(RSDK.GetEntitySlot(self));
            scene.bounds_bottom = ZoneBottom(RSDK.GetEntitySlot(self));
            scene.sfx_jump      = Player->sfxJump;
            RunCore<sp::ClimbPlayer>(e, [&](sp::ClimbPlayer &p) {
                if (callback == sp::kStateClimb)
                    sp::state_climb(p, scene, *this);
                else
                    sp::state_ledge_pullup(p, scene, *this);
            });
            break;
        }
        case sp::kStateHammerDrop:
        case sp::kStateHammerRush: {
            sp::HammerScene scene;
            scene.floor_mode  = floorMode;
            scene.flags_c2cb4 = kSceneOptions;
            scene.sfx_charge  = Player->sfxDropDash;
            scene.sfx_slam    = Player->sfxHammerDash;
            RunCore<sp::HammerPlayer>(e, [&](sp::HammerPlayer &p) {
                if (callback == sp::kStateHammerDrop)
                    sp::state_hammer_drop(p, scene, *this);
                else
                    sp::state_hammer_rush(p, scene, *this);
            });
            break;
        }
        case sp::kGravityTrue: RunCore<sp::AirPlayer>(e, [&](sp::AirPlayer &p) { sp::air_update(p, floorMode); }); break;
        case sp::kGravityFalse: { // 0x1e31a0: clears the camera's +0xbc and the player's +0x2c4.
            uint8 *camera = nullptr;
            std::memcpy(&camera, e + kCamera, sizeof(camera));
            if (camera)
                std::memset(camera + kCamBc, 0, 4);
            std::memset(e + kGravity2c4, 0, 4);
            break;
        }
        case pd::kStateDeath:
        case pd::kStateDrown: {
            RefreshDeathContext();
            RunCore<pd::DeathPlayer>(e, [&](pd::DeathPlayer &p) {
                if (callback == pd::kStateDeath)
                    pd::state_death(p, death, *this);
                else
                    pd::state_drown(p, death, *this);
            });
            Player->offscreenTimer = death.field_1218;
            break;
        }
        case pd::kStateDeathHold: pd::state_death_hold(death); break;
        case s3k_player_hurt::STATE_HURT:
            RunCore<s3k_player_hurt::HurtStatePlayer>(e, [&](s3k_player_hurt::HurtStatePlayer &p) { s3k_player_hurt::state_hurt(p, floorMode); });
            break;
        case s3k_player_update::STATE_GRAVITY_NULL: break; // 0x1e31d0: nothing to do.
        default: ReportMissingState(callback); break;
    }
}

void Player_Update(void)
{
    EntityPlayer *self = reinterpret_cast<EntityPlayer *>(SceneInfo->entity);
    Glue glue(self);

    s3k_player_update::UpdateContext context;
    context.game_mode    = glue.gameMode;
    context.floor_mode   = glue.floorMode;
    context.player_class = Player->classID;
    context.screen_x     = ScreenInfo->position.x;
    context.screen_y     = ScreenInfo->position.y;
    context.screen_w     = ScreenInfo->size.x;
    context.screen_cx    = ScreenInfo->center.x;
    context.screen_cy    = ScreenInfo->center.y;
    context.buttons      = reinterpret_cast<const std::int32_t(*)[36]>(ControllerInfo);
    context.offscreen_timer = Player->offscreenTimer;
    RunCore<s3k_player_update::UpdatePlayer>(glue.e, [&](s3k_player_update::UpdatePlayer &p) {
        glue.updating = &p;
        s3k_player_update::update(p, context, glue);
    });
    Player->offscreenTimer = context.offscreen_timer;
}

void Player_LateUpdate(void)
{
    EntityPlayer *self = reinterpret_cast<EntityPlayer *>(SceneInfo->entity);
    Glue glue(self);

    s3k_player_late_update::LateContext context;
    context.game_mode     = glue.gameMode;
    context.floor_mode    = glue.floorMode;
    // Zone static +0x1b0, read per player id: the players' top bounds, followed by the bottom ones.
    std::int32_t zoneTop[8] = { kNoTopBound, kNoTopBound, kNoTopBound, kNoTopBound, kNoBottomBound, kNoBottomBound, kNoBottomBound, kNoBottomBound };
    if (Zone) {
        std::memcpy(zoneTop, Zone->playerBoundsT, sizeof(Zone->playerBoundsT));
        std::memcpy(zoneTop + 4, Zone->playerBoundsB, sizeof(Zone->playerBoundsB));
    }
    context.zone_top      = zoneTop;
    context.zone_draw_group = Zone ? Zone->drawGroups[5] : 0; // Zone static +0x261
    context.shield_base   = kPlayerCount;
    context.sfx_hurt      = Player->sfxHurt;
    context.sfx_drown     = Water ? Water->body.sfx_drown : Player->sfxDrown;
    context.shield_class  = Shield->classID;
    context.shield_frames = Shield->aniFrames;
    context.debug_setting = 0;
    context.buttons       = reinterpret_cast<const std::int32_t(*)[36]>(ControllerInfo);
    RunCore<s3k_player_late_update::LatePlayer>(glue.e, [&](s3k_player_late_update::LatePlayer &p) {
        const std::uint16_t id = p.player_id; // the top bounds are per player id: one of eight here
        p.player_id &= 7;
        s3k_player_late_update::late_update(p, context, glue);
        p.player_id = id;
    });

    // SWM_S3K_TRACE=1: the player's position, speeds, states, animation and the screen every 10 frames, in the log.
    static const bool trace = std::getenv("SWM_S3K_TRACE") != nullptr;
    static int32 frames = 0;
    if (trace && ++frames % 10 == 0) {
        std::uint64_t state = 0, gravity = 0;
        std::memcpy(&state, glue.e + 0xf0, 8);
        std::memcpy(&gravity, glue.e + 0x120, 8);
        int32 invincible = 0, ability = 0;
        std::memcpy(&invincible, glue.e + 0x1c4, 4);
        std::memcpy(&ability, glue.e + 0x2c4, 4);
        RSDK.PrintLog(PRINT_NORMAL, "[S3K trace] t=%d pos=%d,%d vel=%d,%d gvel=%d ground=%d mode=%d angle=%d state=%llx gravity=%llx anim=%d invincible=%d ability=%d screen=%d,%d",
                      frames, self->position.x >> 16, self->position.y >> 16, self->velocity.x, self->velocity.y,
                      self->groundVel, self->onGround, self->collisionMode, self->angle, static_cast<unsigned long long>(state),
                      static_cast<unsigned long long>(gravity), glue.animator()->animationID, invincible, ability,
                      ScreenInfo->position.x, ScreenInfo->position.y);
    }

}

void Player_StaticUpdate(void) {}

void Player_Draw(void)
{
    // Stand-in for the original Draw: the body sprite, flipped and rotated as the entity says.
    EntityPlayer *self = reinterpret_cast<EntityPlayer *>(SceneInfo->entity);
    RSDK.DrawSprite(reinterpret_cast<Animator *>(reinterpret_cast<uint8 *>(self) + kAnimator), nullptr, false);
}

void Player_Create(void *data)
{
    (void)data;
    EntityPlayer *self = reinterpret_cast<EntityPlayer *>(SceneInfo->entity);
    if (SceneInfo->inEditor)
        return;
    Glue glue(self);
    uint8 *e = glue.e;

    // Stand-in for the stage load's choice of character: the scene's, else Sonic.
    int32 character = 0;
    std::memcpy(&character, e + 0x1a8, 4);
    if (character != 1 && character != 2 && character != 4 && character != 8)
        character = 1;
    std::memcpy(e + 0x1a8, &character, 4);

    s3k_player_create::CreateContext context;
    context.game_mode       = glue.gameMode;
    context.scene_4c34a8    = glue.tileMode;
    context.zone_240        = Zone ? Zone->fgLayers : 0;
    context.zone_260        = Zone ? Zone->drawGroups[4] : 0; // Zone static +0x260: the players' draw group
    context.sprite_sonic    = Player->sonicFrames;
    context.sprite_tails    = Player->tailsFrames;
    context.sprite_tails_tail = Player->tailSpriteFrames;
    context.sprite_knuckles = Player->knuxFrames;
    context.sprite_amy      = Player->amyFrames;
    context.saved_lives     = death.saved_lives;
    context.saved_score     = death.saved_score;
    context.saved_next_life = death.saved_score_extra_life;
    context.saved_1228      = 100;
    context.saved_flags     = savedFlags;
    context.sticks          = reinterpret_cast<std::int32_t(*)[18]>(AnalogStickInfoL);
    RunCore<s3k_player_create::CreatePlayer>(e, [&](s3k_player_create::CreatePlayer &p) { s3k_player_create::create(p, context, glue); });
    savedFlags = context.saved_flags;

    self->active        = ACTIVE_NORMAL;
    self->updateRange.x = 0x800000;
    self->updateRange.y = 0x800000;
    self->tileCollisions = TILECOLLISION_DOWN;
    self->collisionLayers = Zone ? Zone->fgLayers : 0;
    if (Player->leaderSlot < 0)
        Player->leaderSlot = RSDK.GetEntitySlot(self);
}

/** 0x1e50a0: the sprite sets of the player's character (+0x1a8) for an S3K stage (kind 4), into the Player
 * static, and the player's +0x36c. */
void Player_LoadSprites(uint8 *player)
{
    int32 character = 0;
    std::memcpy(&character, player + 0x1a8, 4);
    const s3k_player_sprites::SpriteLoads sets = s3k_player_sprites::player_sprites(4, character);
    for (int32 i = 0; i < sets.count; ++i) {
        const uint16 frames = RSDK.LoadSpriteAnimation(sets.loads[i].path, SCOPE_STAGE);
        switch (sets.loads[i].static_offset) {
            case s3k_player_sprites::kSonic: Player->sonicFrames = frames; break;
            case s3k_player_sprites::kSuperSonic: Player->superSonicFrames = frames; break;
            case s3k_player_sprites::kTails: Player->tailsFrames = frames; break;
            case s3k_player_sprites::kTailSprite: Player->tailSpriteFrames = frames; break;
            case s3k_player_sprites::kKnuckles: Player->knuxFrames = frames; break;
            default: Player->amyFrames = frames; break;
        }
    }
    if (sets.set_36c)
        std::memcpy(player + 0x36c, &sets.value_36c, 4);
}

void Player_StageLoad(void)
{
    // Stand-in for 0x1e5b90 (the sprite sets are loaded with the players' placement below).
    Player->sfxJump        = RSDK.GetSfx("Global/Jump.wav");
    Player->sfxRoll        = RSDK.GetSfx("Global/Roll.wav");
    Player->sfxSkid        = RSDK.GetSfx("Global/Skidding.wav");
    Player->sfxCharge      = RSDK.GetSfx("Global/Charge.wav");
    Player->sfxRelease     = RSDK.GetSfx("Global/Release.wav");
    Player->sfxHurt        = RSDK.GetSfx("Global/Hurt.wav");
    Player->sfxLoseRings   = RSDK.GetSfx("Global/LoseRings.wav");
    Player->sfxPimPom      = RSDK.GetSfx("Stage/PimPom.wav");
    Player->sfxDrown       = RSDK.GetSfx("Stage/Drown.wav");
    Player->sfxPeelRelease = RSDK.GetSfx("Global/PeelRelease.wav");
    Player->sfxDropDash    = RSDK.GetSfx("Global/DropDash.wav");
    Player->sfxGrab        = RSDK.GetSfx("Global/Grab.wav");
    Player->sfxLand        = RSDK.GetSfx("Global/Land.wav");
    Player->sfxSlide       = RSDK.GetSfx("Global/Slide.wav");
    Player->sfxEarthquake  = RSDK.GetSfx("Global/Earthquake.wav");
    Player->sfxHammerJump  = RSDK.GetSfx("Global/HammerJump.wav");
    Player->sfxHammerDash  = RSDK.GetSfx("Global/HammerDash.wav");
    Player->leaderSlot     = -1;
    // As 0x1e3700 (the stage load's players outside competition): every player the scene places whose
    // characterID (+0x1a8, a mask) has the leader's character takes it and becomes player 1, in the first slot (its
    // controller is slot + 1; of several, the last one); the others go (ResetEntity), so in AIZ2 Sonic starts at
    // Sonic's place and Knuckles' is removed. The leader is scene +4's low byte (0x10 and 0x20 use Sonic's
    // places); stand-in: Sonic alone (1).
    const int32 leader = 1;
    const int32 mask   = (leader == 0x10 || leader == 0x20) ? 1 : leader;
    EntityPlayer *spawn = nullptr;
    while (RSDK.GetAllEntities(Player->classID, reinterpret_cast<void **>(&spawn))) {
        uint8 *e = reinterpret_cast<uint8 *>(spawn);
        int32 character = 0;
        std::memcpy(&character, e + 0x1a8, 4);
        if (character & mask) {
            std::memcpy(e + 0x1a8, &leader, 4);
            Player_LoadSprites(e);
            if (RSDK.GetEntitySlot(spawn) != 0)
                RSDK.CopyEntity(RSDK.GetEntity(0), spawn, true);
        }
        else {
            RSDK.ResetEntity(spawn, TYPE_BLANK, nullptr);
        }
    }
    // As 0x1e5d76: player 1's camera (+0x130) is the first screen's, following it.
    EntityPlayer *player1 = static_cast<EntityPlayer *>(RSDK.GetEntity(0));
    if (player1->classID == Player->classID) {
        EntityCamera *camera = Camera ? Camera_SetTargetEntity(0, player1) : nullptr;
        std::memcpy(reinterpret_cast<uint8 *>(player1) + kCamera, &camera, sizeof(camera));
    }
    Player->offscreenTimer = 0;
    Player->idleTimer      = 0;
    Player->flag12cc       = 0;
    Player->debugFlag      = 0;
}

void Player_Serialize(void) { RSDK.SetEditableVar(VAR_INT32, "characterID", static_cast<uint8>(Player->classID), 0x1a8); }

} // namespace

void Player_NewGame() { death = NewGame(); }

bool32 Player_CheckCollisionTouch(uint8 *player, void *entity, Hitbox *hitbox)
{
    int32 ghost = 0;
    std::memcpy(&ghost, player + 0x304, sizeof(ghost));
    if (ghost)
        return false;
    Hitbox *box = nullptr;
    std::memcpy(&box, player + 0x198, sizeof(box));
    if (!box)
        box = RSDK.GetHitbox(reinterpret_cast<Animator *>(player + kAnimator), 0);
    static Hitbox zero = {};
    return RSDK.CheckObjectCollisionTouchBox(entity, hitbox, player, box ? box : &zero);
}

bool32 Player_CheckCollisionPlatform(uint8 *player, void *entity, Hitbox *hitbox)
{
    int32 ghost = 0;
    std::memcpy(&ghost, player + 0x304, sizeof(ghost));
    if (ghost)
        return false;
    Hitbox *box = nullptr;
    std::memcpy(&box, player + 0x198, sizeof(box));
    if (!box)
        box = RSDK.GetHitbox(reinterpret_cast<Animator *>(player + kAnimator), 0);
    static Hitbox zero = {};
    if (!RSDK.CheckObjectCollisionPlatform(entity, hitbox, player, box ? box : &zero, true))
        return false;
    // The side effects as s3k_player_collision::check_platform.
    Entity *p        = reinterpret_cast<Entity *>(player);
    const Entity *o  = reinterpret_cast<const Entity *>(entity);
    const uint8 floor = Glue(nullptr).floorMode;
    const int32 lock  = 0;
    std::memcpy(player + 0x2a4, &lock, sizeof(lock));
    p->collisionMode = floor;
    int32 lo, hi;
    if (o->direction & FLIP_X) {
        lo = o->position.x - (hitbox->right << 16);
        hi = o->position.x - (hitbox->left << 16);
    }
    else {
        lo = o->position.x + (hitbox->left << 16);
        hi = o->position.x + (hitbox->right << 16);
    }
    int32 mask = 0, sensor[5];
    std::memcpy(&mask, player + 0x250, sizeof(mask));
    std::memcpy(sensor, player + 0x254, sizeof(sensor));
    for (int32 i = 0; i < 5; ++i) {
        const int32 x = sensor[i] + p->position.x;
        if (x >= lo && x <= hi)
            mask |= 1 << i;
    }
    std::memcpy(player + 0x250, &mask, sizeof(mask));
    int32 flags = 0;
    std::memcpy(&flags, player + 0x21c, sizeof(flags));
    if (floor == 0 && o->velocity.y <= 0)
        flags |= 1;
    else if (floor == 2 && o->velocity.y >= 0)
        flags |= 2;
    std::memcpy(player + 0x21c, &flags, sizeof(flags));
    return true;
}

uint8 Player_CheckCollisionBox(uint8 *player, void *entity, Hitbox *hitbox)
{
    int32 ghost = 0;
    std::memcpy(&ghost, player + 0x304, sizeof(ghost));
    if (ghost || player[0x2fc])
        return 0;
    Hitbox *own = nullptr;
    std::memcpy(&own, player + 0x198, sizeof(own));
    if (!own)
        own = RSDK.GetHitbox(reinterpret_cast<Animator *>(player + kAnimator), 0);
    Hitbox box = own ? *own : Hitbox{};
    Entity *p = reinterpret_cast<Entity *>(player);
    if (p->onGround)
        box.top += 6;
    const uint8 floor = Glue(nullptr).floorMode;
    const uint8 side  = RSDK.CheckObjectCollisionBox(entity, hitbox, player, &box, true);
    // 0x1dfcb0: the side's effects (s3k_player_collision::check_box_with).
    namespace pc = s3k_player_collision;
    pc::Player core;
    std::memcpy(&core.control_lock, player + 0x2a4, sizeof(core.control_lock));
    std::memcpy(&core.balance_mask, player + 0x250, sizeof(core.balance_mask));
    std::memcpy(core.sensor, player + 0x254, sizeof(core.sensor));
    core.body.x              = p->position.x;
    core.body.collision_mode = p->collisionMode;
    pc::ObjectEntity object;
    const Entity *o  = reinterpret_cast<const Entity *>(entity);
    object.x         = o->position.x;
    object.direction = o->direction;
    pc::Context context;
    context.floor_mode = floor;
    const pc::Hitbox objectBox = { hitbox->left, hitbox->top, hitbox->right, hitbox->bottom };
    std::size_t store  = 0;
    switch (side) {
        case C_TOP:
            if (floor == 0)
                pc::land_on_object(core, object, objectBox, 1, context);
            store = 0xb0;
            break;
        case C_LEFT:
            if ((floor & 0xfd) == 0)
                core.control_lock = 0;
            store = 0xa0;
            break;
        case C_RIGHT:
            if ((floor & 0xfd) == 0)
                core.control_lock = 0;
            store = 0x98;
            break;
        case C_BOTTOM:
            if (floor == 2)
                pc::land_on_object(core, object, objectBox, 1, context);
            store = 0xa8;
            break;
        default: return 0;
    }
    std::memcpy(player + 0x2a4, &core.control_lock, sizeof(core.control_lock));
    std::memcpy(player + 0x250, &core.balance_mask, sizeof(core.balance_mask));
    p->collisionMode = core.body.collision_mode;
    std::memcpy(player + store, &entity, sizeof(entity));
    return side;
}

namespace {

// Player static +0x1298, by player id: whether each was hit (the Zone's results read it); scene +0xc33c4, by player
// id: the cool bonus a hit takes 1000 from.
std::int32_t gotHit[4]    = {};
std::int32_t coolBonus[4] = {};

/** The engine side of Player_Hurt and Player_CheckHit. */
struct HurtGlue {
    uint8 *e;
    std::uint16_t entity_slot() { return static_cast<std::uint16_t>(RSDK.GetEntitySlot(e)); }
    std::uint16_t entity_class(std::uint16_t slot) { return reinterpret_cast<Entity *>(RSDK.GetEntity(slot))->classID; }
    void reset_entity(std::uint16_t slot) { RSDK.ResetEntitySlot(slot, TYPE_BLANK, nullptr); }
    void set_animation(std::uint16_t frames, std::uint16_t anim, bool force, std::int32_t frame)
    {
        RSDK.SetSpriteAnimation(frames, anim, reinterpret_cast<Animator *>(e + kAnimator), force, frame);
    }
    void lose_rings(bool hyper, std::int32_t rings, std::uint8_t plane, std::uint8_t drawGroup)
    {
        const Entity *self = reinterpret_cast<const Entity *>(e);
        if (hyper)
            Ring_LoseHyperRings(self->position.x, self->position.y, rings, plane);
        else
            Ring_LoseRings(self->position.x, self->position.y, rings, plane, drawGroup);
    }
    void play_sfx(std::uint16_t sfx) { RSDK.PlaySfx(sfx, 0, 0xff); }
};

s3k_player_hurt::Context HurtContext()
{
    s3k_player_hurt::Context c;
    c.player_count        = kPlayerCount;
    c.got_hit             = gotHit;
    c.shield_class        = Shield->classID;
    c.sfx_lose_rings      = Player->sfxLoseRings;
    c.sfx_hurt            = Player->sfxHurt;
    c.game_mode           = Glue(nullptr).gameMode;
    c.cool_bonus          = coolBonus;
    c.air_tile_collisions = Glue(nullptr).tileMode;
    c.floor_mode          = Glue(nullptr).floorMode;
    return c;
}

} // namespace

void Player_RestoreInputs(uint8 *player)
{
    s3k_player_input::InputPlayer p;
    load(p, player);
    s3k_player_input::restore_inputs(p);
    store(p, player);
}

void Player_SavedStats(int32 **lives, int32 **score, int32 **flags)
{
    *lives = &death.saved_lives;
    *score = &death.saved_score;
    *flags = &savedFlags;
}

void Player_DisableInputs(uint8 *player, bool park)
{
    s3k_player_input::InputPlayer p;
    load(p, player);
    s3k_player_input::disable_inputs(p, park);
    store(p, player);
}

void Player_Hurt(uint8 *player, bool32 forceKill)
{
    s3k_player_hurt::Player p;
    load(p, player);
    HurtGlue glue{ player };
    // The player's own fields move as the hurt sets them; the animation (through the engine) before they are stored.
    s3k_player_hurt::hurt(p, forceKill != 0, HurtContext(), glue);
    store(p, player);
}

bool32 Player_CheckHit(uint8 *player, int32 entityX)
{
    s3k_player_hurt::Player p;
    load(p, player);
    HurtGlue glue{ player };
    const bool hit = s3k_player_hurt::check_hit(p, entityX, HurtContext(), glue);
    store(p, player);
    return hit;
}

int16 Player_HitboxBottom(uint8 *player)
{
    // The override (+0x198, a pointer), else the body animation's hitbox 0, else the zero hitbox (0x144000218).
    const Hitbox *box = nullptr;
    std::memcpy(&box, player + 0x198, sizeof(box));
    if (!box)
        box = RSDK.GetHitbox(reinterpret_cast<Animator *>(player + kAnimator), 0);
    return box ? box->bottom : 0;
}

void Player_Register()
{
    RSDK.RegisterObject(reinterpret_cast<void **>(&Player), "Player", sizeof(EntityPlayer), sizeof(ObjectPlayer), Player_Update,
                        Player_LateUpdate, Player_StaticUpdate, Player_Draw, Player_Create, Player_StageLoad, nullptr, nullptr,
                        Player_Serialize, nullptr);
}

void RegisterObjects()
{
    TitleSeq_Register();
    Zone_Register();
    Camera_Register();
    BoundsMarker_Register();
    FXAniTiles_Register();
    Water_Register();
    PlaneSwitch_Register();
    Ring_Register();
    Spikes_Register();
    Debris_Register();
    Spring_Register();
    ItemBox_Register();
    Shield_Register();
    Explosion_Register();
    InvincibleStars_Register();
    Music_Register();
    StarPost_Register();
    HUD_Register();
    TitleCard_Register();
    Animals_Register();
    Cyclone_Register();
    Tulippon_Register();
    Saruder_Register();
    Platform_Register();
    CollapsingPlatform_Register();
    AIZRockPile_Register();
    S3K_AIZFire_Register();
    FireBreath_Register();
    WaterfallPlatform_Register();
    ZipRope_Register();
    S3K_AIZSetup_Register();
    Player_Register();
}

} // namespace s3k
