#include "zone_bounds.hpp"
#include <cassert>
#include <iostream>
#include <vector>
using namespace s3k_zone_bounds;

namespace {
struct Eng {
    std::vector<ZonePlayer>* players = nullptr;
    std::vector<std::uint16_t> slots;
    BoundsHitbox box;
    template <class F> void for_each_active_player(F f) {for (auto& p : *players) f(p);}
    std::uint16_t slot_of(ZonePlayer& p) {return slots[static_cast<std::size_t>(&p - players->data())];}
    BoundsHitbox hitbox_of(ZonePlayer&) {return box;}
};

ZoneStatic stage() {
    ZoneStatic z;
    for (int i = 0; i<4; ++i) {
        z.player_l[i] = px(4864); z.player_r[i] = px(16000); z.player_t[i] = 0; z.player_b[i] = px(1152);
        z.death[i] = px(1152);
        z.active_l[i] = z.active_r[i] = 1;
    }
    return z;
}

ZonePlayer at(std::int32_t x, std::int32_t y) {
    ZonePlayer p;
    p.x = px(x); p.y = px(y);
    p.state = 0x1ea160;
    p.on_ground = 1;
    return p;
}

BoundsHitbox body() {
    BoundsHitbox b;
    b.left = -10; b.top = -20; b.right = 10; b.bottom = 20;
    return b;
}
}  // namespace

int main() {
    // Left: against the bound by the hitbox's left edge; on the ground the speeds become the scroll speed.
    {
        ZoneStatic z = stage();
        std::vector<ZonePlayer> players = {at(4870, 1000)};
        players[0].vx = players[0].ground_vel = -0x40000;
        players[0].push = 5;
        Eng e; e.players = &players; e.slots = {0}; e.box = body();
        handle_bounds(z, 0, e);
        assert(players[0].x==px(4874) && players[0].vx==0 && players[0].ground_vel==0 && players[0].push==0);
        assert(players[0].death_type==0);
        // Just inside: untouched.
        players[0].x = px(4874)+1;
        players[0].vx = players[0].ground_vel = -0x40000;
        handle_bounds(z, 0, e);
        assert(players[0].x==px(4874)+1 && players[0].vx==-0x40000);
        // Pushed by a scrolling bound: crushed with +0x218.
        z.scroll_speed = 0x10000;
        players[0].x = px(4874);
        players[0].ground_vel = 0;
        players[0].crushable = 1;
        handle_bounds(z, 0, e);
        assert(players[0].ground_vel==0x10000 && players[0].vx==0x10000 && players[0].death_type==1);
        // In the air only the x speed, and the ground speed is cleared.
        z.scroll_speed = 0;
        players[0] = at(4860, 1000);
        players[0].on_ground = 0;
        players[0].vx = -0x30000;
        players[0].ground_vel = 0x1234;
        handle_bounds(z, 0, e);
        assert(players[0].x==px(4874) && players[0].vx==0 && players[0].ground_vel==0);
        // Not in force: nothing.
        z.active_l[0] = 0;
        players[0].x = px(4000);
        handle_bounds(z, 0, e);
        assert(players[0].x==px(4000));
    }
    // Right, mirrored; a moving player keeps its speed away from the bound.
    {
        ZoneStatic z = stage();
        std::vector<ZonePlayer> players = {at(15995, 1000)};
        players[0].vx = players[0].ground_vel = 0x60000;
        Eng e; e.players = &players; e.slots = {0}; e.box = body();
        handle_bounds(z, 0, e);
        assert(players[0].x==px(15990) && players[0].vx==0 && players[0].ground_vel==0);
    }
    // A sidekick (player 0's bounds) is only put back while within its speed plus a pixel of the bound.
    {
        ZoneStatic z = stage();
        std::vector<ZonePlayer> players = {at(4000, 1000)};
        players[0].sidekick = 1;
        Eng e; e.players = &players; e.slots = {3}; e.box = body();
        handle_bounds(z, 0, e);
        assert(players[0].x==px(4000));
        players[0].x = px(4870);   // 6px past it, standing: still beyond its reach of a pixel
        handle_bounds(z, 0, e);
        assert(players[0].x==px(4870));
        players[0].vx = -0x60000;  // within its speed plus a pixel
        handle_bounds(z, 0, e);
        assert(players[0].x==px(4874));
    }
    // Top and bottom bounds in force: 20px inside them, the y speed cleared, on the ground at the bottom.
    {
        ZoneStatic z = stage();
        z.active_t[0] = z.active_b[0] = 1;
        z.player_t[0] = px(900);
        z.death[0] = px(2000);
        std::vector<ZonePlayer> players = {at(5000, 910)};
        players[0].vy = -0x30000;
        players[0].on_ground = 0;
        Eng e; e.players = &players; e.slots = {0}; e.box = body();
        handle_bounds(z, 0, e);
        assert(players[0].y==px(920) && players[0].vy==0);
        players[0].y = px(1140);
        players[0].vy = 0x30000;
        handle_bounds(z, 0, e);
        assert(players[0].y==px(1132) && players[0].vy==0 && players[0].on_ground==1);
    }
    // Death: below the larger of the bottom and death bounds; the bottom bound is then no longer in force.
    // Not when already dead or dying, nor in a tube; with reversed gravity above the smaller of top and death.
    {
        ZoneStatic z = stage();
        z.active_b[0] = 1;
        std::vector<ZonePlayer> players = {at(5000, 1152)};
        Eng e; e.players = &players; e.slots = {0}; e.box = body();
        players[0].y = px(1152)+1;
        players[0].state = kStateTubing;
        handle_bounds(z, 0, e);
        assert(players[0].death_type==0);
        players[0].y = px(1152)+1;
        players[0].state = 0x1ea160;
        handle_bounds(z, 0, e);
        assert(players[0].death_type==1 && z.active_b[0]==0);
        ZoneStatic r = stage();
        r.active_t[0] = 5;   // not 1: no top clamp (which would keep it inside), but cleared on death
        r.player_t[0] = px(100);
        r.death[0] = px(50);
        players[0] = at(5000, 49);
        handle_bounds(r, 2, e);
        assert(players[0].death_type==1 && r.active_t[0]==0);
    }
    std::cout << "zone_bounds: all checks passed\n";
    return 0;
}
