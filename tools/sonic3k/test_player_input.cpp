#include "player_input.hpp"
#include <cassert>
#include <iostream>
#include <vector>
using namespace s3k_player_input;

namespace {
struct Eng {
    bool connected = true;
    std::vector<std::uint16_t> sfx;
    int assigned = 0, last_device = 0, animations = 0, last_anim = -1, b0 = 0;
    bool controller_connected(std::uint8_t) { return connected; }
    void assign_controller(std::uint8_t, std::int32_t d) { ++assigned; last_device = d; }
    void play_sfx(std::uint16_t s) { sfx.push_back(s); }
    void set_animation(InputPlayer&, std::uint16_t, std::uint16_t a) { ++animations; last_anim = a; }
    void api_b0(bool) { ++b0; }
};

struct World {
    std::int32_t buttons[5][36] = {};
    std::int32_t sticks[5][18] = {};
    std::int32_t idle = 0, flag_12cc = 0;
    std::uint8_t debug_flag = 0;
    InputContext c;
    World() {
        c.buttons = buttons;
        c.sticks = sticks;
        c.player_class = 0x40;
        c.sfx_127e = 0x33;
        c.idle_timer = &idle;
        c.flag_12cc = &flag_12cc;
        c.debug_class = 0x50;
        c.debug_flag = &debug_flag;
        c.debug_draw_group = 9;
    }
};

InputPlayer player(std::uint8_t controller) {
    InputPlayer p;
    p.class_id = 0x40;
    p.controller = controller;
    p.player_id = 1;
    return p;
}
}  // namespace

