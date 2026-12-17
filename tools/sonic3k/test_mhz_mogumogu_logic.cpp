#include "mhz_mogumogu_logic.hpp"
#include <cassert>
#include <iostream>
using namespace mhz_mogumogu;
int main() {
    Core c({100*unit,200*unit});
    assert(c.tick(0).reset_animation&&c.position.y==232*unit&&!c.visible);
    c.tick(c.position.x+160*unit+1);assert(c.state==State::wait&&c.direction==1);
    c.tick(c.position.x-160*unit);assert(c.state==State::rise&&c.visible&&c.direction==0);
    for(int i=0;i<31;++i)c.tick(100*unit);
    assert(c.state==State::rise&&c.position.y==201*unit);
    c.tick(100*unit);assert(c.state==State::throwing&&c.position.y==200*unit);
    assert(!c.tick(0,48).spawn_shroom);
    auto e=c.tick(0,49,true);assert(e.spawn_shroom&&e.sound&&c.thrown&&c.state==State::throwing);
    auto p=c.shroom_spawn({-24,-38},{-11,-10});
    assert(p.position.x==87*unit&&p.position.y==172*unit&&p.direction==0);
    assert(!c.tick(1000*unit,49).spawn_shroom&&c.direction==0);
    c.tick(0,0,true);assert(c.state==State::retreat);
    for(int i=0;i<32;++i)c.tick(0);
    assert(c.state==State::wait&&!c.visible&&c.timer==63&&c.position.y==232*unit);
    for(int i=0;i<63;++i)c.tick(100*unit);
    assert(c.state==State::wait&&c.timer==0);
    c.tick(260*unit);assert(c.state==State::rise&&c.direction==1);
    ShroomFlight s({0,0},0);s.accelerate();s.integrate();
    assert(s.position.x==-0x38000&&s.position.y==0x21c00);
    ShroomFlight right({0,0},1);right.accelerate();right.integrate();
    assert(right.position.x==0x38000);
    Box h{-18,-4,18,4},b{-8,-8,8,8};
    assert(hole_second_pass({0,0},h,{-26,0},b,true,true));
    assert(!hole_second_pass({0,0},h,{-27,0},b,true,true));
    assert(!hole_second_pass({0,0},h,{0,-12},b,true,true));
    assert(!hole_second_pass({0,0},h,{0,0},b,false,true));
    std::cout<<"MoguMogu rise, throw, retreat, wait and hole gates OK\n";
}
