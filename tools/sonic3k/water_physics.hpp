#pragma once
#include <algorithm>
#include <stdexcept>

namespace water {
// Preview parameters from the pinned Mania Sonic physics table, not a
// recovered Origins table. Dry gravity preserves the existing probe.
struct Physics {
    double gravity, acceleration, airAccel, maxSpeed, jumpSpeed, friction;
};
inline Physics physics(bool wet) {
    return wet ? Physics{0.0625,0.0234375,0.046875,3.0,3.5,0.015625}
               : Physics{0.21875,0.046875,0.09375,6.0,6.5,0.03125};
}
template<class Player>
void setUnderwater(Player &p,int wet) {
    if(wet!=0 && wet!=1) throw std::runtime_error("invalid water state");
    if(p.underwater==bool(wet)) return;
    p.underwater=bool(wet);
    if(wet) {p.vx*=0.5;p.vy*=0.25;}
    else if(p.vy>=-4) p.vy=std::max(-16.0,p.vy*2);
}
}
