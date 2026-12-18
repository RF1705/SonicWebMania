#include "player_ground_logic.hpp"
#include <cassert>
#include <cmath>
#include <iostream>
using namespace s3k_player;
static int S[256], C[256];
static int sn(int a) {return S[a&255];}
static int cs(int a) {return C[a&255];}
static GroundPlayer base() {
    GroundPlayer p;
    p.top_speed = 0x60000;p.acceleration = 0xc00;p.friction = 0xc00;p.deceleration = 0x8000;
    return p;
}
int main() {
    for (int i = 0; i<256; ++i) {
        S[i] = static_cast<int>(std::sin(i*M_PI/128)*256);
        C[i] = static_cast<int>(std::cos(i*M_PI/128)*256);
    }
    Trig t;t.sin256 = sn;t.cos256 = cs;
    GroundContext flat;
    // Accelerating right clears the facing-left bit; left sets it.
    GroundPlayer p = base();p.flags = 1;p.input_right = 1;
    ground_movement(p,flat,t);assert(p.ground_speed==0xc00&&(p.flags&1)==0);
    p = base();p.input_left = 1;ground_movement(p,flat,t);
    assert(p.ground_speed==-0xc00&&(p.flags&1)==1);
    // No input: friction pulls toward zero without overshooting.
    p = base();p.ground_speed = 0x3000;ground_movement(p,flat,t);assert(p.ground_speed==0x2400);
    p = base();p.ground_speed = -0x800;ground_movement(p,flat,t);assert(p.ground_speed==0);
    // Top speed is a cap on input acceleration only.
    p = base();p.ground_speed = 0x60000;p.input_right = 1;ground_movement(p,flat,t);assert(p.ground_speed==0x60000);
    // Skidding: braking from above 4px/frame starts the turn timer; the zone can suppress it.
    p = base();p.ground_speed = 0x50000;p.input_left = 1;p.flags = 0;
    ground_movement(p,flat,t);assert(p.ground_speed==0x48000&&p.turn_timer==0x18&&(p.flags&1)==0);
    GroundContext blocked;blocked.zone_skid_block = 1;
    p = base();p.ground_speed = 0x50000;p.input_left = 1;ground_movement(p,blocked,t);assert(p.turn_timer==0);
    // Braking never overshoots past the braking value in the other direction.
    p = base();p.ground_speed = 0x4000;p.input_left = 1;ground_movement(p,flat,t);assert(p.ground_speed==-0x8000);
    // Slope force is sin(angle)*32 (16.16): sin256(0x20)=181.
    p = base();p.angle = 0x20;p.ground_speed = 0x10000;p.input_right = 1;
    ground_movement(p,flat,t);assert(p.ground_speed==0x10000+0xc00+181*32);
    // Slow on a steep slope: slip lock for 30 frames, speed below one pixel.
    p = base();p.angle = 0x30;p.ground_speed = 0x1000;ground_movement(p,flat,t);
    assert(p.control_lock==kControlLockFrames&&p.on_ground==1);
    // A held lock counts down, ignores input and still applies the slope.
    p = base();p.control_lock = 3;p.angle = 0x20;p.input_left = 1;ground_movement(p,flat,t);
    assert(p.control_lock==2&&p.ground_speed==181*32);
    // Slow on a wall or ceiling the player leaves the ground with speed along the slope.
    p = base();p.angle = 0x80;p.ground_speed = 0x10000;p.friction = 0;ground_movement(p,flat,t);
    assert(p.on_ground==0&&p.angle==0&&p.vx==-0x10000&&p.vy==0);
    p = base();p.angle = 0x80;p.ground_speed = 0x30000;ground_movement(p,flat,t);assert(p.on_ground==1);
    // Leaving the ground uses the floor mode for the new angle and collision mode.
    GroundContext wall;wall.floor_mode = 1;
    p = base();p.angle = 0x40;p.ground_speed = 0x20000;leave_ground(p,wall,t);
    assert(p.angle==0x40&&p.collision_mode==1&&p.vy==0x20000&&p.vx==0);
    // Rotation smoothing: quarter steps when slow, half steps when fast, wrapping at 512.
    p = base();p.angle = 0x40;smooth_rotation(p,flat);assert(p.rotation==32);
    p = base();p.angle = 0x40;p.ground_speed = 0x70000;smooth_rotation(p,flat);assert(p.rotation==64);
    p = base();p.angle = 0xf0;p.rotation = 500;smooth_rotation(p,flat);assert(p.rotation==503);
    p = base();p.angle = 0;p.rotation = 123;smooth_rotation(p,flat);assert(p.rotation==0);
    p = base();p.angle = 0x33;p.draw_mode = 5;smooth_rotation(p,flat);assert(p.rotation==0x66);
    std::cout << "player ground logic ok\n";
}
