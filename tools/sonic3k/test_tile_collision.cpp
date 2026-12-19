#include "tile_collision.hpp"
#include <cassert>
#include <cstring>
#include <iostream>
#include <vector>
using namespace s3k_tile_collision;
using s3k_collision::CollisionMask;

namespace {
constexpr int PX = 1<<16;

struct World {
    std::vector<CollisionMask> masks = std::vector<CollisionMask>(0x2000);
    std::vector<std::uint16_t> grid = std::vector<std::uint16_t>(4*8, 0xffff);   // 4x4, two padding rows
    CollisionWorld w;
    World() {
        for (auto& m : masks) std::memset(&m, 0xff, sizeof m);
        s3k_collision::TileLayer& L = w.layers[0];
        L.width_shift = 2;
        L.xsize = L.ysize = 4;
        L.layout = grid.data()+8;
        w.masks = masks.data();
    }
    void put(int col, int row, std::uint16_t tile) { grid[8+row*4+col] = tile; }
};
}  // namespace

int main() {
    World t;
    // Tile 1: a floor 8px into the tile; tile 2: walls (left mask 4, right mask 11); tile 3: a roof
    // 12px down.
    for (int i = 0; i < 16; ++i) {
        t.masks[1].floor[i] = 8;
        t.masks[2].lwall[i] = 4;
        t.masks[2].rwall[i] = 11;
        t.masks[3].roof[i] = 12;
    }
    t.put(1, 2, 0xf001);   // floor at y 40 (x 16..31)
    t.put(2, 1, 0xf002);   // left wall at x 36, right wall at x 43 (y 16..31)
    t.put(0, 0, 0xf003);   // roof at y 12 (x 0..15)
    {   // Floor: only a surface at or above the point, at most 14px away; the offset is kept.
        std::int32_t x = 20*PX, y = 34*PX;
        assert(object_tile_collision(t.w, x, y, 1, 0, 0, 0, 10*PX, 1));   // the point is at y 44
        assert(x == 20*PX && y == 30*PX);
        y = 26*PX;   // point at 36: above the floor
        assert(!object_tile_collision(t.w, x, y, 1, 0, 0, 0, 10*PX, 1) && y == 26*PX);
        y = 34*PX;   // without setting the position
        assert(object_tile_collision(t.w, x, y, 1, 0, 0, 0, 10*PX, 0) && y == 34*PX);
        y = 55*PX;   // 15px below: too far
        assert(!object_tile_collision(t.w, x, y, 1, 0, 0, 0, 0, 1));
        assert(!object_tile_collision(t.w, x, y, 2, 0, 0, 0, 10*PX, 1));   // layer 0 not enabled
        assert(!object_tile_collision(t.w, x, y, 1, 4, 0, 0, 10*PX, 1));   // no such mode
    }
    {   // Walls and roof.
        std::int32_t x = 38*PX, y = 20*PX;
        assert(object_tile_collision(t.w, x, y, 1, 1, 0, 0, 0, 1) && x == 36*PX);
        x = 34*PX;
        assert(!object_tile_collision(t.w, x, y, 1, 1, 0, 0, 0, 1));
        x = 40*PX;
        assert(object_tile_collision(t.w, x, y, 1, 3, 0, 0, 0, 1) && x == 43*PX);
        x = 8*PX;
        y = 8*PX;
        assert(object_tile_collision(t.w, x, y, 1, 2, 0, 0, 0, 1) && y == 12*PX);
    }
    {   // The plane selects the solid bits, but the masks are always those of plane 0.
        std::int32_t x = 20*PX, y = 44*PX;
        t.put(1, 2, 0x1001);
        assert(!object_tile_collision(t.w, x, y, 1, 0, 1, 0, 0, 1));
        t.put(1, 2, 0x4001);
        assert(object_tile_collision(t.w, x, y, 1, 0, 1, 0, 0, 1) && y == 40*PX);
        t.put(1, 2, 0xf001);
    }
    {   // Grip: the first surface on either side within the tolerance.
        std::int32_t x = 20*PX, y = 36*PX;
        assert(object_tile_grip(t.w, x, y, 1, 0, 0, 0, 0, 8) && y == 40*PX);
        y = 36*PX;
        assert(!object_tile_grip(t.w, x, y, 1, 0, 0, 0, 0, 3) && y == 36*PX);
        y = 44*PX;
        assert(object_tile_grip(t.w, x, y, 1, 0, 0, 0, 0, 4) && y == 40*PX);
        x = 30*PX;   // point at 38, wall at 36: left wall grip from the left
        y = 20*PX;
        assert(object_tile_grip(t.w, x, y, 1, 1, 0, 8*PX, 0, 4) && x == 28*PX);
        assert(!object_tile_grip(t.w, x, y, 1, 7, 0, 0, 0, 4));
    }
    std::cout << "tile_collision ok\n";
}
