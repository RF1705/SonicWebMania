// Synthetic checks of fire_breath.hpp and player_boss_hit.hpp: the miniboss waits for player 1 right of it, comes
// down with the boss music, fires five flames, rises, crosses the arena and comes down again; six hits and it falls
// apart, the bombs fall and the act ends. The fly-over's hatches throw twelve bombs up which fall back and burst.
// A player touching a boss hits it when attacking (Knuckles gliding drops), else is hurt.
#include "fire_breath.hpp"
#include "player_boss_hit.hpp"

#include <cassert>
#include <cstring>
#include <deque>
#include <iostream>
#include <string>
#include <vector>

using namespace s3k_fire_breath;

namespace {
constexpr std::int32_t PX = 1<<16;

struct Engine {
    std::deque<FireBreath> crafts;
    std::deque<Piece> pieces;
    std::deque<Spawner> spawners;
    std::vector<Player> players = std::vector<Player>(2);
    std::vector<Marker> markers;
    std::vector<std::string> calls;
    std::vector<int> music_tracks, released, sounds, scores;
    std::vector<std::uint32_t> colours;
    std::vector<const void*> resets;
    int touching = -1;         // the player whose touches succeed (-1 none)
    bool badnik = false, boss = true, ground = true, visible = true;
    int hurts = 0, hits = 0, anim_calls = 0;
    std::int32_t last_anim = -1, last_frame = -1;
    std::vector<std::int32_t> local_frames;

