#include "player_climb.hpp"
#include <cassert>
#include <iostream>
#include <string>
using namespace s3k_player;
struct Engine {
    std::string calls;
    std::int32_t grip[2] = {1, 1};
    int grips = 0;
    std::int32_t hit = 0;
    std::int32_t frame_after = 0;
    std::int32_t moved_x = 0, moved_y = 0;
    void set_animation(ClimbPlayer& p, std::uint16_t, std::uint16_t a, bool force, std::int32_t frame) {
        calls += 'A';
        if (p.animation!=a||force) {p.animation = a;p.frame_id = frame;}
    }
    std::int32_t play_sfx(std::uint16_t) {calls += 'S';return 0;}
    Hitbox get_hitbox(ClimbPlayer&, std::uint8_t) {Hitbox h;h.left = -10;h.top = -20;h.right = 10;h.bottom = 20;return h;}
    void process_animation(ClimbPlayer& p) {calls += 'P';p.frame_id = frame_after;p.anim_speed = 99;}
    std::int32_t tile_grip(ClimbPlayer&, std::uint8_t, std::uint8_t, std::uint8_t, std::int32_t, std::int32_t, std::int32_t) {
        calls += 'G';return grip[grips++];
    }
    std::int32_t tile_collision(ClimbPlayer&, std::uint8_t, std::uint8_t, std::uint8_t, std::int32_t, std::int32_t, bool) {
        calls += 'T';return hit;
    }
    void move_with_hitbox(ClimbPlayer& p, const Hitbox&, const Hitbox&, std::int32_t vx, std::int32_t vy) {
        calls += 'M';moved_x += vx;moved_y += vy;p.x += vx;p.y += vy;
    }
};
static ClimbPlayer climbing() {
    ClimbPlayer p;
    p.state.callback = kStateClimb;p.x = 0x1000000;p.y = 0x1000000;p.animation = 0x4b;
    return p;
}
int main() {
    ClimbScene s;s.bounds_top = 0;s.bounds_bottom = 0x7fffffff;
    // Climbing up 1px (2px with +0x1f4 == 2): the move gets the speed, the animation follows it, vy ends at 0.
    Engine e;ClimbPlayer p = climbing();p.input_up = 1;state_climb(p,s,e);
    assert(e.calls=="GGMTA"&&e.moved_y==-0x10000&&p.animation==0x4c&&p.vy==0&&p.state.callback==kStateClimb);
    p = climbing();p.input_down = 1;p.field_1f4 = 2;e = Engine();state_climb(p,s,e);
    assert(e.moved_y==0x20000&&p.animation==0x4d);
    p = climbing();e = Engine();state_climb(p,s,e);assert(e.moved_y==0&&p.animation==0x4b);
    // Floor mode 2 swaps up and down; the top limit keeps 20px below Zone +0x1b0.
    p = climbing();p.input_up = 1;s.floor_mode = 2;e = Engine();state_climb(p,s,e);assert(e.moved_y==0x10000);
    s.floor_mode = 0;p = climbing();p.input_up = 1;p.y = 0x100000;e = Engine();state_climb(p,s,e);
    assert(p.y==0x140000-0x10000);
    // Blocked by the collision: vy is cleared before the animation is chosen, so Knuckles holds still (0x4b).
    p = climbing();p.input_up = 1;e = Engine();e.hit = 1;state_climb(p,s,e);assert(p.animation==0x4b&&p.vy==0&&e.moved_y==-0x10000);
    // Jump off the wall: 4px away from it, 3.5px up, State_Air, the jump sound; halved with +0x1dc == 1.
    p = climbing();p.flags = 1;p.jump_press = 1;e = Engine();state_climb(p,s,e);
    assert(p.vx==0x40000&&p.ground_speed==0x40000&&p.vy==-0x38000&&(p.flags&1)==0&&p.state.callback==kStateAir);
    assert(p.animation==kAnimJump&&p.anim_speed==0x78&&p.ability_timer==1&&e.calls=="AS");
    p = climbing();p.jump_press = 1;p.field_1dc = 1;e = Engine();state_climb(p,s,e);
    assert(p.vx==-0x20000&&p.vy==-0x1c000&&(p.flags&1)==1);
    // No wall at the hands: snap y to 16px and climb onto the ledge (x kept).
    p = climbing();p.y = 0x1234567;e = Engine();e.grip[0] = 0;state_climb(p,s,e);
    assert(p.state.callback==kStateLedgePullup&&p.climb_timer==1&&p.y==0x1200000+0xa0000&&p.x==0x1000000);
    p = climbing();p.y = 0x1234567;p.field_1e8 = 1;e = Engine();e.grip[0] = 0;state_climb(p,s,e);
    assert(p.y==0x1200000-0x10000&&e.calls=="GGMT");
    // No wall at the feet: let go (State_GlideDrop, animation 0x48 from frame 2).
    p = climbing();e = Engine();e.grip[1] = 0;state_climb(p,s,e);
    assert(p.state.callback==kStateGlideDrop&&p.animation==0x48&&p.frame_id==2);
    // Landed: State_Ground.
    p = climbing();p.on_ground = 1;p.ability_timer = 3;e = Engine();state_climb(p,s,e);
    assert(p.state.callback==kStateGround&&p.ability_timer==0&&e.calls.empty());

    // Pull-up: frame 0 waits 7 updates, then up 10px and 9px forward; frame 1 up 2px and 5px forward;
    // frame 2 ends in State_Ground standing (idle animation) after 10px more.
    p = climbing();p.state.callback = kStateLedgePullup;p.animation = 0x46;p.climb_timer = 1;
    int updates = 0;
    while (p.state.callback==kStateLedgePullup) {e = Engine();state_ledge_pullup(p,s,e);++updates;}
    assert(updates==6+6+6&&p.x==0x1000000+0x90000+0x50000&&p.y==0x1000000-0xa0000-0x20000-0xa0000);
    assert(p.on_ground==1&&p.animation==kAnimIdle&&p.climb_timer==0);
    // Facing left in floor mode 2: mirrored steps (x first, then y).
    s.floor_mode = 2;p = climbing();p.state.callback = kStateLedgePullup;p.animation = 0x46;p.climb_timer = 6;
    p.flags = 1;e = Engine();state_ledge_pullup(p,s,e);
    assert(p.frame_id==1&&e.moved_x==0x90000&&e.moved_y==0xa0000&&e.calls=="AMM");
    // Super: follows ProcessAnimation and puts the animator back.
    s.floor_mode = 0;p = climbing();p.state.callback = kStateLedgePullup;p.animation = 0x46;p.field_36c = 1;
    p.frame_count = 8;e = Engine();e.frame_after = 2;state_ledge_pullup(p,s,e);
    assert(p.climb_timer==2&&e.moved_x==0x50000&&e.moved_y==0x80000&&p.anim_speed!=99&&p.frame_id==0);
    e = Engine();e.frame_after = 7;state_ledge_pullup(p,s,e);assert(p.state.callback==kStateGround);
    std::cout << "player climb tests passed\n";
}
