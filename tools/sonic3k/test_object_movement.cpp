#include "object_movement.hpp"
#include <cassert>
#include <cmath>
#include <cstring>
#include <iostream>
#include <vector>
using namespace s3k_movement;
using s3k_collision::CollisionMask;
using s3k_collision::TileInfo;

namespace {
constexpr int PX = 1<<16;

// A 16x8 tile layer (two padding rows above and below): a floor on row 6 (y 96) in columns 0..9
// and 12..15, a gap in columns 10..11, a slope (angle 0x20) in columns 6..8 and a wall block in
// column 14, rows 2..5 (x 224, y 32..96).
struct World {
    std::vector<CollisionMask> masks = std::vector<CollisionMask>(0x2000);
    std::vector<TileInfo> info = std::vector<TileInfo>(0x2000);
    std::vector<std::uint16_t> grid = std::vector<std::uint16_t>(16*12, 0xffff);
    std::int32_t cos256[256], sin256[256];
    MovementWorld w;
    Hitbox outer{-10, -20, 10, 20}, inner{-9, -20, 9, 20};
    World() {
        for (auto& m : masks) std::memset(&m, 0xff, sizeof m);
        for (auto& i : info) std::memset(&i, 0, sizeof i);
        for (int t = 1; t <= 2; ++t)
            for (int i = 0; i < 16; ++i) {
                masks[t].floor[i] = masks[t].lwall[i] = 0;
                masks[t].roof[i] = masks[t].rwall[i] = 15;
            }
        info[1] = {0x00, 0xc0, 0x40, 0x80, {0, 0, 0, 0}};
        info[2] = {0x20, 0xc0, 0x40, 0x80, {0, 0, 0, 0}};
        for (int c = 0; c < 16; ++c)
            if (c < 10 || c >= 12) put(c, 6, (c >= 6 && c <= 8) ? 0xf002 : 0xf001);
        for (int r = 2; r < 6; ++r) put(14, r, 0xf001);
        for (int i = 0; i < 256; ++i) {
            cos256[i] = static_cast<std::int32_t>(std::cos(i/128.0*M_PI)*256.0);
            sin256[i] = static_cast<std::int32_t>(std::sin(i/128.0*M_PI)*256.0);
        }
        w.collision.layers[0].width_shift = 4;
        w.collision.layers[0].xsize = 16;
        w.collision.layers[0].ysize = 8;
        w.collision.layers[0].layout = grid.data()+2*16;
        w.collision.masks = masks.data();
        w.collision.info = info.data();
        w.collision.minimum_distance = 14*PX;
        w.collision.floor_angle_tolerance = w.collision.wall_angle_tolerance = w.collision.roof_angle_tolerance = 0x20;
        w.cos256 = cos256;
        w.sin256 = sin256;
        w.low_tolerance = 8;
        w.high_tolerance = 14;
    }
    void put(int col, int row, std::uint16_t tile) { grid[(row+2)*16+col] = tile; }
};

MovementEntity at(int x, int y, bool ground) {
    MovementEntity e;
    e.x = x*PX;
    e.y = y*PX;
    e.tile_collisions = 1;
    e.on_ground = ground ? 1 : 0;
    e.collision_layers = 1;
    return e;
}
}  // namespace

