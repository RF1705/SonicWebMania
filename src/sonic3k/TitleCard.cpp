// Sonic 3 & Knuckles TitleCard and FXFade: the engine glue around the reconstructed core
// (tools/sonic3k/title_card.hpp).
//
// At an act's start the title card pauses the engine behind a black FXFade, drops its banner and slides the zone's
// name, "ZONE" and the act in, waits 90 frames, lets the fade clear and the engine run, slides everything out and
// then starts the time (SceneInfo->timeEnabled), which the HUD shows.
//
// The cores keep the card, the fade, the players and cameras they touch as structs: each is loaded once per call
// and stored back at its end, and stored before and loaded after each engine call on its animators.
//
// Stand-ins: scene +0x4c3410 (no card with 2; 0 makes the fade) and +0x4c3414 are 0, the S3K ring style 4 (the
// banner's frame 2), no mode +0x4c3510; scene +0x18 is 0, so the end never sets the cameras and bounds up again
// (the hooks for it are here; the Zone's +0x18 and +0x224 and the Camera static's +4/+8 it would clear and set are
// not mapped); the statistics callback (API +0x608) is none; foreign state callbacks are not run.
#include "Objects.hpp"

#include <cstring>
#include <map>
#include <set>

#include "EntityLayout.hpp"
#include "title_card.hpp"

