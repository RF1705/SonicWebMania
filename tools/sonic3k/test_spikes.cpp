// Synthetic checks of spikes.hpp (the Spikes object): Create's shapes, the movement, the side checks and the hurt.
#include "spikes.hpp"

#include <cassert>
#include <iostream>
#include <vector>

using namespace s3k_spikes;

namespace {

struct Engine {
    std::vector<SpikesPlayer>* players = nullptr;
    int side = 0, hurts = 0;
    std::vector<int> sounds, stopped;
    void play_sfx(std::uint16_t s) { sounds.push_back(s); }
    void stop_sfx(std::uint16_t s) { stopped.push_back(s); }
    void set_animation(SpikesPlayer& p, std::uint16_t, std::uint16_t anim) { p.animation = anim; }
    template <class F> void for_each_player(F f) {
        for (auto& p : *players) f(p);
    }
    int check_box(SpikesPlayer&, const SpikesEntity&) { return side; }
    void player_hurt(SpikesPlayer& p) {
        ++hurts;
        state_set(p.state, kStateHurt, 0);
    }
};

SpikesContext context() {
    SpikesContext c;
    c.draw_group_low = 2;
    c.draw_group_high = 6;
    c.player_class = 7;
    c.sfx_move = 1;
    c.sfx_spike = 2;
    c.sfx_hurt = 3;
    return c;
}

}  // namespace

int main() {
    const SpikesContext c = context();
    // Type 0: four spikes up; 1 down (flipped); 2 right, 3 left.
    {
        SpikesEntity e;
        e.count = 4;
        create(e, 0, c);
        assert(e.type==1&&e.vel_y==-0x80000&&e.direction==0&&e.hitbox_left==-32&&e.hitbox_right==32&&e.hitbox_top==-16);
        assert(e.update_range_x==0xa00000&&e.draw_group==2&&e.active==4&&e.visible==1);
        SpikesEntity d;
        d.count = 2;
        d.plane_filter = 3;
        create(d, 1, c);
        assert(d.type==4&&d.vel_y==0x80000&&d.direction==2&&d.draw_group==6);
        SpikesEntity r;
        r.count = 2;
        create(r, 2, c);
        assert(r.type==3&&r.vel_x==0x80000&&r.hitbox_top==-16&&r.hitbox_right==16);
        SpikesEntity l;
        create(l, 3, c);
        assert(l.type==2&&l.vel_x==-0x80000&&l.direction==1);
    }
    // A moving one starts drawn in, then moves out in four steps of 8 px when its timer comes, and back in.
    {
        SpikesEntity e;
        e.count = 2;
        e.moving = 1;
        e.y = 0x1000000;
        create(e, 0, c);
        assert(e.move_state==1&&e.y==0x1200000);
        std::vector<SpikesPlayer> none;
        Engine g;
        g.players = &none;
        SpikesContext t = c;
        t.zone_timer = 0x40;   // the wrong half for stagger 0
        update(e, t, g);
        assert(e.move_state==1);
        t.zone_timer = 0x80;
        e.on_screen = 1;
        update(e, t, g);
        assert(e.move_state==2&&g.sounds.size()==1);
        for (int i = 0; i<5; ++i) update(e, t, g);
        assert(e.move_state==3&&e.move_offset==0x200000&&e.y==0x1000000);
    }
    // A player landing on the points is hurt (knocked away from the spikes' x); on the side of upright ones not.
    {
        SpikesEntity e;
        e.count = 2;
        e.x = 0x1000000;
        create(e, 0, c);
        std::vector<SpikesPlayer> ps(1);
        ps[0].class_id = 7;
        ps[0].interaction = 1;
        ps[0].x = 0x1100000;
        ps[0].vel_y = 0x40000;
        Engine g;
        g.players = &ps;
        g.side = 2;
        update(e, c, g);
        assert(g.hurts==0&&ps[0].field_218==1);
        g.side = 1;
        update(e, c, g);
        assert(g.hurts==1&&ps[0].vel_x==0x20000&&ps[0].state.callback==kStateHurt&&(ps[0].field_21c&1));
        assert(g.sounds.empty());   // the hurt's own sound: no spike sound without a shield
        update(e, c, g);
        assert(g.hurts==1);   // already hurt
        // with a shield: the spike sound in place of the hurt one
        ps[0].state = StateSlot();
        ps[0].shield = 1;
        update(e, c, g);
        assert(g.hurts==2&&g.stopped.size()==1&&g.stopped[0]==3&&g.sounds.size()==1&&g.sounds[0]==2);
    }
    // The draw: three spikes, one sprite of two and the odd one 16 px back.
    {
        SpikesEntity e;
        e.count = 3;
        e.x = 0x1000000;
        create(e, 0, c);
        std::vector<std::int32_t> xs;
        draw(e, [&](int a, std::int32_t x, std::int32_t) { assert(a==0); xs.push_back(x); });
        assert(xs.size()==2&&xs[0]==0x1000000-0x180000+0x100000&&xs[1]==xs[0]+0x100000);
    }
    std::cout << "spikes ok\n";
}
