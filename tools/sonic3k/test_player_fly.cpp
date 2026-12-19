#include "player_fly.hpp"
#include <cassert>
#include <iostream>
#include <string>
using namespace s3k_player;
struct Leader {
    StateSlot state;
    std::int32_t field_1e8 = 0, field_30c = 0;
};
struct Engine {
    std::string calls;
    Leader leader;
    std::uint64_t carry_to = 0;
    void air_control(FlyPlayer&) {calls += 'c';}
    Leader& leader_entity(std::uint16_t) {calls += 'L';return leader;}
    void carry(FlyPlayer&, Leader& l) {calls += 'C';if (carry_to) l.state.callback = carry_to;}
    void set_animation(FlyPlayer& p, std::uint16_t, std::uint16_t a, bool force, std::int32_t frame) {
        calls += 'A';
        if (p.animation!=a||force) {p.animation = a;p.frame_id = frame;}
    }
};
static FlyPlayer flying() {
    FlyPlayer p;
    p.state.callback = kStateFly;p.y = 0x1000000;p.fly_accel = 0x800;p.animation = 0x4b;
    return p;
}
int main() {
    FlyScene s;
    for (int i = 0; i < 4; ++i) {s.bounds_top[i] = 0;s.bounds_bottom[i] = 0x7fffffff;}
    // Gliding down: +0.03125px per update, wings at speed 0x40, carry check, timer counts.
    Engine e;FlyPlayer p = flying();p.vy = 0x20000;state_fly(p,s,e);
    assert(p.vy==0x20800&&p.animation==0x4b&&p.anim_speed==0x40&&p.fly_timer==1&&e.calls=="cLCA");
    // A jump press lifts: -0.125px acceleration until vy passes -1px, then back to falling.
    p.jump_press = 1;e = Engine();state_fly(p,s,e);assert(p.fly_accel==-0x2000&&p.hover_timer==0);
    p.jump_press = 0;
    int updates = 0;
    while (p.fly_accel<0) {e = Engine();state_fly(p,s,e);++updates;}
    assert(p.vy<-0x10000+0x800&&updates>15&&p.anim_speed==0x80);
    // Hovering (vy between -1px and 0) holds the lift for 60 updates.
    p = flying();p.fly_accel = -0x2000;p.vy = 0x2000;p.hover_timer = 0;
    e = Engine();state_fly(p,s,e);assert(p.vy==0&&p.hover_timer==0);
    for (int i = 0; i < 60; ++i) {p.vy = 0;p.fly_accel = 0;e = Engine();state_fly(p,s,e);}
    assert(p.hover_timer==60&&p.fly_accel==0);
    e = Engine();state_fly(p,s,e);assert(p.fly_accel==0x800);
    // No rising within 16px of the top bound.
    p = flying();p.y = 0x80000;p.vy = -0x30000;p.fly_accel = -0x2000;e = Engine();state_fly(p,s,e);assert(p.vy==0);
    // Floor mode 2 mirrors the acceleration.
    s.floor_mode = 2;p = flying();p.vy = -0x20000;e = Engine();state_fly(p,s,e);assert(p.vy==-0x20800);
    s.floor_mode = 0;
    // Tired after 480 updates (animation 0x4c; 0x4f while carrying), jump presses no longer lift.
    p = flying();p.fly_timer = 0x1df;e = Engine();state_fly(p,s,e);assert(p.fly_timer==0x1e0&&p.animation==0x4c);
    p.jump_press = 1;p.fly_accel = 0x800;e = Engine();state_fly(p,s,e);
    assert(p.fly_timer==0x1e0&&p.fly_accel==0x800&&e.calls=="cLCA");
    e = Engine();e.carry_to = kStateCarried;state_fly(p,s,e);assert(p.animation==0x4f);
    // Carrying: animation 0x4d rising, 0x4e otherwise; underwater 0x52 and no lift.
    p = flying();p.vy = -0x20000;e = Engine();e.carry_to = kStateCarried;state_fly(p,s,e);
    assert(p.animation==0x4d&&p.anim_speed==0x80);
    p = flying();p.underwater = 1;p.jump_press = 1;e = Engine();e.carry_to = kStateCarried;state_fly(p,s,e);
    assert(p.animation==0x52&&p.fly_accel==0x800);
    p = flying();p.underwater = 1;e = Engine();state_fly(p,s,e);assert(p.animation==0x50&&p.anim_speed==0x20);
    // No carrying with +0x1e8 or in scene mode 3.
    s.scene_0 = 3;p = flying();e = Engine();state_fly(p,s,e);assert(e.calls=="cLA");
    // Landed: State_Ground and Gravitytrue.
    s.scene_0 = 0;p = flying();p.on_ground = 1;e = Engine();state_fly(p,s,e);
    assert(p.state.callback==kStateGround&&p.gravity_state.callback==kGravityTrue&&e.calls=="c");
    std::cout << "player fly tests passed\n";
}
