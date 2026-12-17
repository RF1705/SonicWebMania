#include "fbz_crane_logic.hpp"
#include <cassert>
#include <iostream>
using namespace fbz_crane;
int main() {
    Crane c({100*unit,200*unit});
    assert(c.state==State::init&&c.active==4);
    c.tick();assert(c.state==State::wait&&c.active==2);
    Inputs trigger;trigger.trigger=true;c.tick(trigger);
    assert(c.state==State::extend&&c.timer==32);
    for(int i=0;i<32;++i)c.tick();
    assert(c.position.y==264*unit&&c.timer==0);
    c.tick();assert(c.state==State::grab_wait&&c.timer==-1);
    Rider p;p.field20c=1;Inputs hit;hit.candidate=&p;hit.overlap=1;
    assert(!c.tick(hit).grab_sound);
    p.field20c=0;p.velocity={unit,unit};p.ground=1;
    auto e=c.tick(hit);assert(e.grab_sound&&e.grab_state&&c.closed&&c.rider==&p&&p.animation==30);
    assert(p.velocity.x==0&&p.velocity.y==0&&p.ground==0&&c.timer==-1);
    for(int i=0;i<32;++i)c.tick();
    assert(c.state==State::retract_holding&&c.timer==31&&c.position.y==200*unit);
    assert(p.position.x==98*unit&&p.position.y==214*unit);
    c.tick();assert(c.state==State::transport_speed&&c.velocity==0);
    for(int i=0;i<75;++i)c.tick();
    assert(c.state==State::transport_speed&&c.position.x==100*unit+178*unit+unit/8);
    c.tick();assert(c.state==State::transport_slow&&c.velocity==76*acceleration);
    for(int i=0;i<75;++i){e=c.tick();assert(!e.air_state);}
    e=c.tick();assert(e.air_state&&e.chain_sound&&c.state==State::drop&&c.delay==30&&!c.closed);
    assert(c.position.x==461*unit&&p.position.x==459*unit&&c.rider==&p);
    for(int i=0;i<29;++i)c.tick();
    assert(c.state==State::drop&&c.delay==1);
    c.tick();assert(c.state==State::return_speed);
    for(int i=0;i<76;++i)c.tick();
    assert(c.state==State::return_slow&&c.velocity==-76*acceleration);
    for(int i=0;i<76;++i)c.tick();
    assert(c.state==State::wait&&c.position.x==100*unit&&c.rider==nullptr);
    Crane right({},Settings{1,357,1,1});
    right.tick();assert(right.state==State::grab_wait&&right.position.y==64*unit&&!right.visible);
    p.field20c=0;assert(!right.tick(hit).grab_state);
    p.field20c=1;assert(right.tick(hit).grab_state&&right.visible);
    for(int i=0;i<33;++i)right.tick();
    for(int i=0;i<152;++i)right.tick();
    assert(right.state==State::drop&&right.position.x==-361*unit&&p.position.x==-359*unit);
    Inputs off;off.current_range=0;off.origin_range=1;
    assert(!right.tick(off).reset);
    off.origin_range=0;
    assert(right.tick(off).reset&&right.state==State::hold&&right.position.x==0&&right.rider==nullptr);
    right.tick(off);assert(right.state==State::init&&right.active==4);
    Crane early;early.tick(trigger);early.tick();
    p.field20c=0;early.tick(hit);
    assert(early.state==State::retract_holding&&early.timer==30&&early.position.y==2*unit);
    std::cout<<"FBZ crane extend, capture, transport, release and return OK\n";
}
