#pragma once
#include "mhz_platshroom_logic.hpp"
#include <algorithm>

namespace mhz_fungipult {
using mhz_platshroom::Point;
using mhz_platshroom::unit;
using mhz_platshroom::boxes;
using mhz_platshroom::contact;

// State_Init / State_Platform (0x28ce10, 0x28d1e0).
// The parent spawns two Platform-compatible children, and optionally
// an independent Weight child. Preserve the child update order.
struct Config {
    bool direction;
    int extent,speed;
    bool has_weight;
    int step() const {
        if(extent<=0||extent>32767||speed<=0||extent/speed==0)
            throw std::invalid_argument("Invalid Fungipult travel");
        return extent/speed;
    }
};
struct Platform {
    Point origin,draw;
    bool raised=false,moving=false;
    std::uint8_t riders=0;
    // Values supplied by the common collision adapter before update:
    // four Player landing fields, plus the optional weight sample.
    std::array<int,5> impact{};
    int stored_impact=0;
};
struct Launch {
    std::uint8_t riders=0;
    int vy=0;
};
inline int launch_velocity(int impact) {
    // The PE compares the signed high word against 9.
    return impact<9*unit?-13*unit:-0xe8000;
}
inline int weight_launch_velocity(int impact) {
    return impact<9*unit?-4*unit:-5*unit;
}

struct Pair {
    Config config;
    std::array<Platform,2> platforms;
    Point weight_spawn;
    explicit Pair(Point p,Config cfg):config(cfg),platforms{{
        {p,p,false,false,0,{},0},
        {{p.x+(cfg.direction?-64:64)*unit,p.y},
         {p.x+(cfg.direction?-64:64)*unit,p.y-std::int64_t(cfg.extent)*unit},
         true,false,0,{},0}
    }},weight_spawn{p.x,p.y-20*unit} {config.step();}

    // 0x28d302..0x28d5ec: both endpoints are checked in the same child
    // update. A lower endpoint clears raised/moving. On an upper
    // endpoint, only the previously lowered platform releases riders.
    Launch clamp(Platform& p) {
        Launch e;
        if(p.draw.y>=p.origin.y) {
            p.draw.y=p.origin.y;p.raised=false;p.moving=false;
        } else if(p.draw.y<=p.origin.y-std::int64_t(config.extent)*unit) {
            if(!p.raised) {
                e={p.riders,launch_velocity(p.stored_impact)};
                p.riders=0;
            } else p.stored_impact=0;
            p.draw.y=p.origin.y-std::int64_t(config.extent)*unit;
            p.raised=true;p.moving=false;
        }
        return e;
    }

    // Invoke for each child in the engine's object update order, passing
    // the weight's actual attachment state from State_Weight. Rider bits
    // and saved landing velocities must come from the collision callback.
    std::array<Launch,2> update_child(unsigned index,bool weight_attached) {
        if(index>1)throw std::invalid_argument("Invalid Fungipult child");
        auto& self=platforms[index];auto& other=platforms[1-index];
        if(!self.moving && (self.raised||(index==0&&config.has_weight&&weight_attached))
                &&(self.riders&0x81)) {
            self.moving=other.moving=true;
            for(int sample:self.impact)
                other.stored_impact=std::max(other.stored_impact,sample);
        }
        if(self.moving&&self.raised) {
            const auto dy=std::int64_t(config.step())*unit;
            self.draw.y+=dy;other.draw.y-=dy;
        }
        std::array<Launch,2> e{};
        e[index]=clamp(self);e[1-index]=clamp(other);
        return e;
    }
};

// State_Weight arithmetic at 0x28d653..0x28d68b and 0x28d7e8..0x28d83e.
// The actual predicted platform collision, relative attachment position,
// and collision side effects belong to the engine adapter.
inline int weight_gravity(Config c) {
    return 0x1400+c.step()*256;
}
struct Weight {
    Point position,offset;
    std::int64_t vx=0,vy=0;
    bool attached=false,previous_raised=false;
    explicit Weight(Point p):position(p) {}
    void integrate(Config c) {
        position.x+=vx;position.y+=vy;
        if(!attached)vy+=weight_gravity(c);
    }
    void follow(Point platform_draw) {
        if(attached)position={platform_draw.x+offset.x,platform_draw.y+offset.y};
    }
    bool observe_platform(bool raised,int stored_impact) {
        bool released=raised&&!previous_raised;
        if(released){attached=false;vy=weight_launch_velocity(stored_impact);}
        previous_raised=raised;
        return released;
    }
};
}
