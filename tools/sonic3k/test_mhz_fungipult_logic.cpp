#include "mhz_fungipult_logic.hpp"
#include <cassert>
#include <iostream>
using namespace mhz_fungipult;
int main() {
    assert(launch_velocity(9*unit-1)==-13*unit);
    assert(launch_velocity(9*unit)==-0xe8000);
    assert(weight_launch_velocity(9*unit-1)==-4*unit);
    assert(weight_launch_velocity(9*unit)==-5*unit);
    for(bool dir:{false,true}) {
        Point p{100*unit,200*unit};
        Pair q(p,{dir,24,3,true});
        auto& a=q.platforms[0];auto& b=q.platforms[1];
        assert(a.draw.y==200*unit&&b.draw.y==176*unit);
        assert(b.draw.x==(dir?36:164)*unit&&q.weight_spawn.y==180*unit);
        a.riders=2;b.riders=2;
        q.update_child(1,false);
        assert(!a.moving&&!b.moving);
        a.riders=3;b.riders=1;b.impact={0,10*int(unit),0,0,0};
        // Upper child goes down, the opposite child rises.
        for(int i=1;i<=3;++i) {
            q.update_child(0,false);
            auto e=q.update_child(1,false);
            assert(a.draw.y==(200-8*i)*unit&&b.draw.y==(176+8*i)*unit);
            if(i<3)assert(e[0].riders==0);
            else assert(e[0].riders==3&&e[0].vy==-0xe8000);
        }
        assert(a.raised&&!b.raised&&!a.moving&&!b.moving);
        assert(a.riders==0);
        // Return on an eligible landing, with a different saved velocity.
        a.riders=1;a.impact={0,0,0,0,0};b.riders=2;
        for(int i=1;i<=3;++i) {
            auto e=q.update_child(0,false);
            if(i==3)assert(e[1].riders==2&&e[1].vy==-13*unit);
            q.update_child(1,false);
        }
        assert(!a.raised&&b.raised);
    }
    Pair weighted({0,0},{false,24,3,true});
    weighted.platforms[0].riders=1;
    weighted.update_child(0,false);
    assert(!weighted.platforms[0].moving);
    // At both exact endpoints the original's clamp clears the newly
    // set movement flags during this same lower-child update.
    weighted.update_child(0,true);
    assert(!weighted.platforms[0].moving&&!weighted.platforms[1].moving);
    assert(weighted.platforms[1].draw.y==-24*unit);
    Weight w(weighted.weight_spawn);
    assert(weight_gravity(weighted.config)==0x1c00);
    w.integrate(weighted.config);assert(w.vy==0x1c00);
    w.attached=true;w.offset={2*unit,-3*unit};
    w.follow({100*unit,100*unit});assert(w.position.x==102*unit&&w.position.y==97*unit);
    assert(w.observe_platform(true,9*unit)&&!w.attached&&w.vy==-5*unit);
    assert(!w.observe_platform(true,0));
    bool invalid=false;
    try{Pair bad({0,0},{false,24,0,true});(void)bad;}
    catch(const std::invalid_argument&){invalid=true;}
    assert(invalid);
    std::cout<<"Fungipult original child positions, coupled travel, launches and weight arithmetic OK\n";
}