int main() {
    World t;
    {   // No tile collision: plain motion. Missing hitboxes: nothing at all.
        MovementEntity e = at(10, 10, false);
        e.tile_collisions = 0;
        e.vx = 3*PX;
        e.vy = -2*PX;
        process_object_movement(t.w, e, &t.outer, &t.inner);
        assert(e.x == 13*PX && e.y == 8*PX);
        e.tile_collisions = 1;
        process_object_movement(t.w, e, &t.outer, nullptr);
        assert(e.x == 13*PX && e.y == 8*PX && e.vx == 3*PX);
    }
    {   // Falling onto the flat floor: two 4px steps, the second sensor reaches the floor at 96.
        MovementEntity e = at(40, 70, false);
        e.vx = 2*PX;
        e.vy = 8*PX;
        process_object_movement(t.w, e, &t.outer, &t.inner);
        assert(t.w.air_shift == 19 && t.w.offset == 0 && t.w.collision.tolerance == 8);
        assert(e.on_ground == 1 && e.angle == 0 && e.collision_mode == 0);
        assert(e.y == 76*PX && e.x == 42*PX);
        assert(e.ground_vel == 2*PX && e.vx == 2*PX && e.vy == 0);
        // Not far enough yet: plain motion.
        e = at(40, 70, false);
        e.vy = 4*PX;
        process_object_movement(t.w, e, &t.outer, &t.inner);
        assert(e.on_ground == 0 && e.y == 74*PX && e.ground_vel == 0);
    }
    {   // Landing on the slope: the steeper vertical speed becomes the ground speed.
        MovementEntity e = at(120, 70, false);
        e.vx = PX;
        e.vy = 8*PX;
        process_object_movement(t.w, e, &t.outer, &t.inner);
        assert(e.on_ground == 1 && e.angle == 0x20 && e.collision_mode == 0 && e.y == 76*PX);
        assert(e.ground_vel == 8*PX);
        assert(e.vx == (t.cos256[0x20]*8*PX)>>8 && e.vy == (t.sin256[0x20]*8*PX)>>8);
    }
    {   // Walking on the flat floor.
        MovementEntity e = at(40, 76, true);
        e.ground_vel = 3*PX;
        process_object_movement(t.w, e, &t.outer, &t.inner);
        assert(t.w.offset == 8*PX && t.w.collision.tolerance == 8);
        assert(e.on_ground == 1 && e.x == 43*PX && e.y == 76*PX && e.angle == 0);
        assert(e.vx == 3*PX && e.vy == 0 && e.ground_vel == 3*PX);
        e.ground_vel = 6*PX;   // fast: the high tolerance, two steps
        process_object_movement(t.w, e, &t.outer, &t.inner);
        assert(t.w.collision.tolerance == 14 && e.x == 49*PX && e.y == 76*PX);
    }
    {   // Walking off the edge into the gap: falls off, keeps the speed.
        MovementEntity e = at(172, 76, true);
        e.ground_vel = 3*PX;
        process_object_movement(t.w, e, &t.outer, &t.inner);
        assert(e.on_ground == 0 && e.collision_mode == 0 && e.angle == 0);
        assert(e.x == 175*PX && e.y == 76*PX && e.vx == 3*PX && e.vy == 0 && e.ground_vel == 3*PX);
    }
    {   // Walking into the wall at x 224: stopped with the hitbox against it.
        MovementEntity e = at(210, 76, true);
        e.ground_vel = 4*PX;
        process_object_movement(t.w, e, &t.outer, &t.inner);
        assert(e.on_ground == 1 && e.x == 214*PX && e.y == 76*PX && e.ground_vel == 0 && e.vx == 0);
    }
    {   // Flying into the wall: stopped, the vertical motion goes on.
        MovementEntity e = at(210, 60, false);
        e.vx = 6*PX;
        e.vy = -PX;
        process_object_movement(t.w, e, &t.outer, &t.inner);
        assert(e.on_ground == 0 && e.x == 214*PX && e.y == 59*PX && e.vx == 0 && e.ground_vel == 0);
    }
    {   // Small hitboxes take smaller air steps; the up pass for other tile collision modes.
        Hitbox small{-8, -8, 8, 8};
        MovementEntity e = at(40, 70, false);
        e.tile_collisions = 2;
        e.vy = -PX;
        process_object_movement(t.w, e, &small, &t.inner);
        assert(t.w.air_shift == 17 && e.y == 69*PX && e.on_ground == 0);
        e = at(40, 76, true);
        e.tile_collisions = 2;
        e.angle = 0x180;   // only the low byte counts
        process_object_movement(t.w, e, &t.outer, &t.inner);
        assert(t.w.offset == 8*PX && t.w.collision.tolerance == 14);
    }
    std::cout << "object_movement ok\n";
}
