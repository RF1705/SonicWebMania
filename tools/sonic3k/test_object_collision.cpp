#include "object_collision.hpp"
#include <cassert>
#include <iostream>
using namespace s3k_object_collision;

namespace {
constexpr int PX = 1<<16;

ObjectEntity at(int x, int y) {
    ObjectEntity e;
    e.x = x*PX;
    e.y = y*PX;
    return e;
}
bool same(const Hitbox& a, const Hitbox& b) {
    return a.left==b.left&&a.top==b.top&&a.right==b.right&&a.bottom==b.bottom;
}
}  // namespace

int main() {
    const Hitbox big{-16, -16, 16, 16}, small{-8, -8, 8, 8};
    {   // Touch: strict overlap; the direction mirrors the hitbox.
        const ObjectEntity s = at(100, 100);
        ObjectEntity o = at(123, 100);
        assert(check_touch(&s, &big, &o, &small));
        o.x = 124*PX;
        assert(!check_touch(&s, &big, &o, &small));
        const Hitbox lopsided{0, -4, 20, 4};
        ObjectEntity f = at(100, 100);
        o = at(85, 100);   // only reached with the hitbox mirrored to -20..0
        assert(!check_touch(&f, &lopsided, &o, &small));
        f.direction = 1;
        assert(check_touch(&f, &lopsided, &o, &small));
        assert(!check_touch(nullptr, &big, &o, &small) && !check_touch(&s, &big, &o, nullptr));
    }
    {   // Circle: the squared pixel distance below the squared sum of the radii.
        const ObjectEntity a = at(10, 10), b = at(13, 14);   // distance 5
        assert(check_circle(a, 3*PX, b, 3*PX));
        assert(!check_circle(a, 2*PX+PX/2, b, 2*PX+PX/2));   // 5 is not below 5
    }
    {   // Box: the side with the smaller overlap; pushed out and stopped with set_values == 1.
        const ObjectEntity s = at(100, 100);
        ObjectEntity o = at(100, 78);   // 2px into the top
        o.vx = 3*PX;
        o.vy = 4*PX;
        o.tile_collisions = 1;
        assert(check_box(&s, &big, &o, &small, 1)==TOP);
        assert(o.y==76*PX&&o.vy==0&&o.on_ground==1&&o.ground_vel==3*PX&&o.angle==0);

        o = at(78, 100);
        o.vx = 2*PX;
        assert(check_box(&s, &big, &o, &small, 1)==LEFT && o.x==76*PX && o.vx==0);
        o = at(122, 100);
        o.vx = -2*PX;
        assert(check_box(&s, &big, &o, &small, 1)==RIGHT && o.x==124*PX && o.vx==0);
        o = at(122, 100);   // on the ground in mode 2 the ground speed counts mirrored
        o.on_ground = 1;
        o.collision_mode = 2;
        o.vx = o.ground_vel = 2*PX;
        assert(check_box(&s, &big, &o, &small, 1)==RIGHT && o.vx==0 && o.ground_vel==0);

        o = at(100, 122);
        o.vx = PX;
        o.vy = -PX;
        o.tile_collisions = 2;
        assert(check_box(&s, &big, &o, &small, 1)==BOTTOM);
        assert(o.y==124*PX&&o.vy==0&&o.angle==0x80&&o.ground_vel==-PX&&o.on_ground==1);

        // The other centre must lie within the overlap range less 4px (here 20px).
        o = at(120, 78);
        assert(check_box(&s, &big, &o, &small, 0)==TOP && o.y==78*PX);   // set_values 0: unchanged
        o = at(121, 78);
        assert(check_box(&s, &big, &o, &small, 1)==NONE && o.y==78*PX);
        o = at(100, 75);   // the boxes do not meet
        assert(check_box(&s, &big, &o, &small, 1)==NONE);
        o = at(100, 76);   // touching edges count
        assert(check_box(&s, &big, &o, &small, 1)==TOP);
    }
    {   // Platform: only the top surface (or the bottom outside tile collision mode 1), crossed this frame.
        const ObjectEntity s = at(100, 100);
        Hitbox sh{-16, -8, 16, 8}, oh = small;
        ObjectEntity o = at(100, 86);
        o.vx = 2*PX;
        o.vy = 3*PX;   // came from 83
        o.tile_collisions = 1;
        assert(check_platform(&s, &sh, &o, &oh, 1));
        assert(o.y==84*PX&&o.vy==0&&o.ground_vel==2*PX&&o.on_ground==1);

        o = at(100, 86);
        o.vy = -PX;   // moving up: passes through
        o.tile_collisions = 1;
        assert(!check_platform(&s, &sh, &o, &oh, 1) && o.y==86*PX);

        o = at(100, 86);
        o.vy = 0;
        o.tile_collisions = 1;
        assert(check_platform(&s, &sh, &o, &oh, 0) && o.y==84*PX && o.on_ground==0);   // snapped all the same

        o = at(100, 114);
        o.vx = PX;
        o.vy = -3*PX;   // came from 117, below the platform
        o.tile_collisions = 2;
        assert(check_platform(&s, &sh, &o, &oh, 1));
        assert(o.y==116*PX&&o.vy==0&&o.angle==0x80&&o.ground_vel==-PX&&o.on_ground==1);

        // The hitboxes are mirrored by direction during the check and restored afterwards.
        Hitbox lop{-30, -8, 2, 8};
        const Hitbox keep = lop;
        ObjectEntity f = at(100, 100);
        f.direction = 3;
        o = at(120, 86);
        o.vy = PX;
        o.tile_collisions = 1;
        assert(check_platform(&f, &lop, &o, &oh, 1) && same(lop, keep));
    }
    std::cout << "object_collision ok\n";
}
