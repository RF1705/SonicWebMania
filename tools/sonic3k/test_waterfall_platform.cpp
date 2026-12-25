// Synthetic checks of waterfall_platform.hpp: the create, the beat (out of the water, back in, the splash), the
// box check while the frame has a hitbox, the reset off screen and the splash's drawing.
#include "waterfall_platform.hpp"

#include <cassert>
#include <iostream>
#include <vector>

using namespace s3k_waterfall_platform;

namespace {

struct Engine {
    // per animation: frame count, loop frame
    std::uint16_t counts[4] = {6, 4, 3, 1};
    std::uint8_t loops[4] = {3, 0, 0, 0};
    Box box;
    int players = 2;
    bool screen[2] = {true, true};
    int screens = 0;
    std::vector<int> anims, frames, whichs, checks, sounds, processed;
    std::vector<std::uint64_t> others;
    std::int32_t sx = 0, sy = 0;
    void set_animation(WaterfallEntity& e, int which, std::uint16_t, std::uint16_t anim, std::int32_t frame) {
        AnimatorView& a = which ? e.splash : e.ledge;
        a.frame_id = frame;
        a.animation_id = anim;
        a.frame_count = counts[anim & 3];
        a.loop_index = loops[anim & 3];
        anims.push_back(anim), frames.push_back(frame), whichs.push_back(which);
    }
    void process_animation(WaterfallEntity& e, int which) {
        processed.push_back(which);
        AnimatorView& a = which ? e.splash : e.ledge;
        a.frame_id = a.frame_id+1<a.frame_count ? a.frame_id+1 : a.loop_index;
    }
    void play_sfx(std::uint16_t s, std::int32_t x, std::int32_t y) { sounds.push_back(s), sx = x, sy = y; }
    void run_state(WaterfallEntity&, std::uint64_t cb) { others.push_back(cb); }
    Box hitbox(WaterfallEntity&) { return box; }
    template <class F> void for_each_player(F f) {
        for (int i = 0; i<players; ++i) f(i);
    }
    void check_box(int p, const Box& b) {
        assert(b.top==box.top&&b.bottom==box.bottom);
        checks.push_back(p);
    }
    bool on_screen(std::int32_t, std::int32_t, std::int32_t, std::int32_t) { return screen[screens++&1]; }
};

WaterfallContext context(std::int32_t timer) {
    WaterfallContext c;
    c.timer = timer;
    c.draw_group = 2;
    c.ani_frames = 9;
    c.sfx_splash = 5;
    return c;
}

WaterfallEntity platform() {
    WaterfallEntity e;
    e.x = 0x1000000, e.y = 0x2000000;
    e.frequency = 120, e.frequency_offset = 10, e.out_time = 60;
    return e;
}

void test_beat() {
    WaterfallEntity e = platform();
    // (timer - 10 - 1) % 120
    assert(beat(e, context(11))==0);
    assert(beat(e, context(130))==119);
    assert(beat(e, context(131))==0);
    assert(beat(e, context(71))==60);
    assert(beat(e, context(0))==-11);   // signed, as the original's idiv
    e.frequency = -7;
    assert(beat(e, context(30))==19%-7);
    e.frequency = 0;
    assert(beat(e, context(30))==0);
    e.frequency = -1;
    e.frequency_offset = 0x7fffffff;
    assert(beat(e, context(0))==0);     // INT32_MIN / -1
    e.frequency_offset = 0;
    assert(beat(e, context(77))==0);
}

void test_create() {
    WaterfallEntity e = platform();
    Engine g;
    WaterfallContext c = context(0);
    c.in_editor = true;
    create(e, c, g);
    assert(e.active==0&&e.visible==0&&e.state.callback==0&&g.anims.empty());
    c.in_editor = false;
    create(e, c, g);
    assert(e.active==4&&e.visible==1&&e.draw_group==2);
    assert(e.update_range_x==0x800000&&e.update_range_y==0x400000);
    assert(e.start_x==e.x&&e.start_y==e.y);
    assert(e.state.callback==kStateInit);
    assert((g.anims==std::vector<int>{0, 2})&&(g.whichs==std::vector<int>{LEDGE, SPLASH}));
    assert((g.frames==std::vector<int>{0, 0}));
    assert(e.ledge.frame_count==6&&e.splash.animation_id==2);
}

void test_init() {
    for (std::int32_t timer : {11, 70, 71, 130}) {
        WaterfallEntity e = platform();
        Engine g;
        e.state.callback = kStateInit;
        e.active = 4;
        update(e, context(timer), g);
        const int anim = beat(e, context(timer))>=60 ? 1 : 0;
        assert(e.visible==1&&e.active==2&&e.state.callback==kStateIdle);
        assert((g.anims==std::vector<int>{anim, anim}));
        assert(g.frames[0]==0&&g.frames[1]==(anim ? 3 : 5));
        assert(e.ledge.frame_id==(anim ? 3 : 5));
        assert(g.processed.empty());
    }
}

void test_idle() {
    // the beat's first frame: back to animation 0 with the splash, only when not already on it
    {
        WaterfallEntity e = platform();
        Engine g;
        e.state.callback = kStateIdle;
        e.ledge.animation_id = 1, e.ledge.frame_id = 2, e.ledge.frame_count = 4;
        update(e, context(131), g);
        assert((g.processed==std::vector<int>{LEDGE, SPLASH}));
        assert((g.anims==std::vector<int>{0})&&g.frames[0]==0&&e.ledge.animation_id==0);
        assert((g.sounds==std::vector<int>{5})&&g.sx==e.x&&g.sy==e.y);
    }
    {
        WaterfallEntity e = platform();
        Engine g;
        e.state.callback = kStateIdle;
        e.ledge.animation_id = 0, e.ledge.frame_id = 1, e.ledge.frame_count = 6, e.ledge.loop_index = 3;
        update(e, context(131), g);
        assert(g.anims.empty()&&g.sounds.empty()&&e.ledge.frame_id==2);
    }
    // out of the water: on 0 from the loop frame on, once the beat reaches outTime
    for (int frame : {1, 2, 3, 5}) {
        for (std::int32_t timer : {70, 71, 72}) {
            WaterfallEntity e = platform();
            Engine g;
            e.state.callback = kStateIdle;
            e.ledge.animation_id = 0, e.ledge.frame_id = frame, e.ledge.frame_count = 6, e.ledge.loop_index = 3;
            update(e, context(timer), g);
            const int after = frame+1<6 ? frame+1 : 3;
            const bool out = after>=3&&beat(e, context(timer))>=60;
            assert(g.anims.size()==(out ? 1u : 0u));
            if (out) assert(e.ledge.animation_id==1&&e.ledge.frame_id==0);
            else assert(e.ledge.animation_id==0&&e.ledge.frame_id==after);
            assert(g.sounds.empty());
        }
    }
    // on animation 1 nothing but the animators
    {
        WaterfallEntity e = platform();
        Engine g;
        e.state.callback = kStateIdle;
        e.ledge.animation_id = 1, e.ledge.frame_id = 0, e.ledge.frame_count = 4;
        update(e, context(100), g);
        assert(g.anims.empty()&&e.ledge.frame_id==1);
    }
}

void test_solid_and_reset() {
    WaterfallEntity e = platform();
    Engine g;
    e.active = 2;
    e.state.callback = 0x1234;
    e.state.timer = 3;
    update(e, context(0), g);
    assert(g.checks.empty()&&(g.others==std::vector<std::uint64_t>{0x1234})&&e.state.timer==2);
    for (int k = 0; k<4; ++k) {
        Engine h;
        h.box = Box{};
        (&h.box.left)[k] = static_cast<std::int16_t>(k==1 ? -8 : 8);
        WaterfallEntity f = platform();
        f.active = 2;
        update(f, context(0), h);
        assert((h.checks==std::vector<int>{0, 1}));
    }
    // off screen, start too: back to the start, hidden, in bounds, State_Init
    for (int a = 0; a<2; ++a) {
        for (int b = 0; b<2; ++b) {
            Engine h;
            h.screen[0] = a, h.screen[1] = b;
            WaterfallEntity f = platform();
            f.active = 2, f.visible = 1;
            f.start_x = 5, f.start_y = 6;
            f.state.callback = kStateIdle;
            f.state.priority = 0;
            update(f, context(0), h);
            const bool reset = !a&&!b;
            assert(h.screens==(a ? 1 : 2));
            assert(reset==(f.x==5&&f.y==6));
            if (reset) assert(f.visible==0&&f.active==4&&f.state.callback==kStateInit);
            else assert(f.visible==1&&f.active==2&&f.state.callback==kStateIdle);
        }
    }
    // a locked slot keeps its state on the reset
    {
        Engine h;
        h.screen[0] = h.screen[1] = false;
        WaterfallEntity f = platform();
        f.active = 2;
        f.state.callback = 0x99, f.state.priority = 0xff;
        update(f, context(0), h);
        assert(f.state.callback==0x99&&f.active==4&&f.visible==0);
    }
    // only an active (2) one is checked
    for (std::uint8_t act : {0, 1, 3, 4, 5}) {
        Engine h;
        h.screen[0] = h.screen[1] = false;
        WaterfallEntity f = platform();
        f.active = act;
        update(f, context(0), h);
        assert(h.screens==0&&f.active==act&&f.x==0x1000000);
    }
}

void test_draw() {
    WaterfallEntity e = platform();
    e.ledge.loop_index = 3;
    e.ledge.animation_id = 0;
    e.ledge.frame_id = 2;
    assert(!draw_splash(e));
    e.ledge.frame_id = 3;
    assert(draw_splash(e));
    e.ledge.animation_id = 1;
    assert(!draw_splash(e));
    e.ledge.frame_id = 0;
    assert(draw_splash(e));
    e.ledge.animation_id = 2;
    assert(!draw_splash(e));
}

}  // namespace

int main() {
    test_beat();
    test_create();
    test_init();
    test_idle();
    test_solid_and_reset();
    test_draw();
    std::cout << "waterfall platform: ok\n";
    return 0;
}
