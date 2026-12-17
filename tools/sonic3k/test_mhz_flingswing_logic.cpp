#include "mhz_flingswing_logic.hpp"
#include <cassert>
#include <iostream>
using namespace mhz_flingswing;
int main() {
    auto x=[](int){return 0;};auto y=[](int){return 256;};
    Core c({100*unit,200*unit},false);
    auto e=c.tick(x,y);assert(e.frame==0&&c.handle.y==216*unit);
    Player p;p.vx=4*unit;p.collision_field=7;p.draw_group=3;
    auto b=c.capture_box({-10,-20,10,20},p.vx);
    assert(b.top==-36&&b.bottom==-12);
    assert(!c.capture(p,0,false,20).attached);
    auto a=c.capture(p,0,true,20);
    assert(a.attached&&a.sound&&a.animation==62&&c.angular_speed==8);
    assert(p.swinging&&p.vx==0&&p.collision_field==0&&p.position.y==236*unit);
    c.angle=160;e=c.tick(x,y);assert(e.sound&&c.angle==168&&e.frame==5);
    c.pin(p,0,x,y);assert(p.position.y==236*unit&&p.rotation==-80);
    auto j=c.jump(p,0,true,true,false,[](int a){assert(a==672);return 1024;},[](int){return -1024;});
    assert(j.released&&j.animation==15&&p.vx==-8*unit&&p.vy==-12*unit);
    assert(c.occupied());assert(c.detach_if_needed(p,0).detached);
    assert(!c.occupied()&&p.collision_field==7&&p.draw_group==3&&c.riders[0].cooldown==40);
    for(int i=0;i<40;++i)assert(!c.capture(p,0,true,20).attached);
    c.angle=64;
    e=c.tick(x,[](int){return 128;});
    assert(e.begin_damping&&c.phase==Phase::damping&&c.angular_speed==5&&c.divisor==3);
    // Check an alternating engine lookup reaches the observed settle condition.
    for(int i=0;i<20&&c.phase!=Phase::rest;++i) {
        e=c.tick(x,[i](int){return i%2?128:-128;});
    }
    assert(c.phase==Phase::rest&&c.angle==128&&c.angular_speed==0);
    p.vx=0;assert(c.capture(p,0,true,20).attached);
    assert(c.jump(p,0,true,true,false,x,y).released&&p.vy==-0x38000);

    Core mirror({0,0},true);Player q;q.vx=-4*unit;
    assert(mirror.capture(q,0,true,20).attached&&mirror.angular_speed==-8&&q.direction==1);
    mirror.angle=104;e=mirror.tick(x,y);assert(e.sound&&mirror.angle==96&&e.frame==4);
    j=mirror.jump(q,0,true,true,false,[](int){return 1024;},[](int){return -1024;});
    assert(j.released&&q.vx==8*unit&&q.vy==12*unit);
    std::cout<<"FlingSwing capture, rotation, damping, release and cooldown OK\n";
}
