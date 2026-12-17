#include "fbz_folding_doors.hpp"
#include <cassert>
#include <iostream>
using namespace fbz_folding_doors;
int main() {
    FoldingPlatform f({0,512,0,0,120});
    for(int t=0;t<=8;++t) {
        assert(f.synchronize(t)&&f.frame==t/2);
        assert(f.collision_callback==(t==8));
        assert(f.collision_mode==(t==8?0:4));
    }
    f.synchronize(119);f.state_step();
    assert(f.state==FoldState::vanish&&f.timer==120&&f.frame==4);
    f.synchronize(120);assert(f.frame==4&&f.collision_callback);
    f.state_step();assert(f.timer==-1&&f.frame==4);
    f.synchronize(121);f.state_step();assert(f.frame==3&&f.collision_callback);
    f.synchronize(127);f.state_step();assert(f.frame==0&&f.active==4&&f.state==FoldState::idle);
    f.synchronize(128);assert(!f.collision_callback&&f.frame==0);
    FoldingPlatform offset({0,512,416,1,120});
    offset.synchronize(96);assert(offset.frame==0&&offset.state==FoldState::appear);
    FoldingPlatform defaults({0,0,0,0,0});assert(defaults.settings.interval==480&&defaults.settings.duration==240);
    Door d;assert(d.vertical()&&d.speed==-unit&&d.travel()==64);
    assert(d.step(true).sound&&d.state==DoorState::opening&&d.timer==64);
    for(int i=0;i<63;++i)assert(d.step().process_animator);
    assert(d.step().opened&&d.position.y==-64*unit&&d.active==4);
    assert(!d.step().closed&&d.position.y==-64*unit);
    Door long_d({2,5,0,1,1,1});
    assert(!long_d.vertical()&&long_d.speed==-unit&&long_d.draw_direction()==0);
    long_d.step(true);
    for(int i=0;i<128;++i)long_d.step();
    assert(long_d.position.x==-128*unit&&long_d.timer==180&&long_d.active==2);
    for(int i=0;i<180;++i)long_d.step();
    assert(long_d.state==DoorState::closing&&long_d.timer==128);
    long_d.step();assert(long_d.frame==7&&long_d.position.x==-127*unit&&long_d.velocity.x==-unit);
    for(int i=0;i<126;++i)long_d.step();
    assert(long_d.step().closed&&long_d.position.x==0&&long_d.active==4);
    Door auto_d({0,0,1,0,0,0});
    assert(!auto_d.proximity({-64*unit,0},true));
    assert(!auto_d.proximity({-unit,64*unit},true));
    assert(!auto_d.proximity({-unit,0},false));
    assert(!auto_d.proximity({unit,0},true));
    assert(auto_d.proximity({-unit,63*unit},true));
    Door auto_h({1,0,2,0,0,0});
    assert(!auto_h.proximity({0,0},true)&&auto_h.proximity({0,unit},true));
    std::cout<<"FBZ folding platform synchronization and twisting door motion OK\n";
}
