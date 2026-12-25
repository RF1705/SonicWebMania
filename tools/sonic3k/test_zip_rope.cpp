// Synthetic checks of zip_rope.hpp: the create, the sway, the grab, the slide with its player kept at the end, the
// jump off, the spin round the end and the let-go into the rest, the burning rope that falls with its Debris and
// throws its player off, the reset off screen and the drawing.
#include "zip_rope.hpp"

#include <cassert>
#include <cmath>
#include <iostream>
#include <vector>

using namespace s3k_zip_rope;

namespace {

int sin_t(int a) { return static_cast<int>(std::lround(512.0*std::sin((a&0x1ff)*3.141592653589793/256.0))); }

struct Engine {
    std::vector<ZipPlayer*> players;
    std::vector<int> touches = {}, boxes = {};   // results in turn (1 when empty)
    std::size_t touch_n = 0, box_n = 0;
    bool hitbox_found = true;
    Box hitbox{-9, -19, 9, 19}, fallback{-4, -10, 4, 10};
    bool screen[2] = {true, true};
    int screens = 0;
    std::vector<int> rope_anims, player_anims, sounds, cameras, resets, draws;
    std::vector<std::int32_t> draw_x, draw_y;
    std::vector<Box> touch_boxes;
    std::vector<std::uint64_t> others;
    std::int32_t debris_x = 0, debris_y = 0, debris_slot = 0;
    bool camera = true;
    void set_animation(ZipEntity&, int which, std::uint16_t, std::uint16_t anim, bool forced, std::int32_t) {
        assert(which==EDITOR||forced);
        rope_anims.push_back(which*16+anim);
    }
    void set_player_animation(ZipPlayer& p, std::uint16_t, std::uint16_t anim) {
        player_anims.push_back(anim);
        p.anim_speed = 0x40;
    }
    void play_sfx(std::uint16_t s) { sounds.push_back(s); }
    std::int32_t sin512(std::int32_t a) { return sin_t(a); }
    std::int32_t cos512(std::int32_t a) { return sin_t(a+128); }
    const Box* player_hitbox(ZipPlayer&) { return hitbox_found ? &hitbox : nullptr; }
    Box default_hitbox() { return fallback; }
    int touch(ZipPlayer&, ZipEntity&, Box b) {
        touch_boxes.push_back(b);
        return touch_n<touches.size() ? touches[touch_n++] : 1;
    }
    int touch_box(ZipEntity&, Box b, ZipPlayer&, Box q) {
        assert(b.left==-10&&b.top==-8&&b.right==10&&b.bottom==24);
        assert(q.top==0&&q.bottom==0);
        return box_n<boxes.size() ? boxes[box_n++] : 1;
    }
    template <class F> void for_each_player(F f) {
        for (ZipPlayer* p : players) f(*p);
    }
    std::int32_t create_debris(std::int32_t x, std::int32_t y) {
        debris_x = x, debris_y = y;
        return debris_slot = 0x123;
    }
    void move_debris(std::int32_t slot, std::int32_t x, std::int32_t y) {
        assert(slot==0x123);
        debris_x = x, debris_y = y;
    }
    void reset_debris(std::int32_t slot) { resets.push_back(slot); }
    void run_state(ZipEntity&, std::uint64_t cb) { others.push_back(cb); }
    bool on_screen(ZipEntity&) { return screen[screens++&1]; }
    bool pos_on_screen(std::int32_t, std::int32_t, std::int32_t, std::int32_t) { return screen[screens++&1]; }
    bool has_camera(ZipPlayer&) { return camera; }
    void camera_late_update(ZipPlayer& p) { cameras.push_back(p.player_id); }
    void draw(ZipEntity& e, int which, bool at) {
        draws.push_back(which*2+(at ? 1 : 0));
        draw_x.push_back(at ? e.drawn_x : e.x);
        draw_y.push_back(at ? e.drawn_y : e.y);
    }
};

ZipContext context();

/** One frame of the game: the update, then the late update. */
void frame(ZipEntity& e, Engine& g);

ZipContext context() {
    ZipContext c;
    c.draw_group = 2;
    c.ani_frames = 9;
    c.sfx_jump = 5;
    c.sfx_grab = 6;
    return c;
}

void frame(ZipEntity& e, Engine& g) {
    update(e, context(), g);
    late_update(e, g);
}

ZipEntity rope(Engine& g) {
    ZipEntity e;
    e.x = 1000<<16;
    e.y = 500<<16;
    e.limit = 10;
    create(e, context(), g);
    update(e, context(), g);   // State_Init
    return e;
}

ZipPlayer flyer() {
    ZipPlayer p;
    p.x = 990<<16;
    p.y = 560<<16;
    p.vel_x = 0x30000;
    p.vel_y = 0x20000;
    p.ground_vel = 0x30000;
    p.draw_group = 4;
    p.state.callback = kPlayerAir;
    p.player_id = 1;
    return p;
}

void test_create() {
    Engine g;
    ZipEntity e;
    e.x = 7, e.y = 9, e.phase = 3, e.slide_timer = 4, e.debris_slot = 5;
    create(e, context(), g);
    assert(e.visible==1&&e.draw_group==2&&e.active==4&&e.update_range_x==0x800000&&e.update_range_y==0x800000);
    assert(e.segments==3&&e.start_x==7&&e.start_y==9&&e.phase==0&&e.slide_timer==0&&e.debris_slot==0);
    assert(e.state.callback==kStateInit);
    ZipEntity ed;
    ZipContext c = context();
    c.in_editor = true;
    create(ed, c, g);
    assert(ed.state.callback==0&&ed.segments==0&&ed.visible==1&&g.rope_anims.back()==EDITOR*16);
    update(e, context(), g);
    assert((g.rope_anims==std::vector<int>{EDITOR*16, 0, 17, 34})&&e.state.callback==kStateIdle);
}

void test_sway_and_end() {
    Engine g;
    ZipEntity e = rope(g);
    update(e, context(), g);
    assert(e.active==2&&e.phase==4&&e.swing==sin_t(4)*3&&e.step==(sin_t(4)*3)>>3);
    // Straight down: three segments and the handle, 16 px each.
    ZipEntity s;
    s.x = 0, s.y = 0, s.segments = 3, s.angle = 77, s.drawn_x = 5, s.drawn_y = 6;
    compute_end(s, g);
    assert(s.end_x==0&&s.end_y==64<<16&&s.angle==77&&s.drawn_x==5&&s.drawn_y==6&&s.draw_fx==0);
    // A quarter turn (angle 128) points left.
    s.swing = 128<<6;
    compute_end(s, g);
    assert(s.end_x==-(64<<16)&&s.end_y==0);
    // With no segments only the handle, along the kept angle.
    s.segments = 0, s.angle = 0;
    compute_end(s, g);
    assert(s.end_x==0&&s.end_y==16<<16);
}

void test_grab_slide_and_jump() {
    Engine g;
    ZipEntity e = rope(g);
    ZipPlayer p = flyer();
    g.players = {&p};
    p.on_ground = 1;
    update(e, context(), g);
    assert(e.state.callback==kStateIdle&&p.state.callback==kPlayerAir);   // on the ground: no grab
    p.on_ground = 0;
    update(e, context(), g);
    assert(p.state.callback==kPlayerCarried&&p.gravity.callback==kGravityNull&&p.next_air.callback==0);
    assert(p.vel_x==0&&p.vel_y==0&&p.ground_vel==0&&p.draw_group==2&&e.draw_groups[1]==4);
    assert(p.x==e.end_x&&p.y==e.end_y+(19<<16)&&g.player_anims.back()==0x21&&g.sounds.back()==6);
    assert(e.state.callback==kStateSlide&&e.held==2);
    // Sliding: 8 px right and 2 down a frame, the swing up to 0x800; the player kept for the late update.
    const std::int32_t x0 = e.x, y0 = e.y;
    update(e, context(), g);
    assert(e.x==x0+0x80000&&e.y==y0+0x20000&&e.slide_timer==1&&e.kept[1]==1);
    late_update(e, g);
    assert(e.kept[1]==0&&p.x==e.end_x&&g.cameras.size()==1&&(e.held&2));
    // Jumping off: in the air, its draw group back, half the rope's speed, the cooldown.
    p.jump_press = 1;
    update(e, context(), g);
    assert(p.state.callback==kPlayerAir&&p.next_ground.callback==kPlayerGround&&p.gravity.callback==kGravityTrue);
    assert(p.draw_group==4&&g.player_anims.back()==0xf&&p.anim_speed==0x20&&g.sounds.back()==5);
    assert(e.vel_x==e.end_x-e.drawn_x&&e.vel_y==e.end_y-e.drawn_y&&e.vel_x!=0);
    assert(p.vel_x==e.vel_x>>1&&p.vel_y==e.vel_y-0x38000&&p.on_ground==0&&p.field_2c4==1&&e.cooldown==30);
    assert(e.kept[1]==0);
    // The cooldown keeps it from grabbing again.
    p.jump_press = 0;
    update(e, context(), g);
    assert(p.state.callback==kPlayerAir&&e.cooldown==29);
    // Left and right steer the jump.
    ZipEntity f = rope(g);
    ZipPlayer q = flyer();
    g.players = {&q};
    update(f, context(), g);
    q.jump_press = 1, q.left = 1;
    update(f, context(), g);
    assert(q.vel_x==-0x20000);
    ZipEntity h = rope(g);
    ZipPlayer r = flyer();
    g.players = {&r};
    update(h, context(), g);
    r.jump_press = 1, r.right = 1;
    update(h, context(), g);
    assert(r.vel_x==0x20000);
    // A held player that no longer touches is let go of.
    ZipEntity k = rope(g);
    ZipPlayer s = flyer();
    g.players = {&s};
    update(k, context(), g);
    g.touches = {0};
    g.touch_n = 0;
    update(k, context(), g);
    assert(k.kept[1]==0&&s.state.callback==kPlayerCarried);
    g.touches = {2};   // only 1 counts as touching
    g.touch_n = 0;
    update(k, context(), g);
    assert(k.kept[1]==0);
    // Without the player's own hitbox the default one.
    ZipEntity m = rope(g);
    ZipPlayer t = flyer();
    g.players = {&t};
    g.hitbox_found = false;
    update(m, context(), g);
    assert(t.y==m.end_y+(10<<16));
    g.hitbox_found = true;
    // A long slide: the swing stops at 0x800.
    ZipEntity l = rope(g);
    l.limit = 100;
    ZipPlayer v = flyer();
    g.players = {&v};
    for (int i = 0; i<70; ++i) frame(l, g);
    assert(l.state.callback==kStateSlide&&l.swing==0x800&&l.step==0x100);
    // Not touching: no grab.
    ZipEntity n = rope(g);
    ZipPlayer u = flyer();
    g.players = {&u};
    g.boxes = {0};
    g.box_n = 0;
    update(n, context(), g);
    assert(u.state.callback==kPlayerAir&&n.state.callback==kStateIdle);
}

void test_spin_let_go_rest() {
    Engine g;
    ZipEntity e = rope(g);
    ZipPlayer p = flyer();
    g.players = {&p};
    frame(e, g);
    for (int i = 0; i<9; ++i) frame(e, g);
    assert(e.slide_timer==9&&e.state.callback==kStateSlide&&e.swing==0x20*9+sin_t(4)*3);
    frame(e, g);
    assert(e.slide_timer==10&&e.state.callback==kStateSpin);
    // Spinning: the swing turns down by 0x1c6, the player round the end, no handle drawn.
    const std::int32_t swing = e.swing, step = e.step;
    frame(e, g);
    assert(e.swing==((swing-0x1c6)&0x7fff)&&e.step==(step-16>0 ? step-16 : 0));
    assert(p.rotation==e.swing>>6&&g.player_anims.back()==0x3e&&e.held==2);
    assert(g.touch_boxes.back().left==-32&&g.touch_boxes.back().bottom==32);
    assert(p.x==(-19*128)*sin_t(e.swing>>6)+e.end_x&&p.y==e.end_y-(-19*128)*sin_t((e.swing>>6)+128));
    g.draws.clear();
    draw(e, g);
    assert((g.draws==std::vector<int>{0, 1, 1, 1, 4}));
    for (int i = 0; i<20; ++i) frame(e, g);
    assert(e.state.callback==kStateSpin&&e.step==0);
    // A step never goes below 0.
    e.step = 5;
    frame(e, g);
    assert(e.step==0);
    // Jumping off; the rope lets go and turns on to rest.
    p.jump_press = 1;
    frame(e, g);
    assert(p.state.callback==kPlayerAir&&e.held==0);
    p.on_ground = 1;
    frame(e, g);
    assert(e.state.callback==kStateLetGo);
    {
        // The let-go ends when the swing is below 0x400.
        ZipEntity t;
        t.state.callback = kStateLetGo;
        t.swing = 0x400+0x1c6;
        Engine h;
        update(t, context(), h);
        assert(t.state.callback==kStateLetGo&&t.swing==0x400);
        t.swing = 0x3ff+0x1c6;
        update(t, context(), h);
        assert(t.state.callback==kStateRest);
    }
    int n = 0;
    while (e.state.callback==kStateLetGo&&n<200) frame(e, g), ++n;
    assert(e.state.callback==kStateRest&&e.swing==0&&e.phase==0&&e.rest_amp==0x10);
    // Resting: it swings out and dies down to an amplitude of 3.
    frame(e, g);
    assert(e.phase==0x1fc&&e.swing==0x10*sin_t(0x1fc)&&e.step==e.swing>>3);
    for (int i = 0; i<2000; ++i) frame(e, g);
    assert(e.rest_amp==3&&e.state.callback==kStateRest);
    // A rest grabs without sliding.
    ZipPlayer q = flyer();
    q.player_id = 0;
    g.players = {&q};
    frame(e, g);
    assert(q.state.callback==kPlayerCarried&&e.state.callback==kStateRest);
}

void test_burning_rope() {
    Engine g;
    ZipEntity e = rope(g);
    e.catch_fire = 1;
    e.limit = 3;
    ZipPlayer p = flyer(), other = flyer();
    other.player_id = 2;
    g.players = {&p, &other};
    g.boxes = {1, 0, 0, 0, 0, 0, 0, 0};
    frame(e, g);
    assert(p.state.callback==kPlayerCarried&&other.state.callback==kPlayerAir);
    frame(e, g);
    frame(e, g);
    const std::int32_t px = p.x, py = p.y, ox = other.x;
    frame(e, g);
    assert(e.state.callback==kStateFalling&&e.vel_x==0x80000&&e.vel_y==0x20000);
    assert(p.state.callback==kPlayerAir&&p.ground_vel==0x40000&&p.x==px+0x80000&&p.y==py+0x20000);
    assert(p.vel_x==0x40000&&p.vel_y==0x10000&&other.x==ox);
    assert(e.debris_slot==0x123&&g.debris_x==e.x&&g.debris_y==e.y);
    const std::int32_t x = e.x, y = e.y;
    frame(e, g);
    assert(e.x==x+0x80000&&e.y==y+0x20000&&e.vel_y==0x23800&&g.debris_x==e.x&&g.debris_y==e.y-0x40000);
    // Only catchFire 1 burns.
    ZipEntity b = rope(g);
    b.catch_fire = 2;
    b.limit = 2;
    ZipPlayer w = flyer();
    g.players = {&w};
    g.boxes.clear();
    frame(b, g);
    frame(b, g);
    frame(b, g);
    assert(b.state.callback==kStateSpin);
    g.players = {};
    // Off screen with its start: the Debris goes, back to the start, created again.
    g.screen[0] = g.screen[1] = false;
    update(e, context(), g);
    assert((g.resets==std::vector<int>{0x123})&&e.x==e.start_x&&e.y==e.start_y&&e.state.callback==kStateInit);
    assert(e.debris_slot==0&&e.slide_timer==0);
    // Only on screen at its start: kept.
    g.screen[0] = false, g.screen[1] = true;
    g.screens = 0;
    e.x = 5;
    update(e, context(), g);
    assert(e.x==5);
    // Off screen without a Debris: none reset.
    g.screen[1] = false;
    g.screens = 0;
    update(e, context(), g);
    assert(g.resets.size()==1);
    // Another callback runs through the engine; none does nothing.
    e.state.callback = 0x1234;
    g.screen[0] = true;
    update(e, context(), g);
    assert((g.others==std::vector<std::uint64_t>{0x1234}));
    e.state.callback = 0;
    update(e, context(), g);
    assert(g.others.size()==1);
}

void test_late_update_and_draw() {
    Engine g;
    ZipEntity e;
    e.x = 0, e.y = 0, e.segments = 3, e.swing = 0, e.step = 0, e.angle = 9;
    ZipPlayer p = flyer(), q = flyer();
    p.player_id = 0, q.player_id = 3;
    g.players = {&p, &q};
    e.kept[0] = 1;
    g.camera = false;
    late_update(e, g);
    assert(p.x==0&&p.y==(64<<16)+(19<<16)&&e.held==1&&e.kept[0]==0&&g.cameras.empty()&&e.angle==9);
    assert(q.x==990<<16);
    // With no segments only the handle, along the angle a step on.
    ZipEntity z;
    z.segments = 0, z.angle = 0, z.step = 128;
    z.kept[0] = 1;
    late_update(z, g);
    assert(p.x==-(16<<16)&&z.angle==0);
    // Draw: the first segment at the rope, three more 16 px on each, the handle at the end, the anchor.
    g.draws.clear();
    draw(e, g);
    assert((g.draws==std::vector<int>{0, 1, 1, 1, 3, 4}));
    assert(g.draw_y[1]==16<<16&&g.draw_y[3]==48<<16&&g.draw_y[4]==64<<16&&e.draw_fx==0);
    assert(e.drawn_y==64<<16&&e.segment_frame==0&&e.rotation==0);
    // The segments' frames and rotations follow the swing.
    e.swing = (5<<10)|(7<<6);
    e.step = 1<<10;
    draw(e, g);
    assert(e.segment_frame==8&&e.rotation==7);
}

}  // namespace

int main() {
    test_create();
    test_sway_and_end();
    test_grab_slide_and_jump();
    test_spin_let_go_rest();
    test_burning_rope();
    test_late_update_and_draw();
    std::cout << "zip rope: ok\n";
    return 0;
}
