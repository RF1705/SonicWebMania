#include "fbz_launchers.hpp"
#include <cassert>
#include <iostream>
using namespace fbz_launchers;
int main(){
    unsigned cursor=0;
    Launcher h;assert(h.settings.interval==240&&h.settings.count==2);
    h.tick(2,cursor);assert(h.remaining==2);
    assert(!h.tick(240,cursor).spawn&&h.state==LauncherState::open&&h.timer==0);
    auto e=h.tick(241,cursor);assert(e.spawn&&e.type==3&&e.velocity.y==-6*unit&&e.velocity.x==unit&&cursor==1);
    for(int i=0;i<16;++i)assert(!h.tick(242+i,cursor).spawn);
    assert(h.tick(258,cursor).velocity.x==0xe000);
    for(int i=0;i<16;++i)assert(!h.tick(259+i,cursor).spawn);
    assert(h.tick(275,cursor).spawn&&h.state==LauncherState::wait&&h.animation_frame==6);
    MissileSettings odd;odd.interval=5;odd.offset=0;
    Launcher o(odd);o.tick(2,cursor);o.tick(5,cursor);assert(o.timer==41);
    for(int i=0;i<41;++i)assert(!o.tick(6+i,cursor).spawn);
    assert(o.tick(47,cursor).spawn);
    MissileSettings side;side.type=1;side.interval=64;
    Launcher l(side);e=l.tick(64,cursor);
    assert(e.spawn&&e.type==4&&e.velocity.x==-4*unit&&l.position.x==500000&&l.timer==62);
    for(int i=0;i<61;++i)assert(!l.tick(65+i,cursor).spawn);
    assert(l.position.x==288&&l.state==LauncherState::recoil);
    l.tick(126,cursor);assert(l.state==LauncherState::wait&&l.position.x==288);
    side.direction=1;Launcher right(side);assert(right.tick(64,cursor).velocity.x==4*unit&&right.position.x==-500000);
    Missile m;m.velocity={unit,-0x1800};m.move();
    assert(m.state==Flight::down&&m.position.y==-0x1800&&m.position.x==unit);
    m.move();assert(m.velocity.y==0x1000&&m.frame==1&&m.phase==1&&m.position.x==2*unit);
    assert(!m.visibility(false)&&m.destroyed);
    FlameSpring s;assert(s.vy==-10*unit&&FlameSpring(3,1).vy==-16*unit&&FlameSpring(3,1).frame==2);
    std::array<SpringPlayer,2> p{};p[0].animation=13;p[1].animation=7;p[1].field1dc=1;
    auto yes=[](SpringPlayer&){return 1;};auto no=[](SpringPlayer&){return 0;};
    for(int i=0;i<59;++i)assert(!s.charge(p,yes));
    assert(s.timer==59&&s.frame==1);
    assert(!s.charge(p,no)&&s.frame==0);
    for(int i=0;i<59;++i)assert(!s.charge(p,yes));
    assert(s.charge(p,yes)&&s.timer==60);
    assert(s.launch(p[0],1).launch&&p[0].vy==-10*unit&&p[0].saved_animation==13&&p[0].animation==17);
    assert(s.launch(p[1],1).launch&&p[1].vy==-5*unit&&p[1].saved_animation==5);
    FlameSpring fire(3,1);assert(fire.fire_gate(4)&&!fire.fire_sound(4)&&fire.fire_sound(8));
    Fireball b;b.vx=-unit;b.move();assert(b.position.x==-unit&&!b.finish_animation(15,17)&&b.finish_animation(16,17));
    std::cout<<"FBZ hatch, recoil, missile motion and flame spring charge OK\n";
}
