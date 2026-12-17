#include "mhz_outro_logic.hpp"
#include <cassert>
#include <iostream>
using namespace mhz_outro;
int main() {
    Core c;c.position={100*unit+7,200*unit};c.init();
    assert(c.velocity.x==unit&&c.origin.x==100*unit+7);
    c.settings.front_size=16;c.settings.prop_count=3;c.settings.prop_spacing=32;
    assert(first_prop(c.settings,20,-8)==-24);
    auto e=c.step(20,-8,0,40,141);
    assert(e.advance&&!e.spawn&&c.velocity.x==unit+0xc0);
    e=c.step(20,-8,0,40,140);
    assert(e.spawn&&e.spawn_position.x==-32*unit&&e.spawn_position.y==104*unit&&e.spawn_vx==3*unit);
    for(int i=0;i<1000;++i)assert(!c.step(20,-8,0,40,140).spawn);
    assert(c.velocity.x==3*unit);
    c.integrate();assert(c.position.x==103*unit+7);
    c.settings.player_target.x=200*unit;
    Player p;p.index=1;p.position.x=approach_target(c,1)-1;
    assert(!approach(p,c));++p.position.x;p.velocity.x=3*unit;p.ground_speed=unit;
    assert(approach(p,c)&&p.phase==1&&p.timer==0&&p.velocity.x==0&&p.ground_speed==0);
    p.position.x=c.position.x+8*unit;
    assert(select_prop(p,c,20,-8)&&p.phase==2&&p.target_offset==-88*unit);
    assert(relative_target(p,c)==c.position.x-104*unit);
    Player q;q.phase=1;q.position.x=c.position.x+100*unit;
    assert(select_prop(q,c,20,-8)&&q.target_offset==72*unit);
    assert(signed_word(65535)==-1&&pixel(-1)==-1);
    std::cout<<"MHZ2 outro acceleration, prop spawn and player target gates OK\n";
}
