#pragma once
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdlib>
#include <stdexcept>
#include <vector>

namespace mhz_gymbar {
constexpr std::int64_t unit=65536;
struct Point {std::int64_t x=0,y=0;};
struct Box {int left,top,right,bottom;};
enum class Phase { free,hang,swing_horizontal,swing_vertical };
struct Part {Point position;int frame;};
struct Bar {
    Point origin;
    int type,size,animation,draw_group;
    bool no_swing;
    Bar(Point p,int t,int n,int a,bool no,int group)
        :origin(p),type(t),size(n),animation(a),draw_group(group),no_swing(no) {
        if(t<0||t>1||n<3||n>255||a<0||a>3)
            throw std::invalid_argument("Unsupported GymBar configuration");
    }
    Box trigger() const {
        return type==0?Box{-4*size,0,4*(size-2),8}:Box{0,8-4*size,0,4*size-16};
    }
    std::int64_t left() const {return origin.x+(-4*size+5)*unit;}
    std::int64_t right() const {return origin.x+(4*size-12)*unit;}
    std::vector<Part> parts() const {
        std::vector<Part> out;
        // One start, size-1 middle segments, one end.
        for(int i=0;i<size;++i) {
            auto offset=(-4*size+8*i)*unit;
            out.push_back({{origin.x+(type?0:offset),origin.y+(type?offset:0)},i==0?0:1});
        }
        auto offset=4*size*unit;
        out.push_back({{origin.x+(type?0:offset),origin.y+(type?offset:0)},2});
        return out;
    }
};
struct Player {
    Point position{};
    std::int64_t vx=0,vy=0,ground_speed=0,vertical_offset=0;
    int direction=0,draw_group=0,animation=0;
    bool excluded=false,special=false,field_2ac=false,grounded=false;
};
struct Event {
    bool attached=false,sound=false,released=false,move=false;
    int animation=-1,speed=0;
    Point displacement{};
};
struct Rider {
    Phase phase=Phase::free;
    int cooldown=0,previous_frame=0,cycles=0,saved_group=0;
    std::int64_t saved_speed=0;

    // 0x28d9e0: overlap and the vertical preliminary collision are
    // resolved by the original engine. A cooldown decreases only on
    // an eligible update with no overlap, not during sustained overlap.
    Event contact(const Bar& b,Player& p,bool overlap,
                  bool vertical_precheck_passed,int first_frame) {
        if(p.excluded||phase!=Phase::free)return {};
        if(b.type==1&&!vertical_precheck_passed)return {};
        if(!overlap){if(cooldown>0)--cooldown;return {};}
        if(cooldown)return {};
        Event e;
        if(b.type==0) {
            p.position.x=std::clamp(p.position.x,b.left(),b.right());
            p.position.y=b.origin.y;
            if(std::abs(p.vy)>=4*unit&&!b.no_swing) {
                phase=Phase::swing_horizontal;
                saved_speed=p.vy;e.speed=int(std::abs(p.vy)/4096)+256;
                p.grounded=false;
            } else {
                if(p.field_2ac)return {};
                phase=Phase::hang;e.speed=0;
            }
            e.animation=37;
        } else {
            if(std::abs(p.vx)<4*unit)return {};
            phase=Phase::swing_vertical;saved_speed=p.vx;
            p.position.x=b.origin.x;p.direction=p.vx>0?0:1;
            if(p.special)p.position.y-=p.vertical_offset;
            e.animation=38;e.speed=int(std::abs(p.vx)/4096)+224;
        }
        saved_group=p.draw_group;previous_frame=first_frame;cycles=0;cooldown=16;
        p.vx=p.vy=p.ground_speed=0;p.grounded=false;
        e.attached=e.sound=true;p.animation=e.animation;
        return e;
    }
    static int swing_group(int frame_id,int saved,int bar) {
        switch(frame_id){case 48:return (bar-1)&255;case 49:return (bar+1)&255;case 50:return bar;default:return saved;}
    }
    Event jump(Player& p) {
        if(phase==Phase::free)return {};
        if(!p.field_2ac)p.vy=-5*unit;
        phase=Phase::free;cycles=0;saved_speed=0;p.draw_group=saved_group;p.animation=15;
        Event e;e.released=e.sound=true;e.animation=15;return e;
    }
    // Animation is advanced by the Player engine. This callback uses
    // the current index and length, not an invented number of frames.
    // Movement requests must be resolved by the engine before release.
    template<class Move>
    Event tick(const Bar& b,Player& p,int frame,int frame_count,int frame_id,
               bool left_input,bool right_input,bool jump_input,Move move) {
        if(phase==Phase::free)return {};
        if(frame_count<=0||frame<0||frame>=frame_count)
            throw std::invalid_argument("Invalid GymBar animator");
        Event e;
        const auto old=phase;
        p.draw_group=phase==Phase::hang?(b.draw_group-1)&255:
            swing_group(frame_id,saved_group,b.draw_group);
        if(phase!=Phase::swing_vertical) {
            if(left_input) {
                if(p.position.x>b.left()){e.move=true;e.displacement.x=-unit;}
                p.direction=1;
            } else if(right_input) {
                if(p.position.x<b.right()){e.move=true;e.displacement.x=unit;}
                p.direction=0;
            }
            if(e.move)move(p,e.displacement);
            if(phase==Phase::hang){e.animation=left_input||right_input?46:45;p.animation=e.animation;}
        }
        // Explicitly terminate on jump: the original then continues
        // evaluating animator fields; that simultaneous-frame edge
        // case is not reconstructed by this fragment.
        if(jump_input)return jump(p);
        if(old==Phase::hang)return e;
        const int boundary=old==Phase::swing_horizontal&&saved_speed<=0?frame_count/6:frame_count-1;
        if(frame==boundary&&previous_frame!=boundary)++cycles;
        previous_frame=frame;
        const int required=old==Phase::swing_horizontal&&saved_speed<=0?2:1;
        if(cycles<required)return e;
        auto magnitude=std::abs(saved_speed);
        // x86 SAR uses the low five bits of the shift count.
        const int shift=int(magnitude/(4*unit)+(old==Phase::swing_horizontal?magnitude/(16*unit):0))&31;
        const auto divisor=std::int64_t(1)<<shift;
        const auto delta=saved_speed>=0?saved_speed/divisor:-((-saved_speed+divisor-1)/divisor);
        const auto boosted=saved_speed+delta;
        if(old==Phase::swing_horizontal) {
            p.vy=boosted;e.animation=saved_speed>0?5:17;
        } else {
            p.vx=boosted;p.ground_speed=boosted+boosted/4;
            e.move=true;e.displacement={0,6*unit};move(p,e.displacement);
            p.direction=boosted<0?1:0;e.animation=5;
        }
        phase=Phase::free;saved_speed=0;cycles=0;
        p.draw_group=saved_group;p.animation=e.animation;e.released=true;
        return e;
    }
};
}
