#include "player_drop_dash.hpp"
#include <cassert>
#include <iostream>
#include <string>
using namespace s3k_player;
struct Engine {
    std::string calls;
    Hitbox hb{-8, -16, 8, 14};
    DropDashDust dust;
    std::uint16_t played = 0;
    void air_control(DropDashPlayer&) {calls += 'c';}
    void camera_shake(std::int32_t, int, int, int, int) {calls += 'K';}
    const Hitbox* hitbox(DropDashPlayer&, std::uint8_t) {calls += 'H';return &hb;}
    DropDashDust& spawn_dust(DropDashPlayer&, std::uint16_t, std::int32_t x, std::int32_t y) {
        calls += 'D';dust.x = x;dust.y = y;return dust;
    }
    void set_dust_animation(DropDashDust&, std::uint16_t, std::uint16_t, bool, std::int32_t) {calls += 'a';}
    void set_animation(DropDashPlayer& p, std::uint16_t, std::uint16_t a, bool, std::int32_t) {calls += 'A';p.animation = a;}
    void stop_sfx(std::uint16_t) {calls += 's';}
    std::int32_t play_sfx(std::uint16_t sfx) {calls += 'S';played = sfx;return 0;}
    void roll_start(DropDashPlayer&) {calls += 'R';}
};
static DropDashPlayer charging() {
    DropDashPlayer p;
    p.state.callback = kStateDropDash;p.jump_hold = 1;p.animation = 0x46;
    return p;
}
int main() {
    DropDashScene s;
    s.sfx_release = 0x52;s.sfx_release_super = 0x56;
    {   // Charging in the air: air control, Gravitytrue, spin speed +8 up to 0x100.
        Engine e;DropDashPlayer p = charging();p.anim_speed = 0xfc;state_drop_dash(p,s,e);
        assert(e.calls=="c"&&p.gravity_state.callback==kGravityTrue&&p.anim_speed==0x100);
        // Releasing jump in the air: back to State_Air with the jump animation.
        p.jump_hold = 0;p.ability_flag = 2;e = Engine();state_drop_dash(p,s,e);
        assert(p.state.callback==kStateAir&&p.animation==kAnimJump&&p.ability_flag==0);
    }
    {   // Landing facing right at rest: 8px/frame, dust at the feet, sounds, roll start.
        Engine e;DropDashPlayer p = charging();p.on_ground = 1;p.y = 0x500000;state_drop_dash(p,s,e);
        assert(p.ground_speed==0x80000&&p.gravity_state.callback==kGravityFalse);
        assert(e.calls=="HDasSR"&&e.played==0x52&&e.dust.y==0x500000+(14<<16)&&e.dust.state.callback==kDustPuff);
    }
    {   // Already fast: a quarter of the speed is kept, capped at 12px.
        Engine e;DropDashPlayer p = charging();p.on_ground = 1;p.ground_speed = 0x100000;p.vx = 1;
        state_drop_dash(p,s,e);assert(p.ground_speed==0xc0000);
        p = charging();p.on_ground = 1;p.ground_speed = 0x80000;e = Engine();state_drop_dash(p,s,e);
        assert(p.ground_speed==0xa0000);
    }
    {   // Moving the other way: flat ground resets to 8px, a slope keeps half the old speed.
        Engine e;DropDashPlayer p = charging();p.on_ground = 1;p.vx = -0x40000;p.ground_speed = -0x40000;
        state_drop_dash(p,s,e);assert(p.ground_speed==0x80000);
        p = charging();p.on_ground = 1;p.vx = -0x40000;p.ground_speed = -0x40000;p.angle = 0x20;
        e = Engine();state_drop_dash(p,s,e);assert(p.ground_speed==0x60000);
    }
    {   // Holding left turns around and dashes left.
        Engine e;DropDashPlayer p = charging();p.on_ground = 1;p.input_left = 1;state_drop_dash(p,s,e);
        assert((p.flags&1)&&p.ground_speed==-0x80000&&e.dust.flags==p.flags);
    }
    {   // Super: 12px (cap 13px), the screen shakes and the super sound plays.
        Engine e;DropDashPlayer p = charging();p.on_ground = 1;p.super_state = 2;p.has_camera = true;
        p.ground_speed = 0x100000;state_drop_dash(p,s,e);
        assert(p.ground_speed==0xd0000&&e.calls.front()=='K'&&e.played==0x56);
        // The camera lags 8 frames and follows y, unless Zone +0x220 is set.
        assert(p.camera_lag==8&&p.camera_state.callback==kCameraFollowY);
        s.zone_220 = 1;p = charging();p.on_ground = 1;p.has_camera = true;e = Engine();state_drop_dash(p,s,e);
        assert(p.camera_lag==0&&p.camera_state.callback==0);
        s.zone_220 = 0;
    }
    {   // Floor mode 2 swaps the inputs and puts the dust above, flipped.
        s.floor_mode = 2;Engine e;DropDashPlayer p = charging();p.on_ground = 1;p.input_left = 1;p.y = 0x500000;
        state_drop_dash(p,s,e);
        assert(!(p.flags&1)&&(e.dust.flags&1)&&e.dust.y==0x500000-(14<<16)-1);
    }
    std::cout << "player drop dash tests passed\n";
}
