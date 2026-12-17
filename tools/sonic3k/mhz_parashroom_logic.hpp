#pragma once
#include <algorithm>
#include <cstdint>
#include <stdexcept>

namespace mhz_parashroom {
constexpr std::int64_t unit=65536;
struct Point {std::int64_t x=0,y=0;};
struct Box {int left,top,right,bottom;};
constexpr Box solid{-32,-24,32,0},handle{-8,19,8,27};
constexpr int capture_animation=57,release_animation=15;
enum class Phase { idle,flyaway };
struct Player {
    Point position{};
    std::int64_t vx=0,vy=0;
    int angle=0,delay=0;
    bool left=false,shrooming=false;
};
struct Event {
    bool captured=false,release=false,sound=false;
    bool collision_enabled=false,flyaway=false;
};

// Shared horizontal acceleration helper, RVA 0x298a50. The engine
// supplies the signed lookup sample for the current angle.
template<class Lookup>
void steer(std::int64_t& vx,int& angle,bool left,Lookup lookup) {
    constexpr auto max=2*unit;
    if((!left&&vx<max)||(left&&vx>-max)) {
        const auto sample=std::int64_t(lookup(angle))*32;
        vx+=left?sample:-sample;
        angle+=left?-1:1;
        if(!left&&vx>=max){vx=max;--angle;}
        else if(left&&vx<=-max){vx=-max;++angle;}
    }
    vx=std::clamp(vx,-max,max);
}
inline std::int64_t approach_sink(std::int64_t vy) {
    constexpr std::int64_t target=0x8000,step=0x2800;
    return vy>target?std::max(target,vy-step):std::min(target,vy+step);
}
inline bool eligible(unsigned index,std::uint8_t mask,std::int64_t vy,bool air_state) {
    if(index>=4)throw std::invalid_argument("Invalid player index");
    return !(mask&(1u<<index))&&vy>0&&air_state;
}

// Contact geometry in the original handle test: top of the player
// collision box is adjusted by signed integer vertical speed; its
// bottom is exactly eight pixels below the adjusted top.
inline Box capture_box(Box player,std::int64_t vy) {
    auto pixels=vy>=0?vy/unit:-((-vy+unit-1)/unit);
    player.top-=int(pixels);player.bottom=player.top+8;
    return player;
}

struct Core {
    Point position,offset{};
    std::int64_t vx=0,vy=0;
    int angle=0;
    bool left;
    std::uint8_t captured_mask=0;
    Phase phase=Phase::idle;
    explicit Core(Point p,bool start_dir):position(p),left(start_dir) {}

    // Called after the engine confirms the original handle overlap and
    // provides the player's current animation hitbox bottom. Primary
    // player controls the mushroom; secondary players use a separate
    // attachment path and are not simulated by tick_primary().
    Event capture(Player& p,unsigned index,bool air_state,int player_bottom) {
        Event e;
        if(phase!=Phase::idle||!eligible(index,captured_mask,p.vy,air_state))return e;
        p.position={position.x,position.y+(handle.top+std::int64_t(player_bottom<0?-player_bottom:player_bottom))*unit};
        p.vx=p.vy=0;p.left=left;p.shrooming=true;p.delay=32;
        if(index==0) {
            p.vx=(left?-2:2)*unit;p.vy=3*unit;
            vx=vy=0;offset={position.x-p.position.x,position.y-p.position.y};
        }
        captured_mask|=static_cast<std::uint8_t>(1u<<index);
        e.captured=e.sound=true;return e;
    }

    // Primary PlayerState_Shrooming, movement fragment only.
    // The engine must apply the original side probes and external lift
    // interaction, and advance the actual Player position after this call.
    template<class Lookup,class Lift,class Side>
    Event tick_primary(Player& p,bool press_right,bool press_left,
                       bool jump_pressed,bool down,Lookup lookup,Lift lift,Side side) {
        if(!p.shrooming||!(captured_mask&1)||phase!=Phase::idle)
            throw std::logic_error("No primary ParaShroom rider");
        Event e;
        if(p.delay>0&&--p.delay==0)e.collision_enabled=true;
        p.vy=approach_sink(p.vy);
        if(press_right)left=false;else if(press_left)left=true;
        steer(p.vx,p.angle,left,lookup);
        lift(*this);
        position={p.position.x+offset.x+p.vx,p.position.y+offset.y+p.vy};
        vx=p.vx;vy=p.vy;angle=p.angle;p.left=p.vx<0;
        side(*this,p);
        if(jump_pressed) {
            if(!down)p.vy=-0x38000;
            p.shrooming=false;phase=Phase::flyaway;
            e.release=e.sound=e.flyaway=true;
        }
        return e;
    }

    template<class Lookup,class Lift>
    void tick_flyaway(Lookup lookup,Lift lift) {
        if(phase!=Phase::flyaway)throw std::logic_error("ParaShroom is not released");
        steer(vx,angle,left,lookup);
        lift(*this);
        position.x+=vx;position.y+=vy;
    }
};
}
