#include "mhz_heyho_logic.hpp"
#include <cassert>
#include <iostream>
using namespace mhz_heyho;
int main() {
    Core c({100*unit+7,200*unit+5},0,false);
    assert(c.init_body(true).tree_lookup&&!c.visible&&c.active==2);
    assert(!c.wait_start(0,20,99,160,100,20).started);
    assert(!c.wait_start(0,21,100,160,100,20).started);
    auto e=c.wait_start(0,20,100,160,100,20);
    assert(e.started&&e.change_tefutefu&&c.visible&&c.state==State::descend);
    assert(c.position.y==-50*unit+5);
    c.position.y=c.origin.y-unit;assert(c.descend().advance==1);
    assert(c.position.y==c.origin.y&&c.state==State::wait_hover);
    assert(c.wait_hover(0,8).advance==0&&c.hover.turns==1&&c.velocity.y==0x8000);
    for(int i=0;i<200&&c.state==State::wait_hover;++i)c.wait_hover(1,8);
    assert(c.state==State::go_offscreen&&c.velocity.x==4*unit&&c.position.x==100*unit);
    Hover h;assert(h.tick(0,1,8)==2&&!h.positive&&h.turns==1);
    assert(h.tick(0,5,8)==0);assert(h.tick(3,4,8)==2);
    assert(h.tick(12,1,10)==0);
    c.state=State::turnaround;c.animation=9;
    assert(c.turnaround(false).animation==-1);
    assert(c.turnaround(true).animation==3&&c.state==State::rise);
    int y=c.position.y;
    for(int i=0;i<55;++i)c.rise();
    assert(c.state==State::rise&&c.position.y==y-55*unit/2);
    c.rise();assert(c.state==State::wait_for_head&&c.timer==0&&c.position.y==y-28*unit);
    c.timer=1;c.position.y=150*unit;
    c.wait_for_head(100,0,8);
    assert(c.position.y==148*unit&&c.timer==31&&c.state==State::prep_swoop);
    c.state=State::chop_in;
    assert(!c.chop(false,48,false).tree_hit);
    e=c.chop(false,49,true);
    assert(e.tree_hit&&!e.spawn_head&&e.animation==24&&c.chops==1);
    assert(c.chop_out(true).hover_call&&c.velocity.y==2*unit&&c.state==State::lower_chop);
    e=c.chop(true,50,true);
    assert(e.tree_hit&&e.spawn_head&&e.animation==9&&c.chops==2);
    Core tree({0,0},1,true);assert(tree.state==State::tree&&tree.animation==36);
    Core log({0,0},2,false);assert(log.state==State::log&&log.animation==35&&log.active==2);
    Core head({0,0},3,false);assert(head.state==State::head&&head.animation==33);
    Core test({0,0},0,true);test.init_body(false);assert(test.state==State::test&&test.visible);
    std::cout<<"HeyHo entrance, hover, rise and chop fragments OK\n";
}
