#include "mhz_tonba_logic.hpp"
#include <cassert>
#include <iostream>
using namespace mhz_tonba;
int main() {
    Motion m({100*unit,200*unit},0,64,4);
    auto x=[](int a){return a;};auto y=[](int a){return a;};
    assert(!m.tick(x,y));
    assert(m.horizontal_phase==8&&m.vertical_phase==4);
    assert(m.body.x==100*unit+72*3072&&m.body.y==200*unit+4*4096);
    assert(m.tail[0].position.x==100*unit-17*3072);
    assert(m.tail[0].position.y==200*unit-99*4096&&m.tail[0].flip==2);
    assert(m.tail[6].position.x==100*unit+61*3072);
    assert(m.tail[6].position.y==200*unit-21*4096);
    for(int p: {225,226,286,287,737,738,798,799}) {
        m.vertical_phase=p;
        m.tick(x,y);
        const bool slow=p==226||p==286||p==738||p==798;
        assert(m.vertical_phase==p+(slow?2:4));
    }
    m.horizontal_phase=1020;m.vertical_phase=1022;
    m.tick(x,y);assert(m.horizontal_phase==4&&m.vertical_phase==2);
    Motion raw({0,0},1,1,0);
    assert(raw.distance==1&&raw.speed==0);
    Motion up({0,0},1,1,0,true);
    assert(up.distance==64&&up.speed==4&&up.horizontal_phase==512&&up.body_animation==1);
    assert(!up.tick(x,y));
    up.vertical_phase=766;assert(up.tick(x,y));assert(up.body_animation==0);
    assert(!up.reset_if_inactive(true,false));
    assert(!up.reset_if_inactive(false,true));
    assert(up.reset_if_inactive(false,false)&&up.vertical_phase==512);
    assert(tail_can_hurt({0,0},{0,-16*unit}));
    assert(tail_can_hurt({0,0},{0,16*unit}));
    assert(!tail_can_hurt({0,0},{0,-15*unit}));
    assert(!tail_can_hurt({0,0},{0,15*unit}));
    assert(pixel_floor(-1)==-1);
    m.body={0,0};
    for(auto& s:m.tail)s.position={0,0};
    m.tail[0].position.y=-16*unit;m.tail[6].position.y=16*unit;
    int hits=0,spawns=0;
    auto overlap=[](Point){return true;};
    auto hurt=[&](Point){++hits;};
    auto debris=[&](Segment,bool first,int gravity){
        assert(first==(spawns==0)&&gravity==0x3800);++spawns;
    };
    assert(contact(m,false,false,overlap,hurt,debris).hurt_calls==2&&hits==2);
    assert(!contact(m,true,false,overlap,hurt,debris).destroyed&&hits==2);
    assert(contact(m,true,true,overlap,hurt,debris).destroyed&&spawns==7&&!m.alive);
    assert(!contact(m,true,true,overlap,hurt,debris).destroyed&&spawns==7);
    std::cout<<"Tonba phase, segments, collision gates and reset OK\n";
}
