#include "mhz_vinetrap_logic.hpp"
#include <cassert>
#include <iostream>
using namespace mhz_vinetrap;
int main() {
    Core c({100*unit,200*unit},8);
    assert(!c.attach(1,false,true).attached);
    assert(!c.attach(1,true,false).attached);
    assert(c.attach(1,true,true).attached&&!c.attach(2,true,true).attached);
    Player p{{60*unit,212*unit},4*unit,2*unit,0,true};
    int calls=0;
    auto angle=[](auto dx,auto dy){assert(dx==80*unit&&dy==-12*unit);return 0;};
    auto cos=[](int){return 256;};
    auto sin=[](int){return 0;};
    auto e=c.tick_attached(p,angle,cos,sin,[&](Player& q,Point motion){
        ++calls;assert(motion.x==80*256*4&&motion.y==0);
        q.position.x+=motion.x;q.grounded=false;
    });
    assert(calls==1&&p.grounded&&!e.vertical_probe&&p.ground_speed==4*unit-0x100);
    assert(c.tip.x==p.position.x&&c.tip.y==214*unit);
    auto seg=c.segments();
    assert(seg.size()==9&&seg.front().animation==0&&seg.back().animation==2);
    assert(seg[1].animation==1&&seg[1].position.x==c.origin.x+(c.tip.x-c.origin.x)/8);
    p.grounded=false;p.animation=0;
    c.tick_attached(p,[](auto,auto){return 0;},cos,[](int){return -128;},
        [&](Player&,Point m){if(m.y){assert(m.y>0);++calls;}});
    assert(calls==2);
    p.position={-20*unit,230*unit};p.ground_speed=7*unit;p.animation=15;
    p.no_vertical_offset=true;
    e=c.tick_attached(p,[](auto,auto){return 0;},[](int){return 0;},sin,
        [](Player&,Point){});
    assert(e.retract&&c.phase==Phase::retract&&c.vy==-6*unit&&c.tip.y==230*unit);
    c.tick_retract();assert(c.vx==3*unit&&c.tip.x==-20*unit&&c.tip.y==224*unit);
    for(int i=0;i<200&&c.phase==Phase::retract;++i)c.tick_retract();
    assert(c.phase==Phase::idle&&c.tip.x==c.origin.x&&c.tip.y==c.origin.y);
    assert(c.player_slot==-1&&c.vx==0&&c.vy==0);
    Core right({0,0},8);right.phase=Phase::retract;right.tip={unit,-unit};
    right.vy=2*unit;
    assert(!right.tick_retract().returned&&right.vx==-3*unit&&right.tip.y==0);
    assert(right.tick_retract().returned);
    std::cout<<"VineTrap attachment, segment interpolation, release and retract OK\n";
}
