// Sonic 3 & Knuckles Music: the engine glue around the reconstructed core (tools/sonic3k/music.hpp).
//
// The scene's Music entity (AIZ1: "3K/AngelIsland1.ogg", play on load) starts the zone's track; the jingles
// (invincibility, speed shoes, drowning, super, 1up) go on the music stack in the slots 40..47, the music slot 9
// fades tracks in and out. The tracks are the game's own names ("3K/<name>.ogg"); the engine plays the Sonic Origins
// cue for each (retro/sonic3-origins-audio.rsdk).
//
// The core keeps the entities as structs: each slot it touches is loaded once per call and stored back at its end,
// and reloaded after the engine resets it.
//
// Stand-ins: the game mode (scene +0x4c3408) is 4 (Sonic 3 & Knuckles), no medallions, no vape mode; no object sets
// the static's string (+0x260) or its two state slots (+0x278, +0x288, the zones' speed shoes music).
#include "Objects.hpp"

#include <map>

#include "EntityLayout.hpp"
#include "music.hpp"

namespace s3k {

ObjectMusic *Music = nullptr;

namespace {

namespace mu = s3k_music;
using s3k_layout::load;
using s3k_layout::store;

/** The static's fields (0x143db5848), set up again by each stage's static load. */
mu::MusicStatic core;
/** The scene's fields the music reads and writes (the globals: they last from one stage to the next). */
mu::MusicScene scene;

mu::MusicScene &Scene()
{
    scene.in_editor    = SceneInfo->inEditor;
    scene.engine_state = SceneInfo->state;
    scene.game_mode    = 4;
    scene.stars_class  = InvincibleStars ? InvincibleStars->classID : 0;
    core.class_id      = Music->classID;
    return scene;
}

/** The engine side of the core: the music slots it touches, as structs. */
struct Glue {
    std::map<std::uint16_t, mu::MusicEntity> cache;
    std::map<const mu::MusicEntity *, std::uint16_t> slots;

    ~Glue()
    {
        for (auto &entry : cache)
            store(entry.second, Memory(entry.first));
    }
    static uint8 *Memory(std::uint16_t slot) { return static_cast<uint8 *>(RSDK.GetEntity(slot)); }

