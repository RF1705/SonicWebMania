#include "mhz_hoistpulley_logic.hpp"
#include <cassert>
#include <iostream>
using namespace mhz_hoistpulley;
int main() {
    Config cfg{496,4,2,{{{-50*unit,5*unit},{50*unit,5*unit},{0,40*unit}}},
        {{{0,64*unit},{0,64*unit},{0,64*unit}}},{{3,6,7}}};
    Core c({100*unit,512*unit},cfg);
    assert(c.grip(0).x==50*unit&&c.grip(1).x==150*unit);
    assert(c.extension[2]==64*unit);
    Player p;p.vy=2*unit;p.collision_field=7;
    auto b=capture_box({-10,-20,10,20},p.vy);
    assert(b.top==-22&&b.bottom==-14);
    assert(!c.capture(p,0,0,false,20));
    assert(c.capture(p,0,0,true,20)&&p.hanging&&p.collision_field==0);
    assert(p.position.x==50*unit&&p.position.y==591*unit&&c.masks[0]==1);
    Player q;q.vy=unit;
    assert(c.capture(q,1,1,true,-20)&&c.masks[1]==2);
    for(int i=1;i<=16;++i) {
        c.tick_extensions({true,false});
        assert(c.extension[0]==i*4*unit&&c.extension[1]==0);
    }
    assert(c.tooth_phase==-32);
    c.tick_extensions({true,true});assert(c.extension[0]==64*unit&&c.extension[1]==4*unit&&c.tooth_phase==-34);
    c.pin(p,20);assert(p.position.y==655*unit);
    for(int i=0;i<20;++i)c.tick_extensions({false,false});
    assert(c.extension[0]==0&&c.extension[1]==0);
    for(int i=1;i<=10;++i)assert(Core::animation_frame(p,true,3)==i/5);
    assert(Core::animation_frame(p,true,3)==2);
    assert(Core::animation_frame(p,false,3)==1);
    assert(!c.jump(p,true,false,true,false,false).released&&p.hanging);
    assert(c.jump(p,true,true,true,false,true).released);
    assert(p.vx==2*unit&&p.vy==-0x38000&&p.direction==0);
    assert(c.masks[0]==1);c.detach(p,0);assert(c.masks[0]==0&&p.collision_field==7);
    assert(c.jump(q,false,true,true,true,true).released&&q.vx==-2*unit&&q.vy==0);
    c.detach(q,1);assert(c.masks[1]==0);
    c.position.y=20*unit;c.reference_y=16*unit;
    c.tick_return(16*unit);assert(c.position.y==16*unit);
    c.tick_return(16*unit);assert(c.position.y==16*unit);
    std::cout<<"HoistPulley two grips, extension, animation, jump and return arithmetic OK\n";
}
