#include "player_hammer.hpp"
#include <cassert>
#include <iostream>
#include <string>
using namespace s3k_player;
struct Engine {
    std::string calls;
    void air_control(HammerPlayer&) {calls += 'c';}
    void set_animation(HammerPlayer& p, std::uint16_t, std::uint16_t a, bool, std::int32_t) {calls += 'A';p.animation = a;}
    std::int32_t play_sfx(std::uint16_t sfx) {calls += sfx==1 ? 'C' : 'S';return 0;}
    void stop_sfx(std::uint16_t) {calls += 's';}
};
static HammerPlayer dropping() {
    HammerPlayer p;
    p.state.callback = kStateHammerDrop;p.hammer_flag = 1;p.animation = 0x46;
    return p;
}
int main() {
    HammerScene s;
    s.sfx_charge = 1;s.sfx_slam = 2;
    {   // Holding jump charges for 20 updates; the charge sound plays once.
        HammerPlayer p = dropping();p.jump_hold = 1;
        for (int i = 0; i < 19; ++i) {Engine e;state_hammer_drop(p,s,e);assert(e.calls=="c");}
        Engine e;state_hammer_drop(p,s,e);assert(e.calls=="cC"&&p.hammer_timer==20&&p.hammer_flag==0);
        e = Engine();state_hammer_drop(p,s,e);assert(e.calls=="c"&&p.hammer_timer==20);
        // Landing charged facing left: slam, 6px left, reset, animation 0x47, the rush.
        p.on_ground = 1;p.flags = 1;e = Engine();state_hammer_drop(p,s,e);
        assert(e.calls=="cSsA"&&p.ground_speed==-0x60000&&p.hammer_timer==0&&p.hammer_flag==1);
        assert(p.animation==0x47&&p.state.callback==kStateHammerRush);
    }
    {   // Letting go after charging loses the charge; an uncharged landing is just State_Ground.
        HammerPlayer p = dropping();p.hammer_timer = 20;Engine e;state_hammer_drop(p,s,e);
        assert(e.calls=="cs"&&p.hammer_timer==0);
        p.on_ground = 1;e = Engine();state_hammer_drop(p,s,e);assert(p.state.callback==kStateGround);
        // Scene bit 4 forbids charging (the flag stays clear after a reset).
        s.flags_c2cb4 = 0x10;p = dropping();p.hammer_timer = 20;p.jump_hold = 1;p.on_ground = 1;
        e = Engine();state_hammer_drop(p,s,e);assert(p.hammer_flag==0);
        s.flags_c2cb4 = 0;
    }
    {   // The rush: 6px while jump is held, turning with the d-pad, for at most 60 updates.
        HammerPlayer p;p.state.callback = kStateHammerRush;p.on_ground = 1;p.ground_speed = 0x60000;p.jump_hold = 1;
        Engine e;state_hammer_rush(p,s,e);
        assert(p.state.callback==kStateHammerRush&&p.gravity_state.callback==kGravityFalse&&p.hammer_timer==1);
        p.input_left = 1;state_hammer_rush(p,s,e);assert(p.ground_speed==-0x60000&&(p.flags&1));
        p.input_left = 0;p.hammer_timer = 59;state_hammer_rush(p,s,e);
        assert(p.state.callback==kStateGround&&p.hammer_timer==0);
        // Releasing jump, or hitting a wall (angle 0x41..0xc0), ends it; in the air State_Air.
        p = HammerPlayer();p.state.callback = kStateHammerRush;p.ground_speed = 0x60000;p.jump_hold = 0;
        state_hammer_rush(p,s,e);assert(p.state.callback==kStateAir&&p.gravity_state.callback==kGravityTrue);
        p = HammerPlayer();p.state.callback = kStateHammerRush;p.on_ground = 1;p.ground_speed = 0x60000;p.jump_hold = 1;
        p.angle = 0x40;state_hammer_rush(p,s,e);assert(p.state.callback==kStateHammerRush);
        p.angle = 0x41;state_hammer_rush(p,s,e);assert(p.state.callback==kStateGround);
        // Floor mode 2 mirrors the turn and the wall test.
        s.floor_mode = 2;p = HammerPlayer();p.state.callback = kStateHammerRush;p.on_ground = 1;
        p.ground_speed = 0x60000;p.jump_hold = 1;p.angle = 0x80;p.input_right = 1;
        state_hammer_rush(p,s,e);assert(p.state.callback==kStateHammerRush&&(p.flags&1)&&p.ground_speed==-0x60000);
    }
    std::cout << "player hammer tests passed\n";
}
