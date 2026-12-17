#pragma once
#include <cstdint>
#include <stdexcept>

namespace mhz_flingramp {
constexpr std::int64_t unit=65536, minimum_speed=4*unit;
constexpr int launch_animation=28;
enum class Direction { omni=0,right=1,left=2 };
struct Box {int left,top,right,bottom;};
constexpr Box trigger{-16,-16,16,16};

struct Player {
    std::int64_t x=0,y=0,vx=0,vy=0,vertical_offset=0;
    int direction=0,field_30=0;
    bool grounded=false,special_state=false;
};
struct Event {bool launched=false;int animation=0;};
struct Core {
    Direction direction;
    // The PE obtains this branch flag from the engine call with
    // "3K_SPZ1". It is false for Mushroom Hill; do not infer it from
    // player identity or animation.
    bool special_stage;
    explicit Core(Direction d,bool special=false):direction(d),special_stage(special) {
        if(d!=Direction::omni&&d!=Direction::right&&d!=Direction::left)
            throw std::invalid_argument("Invalid FlingRamp direction");
    }

    bool eligible(const Player& p) const {
        if(!p.grounded)return false;
        switch(direction) {
        case Direction::omni:
            return ((p.direction==0||special_stage)&&p.vx>=minimum_speed)||
                   (p.direction==1&&p.vx<=-minimum_speed);
        case Direction::right:
            return (p.direction==0||special_stage)&&p.vx>=minimum_speed;
        case Direction::left:
            return (p.direction==1||special_stage)&&p.vx<=-minimum_speed;
        }
        return false;
    }

    // Collision callback is the original player/object overlap helper
    // at 0x1dff50. Only return value exactly one triggers the launch.
    template<class Overlap>
    Event tick(Player& p,Overlap overlap) const {
        if(!eligible(p)||overlap(p,trigger)!=1)return {};
        bool right=p.direction==0;
        if(special_stage) {
            if(direction==Direction::right)right=true;
            else if(direction==Direction::left)right=false;
            if(p.special_state)p.y-=p.vertical_offset;
        }
        p.vx+=right?minimum_speed:-minimum_speed;
        p.vy=-7*unit;
        p.grounded=false;p.field_30=0;
        return {true,launch_animation};
    }
};
}
