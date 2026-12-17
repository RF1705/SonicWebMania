#include "fbz_magnetic_objects.hpp"
#include <cassert>
#include <iostream>
using namespace fbz_magnetic_objects;
int main() {
    Platform p(300*unit,208);
    assert(p.length==208*unit&&p.state==State::wait);
    assert(Platform(0,0).length==224*unit&&Platform(0,225).length==224*unit);
    auto miss=[](int&,int off){assert(off==-4*unit);return false;};
    assert(!p.step(miss).ceiling_test);
    p.magnet_overlap(true);
    assert(p.active==2&&p.step(miss).ceiling_test&&p.vy==-acceleration);
    assert(p.state==State::fall&&p.motion_y==300*unit);
    p.magnet_overlap(true);p.step(miss);
    assert(p.motion_y==300*unit-acceleration&&p.vy==-2*acceleration);
    assert(p.display_y==300*unit&&p.chain_bottom()==0);
    p.motion_y=93*unit;p.vy=-3*unit;p.magnet_overlap(true);
    auto e=p.step(miss);assert(e.sound&&p.motion_y==92*unit&&p.vy==0);
    p.step(miss);assert(p.vy==acceleration);
    p.motion_y=300*unit-1;p.vy=unit;p.step(miss);
    assert(p.motion_y==300*unit&&p.state==State::wait&&p.active==4);
    Ball b;b.position={0,100*unit};b.magnet_overlap(true);
    auto ceiling=[](Point&,int off){assert(off==-12*unit);return 0;};
    auto floor=[](Point&,int off){assert(off==12*unit);return 0;};
    auto no_platform=[](Point&){return 0;};
    assert(b.step(ceiling,floor,no_platform).ceiling_test&&b.vy==-acceleration&&!b.magnetized);
    assert(b.step(ceiling,floor,no_platform).floor_test&&b.position.y==100*unit-acceleration&&b.vy==0);
    b.vy=unit;
    assert(b.hurt_player(true,1,true)&&!b.hurt_player(true,0,true));
    assert(b.hurt_player(true,0,false)&&!b.hurt_player(false,1,false));
    auto hit=[](Point& p,int){p.y=120*unit;return 1;};
    b.step(ceiling,hit,no_platform);assert(b.position.y==120*unit&&b.vy==0&&b.active==4);
    b.vy=unit;b.step(ceiling,hit,[](Point&){return 2;});
    assert(b.vy==unit+acceleration);
    std::cout<<"FBZ magnet platform bounds, ball pull and collision gates OK\n";
}
