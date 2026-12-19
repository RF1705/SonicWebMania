#include "player_state_ground.hpp"
#include <cassert>
#include <iostream>
#include <string>
using namespace s3k_player;
struct Engine {
    std::string calls;
    std::int32_t speed_after = 0;
    std::int32_t jumping_after = 1;
    template <class P> void set_animation(P& p, std::uint16_t, std::uint16_t a, bool force, std::int32_t frame) {
        calls += 'A';
        if (p.animation!=a||force) {p.animation = a;p.frame_id = frame;}
    }
    void play_sfx(std::uint16_t) {calls += 'S';}
    void smooth_rotation(GroundStatePlayer&) {calls += 'r';}
    void ground_movement(GroundStatePlayer& p) {calls += 'm';p.ground_speed = speed_after;}
    void ground_animation(GroundStatePlayer&) {calls += 'a';}
    void jump_start(GroundStatePlayer& p) {calls += 'J';p.jumping = jumping_after;}
    void roll_start(GroundStatePlayer&) {calls += 'R';}
};
static GroundStatePlayer base() {
    GroundStatePlayer p;
    p.on_ground = 1;p.state.callback = kStateGround;
    return p;
}
int main() {
    // Leaving the ground: State_Air with Gravitytrue, nothing else runs.
    Engine e;GroundStatePlayer p = base();p.on_ground = 0;
    state_ground(p,0,9,e);
    assert(p.state.callback==kStateAirCb&&p.gravity_state.callback==kGravityTrue&&e.calls.empty());
    // Normal update: rotation, movement, Gravityfalse, ground animation.
    e = Engine();p = base();state_ground(p,0,9,e);
    assert(e.calls=="rma"&&p.gravity_state.callback==kGravityFalse);
    // Push counter while stopped against a wall; reset when moving fast or releasing.
    e = Engine();p = base();p.input_right = 1;state_ground(p,0,9,e);state_ground(p,0,9,e);assert(p.push==2);
    p.input_right = 0;state_ground(p,0,9,e);assert(p.push==0);
    // Jump: only from State_Ground; a failed jump clears +0x1ac.
    e = Engine();p = base();p.jump_press = 1;p.field_1ac = 5;state_ground(p,0,9,e);
    assert(e.calls=="rmaJ"&&p.field_1ac==5);
    e = Engine();e.jumping_after = 0;p = base();p.jump_press = 1;p.field_1ac = 5;state_ground(p,0,9,e);
    assert(p.field_1ac==0);
    // Down while moving rolls (with the roll sound), using the speed after the movement.
    e = Engine();e.speed_after = 0x30000;p = base();p.input_down = 1;state_ground(p,0,9,e);assert(e.calls=="rmaRS");
    // Standing on a flat floor: up looks up, down crouches.
    e = Engine();p = base();p.input_up = 1;state_ground(p,0,9,e);
    assert(p.state.callback==kStateLookUp&&p.animation==kAnimLookUp&&p.frame_id==1);
    e = Engine();e.speed_after = 0x8000;p = base();p.input_down = 1;state_ground(p,0,9,e);
    assert(p.state.callback==kStateCrouch&&p.animation==kAnimCrouch);
    // Not on a steep slope, and the angle window follows the floor mode.
    e = Engine();p = base();p.input_down = 1;p.angle = 0x30;state_ground(p,0,9,e);assert(p.state.callback==kStateGround);
    assert(ground_level_for_floor(0x1f,0)&&ground_level_for_floor(0xe1,0)&&!ground_level_for_floor(0x20,0));
    assert(ground_level_for_floor(0x40,1)&&!ground_level_for_floor(0x20,1)&&ground_level_for_floor(0x80,2));
    // Roll start: the ball drops by the jump offset toward the surface.
    RollPlayer r;r.jump_offset = 0x50000;r.has_linked = true;roll_start(r,e);
    assert(r.y==0x50000&&r.linked_c4==0x50000&&r.state.callback==kStateRollCb&&r.animation==kAnimJump);
    r = RollPlayer();r.jump_offset = 0x50000;r.collision_mode = 3;roll_start(r,e);assert(r.x==-0x50000&&r.y==0);
    std::cout << "player state ground ok\n";
}
