#include "player_physics.hpp"
#include <cassert>
#include <iostream>
using namespace s3k_player_physics;

namespace {
PhysicsPlayer make(int character, int shoes = 0, int underwater = 0, int super_state = 0) {
    PhysicsPlayer p;
    p.character_id = character;
    p.speed_shoes = shoes;
    p.underwater = underwater;
    p.super_state = super_state;
    return p;
}
}  // namespace

int main() {
    PhysicsContext c;
    {   // Sonic on land: the classic values
        PhysicsPlayer p = make(1);
        update_physics_state(p, c);
        assert(p.top_speed==0x60000 && p.acceleration==0xc00 && p.friction==0xc00 && p.air_acceleration==0x1800);
        assert(p.deceleration==0x8000 && p.roll_friction==0x600 && p.roll_deceleration==0x2000);
        assert(p.gravity==0x3800 && p.jump_strength==0x68000 && p.jump_cap==-0x40000);
    }
    {   // underwater halves everything and lowers gravity
        PhysicsPlayer p = make(1, 0, 1);
        update_physics_state(p, c);
        assert(p.top_speed==0x30000 && p.acceleration==0x600 && p.gravity==0x1000 && p.jump_strength==0x38000);
    }
    {   // super: friction is a quarter of the acceleration; speed shoes: a half
        PhysicsPlayer p = make(1, 0, 0, 2);
        update_physics_state(p, c);
        assert(p.top_speed==0xa0000 && p.acceleration==0x3000 && p.friction==0xc00 && p.jump_strength==0x80000);
        p = make(1, 1);
        update_physics_state(p, c);
        assert(p.top_speed==0xc0000 && p.acceleration==0x1800 && p.friction==0xc00);
        p = make(1, 1, 0, 2);   // both: the shoes' shift wins
        update_physics_state(p, c);
        assert(p.friction==0xc00 && p.jump_strength==0x80000);
    }
    {   // Knuckles jumps lower; unknown characters use Sonic's table
        PhysicsPlayer p = make(4);
        update_physics_state(p, c);
        assert(p.jump_strength==0x60000);
        p = make(0x10);
        update_physics_state(p, c);
        assert(p.jump_strength==0x68000);
    }
    {   // slowed down: halved speeds, stronger gravity, unchanged friction and jump
        PhysicsPlayer p = make(2, -1);
        update_physics_state(p, c);
        assert(p.top_speed==0x30000 && p.acceleration==0x600 && p.friction==0xc00 && p.gravity==0x5800);
        assert(p.jump_strength==0x68000 && p.deceleration==0x4000);
        p = make(2, -1, 1);
        update_physics_state(p, c);
        assert(p.gravity==0x2000);
    }
    {   // the +0x1e8 flag takes an eighth or sixteenth off
        PhysicsPlayer p = make(1);
        p.field_1e8 = 1;
        update_physics_state(p, c);
        assert(p.top_speed==0x54000 && p.acceleration==0xb40 && p.friction==0xc00 && p.air_acceleration==0x1680);
        assert(p.jump_strength==0x5b000 && p.jump_cap==-0x38000);
    }
    {   // reversed gravity in floor modes 1 and 2
        PhysicsPlayer p = make(1);
        c.floor_mode = 2;
        update_physics_state(p, c);
        assert(p.gravity==-0x3800);
        c.floor_mode = 3;
        update_physics_state(p, c);
        assert(p.gravity==0x3800);
        c.floor_mode = 0;
    }
    {   // competition: its own rows, everything 1.5 times
        c.game_mode = 3;
        PhysicsPlayer p = make(2);
        update_physics_state(p, c);
        assert(p.top_speed==0x72000 && p.acceleration==0x2a00 && p.gravity==0x5400 && p.roll_deceleration==0x3000);
        p = make(1, -1, 1);   // underwater makes no difference there
        update_physics_state(p, c);
        assert(p.top_speed==0x48000 && p.gravity==0x5400);
        c.scene_flags = 8;   // normal row 0, scaled only with shoes or slow-down
        p = make(1);
        p.top_speed = 1;
        update_physics_state(p, c);
        assert(p.top_speed==0x60000 && p.gravity==0x3800);
        p = make(1, 1);
        update_physics_state(p, c);
        assert(p.top_speed==0x78000 && p.gravity==0x4600 && p.jump_cap==-0x50000);
        p = make(1, -1);
        update_physics_state(p, c);
        assert(p.top_speed==0x48000 && p.gravity==0x2a00);
    }
    std::cout << "player physics tests passed\n";
}
