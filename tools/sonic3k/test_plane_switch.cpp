// Synthetic checks of plane_switch.hpp: Create's update range and draw group, and the players' plane and draw
// group by side, path and box.
#include "plane_switch.hpp"

#include <cassert>
#include <cmath>
#include <iostream>
#include <vector>

using namespace s3k_plane_switch;

namespace {

struct Engine {
    std::vector<Passer> players, items;
    int sin256(int a) const { return static_cast<int>(std::lround(std::sin((a & 0xff) * M_PI / 128) * 256)); }
    int cos256(int a) const { return static_cast<int>(std::lround(std::cos((a & 0xff) * M_PI / 128) * 256)); }
    template <class F> void for_each_passer(int kind, F f) {
        for (Passer& p : kind==0 ? players : items) f(p);
    }
};

Passer at(int x, int y, int vx = 0, int ground = 1) {
    Passer p;
    p.x = x << 16; p.y = y << 16; p.vel_x = vx; p.on_ground = ground; p.draw_group = 99; p.collision_plane = 7;
    return p;
}

}  // namespace

int main() {
    const ZoneGroups zone{2, 8, 4, 12, 14};
    Engine eng;

    // Create: an upright switch of size 16 reaches 32 px across and 16 * 8 + 32 px along.
    PlaneSwitchEntity s;
    s.x = 1000 << 16; s.y = 500 << 16; s.size = 16; s.flags = 0b0110;
    create(s, zone, eng);
    assert(s.active==4 && s.visible==0 && s.draw_group==14 && s.neg_angle==0);
    assert(s.update_range_x==0x200000 && s.update_range_y==(16 * 256 << 11) + 0x200000);
    PlaneSwitchEntity t = s; t.angle = 0x40;
    create(t, zone, eng);
    assert(t.neg_angle==0xc0 && t.update_range_x==(16 * 256 << 11) + 0x200000 && t.update_range_y==0x200000);

    // Left of the switch: flags bits 1 (plane 1) and 0 (low); right of it: bits 3 (plane 0) and 2 (high).
    eng.players = {at(990, 500), at(1010, 500), at(1030, 500), at(1010, 700)};
    update(s, zone, true, eng);
    assert(s.visible==1);
    assert(eng.players[0].collision_plane==1 && eng.players[0].draw_group==4);
    assert(eng.players[1].collision_plane==0 && eng.players[1].draw_group==12);
    assert(eng.players[2].collision_plane==7 && eng.players[3].collision_plane==7);   // 30 px away; below the box
    // The speed decides the side: just left but heading right.
    eng.players = {at(999, 500, 0x20000)};
    update(s, zone, false, eng);
    assert(s.visible==0 && eng.players[0].collision_plane==0);

    // onPath: 1 on the ground only, 2 in the air only, others never.
    for (int path = 0; path<4; ++path)
        for (int ground = 0; ground<2; ++ground) {
            s.on_path = static_cast<std::uint8_t>(path);
            eng.players = {at(990, 500, 0, ground)};
            update(s, zone, false, eng);
            const bool hit = path==0||(path==1&&ground==1)||(path==2&&ground==0);
            assert((eng.players[0].collision_plane==1)==hit);
        }
    s.on_path = 0;

    // The other class (CompItem) takes the Zone's +0x25e + 1 and +0x25f.
    eng.players.clear();
    eng.items = {at(990, 500), at(1010, 500)};
    update(s, zone, false, eng);
    assert(eng.items[0].draw_group==3 && eng.items[1].draw_group==8);

    // A switch turned a quarter: across is now vertical; above it is "left".
    PlaneSwitchEntity r;
    r.x = 1000 << 16; r.y = 500 << 16; r.size = 16; r.angle = 0x40; r.flags = 0b0110;
    create(r, zone, eng);
    eng.items.clear();
    eng.players = {at(1000, 490), at(1000, 510)};
    update(r, zone, false, eng);
    assert(eng.players[0].collision_plane!=eng.players[1].collision_plane);
    std::cout << "plane switch: all checks pass\n";
}
