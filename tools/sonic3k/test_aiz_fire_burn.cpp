// Synthetic checks of aiz_fire_burn.hpp: the fire in Angel Island's burning jungle. State_Wait hides the burnt
// jungle and gives the list position back to Act 1; at 30 frames the fire's music starts, FireBreath flies in and
// nine pieces of jungle fly off; at 140 the players have their input back; at 320 the fire wall rises (with its
// waves and sparks), waits, goes up and shows the burnt jungle, then leaves and opens the act with its music.
#include "aiz_fire_burn.hpp"

#include <cassert>
#include <cstring>
#include <deque>
#include <iostream>
#include <string>
#include <vector>

using namespace s3k_aiz_burn;

namespace {
struct Layer {
    std::uint8_t group = 0;
    std::uint16_t xsize = 0, ysize = 0;
    std::int32_t scroll = 0;
    std::int32_t lines[8] = {};
};

struct Engine {
    std::vector<BurnPlayer> players;
    std::vector<BurnDecoration> decorations;
    std::deque<BurnBreath> breaths;
    std::deque<BurnPiece> pieces;
    std::deque<BurnSpark> sparks;
    Layer layers[8];
    std::vector<std::string> calls;
    int restored = 0, parked = 0, destroyed = 0, sfx = 0;
    template <class F> void for_each_decoration(F f) { for (auto& d : decorations) f(d); }
    void decoration_animation(BurnDecoration& d, std::uint16_t, std::uint16_t anim, bool, std::int32_t frame) {
        assert(anim==6);
        d.frame = frame;
    }
    template <class F> void for_each_player(F f) { for (auto& p : players) f(p); }
    void player_animation(BurnPlayer&, std::uint16_t, std::uint16_t anim, bool force, std::int32_t) {
        assert(anim==3&&force);
        calls.push_back("look");
    }
    std::uint16_t layer_ysize(int id) { return layers[id].ysize; }
    std::uint16_t layer_xsize(int id) { return layers[id].xsize; }
    void layer_scroll_px_add(int id, std::int16_t px) { layers[id].scroll += px*65536; }
    void layer_draw_group(int id, int g) { layers[id].group = static_cast<std::uint8_t>(g); }
    void layer_scroll_add(int id, std::int32_t d) { layers[id].scroll += d; }
    void layer_line_scroll(int id, int line, std::int32_t v) { layers[id].lines[line] = v; }
    void copy_palette(int a, int b, int, int, int n) { calls.push_back("palette" + std::to_string(a) + ":" + std::to_string(b) + ":" + std::to_string(n)); }
    void setup_animation(std::uint16_t, std::uint16_t anim, bool, std::int32_t) { calls.push_back("tiles" + std::to_string(anim)); }
    void draw_ani_tiles(int tile) { assert(tile==0x2ec); }
    void park(BurnPlayer&, bool save) { assert(save); ++parked; }
    void sidekick_offscreen(BurnPlayer&) { calls.push_back("offscreen"); }
    void restore_input(BurnPlayer&) { ++restored; }
    void music_play_track(int track, bool stop) { assert(track==3&&stop); calls.push_back("track"); }
    void music_fade_out(float s) { assert(s==kFadeSpeed); calls.push_back("fade"); }
    void music_set_track(int track, const char* path, std::uint32_t loop) {
        assert(track==0&&!std::strcmp(path, "3K/AngelIsland1.ogg")&&loop==0x2739c);
        calls.push_back("settrack");
    }
    void music_play_now() { calls.push_back("now"); }
    BurnBreath& create_breath(std::int32_t x, std::int32_t y) {
        assert(x==(5000-0x30)*65536&&y==(600-0x40)*65536);
        breaths.emplace_back();
        return breaths.back();
    }
    BurnPiece& create_piece(std::int32_t x, std::int32_t y) {
        pieces.emplace_back();
        pieces.back().x = x;
        (void)y;
        pieces.back().range_x = pieces.back().range_y = 0x800000;
        return pieces.back();
    }
    void piece_animation(BurnPiece&, std::uint16_t frames, std::uint16_t anim, bool, std::int32_t) { assert(frames==9&&anim==10); }
    BurnSpark& create_spark(std::int32_t x, std::int32_t y) {
        sparks.emplace_back();
        sparks.back().x_px = static_cast<std::int16_t>(x>>16);
        sparks.back().y_px = static_cast<std::int16_t>(y>>16);
        return sparks.back();
    }
    std::int32_t rand(std::int32_t lo, std::int32_t hi) { assert(lo==0&&hi>0); return hi-1; }
    std::int32_t sin(std::uint8_t a) { return a<0x80 ? 0x100 : -0x100; }
    void stop_sfx(std::uint16_t s) { assert(s==7); }
    void play_sfx(std::uint16_t s, int, int) { assert(s==7); ++sfx; }
    void destroy_piece(BurnPiece&) { ++destroyed; }
};

struct World {
    BurnStatic st;
    BurnZone zone;
    BurnSetup setup;
    BurnGlobals globals;
    BurnScreen screen{100, 600, 424, 240};
    std::uint16_t list_pos = 16;
    std::int32_t p1218 = 0;
    BurnContext c;
    World() {
        static_load(st);
        zone.camera_r = 5000;
        zone.camera_b = 1000;
        zone.layer_242 = 4;
        globals.special = 2;
        globals.stored = 1;
        c.st = &st; c.zone = &zone; c.setup = &setup; c.globals = &globals; c.screen = &screen;
        c.list_pos = &list_pos; c.player_1218 = &p1218; c.scene_4 = 1;
        c.breath_frames = 9; c.spark_sfx = 7;
    }
};
}  // namespace

