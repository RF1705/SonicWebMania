#include "mhz_kekko_logic.hpp"
#include <cassert>
#include <iostream>
using namespace mhz_kekko;
int main() {
    Core k({100*unit,100*unit},0,0);
    k.step({0,0},0,1);assert(k.state==State::idle&&k.active==2);
    assert(k.step({-28*unit-1,100*unit},0,1).animation==-1);
    assert(k.step({0,172*unit+unit},0,1).animation==-1);
    assert(k.step({108*unit+1,100*unit},0,1).animation==-1);
    assert(k.step({-28*unit,172*unit+unit-1},0,1).animation==1);
    assert(k.step({},3,5).animation==-1);
    auto e=k.step({},4,5);assert(e.animation==2&&e.sound&&k.counter==0);
    e=k.step({},0,11);assert(e.wind&&e.particle_due);
    for(int i=1;i<7;++i)assert(!k.step({},0,11).particle_due);
    assert(k.step({},7,11).particle_due);
    assert(!k.step({},8,11).wind);
    assert(k.step({},10,11).animation==0&&k.state==State::idle);
    auto p=particle({0,0},0,0,0);
    assert(p.spawn&&p.position.x==-16*unit&&p.position.y==40*unit);
    assert(p.velocity.x==-6*unit&&p.velocity.y==-640*256&&p.rotation_step==32);
    p=particle({0,0},1,3,31);
    assert(p.spawn&&p.position.x==128*unit&&p.position.y==104*unit);
    assert(p.velocity.x==9*unit&&p.velocity.y==-512*256&&p.rotation_step==-32);
    assert(!particle({0,0},0,2,20).spawn);
    assert(!wind_after_particle(true,true,particle({0,0},0,2,20)));
    assert(wind_after_particle(true,false,{}));
    assert(!particle({0,0},0,4,0).spawn);
    auto w=player_wind({0,0},0,{-255*unit,63*unit},{},0,false,1);
    assert(w.apply&&w.displacement.x==-unit&&w.displacement.y==4*unit);
    assert(!player_wind({0,0},0,{-256*unit,0},{},0,false,0).apply);
    assert(!player_wind({0,0},0,{0,64*unit},{},0,false,0).apply);
    assert(!player_wind({0,0},0,{0,0},{},4,false,0).apply);
    assert(!player_wind({0,0},0,{0,0},{},20,false,0).apply);
    assert(!player_wind({0,0},0,{0,0},{},0,true,0).apply);
    assert(player_wind({0,0},1,{0,0},{},0,false,0).displacement.x==16*unit);
    assert(!k.finish_update(false,true));
    assert(k.finish_update(false,false)&&!k.visible&&k.state==State::init);
    k.step({},0,1);
    assert(k.defeat(true,true,true).reset&&k.state==State::wait_out);
    k.step({},0,1,{},10,true);assert(k.state==State::wait_out);
    k.step({},0,1,{},12,false);assert(k.state==State::wait_reborn);
    assert(!k.step({},0,1,{},32,false).reset);
    assert(!k.step({},0,1,{},33,true).reset);
    assert(k.step({},0,1,{},33,false).reset&&k.state==State::init);
    std::cout<<"Kekko wind gates, particles, animation transitions and respawn OK\n";
}
