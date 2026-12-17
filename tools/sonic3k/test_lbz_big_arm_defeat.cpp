#include "lbz_big_arm_defeat.hpp"
#include <cassert>
#include <iostream>

using namespace lbz_big_arm;
int main() {
    Camera c{17000,1300,424,212,120};
    for(int dx:{-53,53}) {
        Core b(c.left+c.center_x+dx,1400);
        b.hp=0;b.phase=Phase::defeat_pending;
        DefeatSequence d;
        assert(d.begin(b).score==1000);
        bool duplicate=false;
        try{d.begin(b);}catch(const std::logic_error&){duplicate=true;}
        assert(duplicate);
        int probes=0;
        auto tick=[&](int mode=0,bool floor=false) {
            return d.tick(b,c,240,mode,[&](Point& p,int offset){
                ++probes;assert(offset==15);
                if(floor)p.y=1500LL*unit;
                return floor;
            });
        };
        for(int i=0;i<59;++i)assert(tick().explosion_update);
        auto e=tick();
        assert(e.break_apart&&!e.explosion_update&&e.debris_count==5);
        assert(d.phase==DefeatPhase::breakdown&&b.timer==0&&d.breakdown_marker==-1);
        assert(b.vx==-dx*unit/53&&b.vy==-5*unit);
        assert(initial_debris[0].body_frame==6&&initial_debris[1].body_frame==15);
        assert(initial_debris[2].anchor==DebrisAnchor::cached_124);
        assert(initial_debris[4].velocity_index==3);
        auto y=b.position.y;
        tick();assert(b.position.y==y-5*unit&&b.vy==-5*unit+0x3800&&probes==0);
        while(b.vy<=0)tick();
        e=tick(0,true);
        assert(e.impact&&e.debris_count==5&&d.breakdown_marker==-2);
        assert(b.position.y==1500LL*unit&&b.vy==-3*unit&&b.vx==-dx*unit/106);
        assert(impact_debris.front().body_frame==9&&impact_debris.back().body_frame==13);
        const auto count=probes;
        b.position.y=(c.top+240+193LL)*unit;b.vy=unit;
        for(int i=1;i<90;++i) {
            e=tick(0,true);
            assert(e.audio_event_30==(i==30)&&!e.results&&!e.impact);
        }
        assert(tick().results&&d.phase==DefeatPhase::results_requested&&b.timer==0);
        assert(probes==count&&!tick().results);
    }
    for(int mode:{1,2}) {
        Core b(17212,1500);b.hp=0;b.phase=Phase::defeat_pending;
        DefeatSequence d;d.begin(b);b.timer=59;
        auto floor=[](Point&,int){return true;};
        assert(d.tick(b,c,240,mode,floor).break_apart);
        b.vy=unit;
        auto e=d.tick(b,c,240,mode,floor);
        assert(e.impact&&e.clear_sky==(mode==1));
        if(mode==2) {
            b.position.y=(c.top+240+193LL)*unit;b.vy=unit;
            assert(d.tick(b,c,240,mode,floor).clear_sky);
        }
        assert(d.phase==DefeatPhase::clear_sky_requested);
        assert(!d.tick(b,c,240,mode,floor).clear_sky);
    }
    std::cout<<"BigArm defeat, breakdown, debris and branching handoff OK\n";
}
