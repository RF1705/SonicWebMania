// Sonic 3 & Knuckles S3K_AIZFire: the engine glue around the reconstructed core (tools/sonic3k/aiz_fire.hpp).
//
// The end of Angel Island Act 1: once player 1 reaches the act's right end, the players are held there, the music
// fades, they stop and look up; then the act's entities are stored 12032 px to the left and Act 2 is loaded.
//
// Stand-ins: the store (0x1ffd80) keeps nothing yet, so Act 2 starts at its own start (its S3K_AIZSetup, which takes
// the stored players over and starts the fire, is not reconstructed); the scene's globals the state sets are kept
// here and read by nothing else yet; no S3K_AIZSetup (its +0xcb4 is 0); a sidekick flying in
// (0x1dde30) is only reported; API +0x628 is not known and does nothing; the sprites of AIZ's folder.
#include "Objects.hpp"

#include <set>
#include <utility>
#include <vector>

#include "EntityLayout.hpp"
#include "aiz_fire.hpp"

namespace s3k {

ObjectS3K_AIZFire *S3K_AIZFire = nullptr;

namespace {

namespace af = s3k_aiz_fire;
using s3k_layout::load;
using s3k_layout::store;

constexpr std::size_t kFireAnimator = 0x70 + 8 - offsetof(Animator, frameID);

af::FireGlobals globals;
af::FireStatic fireStatic;

void Report(const char *what)
{
    static std::set<const char *> reported;
    if (reported.insert(what).second)
        RSDK.PrintLog(PRINT_NORMAL, "[Sonic 3 & Knuckles] S3K_AIZFire: %s is not reconstructed yet", what);
}

/** The engine side: entities loaded as the core reaches them and stored when the state ends. */
struct Glue {
    uint8 *self;
    std::vector<std::pair<uint8 *, af::FirePlayer>> players;
    std::vector<std::pair<uint8 *, af::FireMarker>> markers;
    af::FirePlayer blank;
    bool destroyed = false;

    af::FirePlayer *entity(int slot)
    {
        uint8 *e = reinterpret_cast<uint8 *>(RSDK.GetEntity(static_cast<uint16>(slot)));
        for (auto &p : players)
            if (p.first == e)
                return &p.second;
        if (!e)
            return &blank;
        players.emplace_back(e, af::FirePlayer{});
        load(players.back().second, e);
        return &players.back().second;
    }
    template <class F> void for_each_marker(F f)
    {
        if (!BoundsMarker)
            return;
        void *entityPtr = nullptr;
        while (RSDK.GetActiveEntities(BoundsMarker->classID, &entityPtr)) {
            uint8 *e = reinterpret_cast<uint8 *>(entityPtr);
            markers.emplace_back(e, af::FireMarker{});
            load(markers.back().second, e);
            f(markers.back().second);
        }
    }
    template <class F> void for_each_player(F f)
    {
        void *entityPtr = nullptr;
        while (RSDK.GetAllEntities(Player->classID, &entityPtr)) {
            uint8 *e = reinterpret_cast<uint8 *>(entityPtr);
            af::FirePlayer *fp = nullptr;
            for (auto &q : players)
                if (q.first == e)
                    fp = &q.second;
            if (!fp) {
                players.emplace_back(e, af::FirePlayer{});
                load(players.back().second, e);
                fp = &players.back().second;
            }
            f(*fp);
        }
    }
    void set_animation(std::uint16_t frames, std::uint16_t anim, bool force, std::int32_t frame)
    {
        RSDK.SetSpriteAnimation(frames, anim, reinterpret_cast<Animator *>(self + kFireAnimator), force, frame);
    }
    void music_fade_out(float speed) { Music_FadeOut(speed); }
    void music_stop() { Music_Stop(); }
    void park(af::FirePlayer &p, bool save)
    {
        // 0x1e4250 on the entity: the core's fields stored first, read back after.
        for (auto &q : players)
            if (&q.second == &p) {
                store(p, q.first);
                Player_DisableInputs(q.first, save);
                load(p, q.first);
            }
    }
    void arrive(af::FirePlayer &, af::FirePlayer &) { Report("a sidekick's arrival (0x1dde30)"); }
    void store_entities(std::int32_t, std::int32_t) { Report("the store of the act's entities (0x1ffd80)"); }
    void destroy(af::FireEntity &) { destroyed = true; }
    void api_628(int) {}
    void set_scene(const char *category, const char *name) { RSDK.SetScene(category, name); }
    void next_scene() { ++SceneInfo->listPos; }
    void load_scene() { RSDK.LoadScene(); }

