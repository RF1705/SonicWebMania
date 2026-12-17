#pragma once
#include <array>
#include <cstdint>
#include <stdexcept>

namespace mhz_platshroom {
constexpr std::int64_t unit=65536;
struct Point {std::int64_t x=0,y=0;};
struct Box {int left,top,right,bottom;};
// Platform animation hitboxes, checked against the local archive.
constexpr std::array<Box,8> boxes{{
    {-15,-12,15,-4},{-18,-11,18,-3},{-21,-10,21,-2},{-23,-9,23,-1},
    {-24,-8,24,0},{-26,-7,26,1},{-27,-6,27,2},{-28,-5,28,3}
}};
struct Player {Point position;std::int64_t vy=0;};
struct Contact {unsigned hitbox=0;int result=0;bool carry=false;};

// PlatShroom StateCollide_Platform, RVA 0x29a6e0.
// The original calls the shared top collision helper, which mutates
// the player position. Keep its semantics at the adapter boundary.
template<class Collide,class Carry>
Contact contact(Player& p,Point entity,Point draw,std::int64_t delta_y,
                bool reverse_gravity,Collide collide,Carry carry) {
    const auto original_vy=p.vy;
    if((!reverse_gravity&&delta_y<0)||(reverse_gravity&&delta_y>0))
        p.vy-=delta_y;
    unsigned attempted=0;
    for(int i=7;i>0;--i) {
        const auto box=boxes[unsigned(i)];
        const bool left=p.position.x<entity.x;
        const auto edge=draw.x+std::int64_t(left?box.left:box.right)*unit;
        if(left?p.position.x>edge:p.position.x<edge)continue;
        const auto saved=p.position;
        // The PE changes only the integer high word of y by i.
        p.position.y+=i*unit;
        ++attempted;
        if(collide(p,boxes[attempted])!=0)break;
        p.position=saved;
    }
    const int result=collide(p,boxes[attempted]);
    if(result==1)carry(p);
    else p.vy=original_vy;
    return {attempted,result,result==1};
}

enum class Phase { fixed,waiting,fall_delay,falling };
struct MotionEvents {
    bool begin_delay=false,begin_fall=false;
    bool reset_requested=false,destroy_requested=false;
    std::uint8_t release_mask=0;
    std::int64_t release_vy=0;
};
struct Motion {
    Point origin,draw,stem;
    std::int64_t vx=0,vy=0;
    int timer=0,deflection=0;
    Phase phase;
    bool falls;
    explicit Motion(Point p,bool falls_):origin(p),draw(p),stem(p),
        phase(falls_?Phase::waiting:Phase::fixed),falls(falls_) {}
    // Common Platform collision registration starts the timer once
    // when an eligible, previously absent rider lands. The exceptional
    // player state in the original uses one tick instead of thirty.
    void landed(bool eligible,bool already_riding,bool fast) {
        if(phase==Phase::waiting&&eligible&&!already_riding&&timer==0)
            timer=fast?1:30;
    }

    // Invoke at the start of the common update, with previous contact.
    void update_deflection(bool previous_contact) {
        if(previous_contact){if(deflection<64)deflection+=4;}
        else if(deflection>0)deflection-=4;
    }

    // Original platform state callbacks use an engine trig lookup result
    // scaled by 1024. Engine supplies that value, contact mask and bounds.
    MotionEvents tick(int trig_sample,std::uint8_t riders,bool in_range,
                      bool nonzero_angle=false) {
        MotionEvents e;
        if(phase==Phase::waiting||phase==Phase::fixed) {
            if(phase==Phase::waiting&&timer>0) {
                --timer;
                if(timer==0||nonzero_angle) {
                    phase=Phase::fall_delay;timer=30;e.begin_delay=true;
                }
            }
            draw={origin.x,origin.y+std::int64_t(trig_sample)*1024};vx=0;
        } else if(phase==Phase::fall_delay) {
            if(--timer<=0) {
                timer=0;phase=Phase::falling;e.begin_fall=true;
                e.release_mask=riders;e.release_vy=vy-unit;
            }
            draw.y+=vy;vy+=0x3800;vx=0;
        } else {
            draw.y+=vy;vy+=0x3800;vx=0;
            if(!in_range) {
                if(nonzero_angle)e.destroy_requested=true;
                else {
                    draw=origin;vy=0;e.reset_requested=true;
                    // Original selects a separate inactive/reset state;
                    // the caller must handle that state, not restart here.
                }
            }
        }
        return e;
    }

    // PlatShroom's Update runs this before the shared Platform update.
    // The stem follows only positive velocity when entity and draw y differ.
    void update_stem(Point entity) {
        if(draw.y==entity.y)stem=draw;
        else if(vy>0){stem.x+=vx;stem.y+=vy;}
    }
};
}
