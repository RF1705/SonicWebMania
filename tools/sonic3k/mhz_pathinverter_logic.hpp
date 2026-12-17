#pragma once
#include <array>
#include <algorithm>
#include <cstdint>
#include <stdexcept>

namespace mhz_pathinverter {
constexpr std::int64_t unit=65536;
constexpr int half_width=56,half_height=16;
struct Point {std::int64_t x=0,y=0;};
struct Player {
    Point position{};
    std::int64_t ground_speed=0,vx=0,vy=0;
    int collision_mode=0,angle=0,direction=0;
    bool grounded=false,rolling_state=false,path_state=false;
};
enum class Action { none,enter,follow,forget,exit };
struct Event {
    Action action=Action::none;
    bool select_animation=false,restore_rolling=false,restore_ground=false;
    int direction=0,animation_frame=0,animation=28,rotation=0;
};
struct Rider {
    bool active=false;
    std::int64_t amplitude=0,saved_speed=0;
};
inline std::int64_t pixel(std::int64_t n) {
    return n>=0?n/unit:-((-n+unit-1)/unit);
}
inline std::int64_t floor256(std::int64_t n) {
    return n>=0?n/256:-((-n+255)/256);
}

struct Core {
    Point origin;
    int directions;
    std::array<Rider,4> riders{};
    Core(Point p,int dir):origin(p),directions(dir) {
        if(dir<0||dir>3)throw std::invalid_argument("Invalid PathInverter direction mask");
    }

    // Only the observed horizontal animation (aniID=0) is supported.
    // 0x29a0d2: leaving the trigger restores the saved ground speed
    // with reversed sign, flips the collision orientation, and requests
    // the original rolling/ground callback. The adapter runs that callback
    // and applies the post-callback direction and field 0x48 update.
    Event gate(Player& p,unsigned index,bool animation15) {
        auto& r=riders.at(index);
        Event e;
        if(p.collision_mode==1||p.collision_mode==3)return e;
        const auto dx=p.position.x-origin.x,dy=p.position.y-origin.y;
        if(dx<=-half_width*unit||dx>=half_width*unit||
           dy<=-(half_height+32)*unit||dy>=(half_height+32)*unit) {
            if(!r.active)return e;
            p.ground_speed=-r.saved_speed;p.vx=-p.vx;
            p.collision_mode=(p.collision_mode+2)&3;p.angle=(p.angle+128)&255;
            p.path_state=false;r={};
            e.action=Action::exit;e.restore_rolling=animation15;e.restore_ground=!animation15;
            return e;
        }
        if(p.path_state){e.action=r.active?Action::follow:Action::enter;return e;}
        if(!p.grounded|| (p.ground_speed>-2*unit&&p.ground_speed<2*unit)) {
            if(r.active)e.action=Action::follow;
            return e;
        }
        const bool right=p.vx>0;
        if(right?dx>=-8*unit:dx<=8*unit) {
            r={};e.action=Action::forget;return e;
        }
        if(!dy)return e;
        const bool below=dy>0;
        const int bit=right?(below?2:1):(below?1:2);
        if(!(directions&bit))return e;
        p.direction=p.rolling_state?(right?0:1):(right?(below?0:2):(below?1:3));
        e.direction=p.direction;e.action=r.active?Action::follow:Action::enter;
        return e;
    }

    // 0x299820: caller supplies the original 256-angle lookup samples
    // at the two engine API slots (0x160 and 0x158) and current hitbox
    // bottom, as well as actual selected animation frame count.
    // The path lookup at 0x138 is a distinct engine function.
    template<class LookupX,class LookupY,class Curve>
    Event follow(Player& p,unsigned index,int bottom,int frame_count,
                 bool preserve_animation,bool entry_animation,
                 LookupX lookup_x,LookupY lookup_y,Curve curve) {
        auto& r=riders.at(index);
        if(frame_count<=0||frame_count>65535)
            throw std::invalid_argument("Invalid PathInverter animation length");
        Event e;
        if(!r.active) {
            const bool opposite=(p.position.y>origin.y)!=(p.position.x>origin.x);
            r.amplitude=std::int64_t(half_height+bottom)*128*(opposite?-1:1);
            r.saved_speed=p.ground_speed;
            const auto max=(p.rolling_state?12:8)*unit;
            p.vx=std::clamp(floor256(p.ground_speed*lookup_x(p.angle)),-max,max);
            p.vy=floor256(p.ground_speed*lookup_y(p.angle));
            r.active=true;p.path_state=true;e.action=Action::enter;
        } else e.action=Action::follow;
        const auto relative=pixel(origin.x-p.position.x)+half_width;
        const auto phase=relative*256/(2*half_width);
        p.position.y=origin.y+r.amplitude*curve(int(phase));
        p.grounded=true;
        if(!preserve_animation) {
            auto frame=relative*(frame_count/2)/(2*half_width);
            if(p.collision_mode==(r.amplitude>=0?2:0))frame=frame_count/2-frame;
            if(frame<0)frame+=frame_count;
            else frame%=frame_count;
            if(entry_animation)frame=frame_count/2;
            e.select_animation=true;e.animation_frame=int(frame);e.rotation=0;
        }
        return e;
    }
    void reset(){riders={};}
};
}
