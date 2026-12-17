#include "mhz_gymbar_logic.hpp"
#include <cassert>
#include <iostream>
using namespace mhz_gymbar;
int main() {
    Bar h({100*unit,200*unit},0,7,0,false,5);
    Bar v({100*unit,200*unit},1,7,2,false,5);
    assert(h.trigger().left==-28&&h.trigger().right==20&&h.trigger().bottom==8);
    assert(v.trigger().top==-20&&v.trigger().bottom==12);
    auto parts=h.parts();assert(parts.size()==8&&parts.front().position.x==72*unit&&parts.back().position.x==128*unit);
    assert(parts.front().frame==0&&parts[1].frame==1&&parts.back().frame==2);
    assert(v.parts().back().position.y==228*unit);
    auto move=[](Player& p,Point d){p.position.x+=d.x;p.position.y+=d.y;};
    Rider r;Player p;
    p.position={50*unit,190*unit};p.vy=unit;p.draw_group=2;
    auto e=r.contact(h,p,true,true,0);
    assert(e.attached&&e.animation==37&&e.speed==0&&r.phase==Phase::hang);
    assert(p.position.x==77*unit&&p.position.y==200*unit);
    e=r.tick(h,p,0,3,32,true,false,false,move);
    assert(!e.move&&e.animation==46&&p.direction==1&&p.draw_group==4);
    e=r.tick(h,p,0,3,32,false,true,false,move);
    assert(e.move&&p.position.x==78*unit);
    e=r.tick(h,p,0,3,32,false,false,true,move);
    assert(e.released&&p.vy==-5*unit&&p.draw_group==2);
    for(int i=0;i<16;++i){assert(!r.contact(h,p,true,true,0).attached);r.contact(h,p,false,true,0);}
    assert(r.cooldown==0);
    p.vy=4*unit;e=r.contact(h,p,true,true,0);
    assert(e.speed==320&&r.phase==Phase::swing_horizontal);
    e=r.tick(h,p,1,6,48,false,false,false,move);
    assert(!e.released&&p.draw_group==4);
    e=r.tick(h,p,5,6,49,false,false,false,move);
    assert(e.released&&e.animation==5&&p.vy==6*unit&&p.draw_group==2);
    Rider up;p.vy=-4*unit;up.contact(h,p,true,true,0);
    assert(!up.tick(h,p,1,6,50,false,false,false,move).released);
    assert(!up.tick(h,p,1,6,50,false,false,false,move).released);
    up.tick(h,p,2,6,50,false,false,false,move);
    e=up.tick(h,p,1,6,50,false,false,false,move);
    assert(e.released&&e.animation==17&&p.vy==-6*unit);
    Rider vert;p.vx=-4*unit;p.special=true;p.vertical_offset=2*unit;
    p.position={80*unit,200*unit};
    assert(!vert.contact(v,p,true,false,0).attached);
    e=vert.contact(v,p,true,true,0);
    assert(e.attached&&e.animation==38&&e.speed==288&&p.position.x==100*unit&&p.position.y==198*unit);
    e=vert.tick(v,p,5,6,50,false,false,false,move);
    assert(e.released&&p.vx==-6*unit&&p.ground_speed==-0x78000&&p.position.y==204*unit&&p.direction==1);
    std::cout<<"GymBar geometry, hang, swing animation gates, velocity and cooldown OK\n";
}
