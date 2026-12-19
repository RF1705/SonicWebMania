#include "player_crouch_lookup.hpp"
#include <cassert>
#include <iostream>
#include <string>
using namespace s3k_player;
struct Engine {
    std::string calls;
    SpindashDust dust;
    template <class P> void set_animation(P& p, std::uint16_t, std::uint16_t a, bool force, std::int32_t frame) {
        calls += 'A';
        if (p.animation!=a||force) {p.animation = a;p.frame_id = frame;}
    }
    void ground_movement(CrouchPlayer&) {calls += 'm';}
    void jump_start(CrouchPlayer&) {calls += 'J';}
    void state_ground(CrouchPlayer&) {calls += 'G';}
    void run_state(CrouchPlayer&, std::uint64_t cb) {calls += 'U';assert(cb==0x1234);}
    SpindashDust& spawn_spindash_dust(CrouchPlayer&, std::uint16_t, std::int32_t, std::int32_t) {calls += 'D';return dust;}
    std::int32_t play_sfx(std::uint16_t) {calls += 'S';return 0;}
};
static CrouchPlayer crouching() {
    CrouchPlayer p;
    p.state.callback = kStateCrouch;p.input_down = 1;p.has_linked = true;p.input_left = 1;
    return p;
}
static CrouchPlayer looking() {
    CrouchPlayer p;
    p.state.callback = kStateLookUp;p.input_up = 1;p.has_linked = true;
    return p;
}
int main() {
    CrouchScene sc;sc.look_delay = 0x78;sc.look_limit = 0x68;
    // Crouching: inputs cleared before the movement, Gravityfalse, air state State_Air, Crouch from frame 1.
    Engine e;CrouchPlayer p = crouching();state_crouch(p,sc,e);
    assert(e.calls=="mA"&&p.input_left==0&&p.gravity_state.callback==kGravityFalse&&p.air_state.callback==kStateAir);
    assert(p.animation==kAnimCrouch&&p.frame_id==1&&p.look_timer==1&&p.camera_offset==0);
    // After 60 updates the camera pans down by 2 per update up to 0x60; reversed on the ceiling.
    p.look_timer = 0x3c;p.camera_offset = 0x5f;state_crouch(p,sc,e);assert(p.camera_offset==0x61);
    state_crouch(p,sc,e);assert(p.camera_offset==0x61);
    sc.floor_mode = 2;p.camera_offset = 0;state_crouch(p,sc,e);assert(p.camera_offset==-2);sc.floor_mode = 0;
    // The last crouch frame holds.
    p.frame_id = 4;p.animation = kAnimCrouch;p.anim_speed = 9;e = Engine();state_crouch(p,sc,e);assert(p.anim_speed==0);
    // Jump while crouching starts the spindash.
    e = Engine();p = crouching();p.jump_press = 1;p.ground_speed = 0x8000;p.charge = 5;p.charge_count = 3;p.draw_group = 2;
    state_crouch(p,sc,e);
    assert(e.calls=="mADAAS"&&p.state.callback==kStateSpindash&&p.animation==kAnimSpindash&&p.ground_speed==0);
    assert(p.charge==0&&p.charge_count==0&&e.dust.state.callback==kDustSpinDash&&e.dust.draw_group==2);
    // Releasing down: Idle and State_Ground right away ...
    e = Engine();p = crouching();p.input_down = 0;state_crouch(p,sc,e);
    assert(e.calls=="mAG"&&p.state.callback==kStateGround&&p.animation==kAnimIdle);
    // ... or, with +0x36c, the animation runs back at speed 0x80 until frame 0, and jumping still works.
    e = Engine();p = crouching();p.input_down = 0;p.field_36c = 1;p.frame_id = 3;p.jump_press = 1;state_crouch(p,sc,e);
    assert(e.calls=="mJ"&&p.state.callback==kStateCrouch&&p.anim_speed==0x80);
    p.frame_id = 0;e = Engine();state_crouch(p,sc,e);assert(p.state.callback==kStateGround);

    // Looking up: LookUp from frame 1, movement with cleared inputs, camera pans up after the delay.
    e = Engine();CrouchPlayer q = looking();q.input_right = 1;state_lookup(q,sc,e);
    assert(e.calls=="Am"&&q.animation==kAnimLookUp&&q.frame_id==1&&q.input_right==0&&q.look_timer==1);
    q.look_timer = 0x78;q.camera_offset = -0x67;state_lookup(q,sc,e);assert(q.camera_offset==-0x69);
    state_lookup(q,sc,e);assert(q.camera_offset==-0x69);
    q.swap_inputs = 1;q.camera_offset = 0;state_lookup(q,sc,e);assert(q.camera_offset==2&&q.rotation==0x80);
    q = looking();q.frame_id = 5;q.animation = kAnimLookUp;q.anim_speed = 7;state_lookup(q,sc,e);assert(q.anim_speed==0);
    // Jump: the +0x2d8 slot if set (its timer counts down), else the normal jump.
    e = Engine();q = looking();q.jump_press = 1;state_lookup(q,sc,e);assert(e.calls=="AmJ");
    e = Engine();q = looking();q.jump_press = 1;q.up_jump.callback = 0x1234;q.up_jump.timer = 3;state_lookup(q,sc,e);
    assert(e.calls=="AmU"&&q.up_jump.timer==2);
    // Releasing up: straight to State_Ground, or with +0x36c back at speed 0x40 until frame 0 or a direction.
    e = Engine();q = looking();q.input_up = 0;state_lookup(q,sc,e);assert(e.calls=="AG"&&q.state.callback==kStateGround);
    e = Engine();q = looking();q.input_up = 0;q.field_36c = 1;q.frame_id = 2;state_lookup(q,sc,e);
    assert(e.calls=="m"&&q.state.callback==kStateLookUp&&q.anim_speed==0x40);
    q.input_left = 1;state_lookup(q,sc,e);assert(q.state.callback==kStateGround);
    e = Engine();q = looking();q.input_up = 0;q.field_36c = 1;q.frame_id = 2;q.jump_press = 1;state_lookup(q,sc,e);
    assert(e.calls=="mJ"&&q.state.callback==kStateLookUp);
    std::cout << "player crouch lookup ok\n";
}
