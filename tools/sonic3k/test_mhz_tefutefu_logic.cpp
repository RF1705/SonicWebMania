#include "mhz_tefutefu_logic.hpp"
#include <cassert>
#include <iostream>
using namespace mhz_tefutefu;
int main() {
    auto s=Settings::from_scene({1024*unit,1024*unit},{unit,unit});
    assert(s.accel.x==1024&&s.cap.x==unit);
    assert(Settings::runtime_accel(-1)==-1);
    Core c({100*unit,200*unit},s);
    auto e=c.tick({200*unit,100*unit},0,false);
    assert(e.reset_animation&&e.collision_pass&&c.state==State::move&&c.active==2);
    e=c.tick({200*unit,100*unit},0,false);
    assert(e.advance_animation&&c.velocity.x==1024&&c.velocity.y==-1024&&c.direction==1);
    assert(c.position.x==100*unit+1024&&c.position.y==200*unit-1024);
    for(int i=0;i<100;++i)c.tick({1000*unit,-1000*unit},0,false);
    assert(c.velocity.x==unit&&c.velocity.y==-unit);
    c.tick(c.position,0,false);
    assert(c.velocity.x==unit&&c.velocity.y==-unit+1024&&c.direction==1);
    c.tick({-1000*unit,1000*unit},0,false);assert(c.direction==0);
    assert(!c.finish_update(false,true).reset_position);
    assert(!c.finish_update(true,false).reset_position);
    auto saved=c.velocity;e=c.finish_update(false,false);
    assert(e.reset_position&&c.position.x==c.origin.x&&c.state==State::init&&!c.visible);
    assert(c.velocity.x==saved.x&&c.velocity.y==saved.y);
    c.tick({0,0},0,false);assert(c.visible&&c.state==State::move);
    assert(!c.contact(false,true,false,false).destroyed);
    assert(!c.contact(true,false,false,false).destroyed);
    e=c.contact(true,true,true,true);
    assert(e.mission_wait&&e.reset_position&&!c.visible&&c.active==1);
    assert(!c.tick({0,0},10,true).collision_pass&&c.state==State::wait_out_of_screen);
    c.tick({0,0},12,false);assert(c.wait_start==12&&c.active==4);
    assert(!c.tick({0,0},32,false).collision_pass&&c.state==State::wait_reborn);
    assert(!c.tick({0,0},33,true).collision_pass);
    assert(c.tick({0,0},33,false).collision_pass&&c.state==State::init&&c.visible);
    c.tick({0,0},34,false);assert(c.state==State::move);
    assert(c.contact(true,true,true,false).destroyed);
    assert(!c.tick({0,0},35,false).collision_pass);
    Core d({0,0});
    for(int i=0;i<100;++i)d.orkal_step();
    assert(d.velocity.x==-unit&&d.velocity.y==-unit&&d.direction==0);
    std::cout<<"TefuTefu acceleration, caps, reset and mission wait gates OK\n";
}
