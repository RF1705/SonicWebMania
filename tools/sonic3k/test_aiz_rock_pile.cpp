// Synthetic checks of aiz_rock_pile.hpp and debris.hpp: the pile's sizes, its pushing, the smashes into pieces, and
// the pieces' fall.
#include "aiz_rock_pile.hpp"
#include "debris.hpp"

#include <cassert>
#include <iostream>
#include <vector>

using namespace s3k_rock_pile;

namespace {

struct Engine {
    std::vector<RockPlayer>* players = nullptr;
    int side = 0, anim = -1, frame = -1, resets = 0, frame_now = 0;
    bool hammer = false, broke = false, gone = false;
    std::vector<int> sounds;
    std::vector<Piece> pieces;
    std::vector<std::pair<std::int32_t, std::int32_t>> at;
    void set_animation(std::uint16_t, std::uint16_t a, std::int32_t f) { anim = a, frame = f; }
    void set_player_animation(RockPlayer& p, std::uint16_t, std::uint16_t a) { p.animation = a; }
    void set_debris_animation(Piece&, std::uint16_t, std::uint16_t) {}
    Piece& create_debris(std::int32_t x, std::int32_t y) {
        at.emplace_back(x, y);
        pieces.emplace_back();
        return pieces.back();
    }
    void play_sfx(std::uint16_t s) { sounds.push_back(s); }
    void reset_self() { ++resets; }
    template <class F> void for_each_player(F f) {
        for (auto& p : *players) {
            if (!f(p)) { broke = true; return; }
        }
    }
    int check_box(RockPlayer&) { return side; }
    int shield_animation(RockPlayer&) { return 0; }
    bool super_hammer(std::int32_t&, std::int32_t&) { return hammer; }
    // the debris
    void clear_animators(s3k_debris::DebrisEntity&) {}
    void process_animation(s3k_debris::DebrisEntity&) {}
    int frame_id(s3k_debris::DebrisEntity&) { return frame_now; }
    void destroy(s3k_debris::DebrisEntity&) { gone = true; }
    bool run_state(s3k_debris::DebrisEntity&, std::uint64_t) { return true; }
    void check_players(s3k_debris::DebrisEntity&) {}
    bool on_screen(s3k_debris::DebrisEntity&) { return true; }
    int layer_height() { return 0; }
};

RockPileContext context() {
    RockPileContext c;
    c.act = 0;
    c.draw_group = 2;
    c.debris_group = 6;
    c.sfx_break = 1;
    c.sfx_push = 2;
    return c;
}

RockPileEntity pile(int size, std::int32_t x = 0x1000000) {
    RockPileEntity e;
    e.x = x, e.y = 0x400000, e.size = size;
    Engine g;
    create(e, context(), g);
    return e;
}

}  // namespace

