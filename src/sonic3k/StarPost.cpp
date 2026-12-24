// Sonic 3 & Knuckles StarPost: the engine glue around the reconstructed core (tools/sonic3k/starpost.hpp).
//
// The checkpoints: a player touching a post sets its ball spinning, marks it and every earlier post as passed and
// keeps the post, the time and the counters in the static; after a death the reload puts the players back at their
// post (the static lasts while the scene's folder stays, as the engine keeps statics on a reload). With enough rings
// the post would make the bonus stars that warp to a bonus stage.
//
// The core keeps the posts and players it touches as structs: each is loaded once per call and stored back at its
// end, and stored before and loaded after each engine call on its animators.
//
// Stand-ins: no SaveGame class, so its slot is a local one the post writes its id to (cleared when the static is set
// up again, so a new folder starts without a post) and its save and load routines do nothing; no bonus stars (scene
// +0x4c340c is 0) and no bonus stages; game mode 0, no competition, no mode +0x4c3510; one player (the Player static's
// count), the sidekick's position history and saved counters (Player static +0x118c..+0x1234) are kept here unread;
// no AIZSetup or SPZSetup classes; DebugMode's entry is not registered; API +0xb0 is not identified.
#include "Objects.hpp"

#include <map>

#include "EntityLayout.hpp"
#include "starpost.hpp"

namespace s3k {

ObjectStarPost *StarPost = nullptr;

namespace {

namespace sp = s3k_starpost;
using s3k_layout::load;
using s3k_layout::store;

/** The static's fields (0x143db5c28), set up again by each static load. */
sp::StarPostStatic core;
/** Stand-in for the SaveGame's slot (SaveGame static +0x28). */
sp::StarPostSave saveSlot;
/** The scene's, Zone's and Player's fields the post reads and writes (the globals: they last from stage to stage). */
sp::StarPostScene scene;

sp::StarPostScene &Scene()
{
    scene.in_editor       = SceneInfo->inEditor;
    scene.entity_slot     = static_cast<std::uint16_t>(SceneInfo->entitySlot);
    scene.list_pos        = static_cast<std::uint16_t>(SceneInfo->listPos);
    scene.category        = SceneInfo->activeCategory;
    scene.minutes         = SceneInfo->minutes;
    scene.seconds         = SceneInfo->seconds;
    scene.ms              = SceneInfo->milliseconds;
    scene.game_mode       = 0;
    scene.ring_style      = 4;
    scene.bonus_kind      = 0;
    scene.player_count    = kPlayerCount;
    scene.zone_draw_group = Zone ? Zone->drawGroups[2] : 0; // Zone static +0x25e
    core.class_id         = StarPost->classID;
    return scene;
}

/** SceneInfo's time back after the core changed it. */
void PutScene()
{
    SceneInfo->minutes      = scene.minutes;
    SceneInfo->seconds      = scene.seconds;
    SceneInfo->milliseconds = scene.ms;
}

// The animators +0xa0, +0xc0, +0xe0 (each frame 8 bytes in), laid out as the Player's.
Animator *AnimatorOf(uint8 *e, int which)
{
    return reinterpret_cast<Animator *>(e + 0xa0 + 0x20 * which + 8 - offsetof(Animator, frameID));
}

/** The engine side of the core: the posts and players it touches, as structs. */
struct Glue {
    std::map<uint8 *, sp::StarPostEntity> posts;
    std::map<uint8 *, sp::StarPostPlayer> players;
    std::map<const void *, uint8 *> memory;

    ~Glue()
    {
        for (auto &entry : posts)
            store(entry.second, entry.first);
        for (auto &entry : players)
            store(entry.second, entry.first);
    }
    uint8 *Memory(const void *core) { return memory.at(core); }

    sp::StarPostEntity &post_at(uint8 *e)
    {
        auto it = posts.find(e);
        if (it == posts.end()) {
            it = posts.emplace(e, sp::StarPostEntity{}).first;
            load(it->second, e);
            memory[&it->second] = e;
        }
        return it->second;
    }
    sp::StarPostPlayer &player_at(uint8 *e)
    {
        auto it = players.find(e);
        if (it == players.end()) {
            it = players.emplace(e, sp::StarPostPlayer{}).first;
            load(it->second, e);
            memory[&it->second] = e;
        }
        return it->second;
    }
    template <class F> void on_post(sp::StarPostEntity &e, F f)
    {
        uint8 *raw = Memory(&e);
        store(e, raw);
        f(raw);
        load(e, raw);
    }

    void reset_self(sp::StarPostEntity &e)
    {
        uint8 *raw = Memory(&e);
        memory.erase(&e);
        posts.erase(raw);
        RSDK.ResetEntity(raw, TYPE_BLANK, nullptr);
    }
    void set_animation(sp::StarPostEntity &e, int which, std::uint16_t frames, std::uint16_t anim, bool force, std::int32_t frame)
    {
        on_post(e, [&](uint8 *raw) { RSDK.SetSpriteAnimation(frames, anim, AnimatorOf(raw, which), force, frame); });
    }
    void process_animation(sp::StarPostEntity &e, int which)
    {
        on_post(e, [&](uint8 *raw) { RSDK.ProcessAnimation(AnimatorOf(raw, which)); });
    }
    void draw_sprite(sp::StarPostEntity &e, int which, std::int32_t x, std::int32_t y)
    {
        on_post(e, [&](uint8 *raw) {
            Vector2 at = { x, y };
            RSDK.DrawSprite(AnimatorOf(raw, which), &at, false);
        });
    }
    std::int32_t sin1024(std::int32_t angle) { return RSDK.Sin1024(angle); }
    std::int32_t cos1024(std::int32_t angle) { return RSDK.Cos1024(angle); }
    std::int32_t sin512(std::int32_t angle) { return RSDK.Sin512(angle); }
    std::int32_t cos512(std::int32_t angle) { return RSDK.Cos512(angle); }

