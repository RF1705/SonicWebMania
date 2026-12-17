#include "mhz_outro_attachment.hpp"
#include <cassert>
#include <iostream>
using namespace mhz_outro;
int main() {
    Core c;c.position={100*unit+7,200*unit+5};c.velocity.x=3*unit;
    Attachment a;a.player.phase=2;a.player.index=1;a.player.position.x=40*unit;
    a.player.velocity={unit,0};a.player.ground_speed=unit;
    assert(a.ground(c,true,32*unit).jump&&a.player.target_offset==-32*unit);
    assert(a.player.velocity.x==0&&a.player.ground_speed==0);
    a.player.position.x=relative_target(a.player,c)+1;
    assert(!a.ground(c,false,0).jump);
    a.player.position={70*unit+9,210*unit+5};a.player.velocity={unit,-1};
    assert(!a.air(c,0,false,0).attach);
    a.player.velocity.y=0;
    auto e=a.air(c,0,false,0);
    assert(e.attach&&e.select_animation50&&e.global_phase2&&e.sound&&a.player.phase==3);
    assert(a.player.position.x==73*unit+9&&a.offset.x==32*unit&&a.offset.y==-10*unit);
    a.follow(c,49,0,0);
    assert(a.player.position.x==68*unit+7&&a.player.position.y==210*unit+5);
    a.follow(c,50,4,8);
    assert(a.player.position.x==73*unit&&a.player.position.y==210*unit);
    Attachment b;b.player.phase=2;b.player.velocity.y=-unit-1;
    assert(!b.air(c,2,false,0).set_air_input);
    b.player.velocity.y=-unit;
    assert(b.air(c,2,false,0).global_phase2&&!b.air(c,2,true,0).global_phase2);
    b.air_state=AirState::special;
    assert(b.air(c,2,false,-9).special_input==-1);
    b.air_state=AirState::other;b.player.velocity.y=0;c.velocity.x=0;
    assert(b.air(c,0,false,0).invalid_divisor);
    Ascent rise;c.velocity.y=0;rise.timer=4;
    assert(rise.tick(c,1).hover&&rise.timer==0);
    for(int i=0;i<64;++i)assert(!rise.tick(c,2).transition);
    auto end=rise.tick(c,2);
    assert(end.transition&&end.stop_sound&&end.fade&&end.scene_argument==10&&rise.timer==65);
    assert(!rise.tick(c,2).transition);
    for(int i=0;i<200;++i)rise.tick(c,2);
    assert(c.velocity.y==-0x3c00);
    std::cout<<"MHZ2 outro player attachment and ascent transition gates OK\n";
}
