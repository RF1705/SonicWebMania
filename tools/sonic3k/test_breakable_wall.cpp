// Synthetic checks of breakable_wall.hpp: Create sets up an AIZ1 floor (2 x 7 tiles in the Platform layer, its top 18 px higher);
// a player rolling onto it breaks it into 14 pieces flung from its bottom middle, bounces up and gets no score in AIZ;
// a walking player, a sidekick and one hitting it from below do not; onlyKnux lets only Knuckles through; a thrown
// hammer breaks it for its thrower; the zone flags follow the folder; Draw outlines it in debug mode. HCZ2's side wall
// (type 0, 2 x 4 tiles): rolling fast, Knuckles, super Sonic and a dashing fire shield break it, gliding Knuckles
// slows down and drops, a slow roll pushes on it, a hammer breaks it from its side. AIZ2's ceiling (type 5): a jump
// into it breaks it at the player's speed, a fall or a walk does not. The burrowing floors (types 2 to 4, in no S3K scene):
// a roll onto type 2 breaks it and stops the fall, type 3 only on plane 1; type 4 breaks from below. ICZ2's cork floor
// (type 6, repeat 4): a roll onto it bounces back, keeps its tiles in the Scratch layer and lowers the wall 16 px; from
// below the player is put through it.
#include "breakable_wall.hpp"

#include <cassert>
#include <iostream>
#include <map>
#include <string>
#include <vector>

using namespace s3k_breakable_wall;

namespace {

struct Pl {
    WallPlayer f;
    int side = 0;
    bool touching = false;
};

struct Engine {
    std::map<std::pair<int, int>, std::uint16_t> layer;
    std::vector<Pl> players;
    std::vector<PieceEntity> pieces;
    std::vector<std::uint16_t> sfx;
    std::string folder = "3K_AIZ1";
    bool destroyed = false, hammer = false, fire_dash = false;
    std::int32_t hammer_x = 0;
    int scores = 0, lines = 0, tics = 0;
    WallStatic s;
    WallContext c;
    s3k_collapsing_platform::CollapsingContext cc;

