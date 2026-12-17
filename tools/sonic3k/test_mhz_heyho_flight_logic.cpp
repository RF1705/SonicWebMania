#include "mhz_heyho_flight_logic.hpp"
#include <cassert>
#include <iostream>
using namespace mhz_heyho;
int main() {
    Flight f;f.timer=30;
    auto hover_step=[](Hover& h,Point& v){++h.turns;v.y=h.velocity;};
    assert(!f.prep(320,hover_step).hover_call&&f.timer==31);
    assert(f.prep(320,hover_step).hover_reset&&!f.hover.positive);
    for(int i=0;i<3;++i)assert(!f.prep(320,hover_step).sound);
    assert(f.prep(320,hover_step).sound&&f.state==FlightState::swoop);
    assert(f.timer==0&&f.velocity.x==-4*unit&&f.velocity.y==7*unit);
    f.position.y=200*unit;f.velocity.y=-7*unit;
    assert(!f.swoop(100,200).repositioned&&f.velocity.y==-7*unit);
    f.position.y=72*unit;
    for(int i=0;i<16;++i)assert(!f.swoop(100,200).repositioned);
    auto e=f.swoop(100,200);
    assert(e.repositioned&&e.setup_scene&&e.sound&&f.state==FlightState::go_offscreen);
    assert(f.position.x==148*unit&&f.position.y==120*unit);
    assert(f.velocity.x==4*unit&&f.velocity.y==4*unit);
    f.position.y=190*unit;f.velocity.y=unit;f.timer=0;
    assert(f.offscreen_vertical(200*unit,false).animation==12);
    assert(f.velocity.y==unit-0x1000);
    for(int i=0;i<7;++i)assert(!f.offscreen_vertical(200*unit,false).player_callbacks);
    assert(f.offscreen_vertical(200*unit,false).player_callbacks&&f.state==FlightState::go_to_tree);
    assert(f.field_f8==1&&f.timer==0&&f.position.y==200*unit&&f.velocity.y==0);
    f.position.x=100*unit;f.velocity.x=4*unit;
    assert(f.tree_approach(unit,300*unit,false).animation==-1&&f.velocity.x==4*unit);
    f.position.x=236*unit;f.velocity.x=0x2000;f.animation=15;
    assert(f.tree_approach(unit,300*unit,true).hover_reset&&f.state==FlightState::wait_camera);
    assert(f.velocity.x==0);
    assert(!f.camera_wait(100,319,420).register_camera_wait);
    assert(f.camera_wait(100,320,420).register_camera_wait&&f.state==FlightState::wait_wrap);
    assert(f.wrap_wait(7).animation==-1);
    assert(f.wrap_wait(0).animation==21&&f.state==FlightState::chop_in&&f.field_f8==0);
    std::cout<<"HeyHo swoop, tree approach and camera gates OK\n";
}
