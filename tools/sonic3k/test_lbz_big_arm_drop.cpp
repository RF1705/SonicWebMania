#include "lbz_big_arm_drop.hpp"
#include <cassert>
#include <iostream>

using namespace lbz_big_arm;
int main() {
    Camera c{17000,1300,424,212,120};
    for(bool direction:{false,true}) {
        Core b(17200,1308);
        b.phase=Phase::patrol;b.timer=-31;b.direction=direction;
        assert(b.tick_motion(c,false,0,0).bounce);
        assert(b.phase==Phase::bounce_pending&&b.vy==0&&b.drop_phase==0);
        assert(!b.tracking&&b.animate_hands&&!b.extra_body_draw&&b.arm_bend==0x1c00);
        const auto x=b.position.x,y=b.position.y;
        int calls=0;
        auto tick=[&](){return tick_drop(b,c,127,[&](Core&){++calls;});};
        tick();assert(b.position.y==y+0x2000&&b.vy==0x2000);
        for(int i=0;i<200&&b.drop_phase==0;++i) {
            auto e=tick();
            assert(e.first_descent==(b.drop_phase==1));
        }
        assert(b.drop_phase==1&&b.extra_body_draw&&b.vy>0);
        assert(Core::pixel(b.position.y)>c.top+200);
        const auto prior=b.vy;
        tick();assert(b.vy==prior-0x8000);
        for(int i=0;i<200&&b.drop_phase==1;++i) {
            auto e=tick();assert(e.upward_pass==(b.drop_phase==2));
        }
        assert(b.drop_phase==2&&b.vy<0&&Core::pixel(b.position.y)<c.top+232);
        for(int i=0;i<200&&b.drop_phase==2;++i) {
            auto e=tick();assert(e.second_descent==(b.drop_phase==3));
        }
        assert(b.drop_phase==3&&Core::pixel(b.position.y)>c.top+216);
        const auto stop=b.position;
        const int before=calls;
        for(int i=0;i<31;++i)assert(!tick().patrol_resumed);
        assert(tick().patrol_resumed&&b.phase==Phase::patrol&&b.timer==323);
        assert(calls==before+32&&b.position.x==x&&b.position.y==stop.y);
        assert(b.direction==direction&&b.vx==(direction?3:-3)*unit);
        assert(!b.tracking&&b.animate_hands);
    }

    Core edge(0,1500);edge.phase=Phase::bounce_pending;
    edge.vy=-0x2000;edge.position.y=1500LL*unit;
    int calls=0;
    auto tick=[&](){return tick_drop(edge,c,0,[&](Core&){++calls;});};
    assert(!tick().first_descent&&edge.vy==0);
    assert(!tick().first_descent&&Core::pixel(edge.position.y)==1500);
    edge.position.y=1501LL*unit;
    assert(tick().first_descent);
    bool rejected=false;
    edge.drop_phase=4;
    try{tick();}catch(const std::invalid_argument&){rejected=true;}
    assert(rejected&&calls==3);
    std::cout<<"BigArm State_Drop acceleration, strict height thresholds and patrol resume OK\n";
}
