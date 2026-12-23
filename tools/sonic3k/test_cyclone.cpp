// Synthetic checks of cyclone.hpp: a Rhinobot on a flat floor patrols (speeds up, skids with a huff of dust,
// turns), huffs and charges at a player in front of it, turns back at an edge, falls off a ledge and lands, is
// broken by a touching player, and starts again where it was placed once both are off screen.
#include "cyclone.hpp"

#include <cassert>
#include <iostream>
#include <vector>

using namespace s3k_cyclone;

namespace {

struct Pl {
    std::int32_t x = 0, y = 0;
    int id = 0;
};
struct Pos {
    std::int32_t x, y;
};

struct Engine {
    std::vector<Pl> players;
    std::int32_t floor_y = 0x1000000;      // the floor's height (the Cyclone's y when gripping)
    std::int32_t edge_left = -0x7fffffff, edge_right = 0x7fffffff; // the floor's ends
    bool screen = true, start_screen = true;
    int touch = 0, breaks = 0, sfx = 0, resets = 0, last_anim[2] = { -1, -1 };

    void set_animation(CycloneEntity&, std::uint16_t, int which, std::uint16_t anim, bool, std::int32_t) { last_anim[which] = anim; }
    void process_animation(CycloneEntity&, int) {}
    bool floor_at(std::int32_t x) const { return x>=edge_left&&x<=edge_right; }
    int tile_grip(CycloneEntity& e, std::uint8_t, std::uint8_t, std::uint8_t, std::int32_t xo, std::int32_t yo, std::int32_t) {
        if (!floor_at(e.x+xo)) return 0;
        if (e.y+yo<floor_y+0xf0000-0x80000) return 0; // within 8 px
        e.y = floor_y;
        return 1;
    }
    int tile_collision(CycloneEntity&, std::uint8_t, std::uint8_t, std::uint8_t, std::int32_t, std::int32_t, bool) { return 0; }
    std::uint16_t get_tile(std::uint16_t, std::int32_t, std::int32_t) { return 0xffff; }
    std::uint8_t tile_angle(std::uint16_t, std::uint8_t, std::uint8_t) { return 0; }
    template <class F> void for_each_player(F f) {
        for (auto& p : players) f(p);
    }
    Pos player_position(std::uint16_t) { return players.empty() ? Pos{0, 0} : Pos{players[0].x, players[0].y}; }
    int badnik_touch(Pl&, CycloneEntity&, const Hitbox&) { return touch; }
    void badnik_break(Pl&, CycloneEntity&, std::int32_t destroy) { breaks += destroy; }
    bool on_screen(const CycloneEntity&) { return screen; }
    bool pos_on_screen(std::int32_t, std::int32_t, std::int32_t, std::int32_t) { return start_screen; }
    void play_sfx(std::uint16_t) { ++sfx; }
    void reset(CycloneEntity&) { ++resets; }
    void draw_sprite(const CycloneEntity&, int, bool, std::int32_t, std::int32_t) {}
    void run_state(std::uint64_t) {}
};

struct Setup {
    CycloneEntity e;
    CycloneStatic s;
    CycloneContext c;
    Engine engine;
    explicit Setup(std::uint8_t dir) {
        e.x = 0x4000000;
        e.y = engine.floor_y;
        e.direction = dir;
        create(e, s, c, engine);
        e.on_screen = 1;
    }
    void step(int n = 1) {
        for (int i = 0; i<n; ++i) update(e, s, c, engine);
    }
};

void patrols() {
    Setup t(1); // to the right
    assert(t.e.state.callback==kStateInit&&t.e.active==4&&t.engine.last_anim[kDust]==2);
    t.step();
    assert(t.e.state.callback==kStateMove&&t.e.active==2&&t.e.vel_x==0x1000);
    // speeds up to 3 px a frame, then skids (animation 1, faces back) and slows down
    int frames = 1;
    while (t.e.facing==1) { t.step(); ++frames; }
    assert(frames==0x30&&t.e.vel_x==0x30000&&t.engine.last_anim[kBody]==1&&t.e.accel==-0x1000);
    int sfx = t.engine.sfx;
    while (t.e.vel_x>=0x28000) t.step();
    assert(t.e.dust==1&&t.engine.sfx==sfx+1);
    // the turn at a standstill: moves left, no dust, animation 0
    while (t.e.moving==1) t.step();
    assert(t.e.vel_x==0&&t.e.direction==0&&t.e.dust==0&&t.engine.last_anim[kBody]==0);
    t.step(5);
    assert(t.e.vel_x==-0x5000);
}

void charges() {
    Setup t(1);
    t.engine.players.push_back(Pl{0x4000000+0x500000, t.engine.floor_y, 0});
    t.step();
    assert(t.e.state.callback==kStateHuff&&t.e.vel_x==0&&t.e.timer==0x20&&t.e.dust==1&&t.engine.sfx==1);
    t.step(0x1f);
    assert(t.e.state.callback==kStateHuff);
    t.step();
    assert(t.e.state.callback==kStateCharge&&t.e.vel_x==0x40000&&t.e.dust==0);
    t.step(3);
    assert(t.e.x==0x4000000+3*0x40000);
    // a player behind it, or too far above, is not charged at
    Setup u(1);
    u.engine.players.push_back(Pl{0x4000000-0x100000, u.engine.floor_y, 0});
    u.engine.players.push_back(Pl{0x4000000+0x100000, u.engine.floor_y-0x210000, 1});
    u.step(2);
    assert(u.e.state.callback==kStateMove&&u.e.vel_x==0x2000);
}

void edge_turns_back() {
    Setup t(0); // to the left
    t.engine.edge_left = 0x4000000-0x80000;
    t.step(3);
    // 4 px ahead goes past the edge (x - 8 px) after a few frames: the Cyclone turns at once
    int frames = 0;
    while (t.e.moving==0&&frames<100) { t.step(); ++frames; }
    assert(frames<100&&t.e.vel_x==0&&t.e.facing==1&&t.e.direction==1&&t.e.state.callback==kStateMove);
}

void falls_and_lands() {
    Setup t(1);
    t.step();
    t.engine.edge_right = 0; // the floor gone under it
    t.step();
    assert(t.e.state.callback==kStateFall);
    t.engine.edge_right = 0x7fffffff;
    t.engine.floor_y += 0x200000; // 32 px lower
    const int sfx = t.engine.sfx;
    int frames = 0;
    while (t.e.state.callback==kStateFall&&frames<200) { t.step(); ++frames; }
    assert(frames<200&&t.e.vel_y==0&&t.e.y==t.engine.floor_y&&t.e.dust==1&&t.engine.sfx==sfx+1);
}

void broken_and_restarted() {
    Setup t(1);
    t.engine.players.push_back(Pl{0x5000000, t.engine.floor_y, 0});
    t.step();
    t.engine.touch = 1;
    t.step();
    assert(t.engine.breaks==1);
    t.engine.touch = 2; // only a touch (1) breaks it
    t.step();
    assert(t.engine.breaks==1);
    t.engine.touch = 0;
    t.step(20);
    t.engine.screen = false;
    t.engine.start_screen = false;
    t.step();
    assert(t.e.x==0x4000000&&t.e.state.callback==kStateInit&&t.e.direction==1);
    // the special mode's reset behind its line
    t.c.mode_3510 = 4;
    t.c.zone_190 = 0x4000001;
    t.step();
    assert(t.engine.resets==1);
}

}  // namespace

int main() {
    patrols();
    charges();
    edge_turns_back();
    falls_and_lands();
    broken_and_restarted();
    std::cout << "cyclone: ok\n";
    return 0;
}
