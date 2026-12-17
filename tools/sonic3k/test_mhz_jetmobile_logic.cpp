#include "mhz_jetmobile_logic.hpp"
#include <cassert>
#include <iostream>
using namespace mhz_jetmobile;
int main() {
    Hover h;
    assert(h.tick()==-0xc000&&h.positive&&h.turns==1);
    for(int i=0;i<22;++i)h.tick();
    assert(h.positive&&h.velocity==0xa000);
    h.tick();assert(h.velocity==0xb000&&h.positive);
    h.tick();assert(h.velocity==0xb000&&!h.positive&&h.turns==2);
    Flight f;Screen s{100,320,0};
    f.position.x=260*unit;assert(f.tick(s,false,false).check_damage&&f.state==State::wait_begin);
    f.position.x=261*unit;f.tick(s,false,false);assert(f.state==State::begin&&f.velocity.x==2*unit);
    f.position.x=486*unit+7;f.tick(s,false,false);
    assert(f.state==State::left&&f.position.x==484*unit+7&&f.velocity.x==unit);
    f.position.x=386*unit+7;f.tick(s,false,false);
    assert(f.state==State::right&&f.position.x==388*unit+7&&f.velocity.x==2*unit);
    f.position.x=481*unit+7;f.tick(s,false,false);
    assert(f.state==State::left&&f.position.x==484*unit+7&&f.velocity.x==unit);
    f.position.x=450*unit;f.tick(s,true,true);assert(f.position.x==453*unit);
    f.state=State::retreat;f.origin={100*unit,200*unit};f.offset={-4*unit,2*unit};
    assert(!f.tick(s,false,false,true).reset_motion);
    auto e=f.tick(s,false,false,false);
    assert(e.reset_motion&&e.player_callbacks&&e.stop_sound&&f.state==State::wait_begin);
    assert(f.position.x==96*unit&&f.position.y==202*unit&&f.velocity.x==0&&f.velocity.y==0);
    DepartureMotion d;d.range_x=128*unit;d.range_y=64*unit;
    assert(!d.tick(false).visible);
    d.tick(true);assert(d.timer==62);
    for(int i=0;i<61;++i)assert(!d.tick(false).play_sound);
    auto a=d.tick(false);assert(a.play_sound&&a.linked_callback&&d.timer==38&&d.state==Departure::rise);
    for(int i=0;i<38;++i)d.tick(false);
    assert(d.position.y==-76*unit&&d.timer==64&&d.state==Departure::hold);
    for(int i=0;i<63;++i)assert(!d.tick(false).play_sound);
    assert(d.tick(false).play_sound&&d.state==Departure::retreat&&d.velocity.x==4*unit);
    assert(d.range_x==16*unit&&d.range_y==8*unit);
    std::cout<<"JetMobile hover, flight boundary and departure timing OK\n";
}
