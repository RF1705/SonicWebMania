#include "mhz_jetmobile_scene.hpp"
#include <cassert>
#include <iostream>
using namespace mhz_jetmobile;
int main() {
    SpecialFall f;f.velocity={unit,2*unit-0x3800};
    auto e=f.tick(0,240);
    assert(e.remove_scene_type7&&!e.destroy&&f.velocity.y==2*unit);
    assert(f.position.x==unit&&f.position.y==2*unit-0x3800);
    assert(!f.tick(0,240).remove_scene_type7);
    f.position.y=272*unit-f.velocity.y-1;
    assert(!f.tick(0,240).destroy&&f.position.y==272*unit-1);
    e=f.tick(0,240);assert(e.destroy&&e.global_phase==5);
    assert(!f.tick(0,240).destroy);
    Background b;b.position={90*unit,40*unit};b.stored_x=100*unit;
    std::array<int,3> players{{1,2,3}};
    auto overlap=[](int player,Point p){assert(p.x==100*unit);return player!=2;};
    int calls=0;
    auto contact=[&](int,Point& p){++calls;p.y+=unit;};
    assert(b.contacts(players,overlap,contact)==0);
    b.field50=1;b.visible=2;assert(b.contacts(players,overlap,contact)==0);
    b.visible=1;assert(b.contacts(players,overlap,contact)==2&&calls==2);
    assert(b.position.x==90*unit&&b.position.y==40*unit);
    auto d=draw_plan(0,2,0,false,false,true);
    assert(d.count==3&&d.palette_swap&&d.order[2]==Animator::beam);
    assert(draw_plan(0,2,0,true,false,false).count==2);
    assert(draw_plan(0,1,0,false,false,false).count==2);
    d=draw_plan(4,0,2,true,false,false);
    assert(d.count==2&&d.order[1]==Animator::beam&&!d.palette_swap);
    assert(draw_plan(4,0,2,false,false,false).count==1);
    assert(draw_plan(4,0,1,true,false,false).count==1);
    assert(draw_plan(2,0,0,false,false,false).count==1);
    assert(draw_plan(3,0,0,false,false,false).count==1);
    auto c=coil_draws({10,20},{3,-2},4,6);
    assert(c[0].frame==4&&c[1].frame==1&&c[2].frame==4);
    assert(c[2].position.x==16&&c[2].position.y==16);
    c=coil_draws({0,0},{1,1},2,5);
    assert(c[0].frame==2&&c[1].frame==4&&c[2].frame==1);
    assert(background_draw_position({1,2},3).x==3);
    auto p=initial_player_bounds(100,300);
    assert(p.field190==100*unit&&p.field1a0==286*unit);
    std::cout<<"JetMobile special fall, background contact and draw gates OK\n";
}