    std::uint16_t get_tile(std::uint16_t, std::int32_t x, std::int32_t y) {
        auto it = layer.find({x, y});
        return it==layer.end() ? 0xffff : it->second;
    }
    void set_tile(std::uint16_t, std::int32_t x, std::int32_t y, std::uint16_t t) { layer[{x, y}] = t; }
    std::uint8_t layer_draw_group(std::uint16_t) { return 9; }
    std::uint16_t layer_id(const char* n) { return std::string(n)=="Far Plane" ? 4 : 5; }
    bool in_folder(const char* n) { return folder==n; }
    template <class F> void for_each_player(F f) {
        for (auto& p : players)
            if (!f(p)) return;
    }
    WallPlayer& fields(Pl& p) { return p.f; }
    int box(Pl& p, WallEntity&, const Hitbox*) { return p.side; }
    bool hammer_check(WallEntity&, int& thrower, std::int32_t& hx) {
        thrower = 0;
        hx = hammer_x;
        return hammer;
    }
    bool hammer_check(WallEntity&) { return hammer; }
    int stops = 0, copies = 0;
    void break_loop() { ++stops; }
    void copy_tile_layer(std::uint16_t, int, int, std::uint16_t, int, int, int, int) { ++copies; }
    bool touch(Pl& p, WallEntity&, const Hitbox*) { return p.touching; }
    int slot(Pl& p) { return static_cast<int>(&p - players.data()); }
    std::uint16_t shield_animation(std::uint16_t) { return fire_dash ? 2 : 0; }
    void set_animation(Pl& p, std::uint16_t, int anim) { p.f.animation = static_cast<std::uint16_t>(anim); }
    Pl& entity(int slot) { return players[slot]; }
    void combo_score(Pl&, std::int32_t, std::int32_t) { ++scores; }
    void play_sfx(std::uint16_t v) { sfx.push_back(v); }
    void destroy(WallEntity& e) {
        destroyed = true;
        e = WallEntity{};
    }
    PieceEntity& create_piece(WallEntity&, std::int32_t x, std::int32_t y) {
        pieces.emplace_back();
        pieces.back().x = x;
        pieces.back().y = y;
        return pieces.back();
    }
    void piece_done(PieceEntity&) {}
    std::int32_t atan2(std::int32_t x, std::int32_t y) { return x>=0 ? (y>=0 ? 32 : 224) : (y>=0 ? 96 : 160); }
    std::int32_t sin256(std::int32_t a) { return a<128 ? 181 : -181; }
    std::int32_t cos256(std::int32_t a) { return a<64||a>=192 ? 181 : -181; }
    void draw_line(int, int, int, int, int, int, int, bool) { ++lines; }
    void draw_tic(WallEntity&, std::int32_t, std::int32_t) { ++tics; }
    void draw_wall_tic(WallEntity&, std::int32_t, std::int32_t) { ++tics; }
    void draw_tile(WallEntity&, std::uint16_t, const std::int32_t*) {}
    std::uint16_t load_frames(const char*) { return 7; }
    void set_tic_animation(std::uint16_t) {}
    std::uint16_t get_sfx(const char* n) { return std::string(n)=="Stage/LedgeBreak.wav" ? 42 : 43; }
    void run_state(WallEntity& e, std::uint64_t cb) {
        if (cb==kStateFloor) state_floor(e, s, c, *this);
        else if (cb==kStateWall) state_wall(e, s, c, *this);
        else if (cb==kStateBurrow) state_burrow(e, s, c, *this);
        else if (cb==kStateBurrowUp) burrow_floor_up(e, s, c, *this);
        else if (cb==kStateCeiling) state_ceiling(e, s, c, *this);
        else if (cb==kStateCork) state_cork(e, s, c, *this);
        else if (cb==kDrawFloor||cb==kDrawWall||cb==kDrawCork) draw_floor(e, c, *this);
    }
};

// AIZ1's floor at (5120, 1112): type 1, 2 x 7 tiles in the Platform layer (targetLayer 2), topOffset 18.
WallEntity make(Engine& g) {
    WallEntity e;
    e.x = 5120 << 16;
    e.y = 1112 << 16;
    e.type = 1;
    e.size_x = 0x20000;
    e.size_y = 0x70000;
    e.layer = 2;
    e.top_offset = 18;
    create(e, g.c, g);
    return e;
}

void fill(Engine& g) {
    for (int y = 1112/16-4; y<1112/16+4; ++y)
        for (int x = 5120/16-1; x<5120/16+1; ++x) g.layer[{x, y}] = static_cast<std::uint16_t>(x*100+y);
}

Engine engine() {
    Engine g;
    g.c.zone_25e = 1;
    g.c.zone_25f = 3;
    g.c.zone_261 = 6;
    g.c.zone_242 = 1;
    g.c.zone_244 = 2;
    g.c.zone_248 = 3;
    g.c.zone_timer = 2;
    static_load(g.s);
    stage_load(g.s, g.c, g);
    static_update(g.s, g.c, g);
    return g;
}

Pl roller(int side) {
    Pl p;
    p.side = side;
    p.f.character = 1;
    p.f.animation = 0xf;
    p.f.vel_y = 0x40000;
    p.f.on_ground = 1;
    return p;
}

}  // namespace

