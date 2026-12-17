#include "mhz_mushroom_logic.hpp"
#include <cassert>
#include <iostream>
using namespace mhz_mushroom;
int main() {
    assert(rebound(0)==-0x66000&&rebound(0x66000)==-0x66000);
    assert(rebound(0x66001)==-0x76000&&rebound(0x76000)==-0x76000);
    assert(rebound(0x76001)==-0x86000&&rebound(100*unit)==-0x86000);
    for(int variant:{0,1}) {
        Core m(variant);
        assert(m.idle_animation()==2*variant&&m.bounce_animation()==2*variant+1);
        Player p{0,8*unit,false};
        auto c=m.inspect(p,m.idle_animation(),32);
        assert(c.check&&!c.nudge&&c.box.top==-8);
        c=m.resolve(p,p.vy,m.idle_animation(),32,true);
        assert(c.save_velocity&&c.start_bounce&&c.clear_fields&&!c.release&&m.tracked(0));
        p.vy=0;p.grounded=true;
        c=m.inspect(p,m.bounce_animation(),50);
        assert(c.check&&c.nudge&&c.box.top==-12);
        c=m.resolve(p,0,m.bounce_animation(),50,true);
        assert(!c.save_velocity&&!c.release);
        c=m.resolve(p,0,m.bounce_animation(),49,true);
        assert(c.release&&c.sound&&c.new_vy==-0x86000&&c.box.top==-12);
        p.vy=c.new_vy;
        c=m.resolve(p,p.vy,m.bounce_animation(),49,false);
        assert(!c.check&&!m.tracked(0)&&m.incoming[0]==0);
        Player other{1,4*unit,false};
        c=m.resolve(other,other.vy,m.bounce_animation(),32,true);
        assert(c.save_velocity&&!c.release&&m.tracked(1)&&!m.tracked(0));
        assert(m.resolve({1,0,true},0,m.bounce_animation(),49,true).new_vy==-0x66000);
        assert(!m.inspect({2,0,true},m.idle_animation(),32).check);
        assert(m.after_animation(m.bounce_animation(),18,20)==m.bounce_animation());
        assert(m.after_animation(m.bounce_animation(),19,20)==m.idle_animation());
        m.reset();assert(!m.tracked(1)&&m.incoming[1]==0);
    }
    Core ignored(0,true);
    assert(!ignored.resolve({0,unit,false},unit,0,32,true).check);
    assert(ignored.after_animation(1,19,20)==1);
    int order=0;
    update([&]{assert(order++==0);},[&]{assert(order++==1);},[&]{assert(order==2||order==3);++order;});
    assert(order==4);
    std::cout<<"Mushroom fixed-point rebound, animation frame IDs, player tracking and update order OK\n";
}