namespace s3k {

ObjectTitleCard *TitleCard = nullptr;
ObjectFXFade *FXFade       = nullptr;

namespace {

namespace tc = s3k_title_card;
using s3k_layout::host;

/** The statics' fields (0x143db5c88, 0x143db4808), set up again by each static load. */
tc::TitleCardStatic cardStatic;
tc::FadeStatic fadeStatic;
/** The scene's and the statics' fields the card and the fade read and write. */
tc::TcScene scene;

tc::TcScene &Scene()
{
    scene.in_editor     = SceneInfo->inEditor;
    scene.time_enabled  = SceneInfo->timeEnabled;
    scene.scene_18      = 0;
    scene.ring_style    = 4;
    scene.card_mode     = 0;
    scene.act_reset     = 0;
    scene.mode_3510     = 0;
    scene.screen_x      = ScreenInfo->position.x;
    scene.screen_width  = ScreenInfo->size.x;
    scene.screen_height = ScreenInfo->size.y;
    scene.has_zone      = Zone != nullptr;
    scene.zone_draw_group = Zone ? Zone->drawGroups[6] : 0; // Zone static +0x262
    scene.fg_layer      = Zone ? Zone->fgLayer : 0;
    for (int i = 0; i < 4; ++i) {
        scene.camera_bounds_l[i] = Zone ? Zone->cameraBoundsL[i] : 0;
        scene.camera_bounds_r[i] = Zone ? Zone->cameraBoundsR[i] : 0;
        scene.player_bounds_l[i] = Zone ? Zone->playerBoundsL[i] : 0;
        scene.player_bounds_r[i] = Zone ? Zone->playerBoundsR[i] : 0;
        scene.bound_active_l[i]  = Zone ? Zone->playerBoundActiveL[i] : 0;
        scene.bound_active_r[i]  = Zone ? Zone->playerBoundActiveR[i] : 0;
    }
    scene.player_class = Player ? Player->classID : 0;
    scene.fade_class   = FXFade ? FXFade->classID : 0;
    cardStatic.class_id = TitleCard ? TitleCard->classID : 0;
    fadeStatic.class_id = FXFade ? FXFade->classID : 0;
    return scene;
}

/** The time and the Zone's bounds back after the core changed them. */
void PutScene()
{
    SceneInfo->timeEnabled = scene.time_enabled;
    if (!Zone)
        return;
    for (int i = 0; i < 4; ++i) {
        Zone->cameraBoundsL[i]      = scene.camera_bounds_l[i];
        Zone->cameraBoundsR[i]      = scene.camera_bounds_r[i];
        Zone->playerBoundsL[i]      = scene.player_bounds_l[i];
        Zone->playerBoundsR[i]      = scene.player_bounds_r[i];
        Zone->playerBoundActiveL[i] = scene.bound_active_l[i];
        Zone->playerBoundActiveR[i] = scene.bound_active_r[i];
    }
}

template <class T> void Get(T &v, const uint8 *e, std::size_t off) { std::memcpy(&v, e + host(off), sizeof(v)); }
template <class T> void Put(const T &v, uint8 *e, std::size_t off) { std::memcpy(e + host(off), &v, sizeof(v)); }
void GetSlot(tc::StateSlot &s, const uint8 *e, std::size_t off)
{
    Get(s.callback, e, off), Get(s.timer, e, off + 8), Get(s.priority, e, off + 0xf);
}
void PutSlot(const tc::StateSlot &s, uint8 *e, std::size_t off)
{
    Put(s.callback, e, off), Put(s.timer, e, off + 8), Put(s.priority, e, off + 0xf);
}

// The card's animators: the banner +0xe8, the act +0x108, the font +0x128 (each frame 8 bytes in).
Animator *AnimatorOf(uint8 *e, int which)
{
    return reinterpret_cast<Animator *>(e + 0xe8 + 0x20 * which + 8 - offsetof(Animator, frameID));
}

template <class E, class F> void CardFields(E &e, F f)
{
    f(e.x, 0x8), f(e.y, 0xc);
    f(e.active, 0x54), f(e.draw_group, 0x57), f(e.visible, 0x5d);
    f(e.name.chars, 0x70), f(e.name.length, 0x78), f(e.name.size, 0x7a);
    f(e.name_width, 0x80);
    f(e.act_id, 0x84);
    auto part = [&](auto &p, std::size_t off) {
        f(p.x, off), f(p.y, off + 4), f(p.target, off + 8), f(p.delay, off + 0xc), f(p.speed, off + 0x10);
    };
    part(e.banner, 0x88), part(e.name_part, 0x9c), part(e.zone, 0xb0), part(e.act, 0xc4);
    f(e.wait_timer, 0xd8), f(e.out_timer, 0xd9), f(e.flags, 0xda);
    f(e.fade, 0xe0);
    f(e.banner_frame, 0xf0);
    f(e.no_banner, 0x148);
}
void Load(tc::TitleCardEntity &e, const uint8 *raw)
{
    CardFields(e, [&](auto &v, std::size_t off) { Get(v, raw, off); });
    GetSlot(e.state, raw, 0x60);
}
void Store(const tc::TitleCardEntity &e, uint8 *raw)
{
    CardFields(e, [&](const auto &v, std::size_t off) { Put(v, raw, off); });
    PutSlot(e.state, raw, 0x60);
}

template <class E, class F> void FadeFields(E &e, F f)
{
    f(e.class_id, 0x3e);
    f(e.active, 0x54), f(e.draw_group, 0x57), f(e.visible, 0x5d);
    f(e.timer, 0x70), f(e.speed_in, 0x74), f(e.wait, 0x78), f(e.speed_out, 0x7c), f(e.color, 0x80);
    f(e.one_way, 0x84), f(e.event_only, 0x88), f(e.over_hud, 0x8c), f(e.fade_out_black, 0x90);
    f(e.transition_scene, 0x94), f(e.offset_r, 0x98), f(e.offset_g, 0x9c), f(e.offset_b, 0xa0);
}
void Load(tc::FadeEntity &e, const uint8 *raw)
{
    FadeFields(e, [&](auto &v, std::size_t off) { Get(v, raw, off); });
    GetSlot(e.state, raw, 0x60);
}
void Store(const tc::FadeEntity &e, uint8 *raw)
{
    FadeFields(e, [&](const auto &v, std::size_t off) { Put(v, raw, off); });
    PutSlot(e.state, raw, 0x60);
}

template <class E, class F> void PlayerFields(E &p, F f)
{
    f(p.x, 0x8), f(p.y, 0xc), f(p.field_20c, 0x20c), f(p.camera, 0x130), f(p.player_id, 0x196);
}
template <class E, class F> void CameraFields(E &c, F f)
{
    f(c.x, 0x8), f(c.y, 0xc), f(c.field_18, 0x18), f(c.field_1c, 0x1c), f(c.target, 0x70);
    f(c.field_e4, 0xe4), f(c.field_e8, 0xe8), f(c.field_f0, 0xf0), f(c.bound_l, 0xf4);
}

/** A struct per entity the cores touch, stored back when the glue ends. */
template <class T> struct Cache {
    std::map<uint8 *, T> items;
    template <class L> T &at(uint8 *raw, L load)
    {
        auto it = items.find(raw);
        if (it == items.end()) {
            it = items.emplace(raw, T{}).first;
            load(it->second, raw);
        }
        return it->second;
    }
};

/** The engine side of the cores. */
struct Glue {
    Cache<tc::TitleCardEntity> cards;
    Cache<tc::FadeEntity> fades;
    Cache<tc::TcPlayer> players;
    Cache<tc::TcCamera> cameras;
    std::map<const void *, uint8 *> memory;
    std::set<uint8 *> gone; // reset entities: not stored back