int main() {
    {   // Create
        Engine g = engine();
        assert(g.s.no_score==1&&g.s.floors==1&&g.s.kind==1&&g.s.zone_set==1&&g.s.sfx==42);
        WallEntity e = make(g);
        assert(e.size_x==2&&e.size_y==7&&e.layer==3&&e.draw_group==4&&e.layer_group==4);
        assert(e.state.callback==kStateFloor&&e.draw_state.callback==kDrawFloor);
        assert(e.hitbox.left==-16&&e.hitbox.right==16&&e.hitbox.top==18-56&&e.hitbox.bottom==56);
        assert(e.gravity==0x3800&&e.active==4&&e.start_x==e.x&&e.visible==0);
        // the default size, FG High
        WallEntity f;
        f.type = 5;
        f.layer = 1;
        create(f, g.c, g);
        assert(f.size_x==2&&f.size_y==2&&f.layer==2&&f.layer_group==3&&f.state.callback==kStateCeiling);
    }
    {   // a rolling player breaks it
        Engine g = engine();
        fill(g);
        WallEntity e = make(g);
        g.players.push_back(roller(1));
        state_run(e.state, e, g);
        assert(g.destroyed&&g.pieces.size()==14&&g.sfx.size()==1&&g.sfx[0]==42&&g.scores==0);
        assert(g.players[0].f.vel_y==-0x30000&&g.players[0].f.on_ground==0);
        // the pieces sit on the tiles' centres, take their tiles, which are cleared
        assert(g.pieces[0].x==(5120-8)<<16&&g.pieces[0].y==(1112-48)<<16);
        assert(g.pieces[13].x==(5120+8)<<16&&g.pieces[13].y==(1112+48)<<16);
        assert(g.pieces[0].tile==static_cast<std::uint16_t>((5120/16-1)*100+(1112-56)/16));
        assert((g.layer[{5120/16-1, (1112-56)/16}]==0xffff));
        assert(g.pieces[0].draw_group==6&&g.pieces[0].gravity==0x2000);
        // flung outward and up from the bottom middle
        assert(g.pieces[0].vel_x<0&&g.pieces[13].vel_x>0&&g.pieces[0].vel_y<0);
    }
    {   // walking, a sidekick, from below: nothing
        for (int k = 0; k<3; ++k) {
            Engine g = engine();
            WallEntity e = make(g);
            Pl p = roller(k==2 ? 4 : 1);
            if (k==0) p.f.animation = 5;
            if (k==1) p.f.sidekick = 1;
            g.players.push_back(p);
            state_run(e.state, e, g);
            assert(!g.destroyed&&g.pieces.empty());
        }
    }
    {   // onlyKnux: Sonic not, Knuckles walking yes (outside AIZ, with a score)
        Engine g = engine();
        g.folder = "3K_MGZ";
        g.s.zone_set = 0;
        static_update(g.s, g.c, g);
        assert(g.s.no_score==0&&g.s.kind==3);
        WallEntity e = make(g);
        e.only_knux = 1;
        g.players.push_back(roller(1));
        state_run(e.state, e, g);
        assert(!g.destroyed);
        g.players[0].f.character = 4;
        g.players[0].f.animation = 5;
        state_run(e.state, e, g);
        assert(g.destroyed&&g.scores==0);   // kind 3: no score
        assert(g.pieces[0].gravity==0x2000);
    }
    {   // LBZ: no floors break; the hammer does
        Engine g = engine();
        g.folder = "3K_LBZ1";
        g.s.zone_set = 0;
        static_update(g.s, g.c, g);
        assert(g.s.floors==0&&g.s.kind==2);
        WallEntity e = make(g);
        g.players.push_back(roller(1));
        state_run(e.state, e, g);
        assert(!g.destroyed);
        g.hammer = true;
        state_run(e.state, e, g);
        assert(g.destroyed&&g.players[0].f.vel_y==0x40000);
    }
    {   // the debug draw
        Engine g = engine();
        WallEntity e = make(g);
        state_run(e.draw_state, e, g);
        assert(g.lines==4&&g.tics==4);
        e.wrap_flag = 1;
        state_run(e.draw_state, e, g);
        assert(g.lines==4);
        g.c.debug_flag = 1;
        state_run(e.state, e, g);
        assert(e.visible==1);
    }
    {   // HCZ2's side wall at (2128, 1568)
        auto wall = [](Engine& g) {
            WallEntity e;
            e.x = 2128 << 16;
            e.y = 1568 << 16;
            e.type = 0;
            e.size_x = 0x20000;
            e.size_y = 0x40000;
            e.layer = 4;
            create(e, g.c, g);
            return e;
        };
        auto roller = [](std::int32_t speed) {
            Pl p;
            p.touching = true;
            p.side = 2;
            p.f.character = 1;
            p.f.on_ground = 1;
            p.f.animation = 0xf;
            p.f.ground_vel = speed;
            p.f.x = 2100 << 16;
            return p;
        };
        {
            Engine g = engine();
            g.folder = "3K_HCZ2";
            WallEntity e = wall(g);
            assert(e.state.callback==kStateWall&&e.draw_state.callback==kDrawWall&&e.layer==2);
            assert(e.hitbox.left==-16&&e.hitbox.top==-32&&e.hitbox.bottom==32);
            g.players.push_back(roller(0x48000));
            state_run(e.state, e, g);
            assert(g.destroyed&&g.pieces.size()==8&&g.sfx.size()==1&&g.scores==0);
            assert(g.players[0].f.ground_vel==0x48000);   // rolls on
            assert(g.pieces[0].vel_x<0);                  // from its right edge: away from the player's side
        }
        {   // too slow: pushes on it
            Engine g = engine();
            WallEntity e = wall(g);
            g.players.push_back(roller(-0x47fff));
            state_run(e.state, e, g);
            assert(!g.destroyed&&g.players[0].f.pushing==1);
            g.players[0].f.ground_vel = -0x48000;   // either way
            g.players[0].f.sidekick = 1;            // never a sidekick
            state_run(e.state, e, g);
            assert(!g.destroyed);
            g.players[0].f.sidekick = 0;
            g.players[0].touching = false;          // not touching
            state_run(e.state, e, g);
            assert(!g.destroyed);
        }
        {   // walking: Knuckles, super Sonic and a dashing fire shield break it; plain Sonic not
            for (int k = 0; k<4; ++k) {
                Engine g = engine();
                WallEntity e = wall(g);
                Pl p = roller(0);
                p.f.animation = 1;
                if (k==0) p.f.character = 4;
                if (k==1) p.f.super_state = 2;
                if (k==2) {
                    p.f.shield = 3;
                    g.fire_dash = true;
                }
                g.players.push_back(p);
                state_run(e.state, e, g);
                assert(g.destroyed==(k<3));
            }
        }
        {   // gliding Knuckles slows down and drops
            Engine g = engine();
            WallEntity e = wall(g);
            Pl p = roller(0);
            p.f.character = 4;
            p.f.on_ground = 0;
            p.f.animation = 0x47;
            p.f.vel_x = 0x40000;
            p.f.ability_speed = 0x40000;
            g.players.push_back(p);
            state_run(e.state, e, g);
            const WallPlayer& k = g.players[0].f;
            assert(g.destroyed&&k.vel_x==0x30000&&k.ability_speed==0x30000);
            assert(k.animation==0x48&&k.state.callback==kGlideDrop);
        }
        {   // a hammer thrown from the right
            Engine g = engine();
            WallEntity e = wall(g);
            g.hammer = true;
            g.hammer_x = 2200 << 16;
            g.players.push_back(roller(0x60000));
            state_run(e.state, e, g);
            assert(g.destroyed&&g.pieces.size()==8&&g.players[0].f.pushing==1);   // the roller is boxed
            assert(g.pieces[0].vel_x>0);
        }
        {   // shown with the wrap flag
            Engine g = engine();
            WallEntity e = wall(g);
            e.wrap_flag = 1;
            state_run(e.state, e, g);
            assert(e.visible==1);
        }
    }
    {   // AIZ2's ceiling at (576, 824): type 5, 2 x 7, topOffset 24
        auto ceiling = [](Engine& g) {
            WallEntity e;
            e.x = 576 << 16;
            e.y = 824 << 16;
            e.type = 5;
            e.size_x = 0x20000;
            e.size_y = 0x70000;
            e.layer = 2;
            e.top_offset = 24;
            create(e, g.c, g);
            return e;
        };
        for (int k = 0; k<4; ++k) {
            Engine g = engine();
            WallEntity e = ceiling(g);
            assert(e.state.callback==kStateCeiling&&e.draw_state.callback==kDrawFloor);
            Pl p = roller(4);
            p.f.on_ground = 0;
            p.f.vel_y = k==1 ? 0x10000 : -0x60000;   // 1: falling
            if (k==2) p.f.animation = 1;              // walking off a ledge into it
            if (k==3) e.only_knux = 1;                // Knuckles only
            g.players.push_back(p);
            state_run(e.state, e, g);
            assert(g.destroyed==(k==0));
            if (k==0) assert(g.pieces.size()==14&&g.players[0].f.vel_y==-0x60000&&g.stops==1&&g.scores==0);
        }
        Engine g = engine();
        WallEntity e = ceiling(g);
        g.hammer = true;   // a thrown hammer
        state_run(e.state, e, g);
        assert(g.destroyed&&g.sfx.size()==1);
    }
    {   // the burrowing floors
        auto burrow = [](Engine& g, int type) {
            WallEntity e;
            e.x = 1000 << 16;
            e.y = 1000 << 16;
            e.type = static_cast<std::uint8_t>(type);
            e.size_x = 0x20000;
            e.size_y = 0x40000;
            create(e, g.c, g);
            return e;
        };
        for (int k = 0; k<3; ++k) {
            Engine g = engine();
            WallEntity e = burrow(g, k==2 ? 3 : 2);
            assert(e.state.callback==kStateBurrow);
            Pl p = roller(1);
            p.f.on_ground = 0;
            if (k==1) p.f.animation = 1;   // not rolling
            g.players.push_back(p);
            state_run(e.state, e, g);
            assert(g.destroyed==(k==0));
            if (k==0) assert(g.pieces.size()==2&&g.players[0].f.vel_y==0&&g.scores==1&&g.stops==1);
        }
        Engine g = engine();
        WallEntity e = burrow(g, 4);
        assert(e.state.callback==kStateBurrowUp);
        Pl p = roller(4);
        p.f.vel_y = -0x50000;
        g.players.push_back(p);
        state_run(e.state, e, g);
        assert(g.destroyed&&g.pieces.size()==4&&g.players[0].f.vel_y==-0x50000);
    }
    {   // ICZ2's cork floor at (12336, 1560): type 6, 2 x 7, repeat 4, topOffset 14
        auto cork_floor = [](Engine& g) {
            WallEntity e;
            e.x = 12336 << 16;
            e.y = 1560 << 16;
            e.type = 6;
            e.size_x = 0x20000;
            e.size_y = 0x70000;
            e.layer = 2;
            e.repeat = 4;
            e.top_offset = 14;
            create(e, g.c, g);
            return e;
        };
        {
            Engine g = engine();
            g.folder = "3K_ICZ2";
            g.s.zone_set = 0;
            static_update(g.s, g.c, g);
            assert(g.s.no_score==0&&g.s.kind==4);
            g.s.scratch = 9;
            WallEntity e = cork_floor(g);
            assert(e.state.callback==kStateCork&&e.draw_state.callback==kDrawCork);
            const std::int32_t y = e.y;
            Pl p = roller(1);
            p.touching = true;
            p.f.on_ground = 0;
            p.f.collision_plane = 1;
            p.f.vel_y = 0x40000;
            p.f.player_id = 1;
            g.players.push_back(p);
            state_run(e.state, e, g);
            assert(!g.destroyed&&e.repeat==3&&e.y==y+(16 << 16)&&e.layers_broken==1&&e.top_offset==7);
            assert(g.copies==2&&g.pieces.size()==14&&g.players[0].f.vel_y==-0x30000);
            for (int n = 0; n<3; ++n) {
                g.players[0].f.vel_y = 0x40000;   // landing again
                state_run(e.state, e, g);
            }
            assert(!g.destroyed&&e.repeat==0);
            g.players[0].f.vel_y = 0x40000;
            state_run(e.state, e, g);
            assert(g.destroyed);
        }
        {   // from below: through it
            Engine g = engine();
            WallEntity e = cork_floor(g);
            Pl p = roller(4);
            p.touching = true;
            p.f.on_ground = 0;
            p.f.collision_plane = 1;
            p.f.vel_y = -0x50000;
            p.f.y = 1600 << 16;
            g.players.push_back(p);
            state_run(e.state, e, g);
            const WallPlayer& q = g.players[0].f;
            assert(!g.destroyed&&q.state.callback==kStateCorkPass&&q.vel_y==0x2'0000&&q.y==(1608 << 16));
            assert(q.ground_vel==0x40000&&q.vel_x==0&&q.animation==0xf);
            g.players[0].f.collision_plane = 2;   // not on its plane
            g.players[0].f.state.callback = 0;
            state_run(e.state, e, g);
            assert(g.players[0].f.state.callback==0);
        }
    }
    std::cout << "breakable wall: ok\n";
    return 0;
}
