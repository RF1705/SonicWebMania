#include "player_sidekick.hpp"
#include <cassert>
#include <iostream>
using namespace s3k_player_input;

namespace {
constexpr int PX = 1<<16;

struct Eng {
    SidekickPlayer lead;
    int moves = 0, last_dx = 0, last_dy = 0;
    SidekickPlayer& leader() { return lead; }
    std::int32_t sin256(std::int32_t) { return 0; }
    void move(SidekickPlayer& p, std::int32_t dx, std::int32_t dy, bool) {
        ++moves;
        last_dx = dx;
        last_dy = dy;
        p.vx = 99;   // the caller keeps only the position
    }
};

struct World {
    std::int32_t buttons[5][36] = {};
    std::int32_t sticks[5][18] = {};
    InputContext c;
    SidekickStatic st;
    World() {
        c.buttons = buttons;
        c.sticks = sticks;
        c.player_class = 0x40;
    }
};

SidekickPlayer at(int x, int y) {
    SidekickPlayer p;
    p.x = x*PX;
    p.y = y*PX;
    p.class_id = 0x40;
    p.controller = 2;
    p.on_ground = 1;
    p.input.callback = STATE_AI;
    return p;
}
}  // namespace

int main() {
    {   // The leader's inputs reach the sidekick 15 updates later; positions are kept for 16 frames.
        World w;
        Eng e;
        e.lead = at(100, 100);
        SidekickPlayer p = at(50, 100);
        e.lead.right = 1;
        update_delayed_inputs(p, w.st, w.c, e);
        assert(p.right==0&&w.st.history[3]==1);
        e.lead.right = 0;
        for (int i = 1; i<15; ++i) update_delayed_inputs(p, w.st, w.c, e);
        assert(p.right==0);
        update_delayed_inputs(p, w.st, w.c, e);
        assert(p.right==1);
        update_delayed_inputs(p, w.st, w.c, e);
        assert(p.right==0);
        // The target is the leader's position from 16 updates ago (here the same spot).
        assert(w.st.target_x==100*PX&&w.st.write==w.st.read);
        e.lead.on_ground = 0;   // in the air with +0x1e0 set the target is the leader itself
        e.lead.field_1e0 = 1;
        e.lead.x = 130*PX;
        update_delayed_inputs(p, w.st, w.c, e);
        assert(w.st.target_x==130*PX);
        e.lead.field_2fc = 1;   // a leader that cannot act: the newest kept position
        e.lead.x = 500*PX;
        const int write = w.st.write;
        update_delayed_inputs(p, w.st, w.c, e);
        assert(w.st.write==write&&w.st.target_x==130*PX);
        p.input.callback = STATE_AI_CATCH_UP;   // waiting: the history runs, the inputs stay
        p.up = 5;
        update_delayed_inputs(p, w.st, w.c, e);
        assert(p.up==5);
    }
    {   // Far from the target the sidekick runs toward it; a slow leader on the ground is aimed 32 px behind.
        World w;
        Eng e;
        e.lead = at(200, 100);
        e.lead.on_ground = 0;
        SidekickPlayer p = at(100, 100);
        w.st.target_x = 200*PX;
        for (auto& q : w.st.pos) { q[0] = 200*PX; q[1] = 100*PX; }
        input_ai(p, w.st, w.c, e);
        assert(p.right==1&&p.left==0);
        p = at(300, 100);
        input_ai(p, w.st, w.c, e);
        assert(p.left==1&&p.right==0);
        p = at(180, 100);   // within 48 px: no new direction
        input_ai(p, w.st, w.c, e);
        assert(p.left==0&&p.right==0);
        e.lead.on_ground = 1;   // slow on the ground facing right: the target is 32 px to its left
        p = at(150, 100);
        input_ai(p, w.st, w.c, e);
        assert(p.right==0);
        p = at(119, 100);
        input_ai(p, w.st, w.c, e);
        assert(p.right==1);
    }
    {   // Running into the target's direction on the ground nudges the sidekick with a checked move.
        World w;
        Eng e;
        e.lead = at(200, 100);
        e.lead.on_ground = 0;
        SidekickPlayer p = at(190, 100);
        for (auto& q : w.st.pos) { q[0] = 200*PX; q[1] = 100*PX; }
        p.ground_vel = 0x10000;
        p.vx = 7;
        input_ai(p, w.st, w.c, e);
        assert(e.moves==1&&p.vx==7);
        p.direction = 1;   // facing away: no nudge
        input_ai(p, w.st, w.c, e);
        assert(e.moves==1);
    }
    {   // No running past a leader by more than 8 px on flat ground.
        World w;
        Eng e;
        e.lead = at(100, 100);
        SidekickPlayer p = at(91, 100);
        for (auto& q : w.st.pos) { q[0] = 100*PX; q[1] = 100*PX; }
        e.lead.left = 1;
        w.st.history[2] = 0x7fff;   // the delayed left arrives now
        input_ai(p, w.st, w.c, e);
        assert(p.left==0);
        p = at(93, 100);
        w.st.history[2] = 0x7fff;
        input_ai(p, w.st, w.c, e);
        assert(p.left==1);
    }
    {   // Pushing a wall or a target far above: hold jump, then jump after 30 or 64 frames.
        World w;
        Eng e;
        e.lead = at(100, 100);
        SidekickPlayer p = at(100, 100);
        for (auto& q : w.st.pos) { q[0] = 100*PX; q[1] = 100*PX; }
        p.animation = ANIM_PUSH;
        for (int i = 1; i<30; ++i) {
            input_ai(p, w.st, w.c, e);
            assert(p.jump_hold==1&&p.jump_press==0&&w.st.jump_timer==i);
            p.jump_hold = 0;
        }
        input_ai(p, w.st, w.c, e);
        assert(p.jump_press==1&&p.jump_hold==1&&w.st.jump_timer==0);
        p.animation = 0;
        p.jump_press = p.jump_hold = 0;
        p.y = 140*PX;   // 40 px below the target
        for (int i = 1; i<0x40; ++i) input_ai(p, w.st, w.c, e);
        assert(w.st.jump_timer==0x3f&&p.jump_press==0);
        input_ai(p, w.st, w.c, e);
        assert(p.jump_press==1&&w.st.jump_timer==0);   // the delayed inputs released the hold: a new press
        p.y = 100*PX;
        w.st.jump_timer = 10;
        input_ai(p, w.st, w.c, e);
        assert(w.st.jump_timer==0);
    }
    {   // Stuck under a control lock while slow: the AI spindash.
        World w;
        Eng e;
        e.lead = at(100, 100);
        SidekickPlayer p = at(100, 100);
        for (auto& q : w.st.pos) { q[0] = 100*PX; q[1] = 100*PX; }
        p.control_lock = 10;
        input_ai(p, w.st, w.c, e);
        assert(p.input.callback==STATE_AI_3F30);
        input_ai_spindash1(p, w.st, w.c, e);   // still locked: nothing yet
        assert(p.input.callback==STATE_AI_3F30);
        p.control_lock = 0;
        p.ground_vel = 0x3000;
        w.st.target_x = 50*PX;
        input_ai_spindash1(p, w.st, w.c, e);
        assert(p.input.callback==STATE_AI_4030&&p.ground_vel==0&&p.down==1&&(p.direction&1)&&w.st.jump_timer==1);
        int revs = 0;
        while (p.input.callback==STATE_AI_4030) {
            input_ai_spindash2(p, w.st, w.c, e);
            revs += p.jump_press;
        }
        assert(revs==3&&p.down==0&&w.st.jump_timer==0&&p.input.callback==STATE_AI);   // at 16, 32 and 48
        p.input.callback = STATE_AI_3F30;
        p.collision_mode = 1;   // on a wall: back to following
        input_ai_spindash1(p, w.st, w.c, e);
        assert(p.input.callback==STATE_AI);
    }
    {   // Catch-up: back to following when the leader is 48 px away or after the timer runs out.
        World w;
        Eng e;
        e.lead = at(100, 100);
        SidekickPlayer p = at(60, 100);
        p.input.callback = STATE_AI_CATCH_UP;
        p.field_1ac = -15;
        input_ai_catch_up(p, w.st, w.c, e);
        assert(p.input.callback==STATE_AI_CATCH_UP&&p.field_1ac==-15);   // waits while the leader stands still
        e.lead.right = 1;
        input_ai_catch_up(p, w.st, w.c, e);
        assert(p.field_1ac==14);
        for (int i = 0; i<13; ++i) input_ai_catch_up(p, w.st, w.c, e);
        assert(p.input.callback==STATE_AI_CATCH_UP&&p.field_1ac==1);
        input_ai_catch_up(p, w.st, w.c, e);
        assert(p.input.callback==STATE_AI&&p.field_1ac==0);
        p = at(52, 100);
        p.input.callback = STATE_AI_CATCH_UP;
        p.field_1ac = 5;
        p.field_1b0 = 3;
        input_ai_catch_up(p, w.st, w.c, e);
        assert(p.input.callback==STATE_AI&&p.field_1ac==0&&p.field_1b0==0);
    }
    {   // A second player pressing anything takes over, unless in game mode 1 or barred.
        World w;
        Eng e;
        e.lead = at(100, 100);
        SidekickPlayer p = at(100, 100);
        w.buttons[2][B_DOWN] = 1;
        assert(p2_pressed(p, w.c, w.st));
        input_ai_spindash2(p, w.st, w.c, e);
        assert(p.input.callback==STATE_INPUT_P2);
        w.c.game_mode = 1;
        assert(!p2_pressed(p, w.c, w.st));
        w.c.game_mode = 0;
        w.st.no_join = 1;
        assert(!p2_pressed(p, w.c, w.st));
        w.st.no_join = 0;
        w.buttons[2][B_DOWN] = 0;
        w.buttons[2][B_PRESS] = 1;   // only held buttons count
        assert(!p2_pressed(p, w.c, w.st));
        w.sticks[2][LEFT] = 1;
        assert(p2_pressed(p, w.c, w.st));
    }
    std::cout << "player sidekick tests passed\n";
}
