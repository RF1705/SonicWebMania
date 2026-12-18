#include "player_air_logic.hpp"
#include <cassert>
#include <iostream>
using namespace s3k_player;
static AirPlayer base() {
    AirPlayer p;
    p.top_speed = 0x60000;p.air_acceleration = 0x1800;p.gravity = 0x3800;p.jump_cap = -0x40000;
    p.apply_jump_cap = 1;p.animation = 0xf;
    return p;
}
int main() {
    // Steering: right accelerates and faces right, left accelerates and faces left.
    AirPlayer p = base();p.vy = 0x50000;p.flags = 1;p.input_right = 1;
    air_control(p,0);assert(p.vx==0x1800&&(p.flags&1)==0);
    p = base();p.vy = 0x50000;p.input_left = 1;air_control(p,0);assert(p.vx==-0x1800&&(p.flags&1)==1);
    // Top speed blocks further acceleration but still turns the player.
    p = base();p.vy = 0x50000;p.vx = 0x60000;p.input_right = 1;p.flags = 1;
    air_control(p,0);assert(p.vx==0x60000&&(p.flags&1)==0);
    // Air drag (vx -= vx/32) only while |vy| < 4px.
    p = base();p.vx = 0x20000;p.vy = -0x30000;air_control(p,0);assert(p.vx==0x20000-0x1000);
    p = base();p.vx = 0x20000;p.vy = -0x40000;air_control(p,0);assert(p.vx==0x20000);
    // On the ceiling floor mode the facing is mirrored.
    p = base();p.vy = 0x50000;p.input_right = 1;air_control(p,2);assert((p.flags&1)==1);
    // Gravity, then the variable jump cap once jump is released.
    p = base();p.vy = -0x68000;p.jump_hold = 1;air_update(p,0);assert(p.vy==-0x68000+0x3800);
    p = base();p.vy = -0x68000;p.vx = 0x40000;air_update(p,0);
    assert(p.vy==-0x40000&&p.vx==0x40000-0x2000);
    p = base();p.vy = -0x68000;p.animation = 0x10;air_update(p,0);assert(p.vy==-0x68000+0x3800);
    // Rotation eases back to upright by 4 per update; collision mode follows the floor mode.
    p = base();p.rotation = 0x10;air_update(p,0);assert(p.rotation==0xc&&p.collision_mode==0);
    p = base();p.rotation = 0x1f0;air_update(p,0);assert(p.rotation==0x1f4);
    // Original quirk: 0x1fe steps to 0x202 first, only the next update resets it to 0.
    p = base();p.rotation = 0x1fe;air_update(p,0);assert(p.rotation==0x202);
    air_update(p,0);assert(p.rotation==0);
    p = base();p.rotation = 0xfe;p.draw_mode = 5;air_update(p,2);assert(p.rotation==0x100&&p.collision_mode==2);
    // A linked entity is flagged every update.
    p = base();p.has_linked = true;air_update(p,0);assert(p.linked_bc==1&&p.linked_b8==0x200000);
    std::cout << "player air logic ok\n";
}
