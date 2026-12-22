#include "player_hurt.hpp"
#include <cassert>
#include <iostream>
#include <vector>
using namespace s3k_player_hurt;

namespace {
struct Eng {
    std::uint16_t cls = 0;
    std::vector<int> calls;   // 1 slot, 2 class, 3 reset, 4 animation, 5/6 ring loss, 7 sfx
    std::int32_t lost = -1;
    std::uint16_t sfx = 0;
    std::uint16_t entity_slot() { calls.push_back(1); return 0; }
    std::uint16_t entity_class(std::uint16_t) { calls.push_back(2); return cls; }
    void reset_entity(std::uint16_t) { calls.push_back(3); }
    void set_animation(std::uint16_t, std::uint16_t a, bool, std::int32_t) { calls.push_back(4); assert(a==ANI_HURT); }
    void lose_rings(bool hyper, std::int32_t rings, std::uint8_t, std::uint8_t) { calls.push_back(hyper ? 6 : 5); lost = rings; }
    void play_sfx(std::uint16_t s) { calls.push_back(7); sfx = s; }
};

struct World {
    std::int32_t got_hit[4] = {0, 0, 0, 0}, cool_bonus[4] = {0, 0, 0, 0};
    Context c;
    World() {
        c.player_count = 2;
        c.shield_class = 0x40;
        c.sfx_lose_rings = 11;
        c.sfx_hurt = 12;
        c.got_hit = got_hit;
        c.cool_bonus = cool_bonus;
        c.air_tile_collisions = 1;
    }
};
}  // namespace

int main() {
    {   // Rings: all lost, knocked up, blinking; the cool bonus drops by 1000.
        World w;
        w.cool_bonus[0] = 10000;
        Player p;
        p.rings = 42;
        p.on_ground = 1;
        p.vx = 0x20000;
        Eng e;
        hurt(p, w.c, e);
        assert(p.state.callback==STATE_HURT && p.state_input.callback==STATE_INPUT);
        assert(p.rings==0 && p.ring_extra_life==100 && e.lost==42 && e.sfx==11);
        assert(p.vy==-0x40000 && p.on_ground==0 && p.blink_timer==120 && p.tile_collisions==1);
        assert(w.got_hit[0]==1 && w.cool_bonus[0]==9000);
        assert((e.calls==std::vector<int>{1, 2, 4, 5, 7}));
    }
    {   // A shield takes the hit (the Shield entity is removed); under water the speed is halved.
        World w;
        Player p;
        p.shield = 2;
        p.rings = 10;
        p.underwater = 1;
        p.vx = -0x20000;
        Eng e;
        e.cls = 0x40;
        hurt(p, w.c, e);
        assert(p.shield==0 && p.rings==10 && e.sfx==12);
        assert(p.vx==-0x10000 && p.vy==-0x20000);
        assert((e.calls==std::vector<int>{1, 2, 3, 4, 7}));
    }
    {   // No rings and no shield: the death flag; force_kill overrides a shield.
        World w;
        Player p;
        Eng e;
        hurt(p, w.c, e);
        assert(p.death_flag==1 && p.state.callback==0 && p.state_input.callback==STATE_INPUT);
        Player q;
        q.shield = 7;   // reduced modulo 5, but force_kill still kills
        hurt(q, true, w.c, e);
        assert(q.shield==2 && q.death_flag==1);
    }
    {   // Sidekicks only get knocked back, upside down in floor mode 2; no "got hit" flag.
        World w;
        w.c.floor_mode = 2;
        Player p;
        p.sidekick = 1;
        p.rings = 0;
        p.player_id = 1;
        Eng e;
        hurt(p, w.c, e);
        assert(p.death_flag==0 && p.vy==0x40000 && w.got_hit[1]==0 && e.sfx==12);
        assert((e.calls==std::vector<int>{4, 7}));
    }
    {   // CheckHit: knock-back away from the entity; nothing while blinking or already hurt.
        World w;
        Player p;
        p.x = 100<<16;
        p.rings = 3;
        Eng e;
        assert(check_hit(p, 100<<16, w.c, e) && p.vx==-0x20000 && p.blink_timer==120);
        assert(!check_hit(p, 0, w.c, e));   // blinking now
        Player q;
        q.x = 101<<16;
        q.rings = 3;
        assert(check_hit(q, 100<<16, w.c, e) && q.vx==0x20000);
        Player h;
        h.state.callback = STATE_DROWN;
        assert(!check_hit(h, 0, w.c, e));
    }
        // State_Hurt: falling by 0x3000 (0xf00 under water), the camera's dead zone held; landing slows by 2 px.
    {
        HurtStatePlayer h;
        h.vy = -0x40000;
        h.has_linked = true;
        state_set(h.state, STATE_HURT, 0);
        state_hurt(h, 0);
        assert(h.vy==-0x3d000&&h.field_1ac==1&&h.linked_b8==0x200000&&h.linked_bc==1);
        h.underwater = 1;
        state_hurt(h, 2);
        assert(h.vy==-0x3df00&&h.collision_mode==2);
        state_hurt(h, 1);
        assert(h.vy==-0x3df00);
        h.on_ground = 1;
        h.vx = -0x30000;
        h.ground_speed = -0x30000;
        state_hurt(h, 0);
        assert(h.state.callback==STATE_GROUND&&h.gravity_state.callback==STATE_GRAVITY&&h.ground_speed==-0x10000&&
               h.field_1ac==0);
        h.vx = 0x20000;
        state_hurt(h, 0);
        assert(h.ground_speed==0);
    }
    std::cout << "player_hurt ok\n";
}
