// Synthetic checks of player_tube_roll.hpp: in a tube a rolling player keeps rolling and cannot jump; leaving the
// ground switches to State_TubeAirRoll with gravity at once, landing back to State_TubeRoll; the control lock hides
// left and right from the movement for its frames; the camera's hold (+0xbc) is cleared on the ground.
#include "player_tube_roll.hpp"

#include <cassert>
#include <iostream>
#include <vector>

using namespace s3k_player;

namespace {
struct Engine {
    std::vector<int> calls;
    int seen_left = -1, seen_right = -1;
    int ground_after = 1;
    void smooth_rotation(TubePlayer&) { calls.push_back(10); }
    void roll_movement(TubePlayer& p) {
        calls.push_back(11);
        seen_left = p.input_left;
        seen_right = p.input_right;
        p.on_ground = ground_after;
    }
    void air_control(TubePlayer& p) {
        calls.push_back(12);
        seen_left = p.input_left;
        p.on_ground = ground_after;
    }
    void gravity_true(TubePlayer&) { calls.push_back(16); }
};

TubePlayer roller() {
    TubePlayer p;
    p.on_ground = 1;
    p.ground_speed = 0x60000;
    p.character_id = 1;
    p.state.callback = kStateTubeRoll;
    p.has_linked = true;
    p.linked_bc = 5;
    p.field_2c4 = 2;
    return p;
}
}  // namespace

int main() {
    {   // rolling on: the animation speed as State_Roll, the camera's hold cleared, no jump
        Engine g;
        TubePlayer p = roller();
        p.apply_jump_cap = 1;
        state_tube_roll(p, g);
        assert((g.calls==std::vector<int>{10, 11}));
        assert(p.state.callback==kStateTubeRoll&&p.anim_speed==0xf0);
        assert(p.anim_speed==roll_animation_speed(0x60000, 1)&&p.linked_bc==0&&p.field_2c4==0&&p.apply_jump_cap==0);
    }
    {   // the control lock hides left and right for its frames
        Engine g;
        TubePlayer p = roller();
        p.control_lock = 1;
        p.input_left = 1;
        p.input_right = 1;
        state_tube_roll(p, g);
        assert(g.seen_left==0&&g.seen_right==0&&p.control_lock==0&&p.input_left==1&&p.input_right==1);
        state_tube_roll(p, g);
        assert(g.seen_left==1&&g.seen_right==1);
    }
    {   // off the ground: State_TubeAirRoll and gravity at once; landing: State_TubeRoll again
        Engine g;
        TubePlayer p = roller();
        g.ground_after = 0;
        state_tube_roll(p, g);
        assert(p.state.callback==kStateTubeAirRoll&&g.calls.back()==16&&p.linked_bc==5);
        g.calls.clear();
        state_tube_air_roll(p, g);
        assert((g.calls==std::vector<int>{10, 12, 16})&&p.state.callback==kStateTubeAirRoll);
        assert(p.state_110.callback==kStateTubeRoll);   // the state to land in
        g.ground_after = 1;
        state_tube_air_roll(p, g);
        assert(p.state.callback==kStateTubeRoll&&p.linked_bc==0);
    }
    {   // a locked state slot is left as it is
        Engine g;
        TubePlayer p = roller();
        p.state.priority = 0xff;
        g.ground_after = 0;
        state_tube_roll(p, g);
        assert(p.state.callback==kStateTubeRoll);
    }
    std::cout << "tube roll: ok\n";
    return 0;
}
