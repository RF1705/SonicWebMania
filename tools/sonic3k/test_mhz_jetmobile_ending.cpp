#include "mhz_jetmobile_ending.hpp"
#include <cassert>
#include <iostream>
using namespace mhz_jetmobile;
int main() {
    Ending b;b.position={100*unit,200*unit};b.velocity.x=2*unit;
    b.linked_offset={3*unit,5*unit};b.direction=3;
    auto miss=[](Point& p){p.x=0;return false;};
    auto hit=[](Point& p){p.x=0;p.y=220*unit;return true;};
    auto e=b.step(false,false,9,6,false,miss);
    assert(e.terrain_test&&e.advance_secondary&&!e.landed);
    assert(b.position.x==105*unit&&b.linked_position.x==104*unit);
    assert(b.linked_position.y==195*unit-0xc000);
    e=b.step(true,true,9,6,false,hit);
    assert(e.landed&&e.stop_sound&&e.adjust_groups&&e.landing_callback);
    assert(b.position.x==111*unit&&b.position.y==220*unit);
    assert(b.velocity.x==0&&b.velocity.y==0&&b.timer==1&&b.field115);
    assert(b.group==9&&b.linked_group==8&&e.linked_animation==12&&e.linked_resource_index==8);
    assert(b.linked_position.x==108*unit&&b.linked_position.y==215*unit);
    for(int i=1;i<63;++i)assert(!b.step(false,false,9,6,false,miss).destroy);
    e=b.step(false,false,9,6,true,miss);
    assert(e.destroy&&e.linked_release&&e.body_animation==7&&e.debris_count==6&&e.change_global_state);
    assert(b.linked_velocity.y==-2*unit&&b.timer==64);
    assert(!b.step(false,false,9,6,true,miss).destroy);
    assert(debris_spawn_argument(5)==7&&debris_spawn_argument(0)==2);
    assert(adjust_landing_group(2)&&adjust_landing_group(7)&&!adjust_landing_group(3));
    Ending child;child.type=4;assert(child.step(false,false,0,0,false,miss).destroy);

    Dish d;
    auto a=d.step(0,false,false);assert(a.advance_all&&a.sound&&d.timer==8);
    for(int i=0;i<8;++i)assert(!d.step(0,false,false).sound);
    a=d.step(15,false,false);assert(a.sound&&d.timer==23);
    a=d.step(0,true,true);
    assert(a.destroy&&a.flash&&a.set_global_timer&&a.global_timer==16);
    assert(a.first_debris_animation==4&&a.second_debris_animation==2&&a.gravity==0x3800);
    assert(a.first_field110==2&&a.second_field110==64);
    assert(!d.step(0,true,true).advance_all);
    std::cout<<"JetMobile terrain landing, linked release, debris and dish gates OK\n";
}
