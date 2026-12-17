#include "lbz_beam_logic.hpp"
#include <cassert>
#include <iostream>

using namespace lbz_beam;
int main() {
    Camera camera{17000,1300,424,240};
    Core b(17568,1556);
    assert(b.hp==9 && b.vy==-unit);
    for(int i=0;i<31;++i)assert(!b.tick(camera,false,false,0).initial_pose);
    assert(b.tick(camera,false,false,0).initial_pose);
    b.y=std::int64_t(camera.top-196)*unit;
    assert(b.tick(camera,true,true,0).side_changed);
    assert(Core::pixel(b.x)==17100 && b.vy==unit && b.laser_x()==17140);
    b.y=std::int64_t(camera.top+camera.height+64)*unit;
    b.tick(camera,false,false,0);
    assert(b.vy==-unit);
    b.y=std::int64_t(camera.top-196)*unit;
    b.tick(camera,false,false,0);
    assert(Core::pixel(b.x)==17376 && b.laser_x()==17336);

    b.tick(camera,false,false,8);
    assert(b.charge==96);
    for(int i=0;i<79;++i)assert(b.tick(camera,false,false,0).lasers==0);
    assert(b.tick(camera,false,false,0).lasers==2);
    for(int i=0;i<15;++i)assert(!b.tick(camera,false,false,0).turret_reset);
    assert(b.tick(camera,false,false,0).turret_reset);
    assert(Core::laser_length(0)==8 && Core::laser_length(5)==48);

    for(int target=8;target>=0;--target) {
        auto e=b.hit();
        assert(b.hp==target);
        assert(e.collapse==(target==5||target==1));
        assert(e.defeated==(target==0));
        if(!target)break;
        b.hit();assert(b.hp==target);
        if(e.collapse) {
            auto start=b.y;
            for(int t=0;b.phase==Phase::collapse && t<100;++t)
                b.tick(camera,false,false,0);
            assert(b.phase==Phase::normal && b.y-start==40*unit);
        }
        while(b.cooldown)b.tick(camera,false,false,0);
        if(target==5) {
            b.charge=17;
            assert(b.tick(camera,false,false,0).lasers==1);
            b.charge=0;
        }
        if(target==1) {
            b.tick(camera,false,false,8);
            assert(b.charge==0);
        }
    }
    b.y=std::int64_t(camera.top+10)*unit;
    assert(b.tick(camera,false,false,0).explosion);
    for(int t=0;b.phase!=Phase::complete && t<500;++t)b.tick(camera,false,false,0);
    assert(b.phase==Phase::complete);
    assert(!b.tick(camera,false,false,0).handoff);
    std::cout<<"BeamRocket HP, collapse, charge, camera and retreat OK\n";
}
