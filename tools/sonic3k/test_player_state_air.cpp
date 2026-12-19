#include "player_state_air.hpp"
#include <cassert>
#include <iostream>
#include <vector>
using namespace s3k_player;
// Minimal engine: SetSpriteAnimation semantics (no change for the same animation unless forced).
struct Engine {
    std::vector<std::uint64_t> runs;
    int animation_calls = 0;
    void set_animation(AirStatePlayer& p, std::uint16_t, std::uint16_t a, bool force, std::int32_t frame) {
        ++animation_calls;
        if (p.air.animation!=a||force) {p.air.animation = a;p.frame_id = frame;p.anim_speed = 0x20;}
    }
    void run_state(AirStatePlayer&, std::uint64_t cb) {runs.push_back(cb);}
};
static AirStatePlayer base() {
    AirStatePlayer p;
    p.air.top_speed = 0x60000;p.air.air_acceleration = 0x1800;p.air.jump_cap = -0x40000;
    p.air.vy = 0x10000;p.air.animation = kAnimFall;
    return p;
}
int main() {
    Engine e;
    // Airborne: Gravitytrue installed, landing will enter State_Ground; the scene value is copied.
    AirStatePlayer p = base();
    state_air(p,1234,0,e);
    assert(p.scene_value==1234&&p.gravity_state.callback==kGravityTrue&&p.next_ground_state.callback==kStateGround);
    // Landing switches the state and the gravity callback.
    p = base();p.on_ground = 1;p.state.callback = 0x1e63a0;
    state_air(p,0,0,e);
    assert(p.state.callback==kStateGround&&p.gravity_state.callback==kGravityFalse&&p.state.timer==0);
    // A slot with a higher priority, or locked with 0xff, is not replaced.
    StateSlot s;s.priority = 1;assert(!state_set(s,kStateGround));
    s.priority = 0xff;assert(!state_set(s,kStateGround,0xff));
    s.priority = 1;s.timer = 5;assert(state_set(s,kStateGround,2)&&s.timer==0&&s.priority==2);
    // Walking off a ledge: fall animation keeps the frame and at least speed 0x40.
    p = base();p.air.animation = kAnimWalk;p.frame_id = 3;p.anim_speed = 0x10;
    state_air(p,0,0,e);
    assert(p.air.animation==kAnimFall&&p.frame_id==3&&p.anim_speed==0x40);
    // Jog: fall from frame 0 with the old speed.
    p = base();p.air.animation = kAnimJog;p.frame_id = 3;p.anim_speed = 0x90;
    state_air(p,0,0,e);
    assert(p.air.animation==kAnimFall&&p.frame_id==0&&p.anim_speed==0x90);
    // Skid counts down before it turns into the fall animation.
    p = base();p.air.animation = kAnimSkid;p.skid_timer = 2;
    state_air(p,0,0,e);assert(p.skid_timer==1&&p.air.animation==kAnimSkid);
    p.skid_timer = 0;state_air(p,0,0,e);assert(p.air.animation==kAnimFall);
    // Spring twirl ends once falling and resumes the stored animation.
    p = base();p.air.animation = kAnimSpringTwirl;p.stored_animation = kAnimJump;
    state_air(p,0,0,e);assert(p.air.animation==kAnimJump);
    p = base();p.air.animation = kAnimSpringTwirl;p.air.vy = -0x10000;p.stored_animation = kAnimJump;
    state_air(p,0,0,e);assert(p.air.animation==kAnimSpringTwirl);
    // Spindash in the air: landing continues into State_Spindash.
    p = base();p.air.animation = kAnimSpindash;
    state_air(p,0,0,e);assert(p.next_ground_state.callback==kStateSpindash);
    // Jump ability runs once vy has reached the jump cap; its timer counts down.
    p = base();p.air.animation = kAnimJump;p.ability.callback = 0x1e0000;p.ability.timer = 2;
    p.air.vy = -0x50000;e.runs.clear();state_air(p,0,0,e);assert(e.runs.empty()&&p.ability.timer==2);
    p.air.vy = -0x40000;state_air(p,0,0,e);assert(e.runs.size()==1&&e.runs[0]==0x1e0000&&p.ability.timer==1);
    p.air.vy = 0x40000;e.runs.clear();state_air(p,0,2,e);assert(e.runs.size()==1);   // ceiling: mirrored
    std::cout << "player state air ok\n";
}
