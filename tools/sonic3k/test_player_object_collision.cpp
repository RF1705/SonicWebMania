#include "player_object_collision.hpp"
#include <cassert>
#include <iostream>
using namespace s3k_player_collision;

namespace {
constexpr int PX = 1<<16;

ObjectEntity at(int x, int y) {
    ObjectEntity e;
    e.x = x*PX;
    e.y = y*PX;
    return e;
}
}  // namespace

int main() {
    Hitbox anim{-9, -19, 9, 19}, fallback{-8, -8, 8, 8}, crate{-16, -16, 16, 16};
    Context c;
    c.animator_hitbox = &anim;
    c.default_hitbox = &fallback;
    {   // Touch: the player's hitbox (override, animator, default); nothing while a ghost.
        Player p;
        p.body = at(100, 100);
        const ObjectEntity e = at(124, 100);   // 24px away: the 9px animator box reaches, the 8px default not
        assert(check_touch(p, &e, &crate, c));
        assert(!check_touch_default(p, &e, &crate, c));
        assert(check_touch_hitbox(p, &anim, &e, &crate, c) && !check_touch_hitbox(p, nullptr, &e, &crate, c));
        Hitbox thin{-2, -2, 2, 2};
        p.hitbox_override = &thin;
        assert(!check_touch(p, &e, &crate, c));
        p.hitbox_override = nullptr;
        Context none = c;
        none.animator_hitbox = nullptr;
        assert(!check_touch(p, &e, &crate, none));   // falls back to the default
        p.is_ghost = 1;
        assert(!check_touch(p, &e, &crate, c) && !check_touch_default(p, &e, &crate, c));
        assert(check_touch_hitbox(p, &anim, &e, &crate, c));   // ignores the ghost flag
    }
    {   // Box: standing on top lands the player, marks the balance probes and stores the object.
        const ObjectEntity e = at(100, 100);
        Player p;
        p.body = at(100, 100-16-19+2);
        p.body.vy = 2*PX;
        p.body.tile_collisions = 1;
        p.control_lock = 20;
        p.body.collision_mode = 3;
        p.sensor[0] = -20*PX;   // outside the crate
        p.sensor[1] = -9*PX;
        p.sensor[2] = 0;
        p.sensor[3] = 16*PX;    // on the crate's right edge
        p.sensor[4] = 17*PX;
        assert(check_box(p, &e, &crate, c)==1);
        assert(p.side_top==&e&&p.control_lock==0&&p.body.collision_mode==0&&p.body.on_ground==1);
        assert(p.body.y==(100-16-19)*PX && p.balance_mask==0b01110);

        // On the ground the player's top is 6px lower: the same overlap from below then misses.
        Player q;
        q.body = at(100, 100+16+19-3);
        assert(check_box(q, &e, &crate, c)==4 && q.side_bottom==&e);
        q.body = at(100, 100+16+19-3);
        q.body.on_ground = 1;
        assert(check_box(q, &e, &crate, c)==0);

        // Sides end the control lock in floor modes 0 and 2 only.
        Player s;
        s.body = at(100-16-9+1, 100);
        s.control_lock = 9;
        Context odd = c;
        odd.floor_mode = 1;
        assert(check_box(s, &e, &crate, odd)==2 && s.side_left==&e && s.control_lock==9);
        s.body = at(100+16+9-1, 100);
        assert(check_box(s, &e, &crate, c)==3 && s.side_right==&e && s.control_lock==0);

        // In floor mode 2 the landing happens on the bottom side instead.
        Context ceiling = c;
        ceiling.floor_mode = 2;
        Player u;
        u.body = at(100, 100+16+19-2);
        u.body.tile_collisions = 2;
        u.body.collision_mode = 0;
        assert(check_box(u, &e, &crate, ceiling)==4 && u.body.collision_mode==2 && u.body.on_ground==1);

        Player g;
        g.body = at(100, 100);
        g.box_off = 1;
        assert(check_box(g, &e, &crate, c)==0);
    }
    {   // Platform: landing sets bit 0 of +0x21c for an object not moving down.
        ObjectEntity e = at(100, 100);
        Hitbox top{-32, -8, 32, 8};
        Player p;
        p.body = at(90, 100-8-19+1);
        p.body.vy = 2*PX;
        p.body.tile_collisions = 1;
        p.control_lock = 5;
        p.sensor[0] = 0;
        p.sensor[1] = 50*PX;
        assert(check_platform(p, &e, &top, c));
        assert(p.body.y==(100-8-19)*PX && p.control_lock==0 && p.field_21c==1 && p.balance_mask==0b11101);   // probes 2..4 at 0 too
        assert(anim.left==-9 && anim.bottom==19);   // restored
        Player q;
        q.body = at(90, 100-8-19+1);
        q.body.vy = 2*PX;
        q.body.tile_collisions = 1;
        e.vy = PX;   // moving down: no flag
        assert(check_platform(q, &e, &top, c) && q.field_21c==0);
        q.is_ghost = 1;
        assert(!check_platform(q, &e, &top, c));
    }
    {   // The side handler.
        Player p;
        const ObjectEntity e = at(0, 0);
        p.control_lock = 3;
        assert(land_on_object(p, e, crate, 3, c)==3 && p.control_lock==0);
        p.control_lock = 3;
        assert(land_on_object(p, e, crate, 4, c)==4 && p.control_lock==3);
        assert(land_on_object(p, e, crate, 7, c)==0);
    }
    std::cout << "player_object_collision ok\n";
}
