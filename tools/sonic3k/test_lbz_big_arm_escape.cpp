#include "lbz_big_arm_escape.hpp"
#include <cassert>
#include <iostream>

using namespace lbz_big_arm;
int main() {
    Camera camera{17000,1300,424,212,120};
    auto egg=FallingDeathEgg::spawn(camera);
    assert(egg.position.x==17520LL*unit&&egg.position.y==1252LL*unit);
    int calls=0;
    auto random=[&](int lo,int hi){
        assert(lo==-12&&hi==13);
        return calls++%2==0?-12:12;
    };
    for(int i=1;i<16;++i)assert(!egg.tick(random).effects);
    auto e=egg.tick(random);
    assert(e.effects&&calls==2&&egg.position.y==1252LL*unit+16*0x1c00);
    assert(e.pair[0].position.x==17532LL*unit&&e.pair[0].position.y==egg.position.y-12*unit);
    assert(e.pair[0].animation==3&&e.pair[1].animation==4);
    assert(e.pair[1].vy==-0x4000&&e.pair[1].field_10c==128);
    for(int i=1;i<16;++i)assert(!egg.tick(random).effects);
    assert(egg.tick(random).effects&&calls==4);

    for(bool knuckles:{false,true}) {
        auto flee=FleeingEggman::spawn(camera,knuckles);
        assert(flee.position.x==17444LL*unit&&flee.position.y==1588LL*unit);
        assert(flee.animation==(knuckles?6:5)&&flee.delay==32&&!flee.visible);
        const auto start=flee.base;
        for(int i=0;i<31;++i)assert(!flee.tick({}).active);
        auto f=flee.tick({});
        assert(f.active&&f.play_flyaway&&f.pose_players&&flee.age==1);
        assert(flee.vx==-8*unit+0x2800&&flee.vy==-0x4a000+0xc00);
        assert(flee.position.x==start.x+flee.vx-20&&flee.position.y==start.y+flee.vy-20);
        assert(flee.scale_x==0x2fc&&flee.scale_y==0x2fc);
        for(int i=1;i<300;++i) {
            f=flee.tick({});assert(!f.play_flyaway&&!f.pose_players);
        }
        assert(flee.vx>=0x8000&&flee.vx<0x8000+0x2800);
        assert(flee.vy>=0x4000&&flee.vy<0x4000+0xc00);
        assert(flee.scale_x<0x100&&flee.scale_x==flee.scale_y);
        assert(flee.player_frame(false)==2&&flee.player_frame(true)==14);
        flee.age=1000;
        assert(flee.player_frame(false)==2&&flee.player_frame(true)==19);
        flee.age=0;
        assert(flee.player_frame(false)==11&&flee.player_frame(true)==0);
        // Corrections affect the cached position only; current frame
        // continues to use the pose calculated before the search.
        flee.age=300;flee.vx=0x8000;flee.vy=0x4000;
        flee.base.y=100LL*unit;flee.scale_x=flee.scale_y=200;
        flee.tick({90LL*unit});
        assert(flee.base.y==100LL*unit&&flee.position.y==100LL*unit+0x4000);
        flee.base.y=80LL*unit;
        flee.tick({90LL*unit});
        assert(flee.base.y==80LL*unit+0x8000);
    }
    std::cout<<"Death Egg fall/effects and Eggman/EggRobo escape math OK\n";
}
