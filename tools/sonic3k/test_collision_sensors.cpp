#include "collision_sensors.hpp"
#include <cassert>
#include <cstring>
#include <iostream>
#include <vector>
using namespace s3k_collision;

namespace {
struct World {
    std::vector<CollisionMask> masks = std::vector<CollisionMask>(0x2000);
    std::vector<TileInfo> info = std::vector<TileInfo>(0x2000);
    std::vector<std::uint16_t> grid[2];
    CollisionEntity entity;
    CollisionWorld w;
    World() {
        for (auto& m : masks) std::memset(&m, 0xff, sizeof m);
        for (auto& i : info) std::memset(&i, 0, sizeof i);
        entity.collision_layers = 1;
        w.masks = masks.data();
        w.info = info.data();
        w.entity = &entity;
        w.tolerance = 14;
        w.minimum_distance = 14<<16;
        w.floor_angle_tolerance = w.wall_angle_tolerance = w.roof_angle_tolerance = 0x20;
        for (int l = 0; l < 2; ++l) {   // 4x4 tiles, two padding rows above and below
            grid[l].assign(4*8, 0xffff);
            TileLayer& L = w.layers[l];
            L.width_shift = 2;
            L.xsize = L.ysize = 4;
            L.layout = grid[l].data()+8;
        }
    }
    void put(int l, int col, int row, std::uint16_t tile) { grid[l][8+row*4+col] = tile; }
};
CollisionSensor at(int x, int y, std::uint8_t angle = 0) {
    CollisionSensor s;
    s.x = x<<16;
    s.y = y<<16;
    s.angle = angle;
    return s;
}
}  // namespace

int main() {
    World t;
    // Tile 1: a flat floor 8px into the tile; tile 2: walls (left mask 4, right mask 11);
    // tile 3: a roof 12px down; tile 4: a floor 4px down (same place, other layer).
    for (int i = 0; i < 16; ++i) {
        t.masks[1].floor[i] = 8;
        t.masks[2].lwall[i] = 4;
        t.masks[2].rwall[i] = 11;
        t.masks[3].roof[i] = 12;
        t.masks[4].floor[i] = 4;
    }
    t.info[2].lwall_angle = 0xc0;
    t.info[2].rwall_angle = 0x40;
    t.info[3].roof_angle = 0x80;
    t.info[4].floor_angle = 0x10;
    t.put(0, 1, 2, 0xf001);
    t.put(0, 2, 1, 0xf002);
    t.put(0, 0, 0, 0xf003);
    {   // Find floor position: three tiles from one above; within the tolerance and the angle window.
        CollisionSensor s = at(20, 36);
        find_floor_position(t.w, s);
        assert(s.collided==1&&s.y==40<<16&&s.angle==0);
        s = at(20, 36, 0x80);
        find_floor_position(t.w, s);
        assert(s.collided==0);
        s = at(20, 36, 0xf0);   // 0x10 from the tile's angle 0 across the full turn
        find_floor_position(t.w, s);
        assert(s.collided==1);
        t.w.tolerance = 3;
        s = at(20, 36);
        find_floor_position(t.w, s);
        assert(s.collided==0);
        t.w.tolerance = 14;
        t.entity.tile_collisions = 1;   // floor bit 0x1000 only
        t.put(0, 1, 2, 0x2001);
        s = at(20, 36);
        find_floor_position(t.w, s);
        assert(s.collided==0);
        t.put(0, 1, 2, 0xf001);
        t.entity.tile_collisions = 0;
    }
    {   // A second layer may only replace the floor with one at least as high.
        t.put(1, 1, 2, 0xf004);
        t.entity.collision_layers = 3;
        CollisionSensor s = at(20, 36, 0x08);
        find_floor_position(t.w, s);
        assert(s.y==36<<16&&s.angle==0x10);
        s = at(20, 44);
        floor_collision(t.w, s);   // the highest floor of both layers
        assert(s.collided==1&&s.y==36<<16&&s.angle==0x10);
        t.entity.collision_layers = 1;
    }
    {   // Floor collision: only a surface at or above the sensor, at most the minimum distance away.
        CollisionSensor s = at(20, 44);
        floor_collision(t.w, s);
        assert(s.collided==1&&s.y==40<<16);
        s = at(20, 38);
        floor_collision(t.w, s);
        assert(s.collided==0&&s.y==38<<16);
        t.w.minimum_distance = 3<<16;
        s = at(20, 44);
        floor_collision(t.w, s);
        assert(s.collided==0);
        t.w.minimum_distance = 14<<16;
    }
    {   // Walls: the masks of the column/row, mirrored searches.
        CollisionSensor s = at(38, 20, 0xc0);
        find_lwall_position(t.w, s);
        assert(s.collided==1&&s.x==36<<16&&s.angle==0xc0);
        s = at(40, 20, 0x40);
        find_rwall_position(t.w, s);
        assert(s.collided==1&&s.x==43<<16&&s.angle==0x40);
        s = at(38, 20, 0x40);
        find_lwall_position(t.w, s);
        assert(s.collided==0);
        s = at(38, 20);
        lwall_collision(t.w, s);
        assert(s.collided==1&&s.x==36<<16&&s.angle==0xc0);
        s = at(34, 20);   // the wall is right of the sensor: not a left wall
        lwall_collision(t.w, s);
        assert(s.collided==0);
        s = at(40, 20);
        rwall_collision(t.w, s);
        assert(s.collided==1&&s.x==43<<16);
        t.entity.collision_plane = 1;   // plane 1 masks are empty
        s = at(40, 20);
        rwall_collision(t.w, s);
        assert(s.collided==0);
        t.entity.collision_plane = 0;
    }
    {   // Roof.
        CollisionSensor s = at(8, 10, 0x80);
        find_roof_position(t.w, s);
        assert(s.collided==1&&s.y==12<<16&&s.angle==0x80);
        s = at(8, 8);
        roof_collision(t.w, s);
        assert(s.collided==1&&s.y==12<<16&&s.angle==0x80);
        s = at(8, 14);   // below the roof: not found
        roof_collision(t.w, s);
        assert(s.collided==0);
    }
    std::cout << "collision_sensors ok\n";
}