int main() {
    const RockPileContext c = context();
    // Create: the frame by act and size; the pieces and tables by size.
    {
        RockPileEntity e;
        e.size = 2;
        Engine g;
        RockPileContext c1 = c;
        c1.act = 1;
        create(e, c1, g);
        assert(g.anim==0&&g.frame==8&&e.size==8&&e.offsets==0x134&&e.speeds_left==0x1f4);
        assert(e.active==4&&e.visible==1&&e.draw_group==2&&e.update_range_x==0x800000);
        assert(pile(0).size==4&&pile(1).size==5&&pile(0).speeds_top==0x24&&pile(1).speeds_right==0xd4);
    }
    // A roll into its side at speed smashes it: four pieces from the right, the player's movement kept.
    {
        RockPileEntity e = pile(0);
        e.smash_sides = 1;
        std::vector<RockPlayer> ps(1);
        ps[0].character = 1, ps[0].animation = 0xf, ps[0].ground_vel = -0x60000, ps[0].on_ground = 1;
        ps[0].x = 0x1100000, ps[0].vel_x = -0x60000;
        Engine g;
        g.players = &ps;
        g.side = 3;
        update(e, c, g);
        assert(g.pieces.size()==4&&g.resets==1&&g.broke&&g.sounds==std::vector<int>{1});
        assert(g.at[0]==std::make_pair(0x1000000-0x40000, 0x400000-0x40000));
        assert(g.pieces[0].vel_x==-0x30000&&g.pieces[0].vel_y==-0x30000&&g.pieces[0].gravity==0x1800);
        assert(g.pieces[0].draw_group==6&&ps[0].ground_vel==-0x60000&&ps[0].vel_x==-0x60000);
    }
    // Too slow, or walking: only solid.
    {
        RockPileEntity e = pile(0);
        e.smash_sides = 1;
        std::vector<RockPlayer> ps(1);
        ps[0].character = 1, ps[0].animation = 0xf, ps[0].ground_vel = 0x47fff, ps[0].on_ground = 1;
        Engine g;
        g.players = &ps;
        g.side = 2;
        update(e, c, g);
        assert(g.pieces.empty()&&!g.broke);
        ps[0].animation = 0x14, ps[0].ground_vel = 0x60000;
        update(e, c, g);
        assert(g.pieces.empty());
    }
    // Knuckles smashes any side; a sidekick never does.
    {
        RockPileEntity e = pile(1);
        e.smash_sides = 1;
        std::vector<RockPlayer> ps(1);
        ps[0].character = 4, ps[0].x = 0x0f00000;
        Engine g;
        g.players = &ps;
        g.side = 2;
        ps[0].sidekick = 1;
        update(e, c, g);
        assert(g.pieces.empty());
        ps[0].sidekick = 0;
        update(e, c, g);
        assert(g.pieces.size()==5&&g.pieces[0].vel_x==0x2c000);  // from the left
    }
    // Only Knuckles: Sonic's roll does nothing.
    {
        RockPileEntity e = pile(0);
        e.smash_sides = 1, e.only_knux = 1;
        std::vector<RockPlayer> ps(1);
        ps[0].character = 1, ps[0].animation = 0xf, ps[0].ground_vel = 0x60000, ps[0].on_ground = 1;
        Engine g;
        g.players = &ps;
        g.side = 2;
        update(e, c, g);
        assert(g.pieces.empty());
    }
    // A roll onto its top: the top speeds and a bounce.
    {
        RockPileEntity e = pile(2);
        e.smash_top = 1;
        std::vector<RockPlayer> ps(1);
        ps[0].character = 1, ps[0].animation = 0xf, ps[0].vel_y = 0x50000;
        Engine g;
        g.players = &ps;
        g.side = 1;
        update(e, c, g);
        assert(g.pieces.size()==8&&ps[0].vel_y==-0x30000&&ps[0].on_ground==0&&g.pieces[0].vel_x==-0x30000);
    }
    // Pushing: one px each 17 frames, the sound each 34, the player along; stopping at its range.
    {
        RockPileEntity e = pile(0);
        e.pushable = 2;
        std::vector<RockPlayer> ps(1);
        ps[0].character = 1, ps[0].animation = 0x14, ps[0].x = 0x0f00000;
        Engine g;
        g.players = &ps;
        g.side = 2;
        for (int i = 0; i<100; ++i) update(e, c, g);
        assert(e.x==0x1020000&&e.push_timer==100&&ps[0].x==0x0f20000);
        assert(g.sounds.size()==1);  // frame 0 (from frame 34 on it stands at its range's end: no sound)
        ps[0].animation = 0;
        update(e, c, g);
        assert(e.push_timer==0);
    }
    // The pieces: created moving, falling by their gravity, gone at frame 0x39 or off screen.
    {
        s3k_debris::DebrisEntity d;
        s3k_debris::DebrisContext dc;
        dc.draw_group = 6;
        Engine g;
        s3k_debris::create(d, 2, dc, g);
        assert(d.type==2&&d.active==2&&d.state.callback==s3k_debris::kStateMove&&d.draw_fx==3&&d.animating==1);
        d.vel_y = -0x30000, d.gravity = 0x1800;
        s3k_debris::update(d, dc, g);
        assert(d.y==-0x30000&&d.vel_y==-0x2e800&&!g.gone);
        g.frame_now = 0x39;
        s3k_debris::update(d, dc, g);
        assert(g.gone);
    }
    std::cout << "test_aiz_rock_pile: ok\n";
    return 0;
}
