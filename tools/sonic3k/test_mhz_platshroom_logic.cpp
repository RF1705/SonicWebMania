#include "mhz_platshroom_logic.hpp"
#include <cassert>
#include <iostream>
#include <vector>
using namespace mhz_platshroom;
int main() {
    Point center{100*unit,200*unit};
    for(int side:{-1,1}) {
        Player p{{center.x+side*30*unit,190*unit+123},2*unit};
        auto start=p.position;int calls=0,carried=0;
        auto r=contact(p,center,center,-unit,false,
            [&](Player& q,Box b){
                ++calls;assert(q.vy==3*unit);
                if(calls==1){assert(b.left==-18&&q.position.y==start.y+7*unit);q.position.x+=unit;return 0;}
                if(calls==2){assert(b.left==-21&&q.position.x==start.x&&q.position.y==start.y+6*unit);return 1;}
                assert(b.left==-21&&q.position.y==start.y+6*unit);return 1;
            },[&](Player&){++carried;});
        assert(r.carry&&r.hitbox==2&&calls==3&&carried==1);
    }
    Player inside{{100*unit,190*unit},4*unit};int calls=0;
    auto r=contact(inside,center,center,unit,true,[&](Player& p,Box b){
        ++calls;assert(b.left==-15&&p.vy==3*unit);return 0;
    },[](Player&){assert(false);});
    assert(!r.carry&&r.hitbox==0&&calls==1&&inside.vy==4*unit);
    Player miss{{60*unit,190*unit},unit};const auto saved=miss.position;
    calls=0;
    r=contact(miss,center,center,0,false,[&](Player& p,Box){
        ++calls;if(calls<8)p.position.x+=unit;return 0;
    },[](Player&){assert(false);});
    assert(r.hitbox==7&&calls==8&&miss.position.x==saved.x&&miss.position.y==saved.y);

    Motion fixed(center,false);fixed.landed(true,false,false);
    assert(fixed.timer==0&&fixed.phase==Phase::fixed);
    for(int i=0;i<16;++i)fixed.update_deflection(true);
    assert(fixed.deflection==64);
    fixed.tick(256,0,true);assert(fixed.draw.y==center.y+4*unit);
    fixed.update_stem(center);assert(fixed.stem.y==center.y);
    fixed.update_stem(fixed.draw);assert(fixed.stem.y==fixed.draw.y);
    for(int i=0;i<17;++i)fixed.update_deflection(false);
    assert(fixed.deflection==0);

    for(bool fast:{false,true}) {
        Motion m(center,true);m.landed(false,false,fast);assert(m.timer==0);
        m.landed(true,true,fast);assert(m.timer==0);
        m.landed(true,false,fast);assert(m.timer==(fast?1:30));
        for(int i=1;i<(fast?1:30);++i)assert(!m.tick(0,1,true).begin_delay);
        assert(m.tick(0,1,true).begin_delay&&m.timer==30);
        for(int i=1;i<30;++i)assert(!m.tick(0,1,true).begin_fall);
        const auto prior=m.vy;
        auto e=m.tick(0,3,true);assert(e.begin_fall&&e.release_mask==3&&e.release_vy==prior-unit);
        auto y=m.draw.y;
        m.tick(0,0,true);assert(m.draw.y==y+prior+0x3800);
        auto stem=m.stem.y;m.update_stem(center);assert(m.stem.y==stem+m.vy);
        assert(m.tick(0,0,false).reset_requested&&m.draw.y==center.y&&m.vy==0);
    }
    std::cout<<"PlatShroom collision selection, stem, fall timing and rider release OK\n";
}