    template <class F> void for_each_player(F f)
    {
        // As the original: the iterator runs to its end.
        void *entity = nullptr;
        while (Player && RSDK.GetActiveEntities(Player->classID, &entity))
            f(player_at(static_cast<uint8 *>(entity)));
    }
    template <class F> void for_each_post(F f)
    {
        void *entity = nullptr;
        while (RSDK.GetAllEntities(StarPost->classID, &entity))
            f(post_at(static_cast<uint8 *>(entity)));
    }
    std::uint16_t slot_of(const sp::StarPostPlayer &p) { return static_cast<std::uint16_t>(RSDK.GetEntitySlot(Memory(&p))); }
    std::uint16_t post_slot(const sp::StarPostEntity &e) { return static_cast<std::uint16_t>(RSDK.GetEntitySlot(Memory(&e))); }
    sp::StarPostPlayer *player(std::uint16_t slot) { return &player_at(static_cast<uint8 *>(RSDK.GetEntity(slot))); }
    sp::StarPostEntity &post(std::uint16_t slot) { return post_at(static_cast<uint8 *>(RSDK.GetEntity(slot))); }

    int touch(sp::StarPostPlayer *p, sp::StarPostEntity &e, const sp::Hitbox &box)
    {
        if (!p)
            return 0;
        uint8 *raw = Memory(p);
        store(*p, raw);
        store(e, Memory(&e));
        Hitbox hitbox = { box.left, box.top, box.right, box.bottom };
        const bool32 hit = Player_CheckCollisionTouch(raw, Memory(&e), &hitbox);
        load(*p, raw);
        return hit ? 1 : 0;
    }
    void play_sfx(std::uint16_t sfx, int loop, int priority) { RSDK.PlaySfx(sfx, loop, priority); }
    void api_b0(int) {}                  // Stand-in: API +0xb0 is not identified.
    void bonus_stage(std::uint64_t) {}   // Stand-in: no bonus stages.
    void store_for_bonus() {}            // Stand-in: no SaveGame (0x1f27a0).
    void stat(int) {}                    // The statistics callback (API +0x608): none.
    sp::StarPostSpz *spz() { return nullptr; }
    sp::StarPostSave &save() { return saveSlot; }
    void save_progress() {}              // Stand-in: no SaveGame (0x1f1320).
    bool save_check() { return false; }  // 0x1400f0ca0 returns false.
    void store_globals() {}
    void load_progress() {}              // Stand-in: no SaveGame (0x1f1170).
    bool aiz_setup() { return false; }   // Stand-in: no AIZSetup class.
    void set_scene(const char *category, const char *name) { RSDK.SetScene(category, name); }
    void load_scene() { RSDK.LoadScene(); }
    std::uint16_t load_frames(const char *path) { return RSDK.LoadSpriteAnimation(path, SCOPE_STAGE); }
    void debug_add(std::uint16_t) {}     // Stand-in: no DebugMode class.
    std::uint16_t get_sfx(const char *path) { return RSDK.GetSfx(path); }
};

sp::StarPostEntity &Self(Glue &glue) { return glue.post_at(reinterpret_cast<uint8 *>(SceneInfo->entity)); }

void StarPost_Update(void)
{
    {
        Glue glue;
        sp::update(Self(glue), core, Scene(), glue);
    }
    PutScene();
}

void StarPost_LateUpdate(void) {}

void StarPost_StaticUpdate(void)
{
    Glue glue;
    sp::static_update(core, Scene(), glue);
}

void StarPost_Draw(void)
{
    Glue glue;
    sp::draw(Self(glue), glue);
}

void StarPost_Create(void *)
{
    {
        Glue glue;
        sp::create(Self(glue), core, Scene(), glue);
    }
}

void StarPost_StageLoad(void)
{
    {
        Glue glue;
        sp::stage_load(core, Scene(), glue);
    }
    PutScene();
}

void StarPost_Serialize(void)
{
    // As 0x1fa720.
    const uint8 id = static_cast<uint8>(StarPost->classID);
    RSDK.SetEditableVar(VAR_ENUM, "id", id, 0x70);
    RSDK.SetEditableVar(VAR_UINT8, "direction", id, 0x56);
    RSDK.SetEditableVar(VAR_BOOL, "vsRemove", id, 0x74);
}

void StarPost_StaticLoad(void *)
{
    // 0x1f9990; the stand-in save slot starts without a post with it.
    sp::static_init(core);
    saveSlot.post_id = 0;
}

} // namespace

void StarPost_ResetStarPosts()
{
    sp::reset_star_posts(core, Scene());
}

void StarPost_Register()
{
    RSDK.RegisterObject(reinterpret_cast<void **>(&StarPost), "StarPost", sizeof(EntityStarPost), sizeof(ObjectStarPost),
                        StarPost_Update, StarPost_LateUpdate, StarPost_StaticUpdate, StarPost_Draw, StarPost_Create,
                        StarPost_StageLoad, nullptr, nullptr, StarPost_Serialize, StarPost_StaticLoad);
}

uint8 *StarPost_StoredTime() { return &core.stored_minutes; }
int32 *StarPost_Stats() { return core.stats; }

void StarPost_Checkpoint(int32 *x, int32 *y, uint8 *dir, uint16 *id)
{
    *x   = core.pos_x[0];
    *y   = core.pos_y[0];
    *dir = core.dirs[0];
    *id  = core.post_ids[0];
}

} // namespace s3k
