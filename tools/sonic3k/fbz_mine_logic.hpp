#pragma once
#include <cstdint>
namespace fbz_mine {
constexpr int unit=65536;
struct Point { int x=0,y=0; };
struct Box { int left=-12,top=-6,right=12,bottom=0; };
struct Target { int kind=0,health=0; };
struct Player { int field1a8=0,field2c4=0; };
struct Events {
    bool armed=false,detonated=false,hit_target=false,destroy_target=false;
    bool explosion_sound=false,target_sound=false,destroy=false;
    bool skip_final_pass=false;
    int explosion_type=0;
    Point explosion_position{};
    int player_hurt=0,player_ground_clear=0;
};
struct Mine {
    Point position{};
    int timer=0,active=4,flash=0;
    bool destroyed=false;
    // The overlap and response callbacks are supplied by the engine adapter.
    // These are ordered passes, not one generic collision predicate.
    template<class Targets,class Players,class TargetOverlap,class Touch,class Shield,class FinalOverlap>
    Events tick(Targets& targets,Players& players,TargetOverlap target_overlap,
                Touch touch,Shield shield,FinalOverlap final_overlap) {
        Events e;
        if(destroyed)return e;
        if(timer>0) {
            flash^=1;
            if(--timer==0) {
                for(auto& t:targets) {
                    if(t.kind!=2||!target_overlap(t))continue;
                    e.hit_target=true;
                    if(--t.health<=0)e.destroy_target=e.target_sound=true;
                    e.explosion_type=3;
                    e.explosion_position={position.x,position.y+3*unit};
                    e.skip_final_pass=true;
                    break;
                }
                if(!e.hit_target) {
                    for(auto& p:players) {
                        if(!touch(p))continue;
                        if(shield(p))++e.player_ground_clear;
                        else ++e.player_hurt;
                    }
                    e.explosion_type=1;
                    e.explosion_position={position.x,position.y-3*unit};
                }
                e.detonated=e.explosion_sound=e.destroy=true;destroyed=true;
                return e;
            }
        } else {
            for(auto& p:players)if(touch(p)) {
                active=2;timer=31;e.armed=true;
            }
        }
        // The separate final overlap helper can shorten even a newly
        // armed timer. It is not the same callback as the initial touch.
        for(auto& p:players)
            if(final_overlap(p)&&p.field1a8==16&&p.field2c4>1)timer=1;
        return e;
    }
    int draw_frame() const {return flash;}
};
} // namespace fbz_mine
