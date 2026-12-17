#include "mhz_pathinverter_logic.hpp"
#include <cassert>
#include <iostream>
using namespace mhz_pathinverter;
int main() {
    Point center{100*unit,200*unit};
    for(int dir:{1,2}) {
        for(bool right:{false,true}) {
            Core c(center,dir);
            bool below=right?(dir==2):(dir==1);
            Player p{{center.x+(right?-40:40)*unit,center.y+(below?12:-12)*unit},
                     (right?3:-3)*unit,(right?3:-3)*unit,0,0,0,0,true};
            assert(c.gate(p,0,false).action==Action::enter);
            Player wrong=p;wrong.position.y=center.y+(below?-12:12)*unit;
            assert(c.gate(wrong,1,false).action==Action::none);
            int phase=-1;
            auto e=c.follow(p,0,20,20,false,true,
                [](int){return 256;},[](int){return 0;},
                [&](int a){phase=a;return 512;});
            assert(e.action==Action::enter&&e.select_animation&&e.animation_frame==10);
            assert(p.path_state&&p.grounded&&c.riders[0].active);
            assert(phase==(right?96:16)*256/112);
            auto amplitude=c.riders[0].amplitude;
            assert(amplitude==(below==!right?1:-1)*36*128);
            assert(p.position.y==center.y+amplitude*512);
            p.position.x=center.x;
            e=c.follow(p,0,20,20,true,false,[](int){return 0;},[](int){return 0;},[](int a){assert(a==128);return 0;});
            assert(e.action==Action::follow&&!e.select_animation&&p.position.y==center.y);
            p.position.x=center.x+(right?56:-56)*unit;p.angle=8;
            e=c.gate(p,0,true);
            assert(e.action==Action::exit&&e.restore_rolling&&!e.restore_ground);
            assert(!p.path_state&&!c.riders[0].active&&p.angle==136&&p.collision_mode==2);
            assert(p.ground_speed==(right?-3:3)*unit&&p.vx==(right?-3:3)*unit);
            assert(c.gate(p,0,false).action==Action::none);
        }
    }
    Core c(center,3);
    Player p{{60*unit,188*unit},unit,unit,0,0,0,0,true};
    assert(c.gate(p,0,false).action==Action::none);
    p.ground_speed=2*unit;p.collision_mode=1;
    assert(c.gate(p,0,false).action==Action::none);
    p.collision_mode=0;p.position.x=92*unit;
    assert(c.gate(p,0,false).action==Action::forget);
    p.position.x=60*unit;p.position.y=200*unit;
    assert(c.gate(p,0,false).action==Action::none);
    p.position.y=188*unit;p.ground_speed=20*unit;
    assert(c.gate(p,0,false).action==Action::enter);
    c.follow(p,0,20,20,false,false,[](int){return 256;},[](int){return -256;},[](int){return 0;});
    assert(p.vx==8*unit&&p.vy==-20*unit);
    p.position.y=248*unit;
    assert(c.gate(p,0,false).restore_ground);
    p.position.y=188*unit;p.ground_speed=20*unit;p.vx=20*unit;p.rolling_state=true;p.collision_mode=0;
    c.follow(p,1,20,20,false,false,[](int){return 256;},[](int){return 0;},[](int){return 0;});
    assert(p.vx==12*unit&&c.riders[1].active);
    c.reset();assert(!c.riders[1].active);
    std::cout<<"PathInverter entry masks, fixed-point curve, clamps and reversed exit OK\n";
}
