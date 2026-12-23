// Synthetic checks of saruder.hpp: a Monkey Dude climbs its trunk (hands, then body, a pause and back), swings its
// arm's four segments, throws one coconut at a player ahead and below, breaks when touched (its body's Debris gone
// with it), is made again at its start off screen, and draws its arm; its coconut flies, falls, hurts a player and
// vanishes off screen; the Debris follows it.
#include "saruder.hpp"

#include <cassert>
#include <cmath>
#include <iostream>
#include <vector>

using namespace s3k_saruder;

namespace {

struct Pl {
    int id = 0;
};
struct Pos {
    std::int32_t x, y;
};

struct Engine {
    std::vector<Pl> players;
    std::vector<SaruderEntity> coconuts;
    std::vector<SaruderDebris> debris;
    std::vector<int> resets_of;
    std::vector<std::pair<int, bool>> draws;
    int screen = 1, start_screen = 0, touch = 0, ptouch = 0, broke = 0, hurts = 0, sfx = 0, resets = 0, rnd = 0;
    Pos nearest{0, 0};
    bool clear_on_break = true;
    SaruderStatic s;
    SaruderContext c;
    Engine() {
        coconuts.reserve(16);
        debris.reserve(16);
        s.class_id = 9;
    }

    void set_animation(SaruderEntity&, Animator, std::uint16_t, std::uint16_t, bool, std::int32_t) {}
    void set_debris_animation(SaruderDebris&, std::uint16_t, std::uint16_t) {}
    void process_animation(SaruderEntity&) {}
    template <class F> void for_each_player(F f) {
        for (auto& p : players) f(p);
    }
    int badnik_touch(Pl&, SaruderEntity&, const Hitbox&) { return touch; }
    int badnik_break(Pl&, SaruderEntity& e, std::int32_t destroy) {
        assert(destroy==1);
        ++broke;
        if (clear_on_break) e = SaruderEntity{};   // the destroy leaves a blank entity
        return 1;
    }
    int player_touch(Pl&, SaruderEntity&, const Hitbox&) { return ptouch; }
    void projectile_hurt(Pl&, SaruderEntity&) { ++hurts; }
    void reset_slot(std::int32_t slot) { resets_of.push_back(slot); }
    void reset(SaruderEntity&) { ++resets; }
    Pos nearest_player(const SaruderEntity&) { return nearest; }
    int rand(int lo, int hi) { return lo+rnd%(hi-lo+1); }
    static std::int32_t trig(double v) { return static_cast<std::int32_t>(std::lround(v*256)); }
    int sin256(int a) { return trig(std::sin((a & 0xff)*2*M_PI/256)); }
    int cos256(int a) { return trig(std::cos((a & 0xff)*2*M_PI/256)); }
    int on_screen(const SaruderEntity&) { return screen; }
    int pos_on_screen(const SaruderEntity&) { return start_screen; }
    SaruderEntity& create_coconut(std::uint16_t cls, std::int32_t x, std::int32_t y) {
        assert(cls==9);
        coconuts.emplace_back();
        SaruderEntity& n = coconuts.back();
        n.x = x;
        n.y = y;
        n.class_id = 9;
        create(n, true, s, c, *this);
        return n;
    }
    SaruderDebris& create_debris(std::uint16_t cls, std::int32_t x, std::int32_t y) {
        assert(cls==c.debris_class);
        debris.emplace_back();
        debris.back().x = x;
        debris.back().y = y;
        return debris.back();
    }
    std::int32_t slot_of(const SaruderEntity&) { return 0x40; }
    std::int32_t slot_of_debris(const SaruderDebris&) { return 0x41; }
    void play_sfx(std::uint16_t) { ++sfx; }
    void draw(Animator a, bool has, std::int32_t, std::int32_t) { draws.push_back({a, has}); }
    void run_state(SaruderEntity&, std::uint64_t) {}
};

SaruderEntity monkey(Engine& g) {
    g.c.zone_25e = 3;
    g.c.zone_25f = 5;
    g.c.debris_class = 7;
    SaruderEntity e;
    e.x = 0x1000000;
    e.y = 0x800000;
    e.class_id = 9;
    create(e, false, g.s, g.c, g);
    e.on_screen = 1;
    return e;
}

void climbs() {
    Engine g;
    g.nearest = {0x2000000, 0x800000};   // behind it: no throw
    SaruderEntity e = monkey(g);
    assert(e.state.callback==kStateInit&&e.active==4&&e.draw_group==3&&e.nummoves==3&&e.start_x==0x1000000);
    update(e, g.s, g.c, g);
    // Init: State_Wait ran at once (timer 1 -> 0) and moved on
    assert(e.state.callback==kStateClimbHands&&e.timer==8&&e.active==2&&e.vel_y==0x10000&&e.hands_y==0x800000);
    assert(g.debris.size()==1&&g.debris[0].permanent==1&&g.debris[0].draw_group==5&&g.debris[0].link==0x40);
    assert(g.debris[0].state.callback==kStateDebrisFollow&&e.link==0x41);
    for (int i = 0; i<4; ++i) assert(e.arm_state[i].callback==kArmSwing&&e.delay[i]==8*i&&e.angle[i]==0);
    for (int i = 0; i<8; ++i) update(e, g.s, g.c, g);
    assert(e.state.callback==kStateClimbBody&&e.hands_y==0x880000&&e.y==0x800000);
    for (int i = 0; i<8; ++i) update(e, g.s, g.c, g);
    // its one move done: the other way, a 60 frames' pause and the moves again
    assert(e.state.callback==kStateWait&&e.y==0x880000&&e.vel_y==-0x10000&&e.timer==0x3c&&e.moves==3);
    for (int i = 0; i<60; ++i) update(e, g.s, g.c, g);
    assert(e.state.callback==kStateClimbHands);
    for (int i = 0; i<16*3; ++i) update(e, g.s, g.c, g);
    assert(e.state.callback==kStateWait&&e.y==0x880000-0x180000&&e.vel_y==0x10000);
    // the Debris follows it
    SaruderDebris& d = g.debris[0];
    e.direction = 1;
    debris_follow(d, e);
    assert(d.x==e.x&&d.y==e.hands_y&&d.direction==1);
}

void swings() {
    Engine g;
    g.nearest = {0x2000000, 0x800000};
    SaruderEntity e = monkey(g);
    update(e, g.s, g.c, g);
    // each segment straight out to 0x80 at 4 a frame after its wait (0, 8, 16, 24); then done
    for (int i = 0; i<32; ++i) update(e, g.s, g.c, g);
    assert(e.angle[0]==0x80&&e.done==0&&e.angle[1]==0x60&&e.angle[3]==0x20);
    update(e, g.s, g.c, g);
    assert(e.done==1);
    for (int i = 0; i<24; ++i) update(e, g.s, g.c, g);
    assert(e.done==0xf);
    g.rnd = 0x30;
    update(e, g.s, g.c, g);
    // all four done: each to the second state and its next swing; the first's target 0x80 - 0x30
    for (int i = 0; i<4; ++i) assert(e.arm_state[i].callback==kArmFollow&&e.arm_dir[i]==1);
    assert(e.target==0x50&&e.done==0&&e.speed==4);
    assert(e.delay[0]==0&&e.delay[1]==4-1&&e.delay[2]==8-1&&e.delay[3]==12-1);
    for (int i = 0; i<200; ++i) update(e, g.s, g.c, g);
    for (int i = 0; i<4; ++i) assert(e.angle[i]>=0x20&&e.angle[i]<=0x84);
}

void throws() {
    Engine g;
    g.players.resize(1);
    SaruderEntity e = monkey(g);
    g.nearest = {e.x-0x400000, e.y+0x600000};   // ahead (it faces left) and below
    update(e, g.s, g.c, g);
    assert(e.throw_state==1&&e.target==0);
    int frames = 0;
    while (g.coconuts.empty()&&frames<1000) {
        update(e, g.s, g.c, g);
        ++frames;
    }
    assert(!g.coconuts.empty()&&e.throw_state==4&&g.sfx==1&&e.angle[3]<=0xa4);
    SaruderEntity& n = g.coconuts[0];
    assert(n.state.callback==kStateCoconut&&n.vel_x==-0x20000&&n.vel_y==-0x40000&&n.direction==0);
    // only one coconut
    for (int i = 0; i<300; ++i) update(e, g.s, g.c, g);
    assert(g.coconuts.size()==1&&e.throw_state==4);
    // its flight: moves, falls by 0x3800, hurts a player it touches
    const std::int32_t x0 = n.x, y0 = n.y;
    g.ptouch = 1;
    update(n, g.s, g.c, g);
    assert(n.x==x0-0x20000&&n.y==y0-0x40000&&n.vel_y==-0x40000+0x3800&&g.hurts==1);
    g.screen = 0;
    update(n, g.s, g.c, g);
    assert(g.resets==1);
    // a player behind it or too far below starts no throw
    Engine h;
    SaruderEntity f = monkey(h);
    h.nearest = {f.x+0x10000, f.y};
    update(f, h.s, h.c, h);
    assert(f.throw_state==0);
    h.nearest = {f.x-0x10000, f.y+0x800001};
    update(f, h.s, h.c, h);
    assert(f.throw_state==0);
    h.nearest = {f.x-0x10000, f.y-0x200000};
    update(f, h.s, h.c, h);
    assert(f.throw_state==0);
    f.on_screen = 0;
    h.nearest = {f.x-0x10000, f.y};
    update(f, h.s, h.c, h);
    assert(f.throw_state==0);
}

void breaks_and_returns() {
    Engine g;
    g.players.resize(2);
    g.nearest = {0x2000000, 0x800000};
    SaruderEntity e = monkey(g);
    update(e, g.s, g.c, g);
    g.touch = 1;
    update(e, g.s, g.c, g);
    // the destroy left a blank entity: no link to clear, nothing more done (the second player is still checked)
    assert(g.broke==2&&g.resets_of.empty()&&e.class_id==0&&e.state.callback==0);
    // with its link still there, its Debris goes
    Engine k;
    k.players.resize(1);
    k.nearest = {0x2000000, 0x800000};
    k.clear_on_break = false;
    SaruderEntity f = monkey(k);
    update(f, k.s, k.c, k);
    k.touch = 1;
    update(f, k.s, k.c, k);
    assert(k.resets_of.size()==1&&k.resets_of[0]==0x41);
    // off screen with its start too: its Debris gone, back to its start and made again
    Engine m;
    m.nearest = {0x2000000, 0x800000};
    SaruderEntity n = monkey(m);
    n.direction = 1;
    n.start_dir = 0;
    update(n, m.s, m.c, m);
    for (int i = 0; i<10; ++i) update(n, m.s, m.c, m);
    m.screen = 0;
    update(n, m.s, m.c, m);
    assert(m.resets_of.size()==1&&n.x==0x1000000&&n.y==0x800000&&n.direction==0&&n.state.callback==kStateInit);
    m.start_screen = 1;
    update(n, m.s, m.c, m);
    assert(m.resets_of.size()==1);
}

void draws() {
    Engine g;
    g.nearest = {0x2000000, 0x800000};
    SaruderEntity e = monkey(g);
    update(e, g.s, g.c, g);
    draw(e, g);
    assert(g.draws.size()==7&&e.arm==4);
    assert(g.draws[0].first==kStaticArm&&g.draws[4].first==kStaticCoconut&&g.draws[5].first==kBody&&!g.draws[5].second);
    assert(g.draws[6].first==kStaticHands);
    e.throw_state = 4;
    g.draws.clear();
    draw(e, g);
    assert(g.draws[4].first==kHand);
    SaruderEntity n;
    create(n, true, g.s, g.c, g);
    g.draws.clear();
    draw(n, g);
    assert(g.draws.size()==1&&g.draws[0].first==kBody);
    SaruderStatic s;
    static_init(s);
    assert(s.frames==0xffff&&s.sfx_drop==0xffff);
}

}  // namespace

int main() {
    climbs();
    swings();
    throws();
    breaks_and_returns();
    draws();
    std::cout << "saruder: ok\n";
    return 0;
}
