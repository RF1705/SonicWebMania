// Sonic 3 & Knuckles WaterfallPlatform: the engine glue around the reconstructed core
// (tools/sonic3k/waterfall_platform.hpp).
//
// A ledge in AIZ's waterfalls that comes out of the water and goes back in on a beat of the zone's timer, solid for
// the players while its sprite frame has a hitbox 1, with a splash when it comes out.
//
// Stand-ins: the sprites of AIZ's folder (3K_AIZ/WaterfallPlatform.bin; the original takes the zone's folder from
// the Zone static +0x894's table); the splash sound without the original's placing by the position on screen
// (0x187d70 sets its volume and pan from where the ledge is).
#include "Objects.hpp"

#include "EntityLayout.hpp"
#include "waterfall_platform.hpp"

namespace s3k {

ObjectWaterfallPlatform *WaterfallPlatform = nullptr;

namespace {

namespace wf = s3k_waterfall_platform;
using s3k_layout::load;
using s3k_layout::store;

// The animators: the ledge at +0x80, the splash at +0xa0 (each frame 8 bytes in), laid out as the Player's.
constexpr std::size_t kLedgeAnimator  = 0x80 + 8 - offsetof(Animator, frameID);
constexpr std::size_t kSplashAnimator = 0xa0 + 8 - offsetof(Animator, frameID);

Animator *AnimatorOf(uint8 *e, int which) { return reinterpret_cast<Animator *>(e + (which ? kSplashAnimator : kLedgeAnimator)); }

void LoadView(wf::AnimatorView &v, const Animator *a)
{
    v.frame_id     = a->frameID;
    v.animation_id = static_cast<std::uint16_t>(a->animationID);
    v.frame_count  = static_cast<std::uint16_t>(a->frameCount);
    v.loop_index   = a->loopIndex;
}

wf::WaterfallContext Context()
{
    wf::WaterfallContext c;
    c.in_editor = SceneInfo->inEditor != 0;
    if (Zone) {
        c.timer      = Zone->timer;          // +0x14c
        c.draw_group = Zone->drawGroups[2];  // +0x25e
    }
    c.ani_frames = WaterfallPlatform->aniFrames;
    c.sfx_splash = WaterfallPlatform->sfxSplash;
    return c;
}

/** The engine side of the core: the animators are the entity's own, their views refreshed after every change. */
struct Glue {
    uint8 *self;

    void set_animation(wf::WaterfallEntity &e, int which, std::uint16_t frames, std::uint16_t anim, std::int32_t frame)
    {
        Animator *a = AnimatorOf(self, which);
        RSDK.SetSpriteAnimation(frames, anim, a, true, frame);
        LoadView(which ? e.splash : e.ledge, a);
    }
    void process_animation(wf::WaterfallEntity &e, int which)
    {
        Animator *a = AnimatorOf(self, which);
        RSDK.ProcessAnimation(a);
        LoadView(which ? e.splash : e.ledge, a);
    }
    void play_sfx(std::uint16_t sfx, std::int32_t, std::int32_t) { RSDK.PlaySfx(sfx, false, 0xff); }
    void run_state(wf::WaterfallEntity &, std::uint64_t) {} // only its own two states are ever set
    wf::Box hitbox(wf::WaterfallEntity &)
    {
        wf::Box b;
        if (const Hitbox *h = RSDK.GetHitbox(AnimatorOf(self, wf::LEDGE), 1)) {
            b.left   = h->left;
            b.top    = h->top;
            b.right  = h->right;
            b.bottom = h->bottom;
        }
        return b;
    }
    template <class F> void for_each_player(F f)
    {
        if (!Player)
            return;
        void *entityPtr = nullptr;
        while (RSDK.GetActiveEntities(Player->classID, &entityPtr)) {
            uint8 *player = reinterpret_cast<uint8 *>(entityPtr);
            f(player);
        }
    }
    void check_box(uint8 *player, const wf::Box &b)
    {
        Hitbox h{ b.left, b.top, b.right, b.bottom };
        Player_CheckCollisionBox(player, self, &h);
    }
    bool on_screen(std::int32_t x, std::int32_t y, std::int32_t rx, std::int32_t ry)
    {
        Vector2 pos{ x, y }, range{ rx, ry };
        return RSDK.CheckPosOnScreen(&pos, &range);
    }
};

void WaterfallPlatform_Update(void)
{
    uint8 *e = reinterpret_cast<uint8 *>(SceneInfo->entity);
    wf::WaterfallEntity self;
    load(self, e);
    LoadView(self.ledge, AnimatorOf(e, wf::LEDGE));
    LoadView(self.splash, AnimatorOf(e, wf::SPLASH));
    Glue glue{ e };
    wf::update(self, Context(), glue);
    store(self, e);
}

void WaterfallPlatform_LateUpdate(void) {}

void WaterfallPlatform_StaticUpdate(void) {}

void WaterfallPlatform_Draw(void)
{
    // 0x27a880: the ledge, then the splash in its frames.
    uint8 *e = reinterpret_cast<uint8 *>(SceneInfo->entity);
    wf::WaterfallEntity self;
    LoadView(self.ledge, AnimatorOf(e, wf::LEDGE));
    RSDK.DrawSprite(AnimatorOf(e, wf::LEDGE), nullptr, false);
    if (wf::draw_splash(self))
        RSDK.DrawSprite(AnimatorOf(e, wf::SPLASH), nullptr, false);
}

void WaterfallPlatform_Create(void *data)
{
    (void)data;
    uint8 *e = reinterpret_cast<uint8 *>(SceneInfo->entity);
    wf::WaterfallEntity self;
    load(self, e);
    Glue glue{ e };
    wf::create(self, Context(), glue);
    store(self, e);
}

void WaterfallPlatform_StageLoad(void)
{
    // As 0x27aaa0 for AIZ.
    WaterfallPlatform->aniFrames = RSDK.LoadSpriteAnimation("3K_AIZ/WaterfallPlatform.bin", SCOPE_STAGE);
    WaterfallPlatform->sfxSplash = RSDK.GetSfx("Stage/Splash3.wav");
}

void WaterfallPlatform_Serialize(void)
{
    // As 0x27aa20.
    const uint8 id = static_cast<uint8>(WaterfallPlatform->classID);
    RSDK.SetEditableVar(VAR_INT32, "frequency", id, 0x60);
    RSDK.SetEditableVar(VAR_INT32, "frequencyOffset", id, 0x64);
    RSDK.SetEditableVar(VAR_INT32, "outTime", id, 0x68);
}

} // namespace

void WaterfallPlatform_Register()
{
    RSDK.RegisterObject(reinterpret_cast<void **>(&WaterfallPlatform), "WaterfallPlatform", sizeof(EntityWaterfallPlatform),
                        sizeof(ObjectWaterfallPlatform), WaterfallPlatform_Update, WaterfallPlatform_LateUpdate,
                        WaterfallPlatform_StaticUpdate, WaterfallPlatform_Draw, WaterfallPlatform_Create,
                        WaterfallPlatform_StageLoad, nullptr, nullptr, WaterfallPlatform_Serialize, nullptr);
}

} // namespace s3k
