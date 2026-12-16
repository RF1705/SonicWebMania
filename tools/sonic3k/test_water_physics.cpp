#include "water_physics.hpp"
#include <cassert>
#include <iostream>
struct Player { bool underwater=false; double vx=6,vy=8; unsigned clock=42; };
int main() {
    auto dry=water::physics(false),wet=water::physics(true);
    assert(dry.gravity==0.21875 && dry.maxSpeed==6 && dry.jumpSpeed==6.5);
    assert(wet.gravity==0.0625 && wet.maxSpeed==3 && wet.jumpSpeed==3.5);
    assert(wet.acceleration==dry.acceleration/2 && wet.airAccel==dry.airAccel/2);
    assert(wet.friction==dry.friction/2);
    Player p;water::setUnderwater(p,1);
    assert(p.underwater && p.vx==3 && p.vy==2 && p.clock==42);
    water::setUnderwater(p,1);assert(p.vx==3 && p.vy==2);
    p.vy=-3;water::setUnderwater(p,0);assert(!p.underwater && p.vy==-6);
    water::setUnderwater(p,0);assert(p.vy==-6);
    water::setUnderwater(p,1);p.vy=-5;water::setUnderwater(p,0);assert(p.vy==-5);
    bool caught=false;try {water::setUnderwater(p,2);} catch(const std::runtime_error &) {caught=true;}
    assert(caught && !p.underwater);
    std::cout << "Water physics parameters, entry/exit velocity, idempotence and validation OK\n";
}