    ~Glue() { flush(); }
    void flush()
    {
        for (auto &c : cards.items)
            if (!gone.count(c.first))
                Store(c.second, c.first);
        for (auto &f : fades.items)
            if (!gone.count(f.first))
                Store(f.second, f.first);
        for (auto &p : players.items)
            PlayerFields(p.second, [&](const auto &v, std::size_t off) { Put(v, p.first, off); });
        for (auto &c : cameras.items) {
            CameraFields(c.second, [&](const auto &v, std::size_t off) { Put(v, c.first, off); });
            PutSlot(c.second.state, c.first, 0x60);
        }
    }

    tc::TitleCardEntity &card(uint8 *raw)
    {
        auto &e = cards.at(raw, [](tc::TitleCardEntity &e, uint8 *r) { Load(e, r); });
        memory[&e] = raw;
        return e;
    }
    tc::FadeEntity &fade_at(uint8 *raw)
    {
        auto &e = fades.at(raw, [](tc::FadeEntity &e, uint8 *r) { Load(e, r); });
        memory[&e] = raw;
        return e;
    }
    template <class F> void on_card(tc::TitleCardEntity &e, F f)
    {
        uint8 *raw = memory.at(&e);
        Store(e, raw);
        f(raw);
        Load(e, raw);
    }
    void forget(uint8 *raw) { gone.insert(raw); }

    // The card.
    void reset_self(tc::TitleCardEntity &e)
    {
        uint8 *raw = memory.at(&e);
        forget(raw);
        RSDK.ResetEntity(raw, TYPE_BLANK, nullptr);
    }
    void set_animation(tc::TitleCardEntity &e, int which, std::uint16_t frames, std::uint16_t anim, bool force, std::int32_t frame)
    {
        on_card(e, [&](uint8 *raw) { RSDK.SetSpriteAnimation(frames, anim, AnimatorOf(raw, which), force, frame); });
    }
    void draw_sprite(tc::TitleCardEntity &e, int which, std::int32_t x, std::int32_t y, bool screen_relative)
    {
        on_card(e, [&](uint8 *raw) {
            Vector2 at = { x, y };
            RSDK.DrawSprite(AnimatorOf(raw, which), &at, screen_relative);
        });
    }
    // The core's strings have RSDK's String layout; the name is the entity's own.
    String *StringOf(const tc::TcString &s) { return reinterpret_cast<String *>(const_cast<tc::TcString *>(&s)); }
    tc::TcString init_string(const char *text, std::uint32_t size)
    {
        String made = {};
        RSDK.InitString(&made, text, size);
        tc::TcString out;
        std::memcpy(&out.chars, &made.chars, sizeof(out.chars));
        out.length = made.length;
        out.size   = made.size;
        return out;
    }
    void set_sprite_string(std::uint16_t frames, int anim, const tc::TcString &s) { RSDK.SetSpriteString(frames, anim, StringOf(s)); }
    std::int32_t string_width(std::uint16_t frames, int anim, const tc::TcString &s, int start, int length, int spacing)
    {
        return RSDK.GetStringWidth(frames, anim, StringOf(s), start, length, spacing);
    }
    void draw_rect(std::int32_t x, std::int32_t y, std::int32_t w, std::int32_t h, std::uint32_t color, int alpha, int ink, bool rel)
    {
        RSDK.DrawRect(x, y, w, h, color, alpha, ink, rel);
    }
    void draw_text(tc::TitleCardEntity &e, int which, std::int32_t x, std::int32_t y, int string, int start, int length, int align,
                   int spacing, bool rel)
    {
        on_card(e, [&](uint8 *raw) {
            // The name: the entity's own String (+0x70); "ZONE" and "ZOO": the static's.
            String *text = string == 0 ? reinterpret_cast<String *>(raw + 0x70) : StringOf(string == 1 ? cardStatic.zone : cardStatic.zoo);
            Vector2 at   = { x, y };
            RSDK.DrawText(AnimatorOf(raw, which), &at, text, start, length, align, spacing, nullptr, nullptr, rel);
        });
    }
    std::uint16_t load_frames(const char *path) { return RSDK.LoadSpriteAnimation(path, SCOPE_STAGE); }
    void editable(int type, const char *name, std::uint8_t id, int off) { RSDK.SetEditableVar(type, name, id, off); }
    void stat(int) {} // The statistics callback (API +0x608): none.
    std::uint64_t create_fade(std::uint16_t classID, std::int32_t x, std::int32_t y)
    {
        return reinterpret_cast<std::uint64_t>(RSDK.CreateEntity(classID, nullptr, x, y));
    }
    tc::FadeEntity &fade(std::uint64_t ptr) { return fade_at(reinterpret_cast<uint8 *>(static_cast<uintptr_t>(ptr))); }
    void set_engine_state(int state) { RSDK.SetEngineState(static_cast<uint8>(state)); }
    void run_state(std::uint64_t) {} // Foreign callbacks: none set here.

