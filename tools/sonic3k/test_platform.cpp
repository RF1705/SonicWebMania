// Synthetic checks of platform.hpp: a linear platform (type 2) is set up by Create and floats along its sine; a player
// landing on it stands on it, the platform sinks under the weight (tension) and carries the player by its move; a
// player not landing keeps its speed; a falling platform's timer starts; a fixed platform stays; Draw draws the
// platform (and a chain for a swing); StaticUpdate clears the stood positions.
#include "platform.hpp"

#include <cassert>
#include <cmath>
#include <iostream>
#include <vector>

using namespace s3k_platform;

namespace {

struct Pl {
    int slot = 0;
    PlatformPlayer f;
    bool lands = false;
};

struct Engine {
    std::vector<Pl> players;
    PlatformStatic s;
    PlatformContext c;
    Hitbox hb{-32, -12, 32, 4};
    int draws = 0, processed = 0;
    std::vector<std::pair<std::int32_t, std::int32_t>> moves;

    void set_animation(PlatformEntity& e, std::uint16_t, std::uint16_t, bool, std::int32_t frame) {
        e.anim_frame = frame;
        e.anim_count = 4;
    }
    int frame_char(PlatformEntity&) { return '1'; }
    const Hitbox* animation_hitbox(PlatformEntity&, int) { return &hb; }
    bool get_hitbox(PlatformEntity&, int, Hitbox& out) {
        out = hb;
        return true;
    }
    static std::int32_t trig(double v, int one) { return static_cast<std::int32_t>(std::lround(v*one)); }
    int sin1024(int a) { return trig(std::sin((a & 0x3ff)*2*M_PI/1024), 1024); }
    int cos1024(int a) { return trig(std::cos((a & 0x3ff)*2*M_PI/1024), 1024); }
    int sin256(int a) { return trig(std::sin((a & 0xff)*2*M_PI/256), 256); }
    int slot_of(const PlatformEntity&) { return 10; }
    ChildEntity kid;
    ChildEntity& child(int) { return kid; }
    void child_done(ChildEntity&) {}
    void hold_item_box(ChildEntity&, PlatformEntity&) {}
    bool screen_wrap() { return false; }
    void draw_hook() {}
    bool sfx_playing(std::uint16_t) { return false; }
    void stop_sfx(std::uint16_t) {}
    void process_animation(PlatformEntity&) { ++processed; }
    void draw_sprite(PlatformEntity&, std::int32_t, std::int32_t) { ++draws; }
    void draw_rect(int, int, int, int, int, int, int, int) {}
    template <class F> void for_each_player(F f) {
        for (auto& p : players) f(p);
    }
    PlatformPlayer& fields(Pl& p) { return p.f; }
    std::uint32_t player_slot(Pl& p) { return static_cast<std::uint32_t>(p.slot); }
    int check_platform(Pl& p, PlatformEntity& e, const Hitbox* h) {
        assert(h==&hb);
        if (!p.lands) return 0;
        p.f.y = e.y+(h->top << 16)-(19 << 16);
        p.f.on_ground = 1;
        return 1;
    }
    void move_player(Pl& p, std::int32_t dx, std::int32_t dy) {
        moves.emplace_back(dx, dy);
        p.f.x += dx;
        p.f.y += dy;
    }
    void run_state(PlatformEntity& e, std::uint64_t cb) {
        if (cb==kStateFixed) state_fixed(e, *this);
        else if (cb==kStateLinear) state_linear(e, c, *this);
        else if (cb==kCollisionPlatform) collision_platform(e, s, c, *this);
    }
};

PlatformEntity make(Engine& g, std::int32_t type, std::int32_t ampx, std::int32_t ampy) {
    PlatformEntity e;
    e.class_id = 7;
    e.x = 6256 << 16;
    e.y = 778 << 16;
    e.type = type;
    e.amplitude_x = ampx;
    e.amplitude_y = ampy;
    e.speed = 1;
    e.has_tension = 1;
    create(e, g.s, g.c, g);
    return e;
}

void floats() {
    Engine g;
    g.s.class_id = 7;
    g.c.zone_25e = 2;
    PlatformEntity e = make(g, 2, 0, static_cast<std::int32_t>(0xffe00000u));
    assert(e.state.callback==kStateLinear && e.collide.callback==kCollisionPlatform);
    assert(e.amplitude_y==-0x800 && e.update_range_y==(32 << 16)+0x800000);
    assert(e.draw_group==2);   // the frame's character '1'
    assert(e.hitbox.top==-12 && e.hitbox.bottom==-4);
    std::int32_t lo = 0x7fffffff, hi = -0x7fffffff;
    for (int t = 0; t<1024; ++t) {
        g.c.zone_timer = t;
        update(e, g.s, g.c, g);
        lo = std::min(lo, e.draw_y);
        hi = std::max(hi, e.draw_y);
        assert(e.x==e.center_x && e.y==e.center_y);
    }
    assert(hi-lo==(64 << 16));   // 32 px either way
    assert(g.processed==0);
}

void carries() {
    Engine g;
    g.s.class_id = 7;
    PlatformEntity e = make(g, 2, 0, static_cast<std::int32_t>(0xffe00000u));
    g.players.push_back(Pl{});
    Pl& p = g.players[0];
    p.f.x = 6256 << 16;
    p.f.y = 700 << 16;
    p.f.vel_y = 0x40000;
    p.lands = true;
    g.c.zone_timer = 100;
    update(e, g.s, g.c, g);
    assert(e.stood==1 && e.stood_players==1 && g.moves.size()==1);
    // Stood: the tension sinks it 4 a frame up to 0x40.
    std::int32_t py = p.f.y, dy = e.draw_y;
    for (int t = 101; t<120; ++t) {
        g.c.zone_timer = t;
        g.s.stood_x[0] = g.s.stood_y[0] = 0;
        p.f.y = py;
        update(e, g.s, g.c, g);
        // The player moves with the platform's whole pixels.
        assert(g.moves.back().second==((e.draw_y & ~0xffff)-(dy & ~0xffff)));
        py = p.f.y;
        dy = e.draw_y;
    }
    assert(e.stood_angle==0x40);
    // Off it: the angle comes back.
    p.lands = false;
    p.f.vel_y = 0x12345;
    g.c.zone_timer = 200;
    update(e, g.s, g.c, g);   // still stood from the frame before
    assert(e.stood_players==0 && e.stood==0 && e.stood_angle==0x40);
    update(e, g.s, g.c, g);
    assert(e.stood_angle==0x3c);
    assert(p.f.vel_y==0x12345 || e.offset_y<0);
}

void falls_and_stays() {
    Engine g;
    PlatformEntity e = make(g, 1, 0, 0);
    assert(e.state.callback==kStateFall && e.amplitude_x==0x3800);
    g.players.push_back(Pl{});
    g.players[0].lands = true;
    g.players[0].f.on_ground = 1;
    collision_platform(e, g.s, g.c, g);
    assert(e.timer==30 && e.stood==1);
    PlatformEntity f = make(g, 0, 0, 0);
    assert(f.state.callback==kStateFixed && f.update_range_x==0x800000);
    const std::int32_t y = f.draw_y;
    update(f, g.s, g.c, g);
    assert(f.draw_y==y && f.vel_x==0 && f.vel_y==0);
}

void draws() {
    Engine g;
    g.s.frames = 3;
    PlatformEntity e = make(g, 2, 0, 0);
    draw(e, g.s, g.c, g);
    assert(g.draws==1);
    PlatformEntity w = make(g, 4, 0x10000, 0xd0000);   // a swing: 12 links, the anchor and the platform
    g.draws = 0;
    draw(w, g.s, g.c, g);
    assert(w.state.callback==kStateSwing && g.draws==14);
    g.s.stood_x[1] = 5;
    static_update(g.s, g.c, g);
    assert(g.s.stood_x[1]==0);
}

}  // namespace

int main() {
    floats();
    carries();
    falls_and_stays();
    draws();
    std::cout << "platform: ok\n";
}
