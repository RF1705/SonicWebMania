#include "player_create.hpp"
#include <cassert>
#include <iostream>
using namespace s3k_player_create;

namespace {
struct Eng {
    int slot = 0, copies = 0, assigned = -1, shields = 0, physics = 0, anims = 0;
    std::uint16_t last_set = 0;
    std::uint16_t entity_slot(CreatePlayer&) { return static_cast<std::uint16_t>(slot); }
    void set_animation(std::uint16_t set, int, CreatePlayer&, bool, int) { last_set = set; ++anims; }
    void copy_frame(std::uint16_t, int, int, int, int) { ++copies; }
    void assign_input(int ctrl, int) { assigned = ctrl; }
    void restore_shield(CreatePlayer&) { ++shields; }
    void update_physics(CreatePlayer&) { ++physics; }
};

struct World {
    std::int32_t sticks[5][18] = {};
    CreateContext c;
    World() {
        c.sticks = sticks;
        c.sprite_sonic = 10; c.sprite_tails = 11; c.sprite_tails_tail = 12; c.sprite_knuckles = 13; c.sprite_amy = 14;
    }
};
}  // namespace

int main() {
    {   // Sonic as player 1, carrying the Player static's values over
        World w; Eng e;
        w.c.saved_rings = 25;
        w.c.saved_lives = 3;
        w.c.saved_score = 120000;
        w.c.saved_next_life = 50000;
        w.c.saved_flags = 0x42;   // bit 6 and a shield of 2
        CreatePlayer p;
        p.character_id = 1;
        create(p, w.c, e);
        assert(p.sprite_set==10 && p.tail_sprite_set==0xffff && p.ability.callback==ABILITY_SONIC);
        assert(p.state.callback==STATE_GROUND && p.input.callback==STATE_INPUT_P1 && p.controller==1 && p.sidekick==0);
        assert(p.rings==25 && w.c.saved_rings==0 && w.c.saved_1228==100 && p.lives==3 && p.score==120000);
        assert(p.next_life_score==150000);
        assert(p.field_e4==1 && p.shield==2 && e.shields==1 && w.c.saved_flags==0);
        assert(e.physics==1 && e.last_set==10 && p.saved_input.callback==STATE_INPUT_P1);
        assert(w.sticks[1][15]==0x3e99999a && p.field_178==0x60000 && p.field_17c==0xa0000);
        assert(e.copies==0);
        w.c.scene_c2cb4 = 4;   // Sonic's extra frames
        p = CreatePlayer();
        p.character_id = 1;
        create(p, w.c, e);
        assert(e.copies==8 && p.slot_2d8.callback==STATE_2D8_SONIC);
    }
    {   // Tails as the sidekick in the second slot
        World w; Eng e;
        e.slot = 1;
        w.c.settings_26 = 1;
        CreatePlayer p;
        p.character_id = 2;
        p.y = 100<<16;
        create(p, w.c, e);
        assert(p.sprite_set==11 && p.tail_sprite_set==12 && p.y==104<<16 && p.ability.callback==ABILITY_TAILS);
        assert(p.controller==2 && e.assigned==2 && p.sidekick==1 && p.input.callback==STATE_AI_CATCH_UP);
    }
    {   // competition: no ability for Knuckles without the scene flag, a fresh score, Tails keeps his
        World w; Eng e;
        w.c.game_mode = 3;
        w.c.settings_26 = 1;
        w.c.saved_score = 7;
        CreatePlayer p;
        p.character_id = 4;
        create(p, w.c, e);
        assert(p.ability.callback==0 && p.score==0 && p.next_life_score==50000 && p.input.callback==STATE_INPUT_P1);
        p = CreatePlayer();
        p.character_id = 2;
        create(p, w.c, e);
        assert(p.ability.callback==ABILITY_TAILS);
    }
    {   // two-player mode with setting 1 leaves the input slot alone; lives are 1
        World w; Eng e;
        w.c.game_mode = 2;
        w.c.settings_26 = 1;
        CreatePlayer p;
        p.character_id = 8;
        create(p, w.c, e);
        assert(p.input.callback==0 && p.lives==1 && p.sprite_set==14 && p.ability.callback==ABILITY_AMY);
    }
    {   // a high flag value: state 0x1ebec0 and the shield modulo 5
        World w; Eng e;
        w.c.saved_flags = 0x87;
        CreatePlayer p;
        create(p, w.c, e);
        assert(p.state.callback==STATE_1EBEC0 && p.shield==2);
    }
    {   // the extras setting only shows Sonic's sprite
        World w; Eng e;
        w.c.settings_2c = 1;
        CreatePlayer p;
        p.character_id = 4;
        create(p, w.c, e);
        assert(p.character_id==1 && e.anims==1 && e.physics==0 && p.state.callback==0);
    }
    std::cout << "player create tests passed\n";
}