    // The fade.
    bool check_scene_folder(const char *name) { return RSDK.CheckSceneFolder(name); }
    void fill_screen(std::int32_t color, std::int32_t r, std::int32_t g, std::int32_t b) { RSDK.FillScreen(color, r, g, b); }
    void reset_fade(tc::FadeEntity &e)
    {
        uint8 *raw = memory.at(&e);
        forget(raw);
        RSDK.ResetEntity(raw, TYPE_BLANK, nullptr);
    }
    void load_scene() { RSDK.LoadScene(); }

    // The end's camera set-up (scene +0x18).
    template <class F> void for_each_player(std::uint16_t classID, F f)
    {
        void *entity = nullptr;
        while (classID && RSDK.GetActiveEntities(classID, &entity)) {
            uint8 *raw = static_cast<uint8 *>(entity);
            auto &p    = players.at(raw, [](tc::TcPlayer &p, uint8 *r) { PlayerFields(p, [&](auto &v, std::size_t off) { Get(v, r, off); }); });
            memory[&p] = raw;
            f(p);
        }
    }
    std::uint64_t camera_in_slot(int slot) { return reinterpret_cast<std::uint64_t>(RSDK.GetEntity(static_cast<uint16>(slot))); }
    tc::TcCamera &camera(std::uint64_t ptr)
    {
        return cameras.at(reinterpret_cast<uint8 *>(static_cast<uintptr_t>(ptr)), [](tc::TcCamera &c, uint8 *r) {
            CameraFields(c, [&](auto &v, std::size_t off) { Get(v, r, off); });
            GetSlot(c.state, r, 0x60);
        });
    }
    std::uint64_t player_pointer(const tc::TcPlayer &p) { return reinterpret_cast<std::uint64_t>(memory.at(&p)); }
    std::uint16_t layer_width(std::uint16_t layer)
    {
        uint16 width = 0;
        std::memcpy(&width, reinterpret_cast<const uint8 *>(RSDK.GetTileLayer(layer)) + 8, sizeof(width));
        return width;
    }
};

uint8 *SelfRaw() { return reinterpret_cast<uint8 *>(SceneInfo->entity); }

void TitleCard_Update(void)
{
    {
        Glue glue;
        tc::update(glue.card(SelfRaw()), cardStatic, Scene(), glue);
    }
    PutScene();
}

void TitleCard_Draw(void)
{
    Glue glue;
    tc::draw(glue.card(SelfRaw()), cardStatic, glue);
}

void TitleCard_Create(void *)
{
    {
        Glue glue;
        tc::create(glue.card(SelfRaw()), cardStatic, Scene(), glue);
    }
    PutScene();
}

void TitleCard_StageLoad(void)
{
    Glue glue;
    tc::stage_load(cardStatic, glue);
}

void TitleCard_Serialize(void)
{
    Glue glue;
    Scene();
    tc::serialize(cardStatic, glue);
}

void TitleCard_StaticLoad(void *) { tc::static_init(cardStatic); } // 0x1fb8f0

void FXFade_Update(void)
{
    Glue glue;
    tc::fade_update(glue.fade_at(SelfRaw()), glue);
}

void FXFade_Draw(void)
{
    Glue glue;
    tc::fade_draw(glue.fade_at(SelfRaw()), glue);
}

void FXFade_Create(void *data)
{
    Glue glue;
    tc::fade_create(glue.fade_at(SelfRaw()), reinterpret_cast<std::uint64_t>(data), Scene(), glue);
}

void FXFade_Serialize(void)
{
    Glue glue;
    Scene();
    tc::fade_serialize(fadeStatic, glue);
}

void FXFade_StaticLoad(void *) { tc::fade_static_init(fadeStatic); } // 0x1171d0

} // namespace

void TitleCard_Register()
{
    RSDK.RegisterObject(reinterpret_cast<void **>(&FXFade), "FXFade", sizeof(EntityFXFade), sizeof(ObjectFXFade), FXFade_Update, nullptr,
                        nullptr, FXFade_Draw, FXFade_Create, nullptr, nullptr, nullptr, FXFade_Serialize, FXFade_StaticLoad);
    RSDK.RegisterObject(reinterpret_cast<void **>(&TitleCard), "TitleCard", sizeof(EntityTitleCard), sizeof(ObjectTitleCard),
                        TitleCard_Update, nullptr, nullptr, TitleCard_Draw, TitleCard_Create, TitleCard_StageLoad, nullptr, nullptr,
                        TitleCard_Serialize, TitleCard_StaticLoad);
}

} // namespace s3k
