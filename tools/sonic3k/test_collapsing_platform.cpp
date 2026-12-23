// Synthetic checks of collapsing_platform.hpp: Create snaps a 96x64 AIZ ledge to its tiles, reads them and picks the
// fall factor; a player standing on it starts its delay, and when the delay runs out the ledge breaks into one piece
// per tile with timers rising away from the falling side; a respawning ledge writes its tiles back once off screen; a
// piece waits, clears its tile and falls, and is destroyed once off screen; Draw outlines the ledge.
#include "collapsing_platform.hpp"

#include <cassert>
#include <iostream>
#include <map>
#include <vector>

using namespace s3k_collapsing_platform;

namespace {

struct Pl {
    CollapsingPlayer f;
    bool on = false;
};

struct Engine {
    std::map<std::pair<int, int>, std::uint16_t> layer; // (x, y) -> tile of the target layer
    std::vector<Pl> players;
    std::vector<PieceEntity> pieces;
    std::vector<std::uint16_t> sfx;
    bool on_screen = true, destroyed = false, piece_destroyed = false;
    int lines = 0, tics = 0, tiles_drawn = 0;
    CollapsingContext c;

    std::uint16_t get_tile(std::uint16_t, std::int32_t x, std::int32_t y) {
        auto it = layer.find({x, y});
        return it==layer.end() ? 0xffff : it->second;
    }
    void set_tile(std::uint16_t, std::int32_t x, std::int32_t y, std::uint16_t t) { layer[{x, y}] = t; }
    std::uint8_t layer_draw_group(std::uint16_t) { return 5; }
    bool in_folder(const char* n) { return std::string(n)=="3K_AIZ1"; }
    template <class F> void for_each_switch(int, F) {}
    void link_switch(CollapsingEntity&, SwitchRef&) {}
    int switch_count(CollapsingEntity&) { return 0; }
    int switch_value(CollapsingEntity&, int) { return 0; }
    bool check_on_screen(CollapsingEntity&) { return on_screen; }
    template <class F> void for_each_player(F f) {
        for (auto& p : players)
            if (!f(p)) return;
    }
    CollapsingPlayer& fields(Pl& p) { return p.f; }
    int check_platform(Pl& p, CollapsingEntity&, const Hitbox*) { return p.on ? 1 : 0; }
    void break_loop() {}
    void play_sfx(std::uint16_t s) { sfx.push_back(s); }
    void destroy(CollapsingEntity& e) {
        destroyed = true;
        e = CollapsingEntity{};
    }
    PieceEntity& create_piece(CollapsingEntity&, std::int32_t x, std::int32_t y) {
        pieces.emplace_back();
        pieces.back().x = x;
        pieces.back().y = y;
        piece_create(pieces.back(), 2, c, *this);
        return pieces.back();
    }
    void piece_done(PieceEntity&) {}
    void draw_line(int, int, int, int, int, int, int, bool) { ++lines; }
    void draw_tic(const CollapsingStatic&, CollapsingEntity&, std::int32_t, std::int32_t) { ++tics; }
    void draw_wall_tic(PieceEntity&, std::int32_t, std::int32_t) {}
    void draw_tile(PieceEntity&, std::uint16_t, const std::int32_t*) { ++tiles_drawn; }
    std::uint16_t load_frames(const char*) { return 7; }
    void set_tic_animation(std::uint16_t) {}
    std::uint16_t get_sfx(const char* n) { return std::string(n)=="Stage/LedgeBreak.wav" ? 42 : 43; }
    int rand(int lo, int) { return lo; }
    bool piece_on_screen(PieceEntity&) { return on_screen; }
    void piece_destroy(PieceEntity& p) {
        piece_destroyed = true;
        p = PieceEntity{};
    }
    void run_state(CollapsingEntity& e, std::uint64_t cb) {
        if (cb==kStateLeft) collapse(e, c, *this, false);
        else if (cb==kStateRight) collapse(e, c, *this, true);
    }
    PieceStatic ps{0, 0xffff};
    void run_state(PieceEntity& p, std::uint64_t cb) {
        if (cb==kPieceWait) piece_wait(p, ps, c, *this);
        else if (cb==kPieceFall) piece_fall(p, c, *this);
        else if (cb==kPieceDraw) piece_draw_tile(p, *this);
    }
};

// AIZ1's first ledge: (7536, 1008), 96x64, type 1, respawning, delay 10.
CollapsingEntity make(Engine& g, std::uint8_t type) {
    for (int x = 0; x<6; ++x)
        for (int y = 0; y<4; ++y) g.layer[{468+x, 61+y}] = static_cast<std::uint16_t>(100+y*6+x);
    CollapsingEntity e;
    e.x = 7536 << 16;
    e.y = 1008 << 16;
    e.size_x = 96 << 16;
    e.size_y = 64 << 16;
    e.respawn = 1;
    e.target_layer = 3;
    e.type = type;
    e.delay = 10;
    CollapsingStatic s;
    create(e, nullptr, s, g.c, g);
    return e;
}

}  // namespace

