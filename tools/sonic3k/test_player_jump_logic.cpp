#include "player_jump_logic.hpp"
#include <cassert>
#include <cmath>
#include <iostream>
#include <vector>
using namespace s3k_player;
struct Engine {
    std::vector<std::uint16_t> sfx;
    std::int32_t sin256(std::int32_t a) {return static_cast<std::int32_t>(std::sin((a&255)*M_PI/128)*256);}
    std::int32_t cos256(std::int32_t a) {return static_cast<std::int32_t>(std::cos((a&255)*M_PI/128)*256);}
    void set_animation(JumpPlayer& p, std::uint16_t, std::uint16_t a, bool force, std::int32_t frame) {
        if (p.animation!=a||force) {p.animation = a;p.frame_id = frame;p.anim_speed = 1;}
    }
    void play_sfx(std::uint16_t id) {sfx.push_back(id);}
};
static JumpPlayer base() {
    JumpPlayer p;
    p.jump_strength = 0x68000;p.jump_offset = 0x50000;p.on_ground = 1;p.state.callback = kStateGround;
    p.character_id = 1;
    return p;
}
int main() {
    Engine e;
    // Flat floor, standing: straight up with the jump strength, y raised by the jump offset.
    JumpPlayer p = base();p.y = 0x1000000;
    jump_start(p,0,77,e);
    assert(p.vx==0&&p.vy==-0x68000&&p.y==0x1050000&&p.on_ground==0&&p.jumping==1);
    assert(p.state.callback==kStateAir&&p.animation==kAnimJump&&p.anim_speed==0x30);
    assert(p.apply_jump_cap==1&&p.jump_ability==1&&e.sfx.size()==1&&e.sfx[0]==77);
    // Running: the ground speed carries over into vx and drives the animation speed.
    p = base();p.ground_speed = 0x60000;
    jump_start(p,0,77,e);
    assert(p.vx==0x60000&&p.vy==-0x68000&&p.anim_speed==0xf0);
    // Speed is capped below 0xf0; Tails always uses 0x78.
    assert(jump_animation_speed(0x100000,1)==0xf0&&jump_animation_speed(-0x60000,1)==0xf0&&jump_animation_speed(-0x20000,1)==0x30+0x50);
    assert(jump_animation_speed(0x30000,1)==0x30+0x78&&jump_animation_speed(0x100000,2)==0x78);
    // Rolling or on a wall: no jump offset; the angle snaps to the floor mode.
    p = base();p.state.callback = kStateRoll;jump_start(p,0,77,e);assert(p.y==0);
    p = base();p.collision_mode = 1;p.angle = 0x40;jump_start(p,1,77,e);
    assert(p.y==0&&p.angle==0x40&&p.collision_mode==1&&p.vx==0x68000&&p.vy==0);
    // +0x20c set mutes the jump sound unless +0x5e or +0x1cc is set too.
    e.sfx.clear();p = base();p.field_20c = 1;jump_start(p,0,77,e);assert(e.sfx.empty());
    p = base();p.field_20c = 1;p.field_1cc = 1;jump_start(p,0,77,e);assert(e.sfx.size()==1);
    std::cout << "player jump logic ok\n";
}
