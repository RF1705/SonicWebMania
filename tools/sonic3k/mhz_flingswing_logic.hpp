#pragma once
#include <array>
#include <cstdint>
#include <cstdlib>
#include <stdexcept>

namespace mhz_flingswing {
constexpr std::int64_t unit=65536;
struct Point {std::int64_t x=0,y=0;};
struct Box {int left,top,right,bottom;};
constexpr Box handle_box{-8,0,8,8};
enum class Phase {rotating,damping,rest};
struct Player {
    Point position{};
    std::int64_t vx=0,vy=0,ground_speed=0;
    int direction=0,collision_field=0,draw_group=0,rotation=0;
    bool swinging=false,grounded=false;
};
struct Rider {bool attached=false;int cooldown=0,radius=0,collision=0,group=0;};
struct Tick {bool sound=false,begin_damping=false,settled=false;int frame=0;};
struct Contact {bool attached=false,detached=false,sound=false;int animation=-1;};
struct Jump {bool released=false,sound=false;int animation=-1;};
inline std::int64_t pixel(std::int64_t v) {
    return v>=0?v/unit:-((-v+unit-1)/unit);
}
inline int wrap(int a){return int(static_cast<unsigned>(a)&255);}
struct Core {
    Point origin,handle;
    bool from_right;
    Phase phase=Phase::rotating;
    int angle=128,angular_speed=0,damp_angle=0,divisor=0;
    std::array<Rider,4> riders{};
    Core(Point p,bool right):origin(p),handle(p),from_right(right){}
    bool occupied() const {
        for(const auto& r:riders)if(r.attached)return true;
        return false;
    }
    bool fast_entry(std::int64_t vx) const {
        return from_right?pixel(vx)<=-4:pixel(vx)>=4;
    }
    Box capture_box(Box p,std::int64_t vx) const {
        p.bottom=p.top+8;
        if(fast_entry(vx))p.top-=16;
        return p;
    }
    // Runtime overlap and new animation hitbox are engine inputs.
    Contact capture(Player& p,unsigned slot,bool overlap,int bottom) {
        auto& r=riders.at(slot);
        if(r.attached)return {};
        if(r.cooldown>0){--r.cooldown;return {};}
        if(!overlap)return {};
        if(slot==0&&fast_entry(p.vx)) {
            angular_speed=from_right?-8:8;divisor=0;phase=Phase::rotating;
        }
        p.direction=from_right?1:0;
        p.vx=p.vy=p.ground_speed=0;p.grounded=false;
        p.position={handle.x,(pixel(handle.y)+handle_box.top+std::abs(bottom))*unit};
        r.radius=int(pixel(p.position.y)-pixel(handle.y));
        r.collision=p.collision_field;r.group=p.draw_group;
        p.collision_field=0;p.swinging=true;r.attached=true;
        return {true,false,true,62};
    }
    // 0x28b9df: original cleanup is deferred until the next object
    // update observes a different player state.
    Contact detach_if_needed(Player& p,unsigned slot) {
        auto& r=riders.at(slot);
        if(!r.attached||p.swinging)return {};
        p.collision_field=r.collision;p.draw_group=r.group;p.rotation=0;
        r={};r.cooldown=40;
        return {false,true,false,-1};
    }
    // Engine lookup at 0x160 / 0x158 (256 angle domain).
    template<class X,class Y>
    Tick tick(X x,Y y,int frame_count=32) {
        if(frame_count<=0||frame_count>256)throw std::invalid_argument("Invalid rope animation");
        Tick e;
        int previous=wrap(angle);
        if(phase==Phase::rotating)angle=wrap(angle+angular_speed);
        int current=wrap(angle);
        if(occupied())e.sound=from_right?(previous>96&&current<=96):
                                             (previous<=160&&current>160);
        if(phase==Phase::rotating&&!occupied()&&
           (from_right?(previous>192&&current<=192):(previous<=64&&current>64))) {
            if(std::abs(angular_speed)>=5)angular_speed=from_right?-5:5;
            damp_angle=wrap(current+angular_speed);
            divisor=3;phase=Phase::damping;e.begin_damping=true;
        }
        if(phase==Phase::damping&&divisor!=0) {
            previous=wrap(angle);
            angle=128-y(damp_angle)/(divisor+1);
            damp_angle=wrap(damp_angle+angular_speed);
            current=wrap(angle);
            if((previous<128)!=(current<128)) {
                divisor+=2;
                if(divisor>=16){angle=128;angular_speed=divisor=0;phase=Phase::rest;e.settled=true;}
            }
        }
        // The PE keeps the sampled angle in a local even when settling.
        int frame=current/(256/frame_count)-frame_count/2;
        if(frame<0)frame+=frame_count;
        if(from_right){frame=frame_count-frame;if(frame>=frame_count)frame=0;}
        e.frame=frame;
        handle={origin.x-std::int64_t(x(current-64))*4096,
                origin.y+std::int64_t(y(current-64))*4096};
        return e;
    }
    template<class X,class Y>
    void pin(Player& p,unsigned slot,X x,Y y) const {
        const auto& r=riders.at(slot);
        if(!r.attached||!p.swinging)return;
        const int a=wrap(angle);
        p.rotation=2*(128-a);
        p.position={handle.x-std::int64_t(x(a-64))*r.radius*256,
                    handle.y+std::int64_t(y(a-64))*r.radius*256};
    }
    // PlayerState_Swingin: engine supplies actual jump authorization,
    // lookup values at 0x110/0x108, and the original no-upward-jump flag.
    template<class X,class Y>
    Jump jump(Player& p,unsigned slot,bool requested,bool allowed,bool no_up,X x,Y y) {
        const auto& r=riders.at(slot);
        if(!r.attached||!p.swinging||!requested||!allowed)return {};
        if(phase==Phase::rotating&&angular_speed!=0) {
            const int speed=std::abs(angular_speed),a=wrap(angle)*4;
            p.vx=-std::int64_t(x(a))*speed*64;
            p.vy= std::int64_t(y(a))*speed*96;
            if(from_right){p.vx=-p.vx;p.vy=-p.vy;}
        } else if(!no_up)p.vy=-0x38000;
        p.swinging=false;
        return {true,true,15};
    }
};
}
