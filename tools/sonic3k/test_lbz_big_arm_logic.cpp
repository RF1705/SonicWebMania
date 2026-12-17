#include "lbz_big_arm_logic.hpp"
#include <cassert>
#include <iostream>

using namespace lbz_big_arm;
int main() {
    Camera camera{17000,1300,424,212,120};
    for(int variant=0;variant<4;++variant) {
        Core b(17596,1144);
        b.start_swoop(camera,variant);
        assert(b.hp==8&&b.direction&&b.vx==3*unit&&b.timer==349);
        assert(Core::pixel(b.position.x)==16888);
        assert(Core::pixel(b.position.y)==1300+entry_y[variant]);
        assert(b.vy==entry_vy[variant]);
        auto y=b.position.y;
        b.tick_motion(camera,false,0,0);
        const auto v=entry_vy[variant]+(variant==2?0x800:variant==1||variant==3?-0x400:0);
        assert(b.vy==v&&b.position.y==y+v);
        assert(Core::pixel(b.position.x)==16891);
        if(variant==2) {
            for(int i=1;i<64;++i)b.tick_motion(camera,false,0,0);
            assert(b.vy==0&&b.arm_bend==0x200);
            b.tick_motion(camera,false,0,0);assert(b.vy==0x200);
        }
    }

    for(bool knuckles:{false,true}) {
        Core b(17596,1144);b.start_swoop(camera,0);
        const int count=knuckles?4:2;
        for(int i=0;i<count;++i) {
            b.timer=1;
            assert(b.tick_motion(camera,knuckles,(i+1)%4,17).next_attack);
            assert(b.phase==(i+1==count?Phase::patrol:Phase::swoop));
        }
        assert(b.timer==213&&b.arm_angle==48&&b.pass==0);
    }

    Core patrol(17596,1144);patrol.start_patrol(camera,0);
    patrol.position.x=(camera.left+camera.center_x+134)*unit;
    assert(patrol.tick_motion(camera,false,0,0).turned);
    assert(patrol.vx==-3*unit&&!patrol.direction);
    patrol.timer=1;
    assert(patrol.tick_motion(camera,false,0,0).stopped&&patrol.vx==0);
    for(int i=0;i<31;++i)assert(!patrol.tick_motion(camera,false,0,0).bounce);
    assert(patrol.tick_motion(camera,false,0,0).bounce);
    assert(patrol.phase==Phase::bounce_pending);

    Core low(17596,1144);low.start_patrol(camera,127);
    low.position.y=(camera.top+camera.center_y+1)*unit;low.timer=-31;
    assert(low.tick_motion(camera,false,0,0).grab&&low.timer==64);

    Core hit(17596,1144);hit.start_swoop(camera,0);
    assert(hit.confirmed_hit().hit&&hit.hp==7&&hit.cooldown==32);
    assert(!hit.confirmed_hit().hit);
    assert(hit.after_contact().grab&&hit.pass==1&&hit.timer==64);
    for(int remaining=6;remaining>=0;--remaining) {
        for(int i=0;i<32;++i)hit.begin_contact_update();
        auto e=hit.confirmed_hit();assert(e.hit&&hit.hp==remaining);
        assert(e.defeat==(remaining==0));
    }
    assert(hit.phase==Phase::defeat_pending&&!hit.confirmed_hit().hit);

    Core arms(100,200);arms.tracking=true;
    arms.track_player(180,200);assert(arms.arm_angle==1);
    arms.track_player(220,200);assert(arms.arm_angle==0);
    auto cos=[](int a){return a==43?128:0;};
    auto sin=[](int a){return a==43?192:256;};
    auto p=arms.arms(cos,sin);
    assert(p.elbow.x==135*unit&&p.elbow.y==209*unit);
    assert(p.hand.x==135*unit&&p.hand.y==231*unit);
    arms.direction=true;
    auto q=arms.arms(cos,sin,{unit,-unit});
    assert(q.elbow.x==65*unit&&q.hand.x==66*unit&&q.hand.y==230*unit);
    assert(cockpit.top==-26&&spikes.top==-56&&grasp.left==-92&&arm_contact.right==10);
    std::cout<<"BigArm original swoop, patrol, contact state and arm pose OK\n";
}
