// Synthetic checks of aiz_fire.hpp: the fire entity waits for player 1 at the act's right end (a bounds marker
// with parameter 1 sets the camera's bound), holds the players there and fades the music; the leader looks up
// short of the last half screen and walks left in it; after 60 frames with everyone settled (or 210 over all) the
// act's entities are stored 12032 px to the left and Act 2 is loaded with the time and the checkpoint kept.
#include "aiz_fire.hpp"

#include <algorithm>
#include <cassert>
#include <cstring>
#include <iostream>
#include <string>
#include <vector>

using namespace s3k_aiz_fire;

namespace {
struct Engine {
    std::vector<FirePlayer> players;
    std::vector<FireMarker> markers;
    std::vector<std::string> calls;
    FirePlayer blank;
    int list_pos = 0;
    FirePlayer* entity(int slot) { return slot<int(players.size()) ? &players[slot] : &blank; }
    template <class F> void for_each_marker(F f) { for (auto& m : markers) f(m); }
    template <class F> void for_each_player(F f) { for (auto& p : players) f(p); }
    void set_animation(std::uint16_t, std::uint16_t, bool, std::int32_t) { calls.push_back("anim"); }
    void music_fade_out(float s) { assert(s==kFadeSpeed); calls.push_back("fade"); }
    void music_stop() { calls.push_back("stop"); }
    void park(FirePlayer& p, bool save) {
        p.input_up = p.input_left = 0;
        if (save) p.input_state = kInputParked;
        calls.push_back(save ? "park" : "park0");
    }
    void arrive(FirePlayer&, FirePlayer&) { calls.push_back("arrive"); }
    void store_entities(std::int32_t x, std::int32_t y) {
        assert(x==12032*65536&&y==128*65536);
        calls.push_back("store");
    }
    void destroy(FireEntity&) { calls.push_back("destroy"); }
    void api_628(int) { calls.push_back("628"); }
    void set_scene(const char* c, const char* n) {
        assert(!std::strcmp(c, "Regular Stages")&&!std::strcmp(n, "Angel Island Zone 1"));
        calls.push_back("scene");
    }
    void next_scene() { ++list_pos; }
    void load_scene() { calls.push_back("load"); }
};

struct World {
    FireStatic st;
    FireZone zone;
    FireScreen screen{12000, 700, 424, 240, 212};
    FireGlobals globals;
    FireStarPost starpost;
    FireContext c;
    World() {
        zone.player_r = 12544<<16;
        zone.camera_b = 1000;
        starpost.id = 7;
        starpost.pos_x = 5264<<16;
        c.st = &st;
        c.zone = &zone;
        c.screen = &screen;
        c.globals = &globals;
        c.starpost = &starpost;
        c.player_class = 7;
        c.minutes = 2;
        c.seconds = 31;
        c.centi = 50;
    }
};

FirePlayer sonic(std::int32_t x) {
    FirePlayer p;
    p.class_id = 7;
    p.x = x;
    p.on_ground = 1;
    p.input_state = 0x1e42a0;
    p.gravity = 0x1e31d0;
    return p;
}
}  // namespace

int main() {
    {   // create and the first state
        World w;
        Engine g;
        FireEntity e;
        create(e, w.c, g);
        assert(e.active==4&&e.visible==1&&e.draw_group==1&&e.range_x==0x800000&&e.state.callback==kStateInit);
        state_init(e, w.c, g);
        assert(e.state.callback==kStateEnterArena&&g.calls.size()==1);
    }
    {   // the arena: the marker moves the camera's bound; player 1 past the bound less half a screen starts the end
        World w;
        Engine g;
        FireEntity e;
        e.state.callback = kStateEnterArena;
        FireMarker m;
        m.parameter = 1;
        m.x = 12300<<16;
        m.width = 160<<16;
        g.markers.push_back(m);
        g.players.push_back(sonic((12544-212-1)<<16));
        state_enter_arena(e, w.c, g);
        assert(e.state.callback==kStateEnterArena&&w.zone.camera_r==12460);   // exactly at the bound: not yet
        g.players[0].x += 1;
        state_enter_arena(e, w.c, g);
        assert(e.state.callback==kStateNextStage&&w.zone.right_on[0]==1&&w.zone.right_on[1]==1);
        assert(g.calls.back()=="fade");
        g.markers[0].parameter = 0;   // no marker of the end: nothing happens
        e.state.callback = kStateEnterArena;
        state_enter_arena(e, w.c, g);
        assert(e.state.callback==kStateEnterArena);
    }
    {   // the end: the leader stops and looks up (here he already does), the time and checkpoint are kept
        World w;
        Engine g;
        FireEntity e;
        e.state.callback = kStateNextStage;
        g.players.push_back(sonic(12100<<16));
        g.players[0].anim = kAnimLookUp;
        for (int k = 0; k<59; ++k) state_next_stage(e, w.c, g);
        assert(g.players[0].input_up==1&&g.players[0].input_state==kInputParked&&w.zone.camera_t==1000-240);
        assert(std::count(g.calls.begin(), g.calls.end(), "load")==0);
        state_next_stage(e, w.c, g);
        assert(g.calls.back()=="load"&&g.list_pos==1&&w.globals.special==2&&w.globals.aiz_flag==1);
        assert(w.globals.starpost_id==7&&w.globals.starpost_x==(5264<<16)&&w.globals.minutes==2&&w.globals.seconds==31);
        assert(w.globals.centi==50&&w.globals.field_b2cb0==1);
    }
    {   // in the last half screen the leader walks left; the act waits (every 10 frames) up to 210 frames in all
        World w;
        Engine g;
        FireEntity e;
        g.players.push_back(sonic(12500<<16));
        for (int k = 0; k<60; ++k) state_next_stage(e, w.c, g);
        assert(g.players[0].input_left==1&&e.timer==0x32&&g.list_pos==0);
        while (g.list_pos==0) state_next_stage(e, w.c, g);
        assert(w.st.timer==0xd2);
    }
    std::cout << "aiz fire: ok\n";
    return 0;
}
