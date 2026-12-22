// Synthetic checks of spring.hpp: the springs' types and speeds, launches up, down, sideways and diagonally, the
// sound timer and the plane swap.
#include "spring.hpp"

#include <cassert>
#include <iostream>
#include <vector>

using namespace s3k_spring;

namespace {

struct Engine {
    std::vector<SpringPlayer> players;
    int box = 0, platform = 0, touch = 0, sounds = 0, anim = -1, player_anim = -1, platforms = 0;
    void set_animation(std::uint16_t, std::uint16_t a) { anim = a; }
    void set_player_animation(SpringPlayer& p, std::uint16_t, std::uint16_t a) { p.animation = a, player_anim = a; }
    void play_sfx(std::uint16_t) { ++sounds; }
    void process_animation(SpringEntity&) {}
    template <class F> void for_each_player(F f) {
        for (auto& p : players) f(p);
    }
    int check_box(SpringPlayer&, const Hitbox&) { return box; }
    bool check_platform(SpringPlayer&, const Hitbox&) { ++platforms; return platform!=0; }
    bool check_touch(SpringPlayer&, const Hitbox&) { return touch!=0; }
};

SpringContext context() {
    SpringContext c;
    c.draw_group_low = 2, c.draw_group_high = 5;
    c.tile_mode = 0;
    return c;
}

SpringEntity spring(int type, int flip, Engine& g, std::int16_t vo = 0) {
    SpringEntity e;
    e.type = type, e.flip_flag = flip, e.vel_override = vo, e.interaction = 1;
    create(e, 0, 0, context(), g);
    e.frame_count = 3;
    return e;
}

SpringPlayer player() {
    SpringPlayer p;
    p.animation = 5;
    p.state.callback = kStateGround;
    p.on_ground = 1;
    return p;
}

}  // namespace

