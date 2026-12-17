#pragma once
#include "lbz_big_arm_logic.hpp"

namespace lbz_big_arm {
// State_Drop (RVA 0x24edc0): three vertical passes followed by a
// stationary delay. Thresholds refer to camera top, not terrain.
struct DropEvents {
    bool first_descent=false,upward_pass=false,second_descent=false;
    bool patrol_resumed=false;
};

template<typename Shared>
DropEvents tick_drop(Core& b,Camera c,int patrol_delay,Shared shared_update) {
    Core::validate(c);
    if(b.phase!=Phase::bounce_pending)
        throw std::logic_error("BigArm is not in State_Drop");
    if(b.drop_phase<0||b.drop_phase>3||patrol_delay<0||patrol_delay>=128)
        throw std::invalid_argument("Invalid BigArm drop state or patrol delay");
    DropEvents e;
    switch(b.drop_phase) {
    case 0:
        b.vy+=0x2000;
        b.position.y+=b.vy;
        if(b.vy>0&&Core::pixel(b.position.y)>c.top+200) {
            b.extra_body_draw=true;++b.drop_phase;e.first_descent=true;
        }
        break;
    case 1:
        b.vy-=0x8000;
        b.position.y+=b.vy;
        if(b.vy<0&&Core::pixel(b.position.y)<c.top+232) {
            ++b.drop_phase;e.upward_pass=true;
        }
        break;
    case 2:
        b.vy+=0x4000;
        b.position.y+=b.vy;
        if(b.vy>0&&Core::pixel(b.position.y)>c.top+216) {
            ++b.drop_phase;e.second_descent=true;
        }
        break;
    case 3:
        if(++b.timer>=32) {
            // Resume the existing patrol in place. Do not call start_patrol:
            // that helper would teleport, reverse direction and reset arms.
            b.timer=196+patrol_delay;
            b.vx=b.direction?3*unit:-3*unit;
            b.phase=Phase::patrol;e.patrol_resumed=true;
        }
        break;
    }
    shared_update(b);
    return e;
}
}
