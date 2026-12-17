#pragma once
#include "lbz_big_arm_logic.hpp"

namespace lbz_big_arm {
// State_Defeated / State_Breakdown, confirmed from the development PE.
// Keep stage callbacks external: this core does not select a next level.
enum class DefeatPhase { explosions, breakdown, results_requested, clear_sky_requested };
enum class DebrisAnchor { body, cached_124, cached_12c };
struct DebrisSpec {
    int body_frame,velocity_index;
    DebrisAnchor anchor;
    bool fixed_flip_one=false;
};
constexpr std::array<DebrisSpec,5> initial_debris{{
    {6,2,DebrisAnchor::cached_12c,true},
    {15,2,DebrisAnchor::cached_12c,true},
    {4,5,DebrisAnchor::cached_124},
    {5,3,DebrisAnchor::cached_12c},
    {14,3,DebrisAnchor::cached_12c}
}};
constexpr std::array<DebrisSpec,5> impact_debris{{
    {9,0,DebrisAnchor::body},{10,1,DebrisAnchor::body},
    {11,5,DebrisAnchor::body},{12,4,DebrisAnchor::body},
    {13,2,DebrisAnchor::body}
}};
struct DefeatEvents {
    bool explosion_update=false,break_apart=false,impact=false;
    bool audio_event_30=false,results=false,clear_sky=false;
    int debris_count=0,score=0;
};
struct DefeatSequence {
    DefeatPhase phase=DefeatPhase::explosions;
    // The PE decrements the byte at entity offset 0x118 from zero
    // to 0xff and on floor impact to 0xfe.
    int breakdown_marker=0;
    bool started=false;

    DefeatEvents begin(Core& boss) {
        if(started||boss.hp!=0||boss.phase!=Phase::defeat_pending)
            throw std::logic_error("Invalid BigArm defeat");
        started=true;boss.timer=0;
        DefeatEvents e;e.score=1000;
        return e;
    }

    // Camera height is independent of center_y. mode is the original
    // entity field at 0x110; its character/stage initialization remains
    // to be traced. Floor callback may adjust position as RSDK does.
    template<typename Floor>
    DefeatEvents tick(Core& b,Camera c,int height,int mode,Floor floor_probe) {
        Core::validate(c);
        if(!started||height<=0)throw std::invalid_argument("Invalid defeat state or camera height");
        DefeatEvents e;
        if(phase==DefeatPhase::results_requested||phase==DefeatPhase::clear_sky_requested)return e;
        if(phase==DefeatPhase::explosions) {
            if(++b.timer<60) {e.explosion_update=true;return e;}
            b.timer=0;breakdown_marker=-1;
            // PE uses signed fixed-point division by 53, toward zero.
            const auto delta=std::int64_t(c.left+c.center_x)-Core::pixel(b.position.x);
            b.vx=delta*unit/53;b.vy=-5*unit;
            phase=DefeatPhase::breakdown;e.break_apart=true;
            e.debris_count=int(initial_debris.size());
            return e;
        }
        b.position.x+=b.vx;b.position.y+=b.vy;b.vy+=0x3800;
        if(breakdown_marker==-1&&b.vy>0&&floor_probe(b.position,15)) {
            breakdown_marker=-2;b.timer=0;
            // Arithmetic right shift of the original signed velocity.
            b.vx=b.vx>=0?b.vx/2:-((-b.vx+1)/2);
            b.vy=-3*unit;
            e.impact=true;e.debris_count=int(impact_debris.size());
            if(mode==1) {
                phase=DefeatPhase::clear_sky_requested;e.clear_sky=true;
                return e;
            }
        }
        if(Core::pixel(b.position.y)>c.top+height+192) {
            if(mode!=0) {
                phase=DefeatPhase::clear_sky_requested;e.clear_sky=true;
            } else {
                ++b.timer;
                e.audio_event_30=b.timer==30;
                if(b.timer>=90) {
                    b.timer=0;phase=DefeatPhase::results_requested;e.results=true;
                }
            }
        }
        return e;
    }
};
}
