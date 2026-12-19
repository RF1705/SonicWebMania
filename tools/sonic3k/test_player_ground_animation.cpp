#include "player_ground_animation.hpp"
#include <cassert>
#include <iostream>
#include <string>
using namespace s3k_player;
struct Engine {
    std::string calls;
    int ledge = 0;     // grip result per probe (bit i = probe i)
    int grips = 0;
    StateSlot dust;
    void set_animation(GroundAnimPlayer& p, std::uint16_t, std::uint16_t a, bool force, std::int32_t frame) {
        calls += 'A';
        if (p.animation!=a||force) {p.animation = a;p.frame_id = frame;p.anim_speed = 1;}
    }
    void play_sfx(std::uint16_t) {calls += 'S';}
    StateSlot& spawn_dust(GroundAnimPlayer&, std::uint16_t, std::int32_t, std::int32_t) {calls += 'D';return dust;}
    std::int32_t tile_grip(GroundAnimPlayer& p, std::uint8_t, std::uint8_t, std::uint8_t, std::int32_t, std::int32_t, std::int32_t) {
        calls += 'T';p.x += 0x10000;   // the probe moves the player; the routine restores it
        return (ledge>>grips++)&1;
    }
};
static GroundAnimPlayer base() {
    GroundAnimPlayer p;
    p.state = kStateGround;p.character_id = 1;p.jog_threshold = 0x60000;p.dash_threshold = 0x70000;
    p.acceleration = 0xc00;
    return p;
}
int main() {
    GroundAnimScene scene;
    // Walking: Walk with speed 0x14 + |speed|*60/0x60000; Run from 6px, Dash from 7px.
    Engine e;GroundAnimPlayer p = base();p.ground_speed = 0x30000;ground_animation(p,scene,e);
    assert(p.animation==kAnimWalk&&p.anim_speed==0x14+30&&p.jog_threshold==0x60000&&p.dash_threshold==0x70000);
    p = base();p.ground_speed = 0x60000;ground_animation(p,scene,e);
    assert(p.animation==kAnimRun&&p.anim_speed==0x50&&p.jog_threshold==0x58000&&p.dash_threshold==0x68000);
    p = base();p.ground_speed = -0x70000;ground_animation(p,scene,e);assert(p.animation==kAnimRun&&p.anim_speed==0xf0);
    scene.flags_c2cb4 = 4;p = base();p.ground_speed = 0x70000;ground_animation(p,scene,e);assert(p.animation==kAnimDash);
    scene.flags_c2cb4 = 0;p = base();p.character_id = 2;p.ground_speed = 0x70000;ground_animation(p,scene,e);
    assert(p.animation==kAnimDash);
    // Skid start: Skid animation, sound and dust; a slow skid lasts 8 updates less.
    e = Engine();p = base();p.skid_timer = 10;p.ground_speed = 0x40000;ground_animation(p,scene,e);
    assert(e.calls=="ASD"&&p.animation==kAnimSkid&&p.skid_timer==1&&e.dust.callback==kDustState);
    // Skidding ends once the speed no longer points the way the player faces.
    p.skid_timer = 3;p.ground_speed = 0x10000;p.flags = 0;ground_animation(p,scene,e);assert(p.animation==kAnimSkid&&p.skid_timer==2);
    p.ground_speed = -0x10000;ground_animation(p,scene,e);
    assert(p.animation==kAnimWalk&&p.skid_timer==-1);
    // Pushing: counter beyond +-2 shows Push and is clamped to +-3.
    p = base();p.push = 9;ground_animation(p,scene,e);assert(p.animation==kAnimPush&&p.push==3);
    // Only probe 0 grips: Balance 2 for Sonic, facing bit set in floor mode 0.
    e = Engine();e.ledge = 1;p = base();p.flags = 0;ground_animation(p,scene,e);
    assert(e.calls=="TTTTTA"&&p.animation==kAnimBalance2&&(p.flags&1)==1&&p.x==0&&p.balance_mask==0);
    e = Engine();e.ledge = 3;p = base();p.character_id = 4;ground_animation(p,scene,e);assert(p.animation==kAnimBalance1);
    // No ledge: idle, then bored after 240 updates.
    e = Engine();e.ledge = 0x1f;p = base();p.idle_timer = 5;ground_animation(p,scene,e);
    assert(p.animation==kAnimIdle&&p.idle_timer==6);
    p.idle_timer = 0xf0;ground_animation(p,scene,e);assert(p.animation==kAnimBored1&&p.idle_timer==0xf0);
    // Sonic with +0x36c: Bored 2 at 720 and back to idle once it has played (frame 0x43).
    GroundAnimPlayer q = base();q.field_36c = 1;q.idle_timer = 0x2d0;Engine f;
    idle_animation(q,f);assert(q.animation==kAnimBored2);q.frame_id = 0x43;idle_animation(q,f);assert(q.idle_timer==0);
    std::cout << "player ground animation ok\n";
}
