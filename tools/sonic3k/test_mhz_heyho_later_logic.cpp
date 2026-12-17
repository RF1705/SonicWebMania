#include "mhz_heyho_later_logic.hpp"
#include <cassert>
#include <iostream>
using namespace mhz_heyho;
int main() {
    LogMotion log;
    log.velocity={unit,-0x3800};log.gravity=0x3800;
    int calls=0;
    auto floor=[&](Point& p){++calls;p.y=100*unit;return true;};
    auto in=[](Point){return true;};
    auto e=log.step(floor,in);
    assert(log.rotation==32&&log.velocity.y==0&&!e.terrain_test&&calls==0);
    log.sound_enabled=true;e=log.step(floor,in);
    assert(e.bounced&&e.impact_fx&&e.impact_sound&&calls==1);
    assert(log.velocity.x==unit&&log.velocity.y==-0x3800&&log.position.y==100*unit);
    log.integrate();assert(log.position.x==unit&&log.position.y==100*unit-0x3800);
    e=log.step(floor,[](Point){return false;});assert(e.destroy&&!log.alive&&log.rotation==96);
    log.integrate();assert(log.position.x==unit);

    HeadFall head;head.velocity={-5,-0x1c01};
    auto h=head.step(floor);assert(h.advance&&!h.terrain_test&&head.velocity.y==-1);
    head.velocity.y=0x1c01;
    h=head.step(floor);
    assert(h.impact_fx&&!h.landed&&head.phase==1&&head.velocity.x==-2&&head.velocity.y==-0x1c00);
    head.timer=17;head.velocity.y=-0x1c00;
    h=head.step(floor);
    assert(h.landed&&h.terrain_test&&head.phase==2&&head.timer==0&&head.jet_field==0);
    assert(head.velocity.x==0&&head.velocity.y==0&&!head.step(floor).advance);

    Lowering chop;chop.origin={0,100*unit};chop.chops=3;
    chop.position.y=196*unit-1;chop.velocity.y=2*unit;
    assert(chop.step(false).animation==-1);
    ++chop.position.y;
    auto c=chop.step(false);
    assert(c.animation==21&&c.hover_reset&&chop.stage==ChopStage::chop_in&&chop.velocity.y==2*unit);
    chop.stage=ChopStage::lowering;chop.chops=4;chop.position.y=213*unit;
    c=chop.step(false);
    assert(c.animation==27&&chop.position.y==212*unit&&chop.velocity.y==0&&chop.timer==0);
    c=chop.stuck(50,320);
    assert(c.hover_call&&c.advance&&chop.timer==1&&chop.position.y==212*unit);
    c=chop.stuck(51,320);
    assert(!c.hover_call&&chop.stage==ChopStage::unstuck&&chop.velocity.x==-4*unit&&chop.velocity.y==-4*unit);
    Lowering mission;mission.origin=chop.origin;mission.chops=4;mission.position.y=212*unit;
    assert(mission.step(true).animation==30&&mission.stage==ChopStage::chop_head);
    std::cout<<"HeyHo log bounce, first head landings and later chop gates OK\n";
}
