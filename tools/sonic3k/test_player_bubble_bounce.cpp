#include "player_bubble_bounce.hpp"
#include <cassert>
#include <cmath>
#include <iostream>
#include <string>
using namespace s3k_player;
struct Engine {
    std::string calls;
    ShieldEntity shield;
    std::uint16_t slot_seen = 0, played = 0;
    void air_control(BubblePlayer&) {calls += 'c';}
    std::int32_t sin256(std::int32_t a) {return (int)(std::sin((a & 0xff) * M_PI / 128) * 256);}
    std::int32_t cos256(std::int32_t a) {return (int)(std::cos((a & 0xff) * M_PI / 128) * 256);}
    template <class P> void set_animation(P& p, std::uint16_t, std::uint16_t a, bool force, std::int32_t frame) {
        calls += 'A';
        if (p.animation!=a||force) {p.animation = a;p.frame_id = frame;}
    }
    std::uint16_t entity_slot(BubblePlayer&) {calls += 'e';return 1;}
    ShieldEntity& shield_at(std::uint16_t s) {calls += 'G';slot_seen = s;return shield;}
    std::int32_t play_sfx(std::uint16_t sfx) {calls += 'S';played = sfx;return 0;}
};
static BubblePlayer diving() {
    BubblePlayer p;
    p.shield = 2;p.state.callback = kStateBubbleBounce;p.vy = 0x80000;
    return p;
}
int main() {
    BubbleScene s;
    s.shield_slot_base = 0x40;s.sfx_bounce = 0x77;
    {   // Diving: air control only.
        Engine e;BubblePlayer p = diving();p.field_2a4 = 5;state_bubble_bounce(p,s,e);
        assert(e.calls=="c"&&p.field_2a4==5&&p.state.callback==kStateBubbleBounce);
    }
    {   // The bubble lost (other shield, invincible or super): State_Air at once.
        Engine e;BubblePlayer p = diving();p.shield = 3;state_bubble_bounce(p,s,e);
        assert(p.state.callback==kStateAir&&e.calls.empty());
        p = diving();p.super_state = 2;e = Engine();state_bubble_bounce(p,s,e);assert(p.state.callback==kStateAir);
    }
    {   // Landing on flat ground at rest: 7.5px straight up, jump animation, shield squash, sound.
        Engine e;BubblePlayer p = diving();p.on_ground = 1;BubbleCamera cam;p.camera = &cam;
        state_bubble_bounce(p,s,e);
        assert(p.vx==0&&p.vy==-0x78000&&p.on_ground==0&&p.state.callback==kStateAir);
        assert(p.animation==kAnimJump&&p.anim_speed==0x30&&p.apply_jump_cap==1&&p.ability_flag==1);
        assert(e.slot_seen==0x41&&e.shield.anim.animation==10&&e.shield.state.callback==kShieldBubbleBounce);
        assert(cam.field_b8==0x200000&&cam.field_bc==1&&e.played==0x77);
    }
    {   // Underwater only 4px; the ground speed carries over and speeds up the spin (capped at 0xf0).
        Engine e;BubblePlayer p = diving();p.on_ground = 1;p.underwater = 1;p.ground_speed = 0x100000;
        state_bubble_bounce(p,s,e);
        assert(p.vy==-0x40000&&p.vx==0x100000&&p.anim_speed==0xf0);
    }
    {   // Scene +0x4c34dc selects the shield's second animator; floor mode sets angle and mode.
        s.scene_4c34dc = 1;s.floor_mode = 2;Engine e;BubblePlayer p = diving();p.on_ground = 1;
        state_bubble_bounce(p,s,e);
        assert(e.shield.anim2.animation==10&&p.angle==0x80&&p.collision_mode==2);
    }
    std::cout << "player bubble bounce tests passed\n";
}