    void finish()
    {
        for (auto &p : players)
            store(p.second, p.first);
        for (auto &m : markers)
            store(m.second, m.first);
    }
};

/** The Zone static's part and the screen, as the core reads them (written back after). */
struct ZoneLink {
    af::FireZone zone;
    af::FireScreen screen;
    ZoneLink()
    {
        zone.camera_r    = Zone->cameraBoundsR[0];
        zone.camera_t    = Zone->cameraBoundsT[0];
        zone.camera_b    = Zone->cameraBoundsB[0];
        zone.player_r    = Zone->playerBoundsR[0];
        zone.right_on[0] = Zone->playerBoundActiveR[0];
        zone.right_on[1] = Zone->playerBoundActiveR[1];
        screen.x  = ScreenInfo[0].position.x;
        screen.y  = ScreenInfo[0].position.y;
        screen.w  = ScreenInfo[0].size.x;
        screen.h  = ScreenInfo[0].size.y;
        screen.cx = ScreenInfo[0].center.x;
    }
    void write()
    {
        Zone->cameraBoundsR[0]      = zone.camera_r;
        Zone->cameraBoundsT[0]      = zone.camera_t;
        Zone->cameraBoundsB[0]      = zone.camera_b;
        Zone->playerBoundsR[0]      = zone.player_r;
        Zone->playerBoundActiveR[0] = zone.right_on[0];
        Zone->playerBoundActiveR[1] = zone.right_on[1];
    }
};

void Run(void (*state)(af::FireEntity &, const af::FireContext &, Glue &))
{
    uint8 *e = reinterpret_cast<uint8 *>(SceneInfo->entity);
    af::FireEntity self;
    load(self, e);
    ZoneLink link;
    af::FireStarPost starpost;
    StarPost_Checkpoint(&starpost.pos_x, &starpost.pos_y, &starpost.dir, &starpost.id);
    af::FireContext c;
    c.st          = &fireStatic;
    c.zone        = &link.zone;
    c.screen      = &link.screen;
    c.globals     = &globals;
    c.starpost    = &starpost;
    c.player_class = Player->classID;
    c.setup_cb4   = 0;
    c.in_editor   = SceneInfo->inEditor == 1;
    c.minutes     = SceneInfo->minutes;
    c.seconds     = SceneInfo->seconds;
    c.centi       = SceneInfo->milliseconds;
    Glue glue{ e, {}, {}, {} };
    state(self, c, glue);
    link.write();
    glue.finish();
    if (glue.destroyed) {
        RSDK.ResetEntity(e, 0, nullptr);
        return;
    }
    store(self, e);
}

void S3K_AIZFire_Update(void)
{
    // 0x108c90: the state slot +0x60.
    uint8 *e = reinterpret_cast<uint8 *>(SceneInfo->entity);
    af::FireEntity self;
    load(self, e);
    switch (self.state.callback) {
        case af::kStateInit: Run(af::state_init<Glue>); break;
        case af::kStateEnterArena: Run(af::state_enter_arena<Glue>); break;
        case af::kStateNextStage: Run(af::state_next_stage<Glue>); break;
        case 0: break;
        default: Report("a fire state (Act 2)"); break;
    }
}

void S3K_AIZFire_LateUpdate(void) {}
void S3K_AIZFire_StaticUpdate(void) {}
void S3K_AIZFire_Draw(void) {} // 0x9d5b0: nothing

void S3K_AIZFire_Create(void *data)
{
    (void)data;
    Run(af::create<Glue>);
}

void S3K_AIZFire_StageLoad(void)
{
    // 0x2b0450: "<zone folder>/FireBreath.bin" (static +0x4), the timer cleared.
    fireStatic.ani_frames = RSDK.LoadSpriteAnimation("3K_AIZ/FireBreath.bin", SCOPE_STAGE);
    fireStatic.timer      = 0;
}

void S3K_AIZFire_StaticLoad(void *) { fireStatic = af::FireStatic{}; } // 0x2b0000

} // namespace

void S3K_AIZFire_Register()
{
    RSDK.RegisterObject(reinterpret_cast<void **>(&S3K_AIZFire), "S3K_AIZFire", sizeof(EntityS3K_AIZFire),
                        sizeof(ObjectS3K_AIZFire), S3K_AIZFire_Update, S3K_AIZFire_LateUpdate, S3K_AIZFire_StaticUpdate,
                        S3K_AIZFire_Draw, S3K_AIZFire_Create, S3K_AIZFire_StageLoad, nullptr, nullptr, nullptr,
                        S3K_AIZFire_StaticLoad);
}

} // namespace s3k