int main() {
    {   // the static's tables
        BurnStatic s;
        static_load(s);
        assert(s.ani_frames==0xffff&&s.delays[0]==0xf0&&s.delays[3]==0x96&&s.delays[8]==0);
        assert(s.offsets[0][0]==-0x200000&&s.offsets[8][1]==0x2a80000&&s.speeds[4]==0x18000&&s.frames[8]==2);
    }
    {   // the whole fire
        World w;
        Engine g;
        BurnPlayer sonic, tails;
        sonic.anim = 3;
        tails.sidekick = 1;
        tails.state = 0x1ea160;
        g.players = {sonic, tails};
        BurnDecoration burnt, switching;
        burnt.anim = 1;
        burnt.visible = 1;
        switching.anim = 6;
        switching.frame = 3;
        g.decorations = {burnt, switching};
        g.layers[2].ysize = 30;
        g.layers[4].xsize = 0x200;
        BurnEntity e;
        state_set(e.state, kStateWait);
        state_wait(e, w.c, g);
        assert(w.list_pos==15&&w.globals.aiz_flag==1&&w.globals.special==0&&w.globals.stored==0);
        assert(w.globals.field_c3348==4&&w.setup.ca8==4&&w.setup.cb4==0);
        assert(g.decorations[0].visible==0&&g.decorations[1].frame==2);
        assert(g.layers[2].group==0&&g.layers[4].group==0x10&&g.calls[0]=="look");
        assert(g.parked==1&&g.players[1].input_up==1&&e.timer==1);
        state_wait(e, w.c, g);
        assert(g.parked==2&&w.p1218==0xf0&&g.calls.back()=="offscreen");
        while (e.timer<0x1e) state_wait(e, w.c, g);
        assert(g.breaths.size()==1&&g.breaths[0].state.callback==kFireBreathFlyIn&&g.breaths[0].field_a4==(1000-0x74)*65536);
        assert(g.pieces.size()==9&&g.pieces[0].x==100*65536-0x980000&&g.pieces[8].vel_x==0x20000&&g.pieces[8].delay==0xf0);
        assert(g.pieces[0].range_x==0x1000000&&g.pieces[0].state.callback==kStateMini&&g.pieces[0].draw_group==1);
        while (e.timer<0x8c) state_wait(e, w.c, g);
        assert(w.zone.right_on==1&&g.restored==2);
        while (e.state.callback==kStateWait) state_wait(e, w.c, g);
        assert(e.timer==0&&e.vel_y==0x40000&&g.layers[3].group==0xd);
        // the wall rises, slowing, to 120 px
        int frames = 0;
        while (e.state.callback==kStateFireEnter) {
            state_fire_enter(e, w.c, g);
            ++w.zone.timer;
            ++frames;
        }
        assert(e.height>=0x780000&&e.vel_y==0&&g.calls.back()=="fade"&&g.sparks.size()==std::size_t(frames));
        assert(g.sfx==(frames+2)/3&&g.sparks[0].x_px==100+424&&g.sparks[0].y_px==600+240&&g.sparks[0].draw_group==8);
        assert(g.layers[3].scroll==(frames/6)*0x600000);
        assert(g.layers[3].lines[0]==e.height+(0x100<<10)||g.layers[3].lines[0]==e.height-(0x100<<10));
        while (e.state.callback==kStateFireWait) state_fire_wait(e, w.c, g);
        assert(e.timer==0);
        while (e.state.callback==kStateFireUp) state_fire_up(e, w.c, g);
        assert(e.vel_y==0x80000&&g.layers[2].group==0x10&&g.layers[4].group==1&&w.setup.c9c==0&&w.setup.cac==1);
        assert(g.calls[g.calls.size()-2]=="palette3:128:64"&&g.calls.back()=="tiles7");
        assert(g.decorations[0].visible==1&&g.decorations[1].frame==3);
        const std::size_t sparks = g.sparks.size();
        while (e.state.callback==kStateFireOut) state_fire_out(e, w.c, g);
        assert(g.sparks.size()==sparks&&e.height>=0x6000000&&e.active==2&&e.state.callback==kStateBG);
        assert(w.zone.camera_r==0x2000&&w.zone.player_r==0x2000*65536&&w.zone.camera_t==0&&g.layers[3].group==0x10);
        assert(g.calls[g.calls.size()-2]=="settrack"&&g.calls.back()=="now");
    }
    {   // a piece waits, then flies right until 32 px past the screen
        Engine g;
        BurnScreen s{100, 600, 424, 240};
        BurnPiece p;
        p.delay = 2;
        p.x = (100+424)*65536;
        p.vel_x = 0x100000;
        state_mini(p, s, g);
        state_mini(p, s, g);
        assert(p.delay==0&&p.x==(100+424)*65536);
        state_mini(p, s, g);
        assert(p.x==(100+424+16)*65536&&g.destroyed==0);
        state_mini(p, s, g);
        assert(g.destroyed==1);
    }
    std::cout << "aiz fire burn: ok\n";
    return 0;
}