int main() {
    const SpringContext c = context();
    // Create: the types and their speeds, the direction from the flip flag, the data's type and flag.
    {
        Engine g;
        SpringEntity e = spring(0, 0, g);
        assert(e.vel_y==-0xa0000&&e.state.callback==kStateVertical&&e.hitbox_top==-8&&e.active==4&&e.draw_group==2);
        e = spring(1, 1, g);
        assert(e.vel_y==0x100000&&e.direction==1&&g.anim==1);
        e = spring(3, 1, g);
        assert(e.vel_x==-0x100000&&e.state.callback==kStateHorizontal&&e.hitbox_left==-8);
        e = spring(4, 3, g);
        assert(e.vel_x==-0x74000&&e.vel_y==0x74000&&e.state.callback==kStateDiagonal);
        e = spring(7, 0, g);  // modulo 6: type 1
        assert(e.type==1&&e.vel_y==-0x100000);
        e = spring(0, 0, g, 12);
        assert(e.vel_y==-0xc0000);
        SpringEntity d;
        d.plane_filter = 3;
        create(d, 0x0102, 0, c, g);
        assert(d.type==2&&d.flip_flag==1&&d.direction==1&&d.vel_x==-0xa0000&&d.draw_group==5);
        SpringEntity w;
        SpringContext cw = c;
        cw.screen_wrap = true;
        create(w, 0, 0, cw, g);
        assert(w.active==2);
        SpringEntity ed;
        SpringContext ce = c;
        ce.in_editor = true;
        create(ed, 0, 0, ce, g);
        assert(ed.draw_fx==1&&ed.state.callback==0);
    }
    // Up: the box's top launches with the spring animation, the sound once in 8 frames.
    {
        Engine g;
        SpringEntity e = spring(1, 0, g);
        e.swap = 2;
        g.players.push_back(player());
        g.box = 1;
        update(e, c, g);
        SpringPlayer& p = g.players[0];
        assert(p.vel_y==-0x100000&&p.on_ground==0&&p.state.callback==kStateAir&&p.animation==0x11);
        assert(p.prev_animation==5&&p.rotation==0x100&&p.collision_plane==1&&e.anim_speed==0x80&&e.frame_id==1);
        assert(g.sounds==1&&e.timer==8);
        p.on_ground = 1;
        update(e, c, g);
        assert(g.sounds==1&&e.timer==7);
        // A side of the box does not; a player standing still on its face (touch) does.
        g.box = 3;
        p.vel_y = 0;
        update(e, c, g);
        assert(p.vel_y==0);
        g.box = 0, g.touch = 1;
        p.on_ground = 1;
        update(e, c, g);
        assert(p.vel_y==-0x100000);
        g.touch = 0;
        // The twirl; a carried player stays carried, without the animation.
        e.twirl = 1;
        p = player();
        g.box = 1;
        update(e, c, g);
        assert(p.animation==0x1c);
        p = player();
        p.direction = 1;
        update(e, c, g);
        assert(p.animation==0x38);
        p = player();
        p.state.callback = kStateCarried2;
        p.animation = 9;
        update(e, c, g);
        assert(p.state.callback==kStateCarried&&p.animation==9&&p.prev_animation==9);
        // Another plane, or the spring's +0x4c clear: nothing.
        p = player();
        e.plane_filter = 2;
        update(e, c, g);
        assert(p.vel_y==0);
        e.plane_filter = 0, e.interaction = 0;
        update(e, c, g);
        assert(p.vel_y==0);
    }
    // passThrough and the platform types use the platform check (0xff only for a player rising fast).
    {
        Engine g;
        SpringEntity e = spring(0, 0, g);
        g.players.push_back(player());
        e.pass_through = 1;
        g.platform = 1;
        update(e, c, g);
        assert(g.platforms==1&&g.players[0].vel_y==-0xa0000);
        e.pass_through = 0, e.type = 0xff;
        g.players[0].vel_y = -0x40000;
        update(e, c, g);
        assert(g.platforms==1);
        g.players[0].vel_y = -0x60000;
        update(e, c, g);
        assert(g.platforms==2);
    }
    // Down: the box's bottom; a roll is not lifted without the gravity turned.
    {
        Engine g;
        SpringEntity e = spring(0, 1, g);
        SpringPlayer p = player();
        p.on_ground = 0;
        p.animation = 0xf;
        p.jump_offset = 0x50000;
        g.players.push_back(p);
        g.box = 4;
        update(e, c, g);
        assert(g.players[0].vel_y==0xa0000&&g.players[0].y==0&&g.players[0].animation==0xf&&g.player_anim==-1);
    }
    // Sideways: the box's side or a touch standing still; the control lock and the facing.
    {
        Engine g;
        SpringEntity e = spring(2, 0, g);
        SpringPlayer p = player();
        p.vel_x = 0x20000;
        p.animation = 0x13;
        g.players.push_back(p);
        g.box = 3;
        update(e, c, g);
        SpringPlayer& q = g.players[0];
        assert(q.vel_x==0xa0000&&q.ground_vel==0xa0000&&q.control_lock==0x10&&q.direction==0&&q.animation==5);
        assert(q.state.callback==kStateGround);
        SpringEntity l = spring(2, 1, g);
        q = player();
        q.collision_mode = 2;
        g.box = 2;
        update(l, c, g);
        assert(q.vel_x==-0xa0000&&q.ground_vel==0xa0000&&q.direction==1);
        // onGround springs only take players on the ground.
        l.on_ground = 1;
        q = player();
        q.on_ground = 0;
        update(l, c, g);
        assert(q.vel_x==0);
    }
    // Diagonal: both speeds, an eighth faster with a shield of 5 or more; not for a player rising steeply.
    {
        Engine g;
        SpringEntity e = spring(5, 1, g);
        SpringPlayer p = player();
        p.shield = 5;
        g.players.push_back(p);
        g.touch = 1;
        update(e, c, g);
        SpringPlayer& q = g.players[0];
        assert(q.vel_x==-0xb4000-0xb4000/8&&q.vel_y==-0xb4000&&q.direction==1&&q.animation==0x11&&q.state.callback==kStateAir);
        q = player();
        q.on_ground = 0, q.vel_x = 0x10000, q.vel_y = -0x40000;
        update(e, c, g);
        assert(q.vel_y==-0x40000);
        SpringEntity down = spring(4, 2, g);
        q = player();
        q.animation = 0x13;
        update(down, c, g);
        assert(q.vel_y==0x74000&&q.animation==5&&q.direction==0);
    }
    std::cout << "spring: all checks passed\n";
    return 0;
}