int main() {
    CollapsingStatic s;
    static_load(s);
    assert(s.frames==0xffff&&s.sfx==0xffff&&s.table[0]==0x1c&&s.table[7]==0xc);
    {
        Engine g;
        stage_load(s, g.c, g);
        assert(s.frames==7&&s.sfx==42);
        g.c.scene_4c3404 = 4;
        stage_load(s, g.c, g);
        assert(s.sfx==43);
        g.c.scene_4c3404 = 0;
        stage_load(s, g.c, g);
    }

    // Create: snapped to 8px, the tiles read row by row, the layer's draw group, AIZ's fall factor, type 1 Right.
    {
        Engine g;
        CollapsingEntity e = make(g, 1);
        assert(e.x==(7536 << 16)&&e.y==(1008 << 16));
        assert(e.origin_x==(7536 << 16));
        assert(e.tiles[0]==100&&e.tiles[5]==105&&e.tiles[6]==106&&e.tiles[23]==123&&e.tiles[24]==0);
        assert(e.hitbox.left==-48&&e.hitbox.right==48&&e.hitbox.top==-48&&e.hitbox.bottom==32);
        assert(e.draw_group==5&&e.active==4&&e.fall_factor==0.75f);
        assert(e.state.callback==kStateRight);
        CollapsingEntity f = make(g, 0);
        assert(f.state.callback==kStateLeft);
        CollapsingEntity h;
        h.x = 0x123456;
        h.target_layer = 3;
        create(h, nullptr, s, g.c, g);
        assert(h.x==0x100000);
    }

    // A player standing on it starts the delay; after it the ledge breaks: 24 pieces, the right column first.
    {
        Engine g;
        CollapsingEntity e = make(g, 1);
        g.players.push_back({});
        g.players[0].f.x = 7530 << 16;
        g.players[0].f.on_ground = 1;
        update(e, s, g.c, g);
        assert(e.timer==0&&e.stood_pos==0);   // not on it yet
        g.players[0].on = true;
        update(e, s, g.c, g);
        assert(e.timer==10&&e.stood_pos==(7530 << 16));
        for (int i = 0; i<9; ++i) update(e, s, g.c, g);
        assert(e.timer==1&&g.pieces.empty());
        update(e, s, g.c, g);
        assert(g.pieces.size()==24&&g.sfx.size()==1&&g.sfx[0]==s.sfx);
        assert(e.active==2&&e.timer==0&&e.stood_pos==0&&!g.destroyed);
        // the top right tile breaks first, the bottom left last; pieces carry their tiles
        const PieceEntity& tr = g.pieces[5];
        const PieceEntity& bl = g.pieces[18];
        assert(tr.tile==105&&tr.tile_x==473&&tr.tile_y==61);
        assert(bl.tile==118&&bl.tile_x==468&&bl.tile_y==64);
        assert(tr.timer<bl.timer);
        assert(tr.timer==static_cast<std::int32_t>(((2*(6-5)-0+4)*3)*0.75f));   // column 6-i, doubled, minus the row, plus 4 rows
        assert(bl.timer==static_cast<std::int32_t>(((2*(6-0)-3+4)*3)*0.75f));
        assert(tr.x==((7536-48+8+80) << 16)&&tr.y==((1008-32+8) << 16));
        assert(tr.state.callback==kPieceWait&&tr.active==2&&tr.layer==3&&tr.update_range_x==0x400000);

        // the pieces clear their tiles once their timers run out and fall
        for (int f = 0; f<40; ++f)
            for (auto& p : g.pieces) piece_update(p, g);
        for (int x = 0; x<6; ++x)
            for (int y = 0; y<4; ++y) assert(g.get_tile(3, 468+x, 61+y)==0xffff);
        assert(g.pieces[5].state.callback==kPieceFall&&g.pieces[5].y>((1008-32+8) << 16));
        piece_draw(g.pieces[5], g.c, g);
        assert(g.tiles_drawn==1);

        // respawn: once off screen the tiles are written back
        update(e, s, g.c, g);
        assert(e.active==2);
        g.on_screen = false;
        update(e, s, g.c, g);
        assert(e.active==4&&g.get_tile(3, 468, 61)==100&&g.get_tile(3, 473, 64)==123);
    }

    // Without respawn the ledge is destroyed; a sidekick or a player in the air does not trigger it.
    {
        Engine g;
        CollapsingEntity e = make(g, 0);
        e.respawn = 0;
        e.delay = 0;
        g.players.push_back({});
        g.players[0].on = true;
        g.players[0].f.on_ground = 0;
        g.players[0].f.x = 1;
        update(e, s, g.c, g);
        assert(e.stood_pos==0&&g.pieces.empty());
        g.players[0].f.on_ground = 1;
        g.players[0].f.sidekick = 1;
        update(e, s, g.c, g);
        assert(e.stood_pos==0);
        g.players[0].f.sidekick = 0;
        update(e, s, g.c, g);   // delay 0: breaks at once
        assert(g.destroyed&&g.pieces.size()==24);
        // type 0: the left column first
        assert(g.pieces[0].timer<g.pieces[5].timer);
    }

    // A piece off screen while waiting clears its tile and is destroyed.
    {
        Engine g;
        PieceEntity p;
        piece_create(p, 2, g.c, g);
        p.timer = 5;
        p.tile_x = 2;
        p.tile_y = 3;
        g.layer[{2, 3}] = 9;
        g.on_screen = false;
        piece_update(p, g);
        assert(g.piece_destroyed&&g.get_tile(0, 2, 3)==0xffff);
        PieceEntity q;
        piece_create(q, 1, g.c, g);
        assert(q.state.callback==kPieceFall&&q.draw_state.callback==kPieceDraw&&q.update_range_x==0x100000&&q.spin==-8);
    }

    // Draw: four lines and four TicMarks, only in debug mode visible.
    {
        Engine g;
        CollapsingEntity e = make(g, 0);
        draw(e, s, g);
        assert(g.lines==4&&g.tics==4&&e.direction==2);
        update(e, s, g.c, g);
        assert(e.visible==0);
        g.c.has_debug = true;
        g.c.debug_flag = 1;
        update(e, s, g.c, g);
        assert(e.visible==1);
    }

    std::cout << "collapsing_platform: all checks passed\n";
    return 0;
}