int main() {
    {   // Buttons and stick combine; left and right together cancel; A, B or C jump.
        World w;
        Eng e;
        InputPlayer p = player(1);
        w.buttons[1][UP] = 1;
        w.sticks[1][RIGHT] = 1;
        w.buttons[1][B_PRESS] = 1;
        w.buttons[1][C_DOWN] = 1;
        input_p1(p, w.c, e);
        assert(p.up==1&&p.down==0&&p.left==0&&p.right==1&&p.jump_press==1&&p.jump_hold==1);
        w.buttons[1][LEFT] = 1;
        input_p1(p, w.c, e);
        assert(p.left==0&&p.right==0);
        w.buttons[1][LEFT] = 2;   // only exactly 1 and 1 cancel
        input_p1(p, w.c, e);
        assert(p.left==2&&p.right==1);
        w.buttons[1][X_PRESS] = 1;   // X does not jump for player 1 (but enters debug mode when allowed)
        w.buttons[1][B_PRESS] = 0;
        input_p1(p, w.c, e);
        assert(p.jump_press==0&&w.debug_flag==0);
        p.controller = 5;   // an invalid controller changes nothing
        p.up = 7;
        input_p1(p, w.c, e);
        assert(p.up==7);
    }
    {   // The +0x60 button in game mode 1 plays a sound.
        World w;
        Eng e;
        InputPlayer p = player(1);
        w.buttons[1][BUTTON_64] = 1;
        input_p1(p, w.c, e);
        assert(e.sfx.empty());
        w.c.game_mode = 1;
        input_p1(p, w.c, e);
        assert(e.sfx.size()==1&&e.sfx[0]==0x33);
    }
    {   // Debug mode: controller 1, setting on, X pressed, not in game mode 2 or the blocking state.
        World w;
        Eng e;
        InputPlayer p = player(1);
        p.vx = 5;
        p.vy = 6;
        p.ground_vel = 7;
        p.jump_press = p.jump_hold = 1;
        p.saved_input.callback = 0x123;
        w.c.debug_setting = 1;
        w.buttons[1][X_PRESS] = 1;
        w.c.game_mode = 2;
        input_parked(p, w.c, e);
        assert(p.class_id==0x40);
        w.c.game_mode = 0;
        p.state = STATE_DEBUG_BLOCK;
        input_parked(p, w.c, e);
        assert(p.class_id==0x40);
        p.state = 0;
        input_parked(p, w.c, e);
        assert(p.class_id==0x50&&p.vx==0&&p.vy==0&&p.ground_vel==0&&p.draw_group==9);
        assert(e.animations==1&&e.last_anim==7&&e.b0==1);
        assert(p.jump_press==0&&p.jump_hold==0&&p.input.callback==0x123);
        assert(p.field_5d==1&&p.field_54==2&&w.debug_flag==1);
        assert(w.flag_12cc==0);
        p.player_id = 0;   // player 0 always sets the static flag
        input_parked(p, w.c, e);
        assert(w.flag_12cc==1);
    }
    {   // Disabling parks the input state and saves the old one once; restoring brings it back.
        InputPlayer p = player(1);
        p.up = p.down = p.left = p.right = p.jump_press = p.jump_hold = 1;
        p.input.callback = 0x1e42a0;
        p.input.timer = 4;
        p.input.priority = 0;
        disable_inputs(p, false);
        assert(p.up==0&&p.right==0&&p.jump_hold==0&&p.input.callback==0x1e42a0);
        disable_inputs(p, true);
        assert(p.input.callback==STATE_INPUT_PARKED&&p.input.timer==0);
        assert(p.saved_input.callback==0x1e42a0&&p.saved_input.timer==4);
        disable_inputs(p, true);   // parked already: the saved state stays
        assert(p.saved_input.callback==0x1e42a0);
        restore_inputs(p);
        assert(p.input.callback==0x1e42a0&&p.input.timer==4);
        p.input.priority = 0xff;   // a locked slot is not parked, but still saved
        disable_inputs(p, true);
        assert(p.input.callback==0x1e42a0&&p.saved_input.priority==0xff);
    }
    {   // A saved sidekick AI state restarts the AI's catch-up instead.
        for (std::uint64_t s : {STATE_AI, STATE_AI_3F30, STATE_AI_4030, STATE_AI_CATCH_UP}) {
            InputPlayer p = player(2);
            p.saved_input.callback = s;
            p.input.callback = STATE_INPUT_PARKED;
            restore_inputs(p);
            assert(p.input.callback==STATE_AI_CATCH_UP&&p.field_1ac==-15);
        }
    }
    {   // Player 2: X jumps too; the AI takes over after 600 idle frames or when unplugged.
        World w;
        Eng e;
        InputPlayer p = player(2);
        w.buttons[2][X_PRESS] = 1;
        input_p2(p, w.c, e);
        assert(p.jump_press==1&&w.idle==1);   // a press alone counts as idle
        w.buttons[2][X_PRESS] = 0;
        w.buttons[2][X_DOWN] = 1;
        input_p2(p, w.c, e);
        assert(p.jump_hold==1&&w.idle==0);
        w.buttons[2][X_DOWN] = 0;
        w.idle = 598;
        input_p2(p, w.c, e);
        assert(w.idle==599&&e.assigned==0);
        input_p2(p, w.c, e);
        assert(w.idle==600&&e.assigned==1&&e.last_device==-1&&p.input.callback==STATE_AI);
        InputPlayer q = player(3);
        e.connected = false;
        q.up = 5;
        input_p2(q, w.c, e);
        assert(q.input.callback==STATE_AI&&e.assigned==2&&q.up==5);
    }
    {   // Who can act.
        World w;
        InputPlayer p = player(1);
        assert(can_act(p, w.c));
        p.field_2fc = 1;
        assert(!can_act(p, w.c));
        p.field_2fc = 0;
        for (std::uint64_t s : CANNOT_ACT) {
            p.state = s;
            assert(!can_act(p, w.c));
        }
        p.state = 0x1e42a0;
        p.class_id = 0x41;
        assert(!can_act(p, w.c));
    }
    std::cout << "player input tests passed\n";
}