    template <class T> void set_animation(T&, std::uint16_t frames, std::uint16_t anim, bool, std::int32_t frame) {
        assert(frames==0x33);
        ++anim_calls;
        last_anim = anim;
        last_frame = frame;
    }
    void process_animation(Piece& p) { ++p.frame; }
    void draw_body(FireBreath&) { calls.push_back("body"); }
    void local_animation(std::uint16_t, std::uint16_t anim) { calls.push_back("anim" + std::to_string(anim)); }
    void draw_local(std::int32_t frame, std::int32_t, std::int32_t) { local_frames.push_back(frame); }
    std::uint16_t zone_sprite(const char* n) {
        assert(!std::strcmp(n, "FireBreath"));
        return 0x33;
    }
    std::uint16_t sfx_id = 0x40;
    std::uint16_t sfx(const char*) { return sfx_id++; }
    void badnik_class(std::uint16_t cls, int a, int b, int t) {
        assert(cls==9&&a==0&&b==0&&t==1);
        calls.push_back("class");
    }
    template <class F> void for_each_fire_breath(F f) { for (auto& c : crafts) f(c); }
    template <class F> void for_each_active_fire_breath(F f) { for (auto& c : crafts) f(c); }
    template <class F> void for_each_active_player(F f) { for (auto& p : players) f(p); }
    template <class F> void for_each_player(F f) { for (auto& p : players) f(p); }
    template <class F> void for_each_debris(F f) { for (auto& p : pieces) f(p); }
    template <class F> void for_each_marker(F f) { for (auto& m : markers) f(m); }
    std::uint16_t entity_slot(const FireBreath&) { return 21; }
    void add_draw_list(std::uint8_t g, std::uint16_t slot) { calls.push_back("list" + std::to_string(g) + ":" + std::to_string(slot)); }
    Spawner& create_explosion(int type, std::int32_t, std::int32_t) {
        assert(type==7);
        spawners.emplace_back();
        return spawners.back();
    }
    Piece& create_debris(int data, std::int32_t x, std::int32_t y) {
        pieces.emplace_back();
        pieces.back().x = x;
        pieces.back().y = y;
        pieces.back().field_fc = data;   // remembered for the checks
        return pieces.back();
    }
    void palette(int bank, int index, std::uint32_t colour) {
        assert(bank==0&&(index==0xc0||index==0xd0));
        colours.push_back(colour);
    }
    bool badnik_touch(Player& p, FireBreath&, Hitbox) { return badnik&&&p==&players[0]; }
    template <class T> bool touch(Player& p, T&, Hitbox) { return touching>=0&&&p==&players[touching]; }
    bool boss_hit(Player&, FireBreath&) { return boss; }
    void check_hit(Player&, Piece&) { ++hits; }
    template <class T> void fire_hurt(Player&, T&) { ++hurts; }
    Player& leader() { return players[0]; }
    void give_score(Player& p, int s) {
        assert(&p==&players[0]);
        scores.push_back(s);
    }
    void play_sfx(std::uint16_t s) { sounds.push_back(s); }
    void music(int track, float speed) {
        assert(speed==kMusicSpeed);
        music_tracks.push_back(track);
    }
    template <class T> void reset(T& o) { resets.push_back(&o); }
    bool on_screen(FireBreath&) { return visible; }
    template <class T> std::uint64_t raw(T& o) { return reinterpret_cast<std::uintptr_t>(&o); }
    FireBreath* parent(Piece& p) { return reinterpret_cast<FireBreath*>(static_cast<std::uintptr_t>(p.parent)); }
    void release_lock(Marker& m, int side) { released.push_back(m.parameter*10+side); }
    void signpost_drop(std::int32_t x) { calls.push_back("signpost" + std::to_string(x>>16)); }
    void set_scene(const char* c, const char* n) {
        assert(!std::strcmp(c, "Regular Stages")&&!std::strcmp(n, "Angel Island Zone 1"));
        calls.push_back("scene");
    }
    bool tile_collision(Piece&, int layers, int mode, int plane, std::int32_t xo, std::int32_t yo, bool set) {
        assert(layers==5&&mode==0&&plane==0&&xo==0&&yo==0x80000&&!set);
        return ground;
    }
    std::vector<std::uint64_t> ran, hatches;
    void run_state(FireBreath&, std::uint64_t s) { ran.push_back(s); }
    void run_hatch(FireBreath& e, std::uint64_t s) { hatches.push_back(s*4+e.hatch); }
};

struct World {
    FireBreathStatic st;
    std::int32_t zone18 = 0, time = 1, act_clear = 0, b2cb0 = 0;
    std::uint8_t f3505 = 0;
    std::uint16_t list = 7;
    StateSlot zone_state;
    std::int32_t speeds[39][2];
    Context c;
    World() {
        static_load(st);
        st.ani_frames = 0x33;
        st.sfx_boss_hit = 0x61;
        st.sfx_shot = 0x62;
        st.sfx_small_flame = 0x63;
        st.sfx_drop = 0x64;
        st.sfx_explosion = 0x65;
        std::memcpy(speeds, kDebrisSpeeds, sizeof(kDebrisSpeeds));
        speeds[38][0] = speeds[38][1] = 0x777;
        c.st = &st;
        c.screen = Screen{4300, 1000, 320, 224, 160, 112};
        c.zone_draw_group = 3;
        c.zone_layers = 5;
        c.camera_l = 4300;
        c.camera_r = 4620;
        c.zone_timer = 2;
        c.zone_18 = &zone18;
        c.zone_state = &zone_state;
        c.players = 1;
        c.flag_3505 = &f3505;
        c.flag_b2cb0 = &b2cb0;
        c.time_enabled = &time;
        c.list_pos = &list;
        c.act_clear = &act_clear;
        c.has_aiz_setup = true;
        c.debris_speeds = speeds;
        c.home_low = 0x1234;
    }
};

void hover_and_speeds() {
    std::int32_t vel = 0;
    std::uint8_t down = 0;
    int steps = 0;
    while (!hover(vel, down, 0xc000, 0x1000)) ++steps;
    assert(steps==11&&down==1&&vel==-0xb000);
    while (!hover(vel, down, 0xc000, 0x1000)) {}
    assert(down==0&&vel==0xb000);

    World w;
    Piece p;
    debris_speed(p, 0x25, w.speeds);
    assert(p.vel_x==0x20000&&p.vel_y==-0x30000);
    debris_speed(p, 0x26, w.speeds);   // taken modulo 38
    assert(p.vel_x==-0x10000&&p.vel_y==-0x10000);
    p.direction = 3;
    debris_speed(p, 0x4b, w.speeds);   // 75 % 38 = 37
    assert(p.vel_x==-0x20000&&p.vel_y==-0x30000);

    assert(w.st.column_l[0]==2&&w.st.column_r[11]==1&&w.st.kinds[3]==2&&w.st.x_l[0]==-0xec*PX&&w.st.x_r[4]==0xf2*PX);
    assert(w.st.burst[0][1]==-0x24*PX&&w.st.burst[6][0]==-4*PX&&w.st.delays[0]==0x18&&w.st.delays[6]==0);
    assert(w.st.field_b4==0x100000&&w.st.field_c0==0x80000&&w.st.field_d4==0x80000);
    FireBreathStatic s;
    static_load(s);
    assert(s.ani_frames==0xffff&&s.sfx_explosion==0xffff&&s.loaded==0);
    Engine eng;
    s.class_id = 9;
    stage_load(s, eng);
    assert(s.ani_frames==0x33&&s.sfx_boss_hit==0x40&&s.sfx_explosion==0x44&&s.loaded==1&&eng.calls.back()=="class");
}

void create_and_draw() {
    World w;
    Engine eng;
    FireBreath e;
    w.c.in_editor = 1;
    create(e, w.c, eng);
    assert(e.active==4&&e.range_x==0x800000&&e.field_5b==1&&e.draw_group==4&&e.state.callback==0&&e.h0_y==0);
    w.c.in_editor = 0;
    create(e, w.c, eng);
    assert(e.h0_y==-0x200000&&e.h1_x==0x90000&&e.h1_y==-0x1c0000&&e.h2_x==0x120000&&e.h2_y==-0x180000);
    assert(e.state.callback==kStateInit);

    w.c.draw_group = 4;
    draw(e, w.c, eng);
    assert(eng.calls.size()==3&&eng.calls[0]=="body"&&eng.calls[1]=="anim3"&&eng.calls[2]=="anim1");
    assert(eng.local_frames.size()==2&&eng.local_frames[1]==1);
    e.defeated = 1;
    eng.calls.clear();
    draw(e, w.c, eng);
    assert(eng.calls.size()==2);
    w.c.draw_group = 3;
    e.timer = 0x28;
    eng.calls.clear();
    draw(e, w.c, eng);
    assert(eng.calls.empty());
    e.defeated = 0;
    e.h1_frame = 2;
    eng.local_frames.clear();
    draw(e, w.c, eng);
    assert(eng.calls.back()=="anim2"&&eng.local_frames.size()==3&&eng.local_frames[1]==2);

    eng.crafts.resize(2);
    eng.crafts[0].draw_group = 4;
    eng.calls.clear();
    static_update(eng);
    assert(eng.calls.size()==2&&eng.calls[0]=="list3:21"&&eng.calls[1]=="list255:21");
}

void miniboss_round() {
    World w;
    Engine eng;
    eng.crafts.resize(2);
    FireBreath& e = eng.crafts[0];
    create(e, w.c, eng);
    e.x = 4448*PX;
    e.y = 1244*PX;
    eng.players[0].x = 4500*PX;
    state_init(e, w.c, eng);   // not touching
    assert(e.timer==0&&e.visible==0);
    eng.badnik = true;
    eng.players[0].x = e.x;
    state_init(e, w.c, eng);   // not right of it
    assert(e.timer==0);
    eng.players[0].x = e.x+PX;
    w.st.bomb = 7;
    w.st.bombs = 5;
    state_init(e, w.c, eng);
    assert(e.timer==1&&e.visible==1&&e.health==6&&e.active==2&&e.target_y==1244*PX&&e.top==(1244-0x60)*PX);
    assert(e.left==(4620-320+0x2a)*PX&&e.right==(4620-0x2a)*PX&&e.x==e.right&&e.y==(1000-0x50)*PX);
    assert(e.speed==PX&&e.vel_y==0xc000&&e.bob_max==0xc000&&e.bob_accel==0x1000&&w.st.bomb==3&&w.st.bombs==0);
    assert(eng.music_tracks.back()==3&&eng.resets.size()==1&&eng.resets[0]==&eng.crafts[1]);
    assert(eng.colours.size()==2&&eng.colours[0]==0x2000&&eng.colours[1]==0x4020);
    for (int i = 1; i<0x77; ++i) state_init(e, w.c, eng);
    assert(e.state.callback==kStateInit&&e.timer==0x78-1);
    state_init(e, w.c, eng);
    assert(e.state.callback==kStateDecend&&e.timer==0);

    FireBreath k;
    w.c.mode_34f8 = 1;
    eng.music_tracks.clear();
    k.x = 0;
    state_init(k, w.c, eng);
    assert(eng.music_tracks.back()==4);
    w.c.mode_34f8 = 0;

    eng.badnik = false;
    e.y = e.target_y-PX;
    state_decend(e, w.c, eng);
    assert(e.state.callback==kStateWaitToLaunch&&e.bobs==5);

    // The hover: five turns, then (Knuckles: the hatches too) the five flames.
    w.c.players = 4;
    while (e.state.callback==kStateWaitToLaunch) state_wait_to_launch(e, w.c, eng);
    assert(e.state.callback==kStateWaitToFire&&e.bobs==0&&e.h0_state.callback==kHatchDelay&&e.h1_timer==0x10);
    e.bobs = 1;
    e.direction = 0;
    while (e.state.callback==kStateWaitToFire) state_wait_to_fire(e, w.c, eng);
    assert(e.bobs==8&&e.state.callback==kStateWaitToAscend&&eng.pieces.size()==5&&eng.sounds.back()==0x63);
    const std::int32_t ox[5] = {-0x2c0000, -0x600000, -0x440000, -0x540000, -0x640000};
    const std::int32_t delays[5] = {1, 2, 4, 8, 0xc};
    for (int i = 0; i<5; ++i) {
        const Piece& f = eng.pieces[i];
        assert(f.x==e.x+ox[i]&&f.off_x==ox[i]&&f.delay==delays[i]&&f.state.callback==kFireMain&&f.visible==0);
        assert(f.parent==eng.raw(e)&&f.draw_group==e.draw_group&&f.field_44==1&&f.field_fc==3);
    }
    assert(eng.pieces[2].y==e.y+0x40000);
    e.bobs = 1;
    while (e.state.callback==kStateWaitToAscend) state_wait_to_ascend(e, w.c, eng);
    e.y = e.top+PX;
    state_ascend(e, w.c, eng);
    assert(e.state.callback==kStateWaitToMove&&e.timer==0x10&&e.vel_x==-e.speed);
    for (int i = 0; i<0x11; ++i) state_wait(e, w.c, eng, kStateMove);
    assert(e.state.callback==kStateMove);
    e.x = e.left+PX/2;
    state_move(e, w.c, eng);
    assert(e.state.callback==kStateWaitToDecend&&e.direction==1&&e.timer==0x10);

    // A flame follows the craft once shown, burning player 2; it goes at its last frame.
    Piece& f = eng.pieces[0];
    const std::size_t gone = eng.resets.size();
    fire_main(f, eng);
    assert(f.visible==1&&f.delay==0);
    eng.touching = 1;
    f.frame_count = 3;
    fire_main(f, eng);
    assert(f.direction==1&&f.x==e.x-f.off_x&&f.y==e.y+f.off_y&&eng.hurts==1&&eng.resets.size()==gone);
    fire_main(f, eng);
    assert(eng.resets.back()==&f);
    eng.touching = -1;
}

void hits_and_end() {
    World w;
    Engine eng;
    eng.crafts.resize(1);
    FireBreath& e = eng.crafts[0];
    e.x = 4400*PX;
    e.y = 1200*PX;
    e.health = 2;
    e.draw_group = 4;
    eng.badnik = true;
    check_hits(e, w.c, eng);
    assert(e.health==1&&e.hit_timer==0x20&&eng.sounds.back()==0x61);
    check_hits(e, w.c, eng);   // blinking: no hit
    assert(e.hit_timer==0x1f&&eng.colours[0]==0xe0e0e0&&eng.colours[1]==0xc0c0c0);
    check_hits(e, w.c, eng);
    assert(eng.colours[2]==0x2000);
    e.hit_timer = 0;
    eng.boss = false;
    check_hits(e, w.c, eng);
    assert(e.health==1);
    eng.boss = true;
    check_hits(e, w.c, eng);
    assert(e.health==0&&e.defeated==1&&e.state.callback==kStateExploding&&w.time==0&&eng.scores[0]==1000);
    const Spawner& s = eng.spawners.back();
    assert(s.range_x==0x18&&s.range_y==0x18&&s.frames==0x60&&s.interval==3&&s.spawn_type==2&&s.draw_group==5);
    assert(s.parent==0&&s.field_44==1);
    FireBreath g;
    g.health = 1;
    w.c.mode_34f8 = 1;
    check_hits(g, w.c, eng);
    assert(w.f3505==1&&w.time==0);
    w.c.mode_34f8 = 0;
    eng.badnik = false;
    eng.touching = 0;
    e.health = 3;
    check_hits(e, w.c, eng);   // touched from below: burnt
    assert(eng.hurts==1);
    eng.touching = -1;

    // State_Exploding: the hatches fly apart, then four pieces, then the bombs fall and the act ends.
    e.timer = 0x27;
    e.direction = 0;
    e.h0_x = 0;
    e.h1_x = 0x90000;
    e.h2_x = 0x120000;
    e.h2_y = -0x180000;
    state_exploding(e, w.c, eng);
    assert(eng.pieces.size()==3);
    for (int i = 0; i<3; ++i) {
        const Piece& p = eng.pieces[i];
        assert(p.vel_x==kPartSpeeds[i]&&p.vel_y==-0x20000&&p.gravity==0x3800&&p.blink==1&&p.field_fc==2);
    }
    assert(eng.pieces[1].x==e.x+0x90000&&eng.pieces[2].y==e.y-0x180000);
    FireBreath m = e;
    m.direction = 1;
    m.timer = 0x27;
    state_exploding(m, w.c, eng);
    assert(eng.pieces[4].x==e.x-0x90000&&eng.pieces[3].vel_x==0x10000&&eng.pieces[5].vel_x==-0x10000);
    eng.pieces.clear();
    e.timer = 0x4f;
    state_exploding(e, w.c, eng);
    assert(eng.pieces.size()==4&&e.visible==0&&eng.pieces[0].vel_x==-0x20000&&eng.pieces[3].vel_y==-0x20000);
    eng.pieces.clear();
    eng.pieces.resize(3);
    eng.pieces[0].owner = 21;
    eng.pieces[1].owner = 5;
    eng.pieces[2].owner = 21;
    eng.pieces[2].frame = 4;
    e.timer = 0x59;
    e.defeated = 1;
    state_exploding(e, w.c, eng);
    assert(e.defeated==0&&eng.pieces[0].state.callback==kDebrisMove&&eng.pieces[1].state.callback==0);
    assert(eng.pieces[2].vel_x==0x10000&&eng.pieces[2].frame==0&&eng.pieces[2].gravity==0x3800);
    assert(eng.music_tracks.back()==0&&eng.released.empty());
    eng.markers.resize(2);
    eng.markers[0].parameter = 1;
    eng.markers[1].parameter = 2;
    w.c.mode_34f8 = 1;
    e.timer = 0x59;
    state_exploding(e, w.c, eng);
    assert(w.b2cb0==1&&eng.released.size()==1&&eng.released[0]==11);
    w.c.mode_34f8 = 0;
    e.timer = 0xb3;
    state_exploding(e, w.c, eng);
    assert(eng.calls.back()=="scene"&&eng.calls[eng.calls.size()-2]=="signpost4400"&&w.act_clear==1&&w.zone18==1);
    assert(w.zone_state.callback==kZoneStateActEnd&&w.list==8&&e.state.callback==0);
    w.c.has_aiz_setup = false;
    e.timer = 0xb3;
    state_exploding(e, w.c, eng);
    assert(w.list==8);
}

void fly_over() {
    World w;
    Engine eng;
    eng.crafts.resize(1);
    FireBreath& e = eng.crafts[0];
    create(e, w.c, eng);
    e.mode = 1;
    e.x = 4500*PX;
    e.y = 1000*PX;
    e.target_y = e.y;
    e.draw_group = 4;
    state_decend(e, w.c, eng);
    assert(e.state.callback==kStateFiring&&e.bobs==6&&e.h0_timer==0x20&&e.h1_timer==0x10&&e.h2_timer==0);
    assert(e.h2_state.callback==kHatchDelay&&e.vel_y==0xc000);

    // The hatches: delay, opening, open (a bomb and its flash), closing.
    e.hatch = 2;
    hatch_delay(e);
    assert(e.h2_frame==1&&e.h2_timer==6&&e.h2_state.callback==kHatchOpening);
    for (int i = 0; i<6; ++i) hatch_opening(e);
    assert(e.h2_frame==2&&e.h2_state.callback==kHatchOpen);
    e.h2_timer = 0x18;
    e.on_screen = 0;
    hatch_open(e, w.c, eng);
    assert(eng.pieces.empty()&&e.h2_timer==0x19);
    e.h2_timer = 0x18;
    e.on_screen = 1;
    hatch_open(e, w.c, eng);
    assert(eng.pieces.size()==2&&eng.sounds.back()==0x62&&e.h2_timer==-3);
    Piece& b = eng.pieces[0];
    Piece& fl = eng.pieces[1];
    assert(b.state.callback==kBombFlyUp&&b.kind==2&&b.owner==21&&b.mode==1&&b.draw_group==3&&b.field_44==1);
    assert(b.x==e.x+e.h2_x&&b.y==e.y+e.h2_y+0x80000&&b.parent==eng.raw(e)&&eng.last_anim==5);
    assert(fl.state.callback==kBombFlash&&fl.kind==2&&fl.y==b.y-0x80000&&fl.parent==b.parent&&fl.field_44==1);
    e.mode = 0;
    e.h2_timer = 0x18;
    hatch_open(e, w.c, eng);
    assert(e.h2_timer==0x19);
    e.h2_timer = 0x31;
    hatch_open(e, w.c, eng);
    assert(e.h2_state.callback==kHatchClosing&&e.h2_frame==1&&e.h2_timer==6);
    for (int i = 0; i<6; ++i) hatch_closing(e);
    assert(e.h2_frame==0&&e.h2_state.callback==0);
    e.mode = 1;

    // The flash follows its hatch until its last frame.
    fl.frame_count = 3;
    e.direction = 1;
    bomb_flash(fl, eng);
    assert(fl.direction==1&&fl.x==e.x-e.h2_x&&fl.y==e.y-e.h2_y+0x40000&&eng.resets.empty());
    bomb_flash(fl, eng);
    assert(eng.resets.back()==&fl);
    e.direction = 0;

    // The bomb flies up; above the screen it takes its column.
    b.y = (1000-0x1c)*PX;
    b.direction = 0;
    w.st.bomb = 3;
    w.st.bombs = 11;
    eng.touching = 0;
    bomb_fly_up(b, w.c, eng);
    assert(eng.hits==0&&b.state.callback==kBombFlyUp);   // the fly-over's bombs hurt no one
    bomb_fly_up(b, w.c, eng);
    const std::int32_t off = w.st.x_l[w.st.column_l[3]];
    const std::int32_t scaled = static_cast<std::int32_t>(160u*static_cast<std::uint32_t>(off>>16))/160;
    const std::uint32_t expect = ((static_cast<std::uint32_t>(off)&0xffffu)|(static_cast<std::uint32_t>(static_cast<std::uint16_t>(scaled))<<16))+
                                 ((static_cast<std::uint32_t>(4620-0x30)<<16)|0x1234u);
    assert(static_cast<std::uint32_t>(b.x)==expect&&b.kind==2&&b.delay==0x3c&&w.st.bombs==12&&w.st.bomb==4);
    assert(b.direction==2&&b.state.callback==kBombWait);
    Piece c2;
    c2.parent = b.parent;
    c2.y = b.y;
    bomb_fly_up(c2, w.c, eng);   // the twelfth bomb was the last
    assert(eng.resets.back()==&c2&&w.st.bomb==4);
    w.st.bombs = 0;
    w.st.bomb = 11;
    c2.direction = 1;
    c2.state.callback = kBombFlyUp;
    bomb_fly_up(c2, w.c, eng);
    assert(c2.kind==1&&c2.delay==0x3c&&w.st.bomb==0&&w.st.bombs==1&&c2.direction==3);
    assert((static_cast<std::uint32_t>(c2.x)>>16)==static_cast<std::uint16_t>(0x7a+4300+0x2a));
    w.st.bomb = 4;
    c2.state.callback = kBombFlyUp;
    c2.y = b.y;
    bomb_fly_up(c2, w.c, eng);   // kind 2: its delay by the bomb
    assert(c2.kind==2&&c2.delay==0x5c);

    // The miniboss's bombs: hurting, no kind, the delay alone; the players' loop leaves 0xfffc behind.
    e.mode = 0;
    Piece d;
    d.parent = b.parent;
    d.y = b.y;
    w.st.bomb = 5;
    bomb_fly_up(d, w.c, eng);
    assert(eng.hits==1&&d.kind==0&&d.delay==0x40&&(static_cast<std::uint32_t>(d.x)&0xffffu)==((static_cast<std::uint32_t>(w.st.x_l[w.st.column_l[5]])+0xfffcu)&0xffffu));
    eng.touching = -1;

    // The wait, then the fall.
    d.delay = 1;
    bomb_wait(d, w.c, eng);
    assert(d.delay==0&&d.state.callback!=kBombFallDown);
    bomb_wait(d, w.c, eng);
    assert(d.state.callback==kBombFallDown&&eng.sounds.back()!=0x64);
    d.kind = 2;
    bomb_wait(d, w.c, eng);
    assert(eng.sounds.back()==0x64);

    Piece k1;
    k1.kind = 1;
    k1.y = (1000+224+0x1f)*PX;
    bomb_fall_down(k1, w.c, eng);
    assert(eng.resets.back()==&k1);
    Piece k0;
    k0.kind = 0;
    k0.y = 1000*PX;
    eng.touching = 1;
    bomb_fall_down(k0, w.c, eng);
    assert(eng.hits==2);
    k0.mode = 1;
    bomb_fall_down(k0, w.c, eng);
    assert(eng.hits==2);
    eng.touching = -1;
    k0.y = (1000+112)*PX;
    k0.x = 4400*PX;
    k0.draw_group = 3;
    eng.ground = false;
    const std::size_t before = eng.pieces.size();
    bomb_fall_down(k0, w.c, eng);
    assert(eng.pieces.size()==before);
    eng.ground = true;
    bomb_fall_down(k0, w.c, eng);
    assert(eng.pieces.size()==before+7&&eng.sounds.back()==0x65&&eng.resets.back()==&k0);
    const Piece& x6 = eng.pieces[before+6];
    assert(x6.state.callback==kBombExplosionWait&&x6.delay==0&&x6.kind==0&&x6.draw_group==4&&x6.visible==0);
    assert(x6.x==k0.x-4*PX&&x6.y==k0.y-4*PX&&eng.pieces[before].delay==0x18&&eng.last_anim==9);

    // The burst's explosions.
    Piece x = x6;
    x.delay = 1;
    bomb_explosion_wait(x);
    assert(x.delay==0&&x.visible==0);
    bomb_explosion_wait(x);
    assert(x.state.callback==kBombExplosion&&x.visible==1);
    x.frame_count = 3;
    eng.touching = 0;
    bomb_explosion(x, eng);
    assert(eng.hurts==1);
    x.kind = 2;
    x.frame = 0;
    bomb_explosion(x, eng);
    assert(eng.hurts==1);
    bomb_explosion(x, eng);
    assert(eng.resets.back()==&x);

    // The retreat: away to the right, gone off the screen.
    e.vel_x = 0;
    state_retreat(e, w.c, eng);
    assert(e.vel_x==0x3800);
    eng.visible = false;
    state_retreat(e, w.c, eng);
    assert(eng.resets.back()==&e);
    e.bobs = 1;
    e.bob_down = 1;
    e.vel_y = 0xb000;
    state_firing(e, w.c, eng);
    assert(e.bobs==0&&e.state.callback==kStateRetreat);
}

void dispatch() {
    World w;
    Engine eng;
    FireBreath e;
    assert(!run(e, 0x123, w.c, eng)&&!run_hatch(e, 0x123, w.c, eng));
    Piece p;
    assert(!run_piece(p, kDebrisMove, w.c, eng));
    e.state.callback = kStateMove;
    e.state.timer = 2;
    e.h1_state.callback = kHatchOpen;
    e.h2_state.timer = 1;
    update(e, eng);
    assert(e.state.timer==1&&e.h2_state.timer==0&&eng.ran.size()==1&&eng.ran[0]==kStateMove);
    assert(eng.hatches.size()==1&&eng.hatches[0]==kHatchOpen*4+1&&e.hatch==3);
    e.state.callback = kStateWaitToDecend;
    e.timer = 0;
    assert(run(e, kStateWaitToDecend, w.c, eng)&&e.state.callback==kStateDecend);
    e.hatch = 0;
    e.h0_timer = 0;
    assert(run_hatch(e, kHatchDelay, w.c, eng)&&e.h0_state.callback==kHatchOpening);
    p.delay = 2;
    assert(run_piece(p, kBombExplosionWait, w.c, eng)&&p.delay==1);
}

// The boss hit: Knuckles gliding hits and drops; touching it unarmed hurts, knocked away from the boss.
namespace bh = s3k_player_badnik;
struct BossEngine {
    std::vector<bh::Entity*> flickies;
    bh::Entity tracked;
    int hurts = 0, anims = 0;
    std::int32_t anim = -1, frame = -1;
    std::uint16_t entity_slot(const bh::Entity&) { return 30; }
    bool next(std::uint16_t cls, bh::Entity*& cur) {
        if (cls!=0x70) return false;
        std::size_t i = 0;
        if (cur) {
            while (flickies[i]!=cur) ++i;
            ++i;
        }
        if (i>=flickies.size()) return false;
        cur = flickies[i];
        return true;
    }
    void break_loop() {}
    bh::Entity* get_entity(std::uint16_t) { return &tracked; }
    void hurt(bh::BossPlayer&) { ++hurts; }
    void set_animation(bh::BossPlayer&, std::uint16_t frames, std::uint16_t a, bool force, std::int32_t f) {
        assert(frames==0x99&&!force);
        ++anims;
        anim = a;
        frame = f;
    }
};

void boss_hit() {
    bh::Context c;
    bh::Entity boss;
    boss.body.x = 100*PX;
    boss.body.y = 100*PX;
    boss.class_id = 0x50;
    BossEngine eng;
    bh::BossPlayer k;
    k.character_id = 4;
    k.animation = 0x47;
    k.ani_frames = 0x99;
    k.vx = 0x30000;
    k.vy = 0x10000;
    k.ground_vel = 5;
    k.state.callback = 0x1e8b20;
    assert(bh::check_boss_hit(k, boss, c, eng));
    assert(k.vx==-0x30000&&k.vy==-0x10000&&k.ground_vel==-5&&eng.anim==0x48&&eng.frame==0);
    assert(k.state.callback==bh::STATE_GLIDE_DROP&&k.state.callback==0x1e8fc0);

    bh::BossPlayer s;
    s.character_id = 4;
    s.animation = 0x48;   // dropping: not attacking
    s.x = boss.body.x;
    assert(!bh::check_boss_hit(s, boss, c, eng));
    assert(eng.hurts==1&&s.vx==-0x20000);
    s.x = boss.body.x+1;
    assert(!bh::check_boss_hit(s, boss, c, eng));
    assert(eng.hurts==2&&s.vx==0x20000);
    s.state.callback = bh::STATE_HURT;
    assert(!bh::check_boss_hit(s, boss, c, eng)&&eng.hurts==2);

    // A rolling player in the air state 0x1e7c10 bounces into State_Air at most 4 px a frame up.
    bh::BossPlayer r;
    r.character_id = 5;
    r.animation = 0xf;
    r.ani_frames = 0x99;
    r.vy = 0x60000;
    r.state.callback = bh::STATE_1E7C10;
    assert(bh::check_boss_hit(r, boss, c, eng)&&r.vy==-0x40000&&r.state.callback==bh::STATE_AIR_1E63A0&&eng.anim==0xf);

    // A super flicky with no target is passed over.
    bh::BadnikClass cls;
    cls.class_id = 0x50;
    cls.trackable = 1;
    bh::Target targets[3];
    targets[0].active = 1;
    targets[0].class_id = 0x50;
    targets[0].hitbox = s3k_object_collision::Hitbox{-50, -50, 50, 50};
    bh::Hitbox fh{-50, -50, 50, 50};
    c.has_flicky_class = true;
    c.flicky_class = 0x70;
    c.flicky_hitbox = &fh;
    c.class_count = 1;
    c.classes = &cls;
    c.targets = targets+1;
    bh::Entity flicky;
    flicky.body.x = boss.body.x;
    flicky.body.y = boss.body.y;
    flicky.state_60 = bh::STATE_FLICKY_ATTACK;
    flicky.flicky_target = -1;
    eng.flickies.push_back(&flicky);
    eng.tracked.class_id = 0x50;
    bh::BossPlayer h;
    h.character_id = 1;
    h.hyper = 2;
    h.x = 0;
    assert(!bh::check_boss_hit(h, boss, c, eng));
    assert(flicky.flicky_timer==0&&flicky.flicky_target==-1&&eng.hurts==3);
}
}  // namespace

int main() {
    hover_and_speeds();
    create_and_draw();
    miniboss_round();
    hits_and_end();
    fly_over();
    dispatch();
    boss_hit();
    std::cout << "fire breath: all checks passed\n";
    return 0;
}
