#include "mhz_parashroom_logic.hpp"
#include <cassert>
#include <iostream>
using namespace mhz_parashroom;
int main() {
    assert(!eligible(0,0,0,true)&&!eligible(0,0,unit,false));
    assert(!eligible(1,2,unit,true)&&eligible(1,0,unit,true));
    auto b=capture_box({-10,-20,10,20},2*unit+unit/2);
    assert(b.top==-22&&b.bottom==-14&&b.left==-10&&b.right==10);
    auto lookup=[](int){return -256;};
    std::int64_t v=2*unit-1;int a=4;
    steer(v,a,false,lookup);assert(v==2*unit&&a==4);
    v=-2*unit+1;steer(v,a,true,lookup);assert(v==-2*unit&&a==4);
    assert(approach_sink(0x8001)==0x8000&&approach_sink(0x7fff)==0x8000);
    for(bool left:{false,true}) {
        Core m({100*unit,200*unit},left);
        Player p{{100*unit,150*unit},0,unit};
        auto e=m.capture(p,0,true,20);
        assert(e.captured&&e.sound&&p.shrooming&&p.delay==32);
        assert(p.position.x==100*unit&&p.position.y==239*unit);
        assert(p.vx==(left?-2:2)*unit&&p.vy==3*unit&&m.offset.y==-39*unit);
        assert(!m.capture(p,0,true,20).captured);
        Player second{{100*unit,150*unit},0,unit};
        assert(m.capture(second,1,true,-20).captured&&m.captured_mask==3);
        assert(second.vx==0&&second.vy==0&&second.position.y==239*unit);
        int lifts=0,sides=0;
        auto lift=[&](Core&){++lifts;};
        auto side=[&](Core& q,Player& rider){
            ++sides;assert(q.position.x==rider.position.x+q.offset.x+rider.vx);
        };
        auto tick=[&](bool jump=false,bool down=false){
            return m.tick_primary(p,!left,left,jump,down,lookup,lift,side);
        };
        for(int i=1;i<=32;++i) {
            e=tick();
            assert(e.collision_enabled==(i==32)&&!e.release);
            p.position.x+=p.vx;p.position.y+=p.vy;
            if(i==1)assert(p.vy==3*unit-0x2800);
        }
        assert(p.vy==0x8000&&lifts==32&&sides==32);
        e=tick(true,left);
        assert(e.release&&e.flyaway&&e.sound&&!p.shrooming);
        assert(p.vy==(left?0x8000:-0x38000));
        auto prev=m.position;
        m.tick_flyaway(lookup,lift);
        assert(m.position.x==prev.x+m.vx&&m.position.y==prev.y+m.vy);
        assert(m.phase==Phase::flyaway&&lifts==34&&sides==33);
    }
    std::cout<<"ParaShroom capture, steering, sink, jump and free flight OK\n";
}