    mu::MusicEntity &entity(std::uint16_t slot)
    {
        auto it = cache.find(slot);
        if (it == cache.end()) {
            it = cache.emplace(slot, mu::MusicEntity{}).first;
            load(it->second, Memory(slot));
            slots[&it->second] = slot;
        }
        return it->second;
    }
    void reset(mu::MusicEntity &e, std::uint16_t classID)
    {
        const std::uint16_t slot = slots.at(&e);
        RSDK.ResetEntity(Memory(slot), classID, nullptr);
        load(e, Memory(slot));
    }
    void reset_slot(std::uint16_t slot)
    {
        RSDK.ResetEntitySlot(slot, TYPE_BLANK, nullptr);
        auto it = cache.find(slot);
        if (it != cache.end())
            load(it->second, Memory(slot));
    }
    mu::MusicPlayer player()
    {
        mu::MusicPlayer p;
        load(p, Memory(0));
        return p;
    }
    bool stars_active(std::uint16_t classID)
    {
        // As the original: the iterator runs to its end.
        bool any       = false;
        void *entity = nullptr;
        while (classID && RSDK.GetActiveEntities(classID, &entity))
            any = true;
        return any;
    }
    void stop_channel(std::int32_t channel) { RSDK.StopChannel(static_cast<uint32>(channel)); }
    std::int32_t play_stream(const char *name, std::uint32_t start, std::uint32_t loop)
    {
        return RSDK.PlayStream(name, 0, start, loop, true);
    }
    void set_channel(std::int32_t channel, float volume, float pan, float speed)
    {
        if (channel >= 0)
            RSDK.SetChannelAttributes(static_cast<uint8>(channel), volume, pan, speed);
    }
    std::uint32_t channel_pos(std::int32_t channel) { return RSDK.GetChannelPos(static_cast<uint32>(channel)); }
    void get_cstring(char *destination, const mu::MusicEntity &e)
    {
        RSDK.GetCString(destination, reinterpret_cast<String *>(Memory(slots.at(&e)) + 0x70));
    }
    void take_override(mu::MusicEntity &) {} // Stand-in: nothing sets the static's string +0x260.
    std::uint16_t load_frames(const char *path) { return RSDK.LoadSpriteAnimation(path, SCOPE_STAGE); }
};

/** Whether the stage has the Music class (its entities and slots are only the music's then). */
bool Loaded() { return Music && Music->classID != TYPE_BLANK; }

void Music_Update(void)
{
    Glue glue;
    mu::MusicEntity &self = glue.entity(static_cast<std::uint16_t>(RSDK.GetEntitySlot(SceneInfo->entity)));
    mu::update(core, Scene(), self, glue);
}

void Music_LateUpdate(void) {}

void Music_StaticUpdate(void) {}

void Music_Draw(void) {}

void Music_Create(void *)
{
    Glue glue;
    mu::MusicEntity &self = glue.entity(static_cast<std::uint16_t>(RSDK.GetEntitySlot(SceneInfo->entity)));
    mu::create(core, Scene(), self, glue);
}

void Music_StageLoad(void)
{
    Glue glue;
    mu::stage_load(core, Scene(), glue);
}

void Music_Serialize(void)
{
    // As 0x1d5c90.
    const uint8 id = static_cast<uint8>(Music->classID);
    RSDK.SetEditableVar(VAR_STRING, "trackFile", id, 0x70);
    RSDK.SetEditableVar(VAR_STRING, "soundTestTitle", id, 0x80);
    RSDK.SetEditableVar(VAR_ENUM, "trackID", id, 0x90);
    RSDK.SetEditableVar(VAR_UINT32, "trackLoop", id, 0x94);
    RSDK.SetEditableVar(VAR_BOOL, "playOnLoad", id, 0x98);
}

void Music_StaticLoad(void *)
{
    // 0x1d49d0.
    mu::static_init(core);
}

} // namespace

void Music_PlayJingle(int32 track)
{
    if (!Loaded())
        return;
    Glue glue;
    mu::play_jingle(core, Scene(), track, glue);
}

void Music_PlayTrack(int32 track, bool stop)
{
    if (!Loaded())
        return;
    Glue glue;
    mu::play_track(core, Scene(), track, stop, glue);
}

void Music_TransitionTrack(int32 track, float fadeSpeed)
{
    if (!Loaded())
        return;
    Glue glue;
    Scene();
    mu::transition_track(core, track, fadeSpeed, glue);
}

void Music_SetTrack(int32 track, const char *path, uint32 loop)
{
    if (!Loaded())
        return;
    mu::set_track(core, track, path, loop);
}

void Music_RestoreNow()
{
    if (!Loaded())
        return;
    Glue glue;
    mu::restore_now(core, Scene(), glue);
}

void Music_Stop()
{
    // 0x1d6f10: API +0x4f0 (StopChannel) with the static's channel +0x248.
    RSDK.StopChannel(static_cast<uint32>(core.channel));
}

void Music_FadeOut(float fadeSpeed)
{
    if (!Loaded())
        return;
    Glue glue;
    Scene();
    mu::fade_out(core, fadeSpeed, glue);
}

void Music_JingleFadeOut(int32 track, int32 transition)
{
    if (!Loaded())
        return;
    Glue glue;
    Scene();
    mu::jingle_fade_out(core, track, transition, glue);
}

void Music_ClearStack()
{
    if (!Loaded())
        return;
    Glue glue;
    mu::clear_stack(glue);
}

void Music_RestoreFade(float fadeSpeed)
{
    if (!Loaded())
        return;
    Glue glue;
    mu::restore_fade(core, Scene(), fadeSpeed, glue);
}

void Music_Register()
{
    RSDK.RegisterObject(reinterpret_cast<void **>(&Music), "Music", sizeof(EntityMusic), sizeof(ObjectMusic), Music_Update,
                        Music_LateUpdate, Music_StaticUpdate, Music_Draw, Music_Create, Music_StageLoad, nullptr, nullptr,
                        Music_Serialize, Music_StaticLoad);
}

} // namespace s3k
