#pragma once
#include "lbz_beam_logic.hpp"

namespace lbz_beam {
// Coordinates here remain 16.16. Collision eligibility and the player's
// own hitbox are delegated to the engine, just as the original calls a
// shared Player collision helper with the following local rectangle.
struct Box { int left,top,right,bottom; };

struct Laser {
    std::int64_t x,y;
    bool right_facing;
    int frame=0;
    explicit Laser(const Core& parent,int emitter=0)
        :x(parent.x),y(parent.y+std::int64_t(emitter)*40*unit),right_facing(parent.right_facing) {
        if(emitter<0||emitter>1)throw std::invalid_argument("Invalid laser emitter");
    }

    // Caller gives the result of processing the original Laser animation
    // (six 1-duration frames, speed 1, loop 5). A final-frame update does
    // not process the animator; it moves independently and emits a sparkle.
    bool tick(const Core& parent,int processed_frame) {
        if(frame==5) {
            x+=(right_facing?8:-8)*unit;
            return true;
        }
        if(processed_frame<0||processed_frame>5)
            throw std::invalid_argument("Invalid processed laser frame");
        frame=processed_frame;
        if(!parent.cooldown)y+=parent.vy;
        right_facing=parent.right_facing;
        // The original replaces the integer high word, retaining the
        // laser's own fractional coordinate.
        x=std::int64_t(parent.laser_x())*unit+(x-std::int64_t(Core::pixel(x))*unit);
        return false;
    }

    Box local_hitbox() const {
        return {-Core::laser_length(frame),-5,0,5};
    }
    Box oriented_hitbox() const {
        auto b=local_hitbox();
        return right_facing?Box{-b.right,b.top,-b.left,b.bottom}:b;
    }
    // A convenience adapter for world-space player bounds. The caller
    // must perform engine-specific immunity, plane and hit arbitration.
    bool overlaps(Box player) const {
        auto b=oriented_hitbox();
        const int px=Core::pixel(x),py=Core::pixel(y);
        return player.left<px+b.right&&player.right>px+b.left&&
            player.top<py+b.bottom&&player.bottom>py+b.top;
    }
};

// First seven entries of the shared Debris velocity table at static
// object offset 0x238 (RVA 0x1c5aae onwards); signed 16.16.
constexpr std::array<std::array<int,2>,7> part_velocity{{
    {{-unit,-unit}},{{unit,-unit}},{{-2*unit,-2*unit}},
    {{2*unit,-2*unit}},{{-3*unit,-2*unit}},{{3*unit,-2*unit}},{{-2*unit,-2*unit}}
}};

struct Debris {
    Part part;
    std::int64_t x,y,vx,vy;
    bool right_facing,visible=true;
    Debris(Part p,const Core& parent,std::int64_t anchor_x,std::int64_t anchor_y,int dynamic_frame=0)
        :part(p),x(anchor_x),y(anchor_y),vx(0),vy(0),right_facing(parent.right_facing) {
        if(p.velocity_index<0||p.velocity_index>=int(part_velocity.size()))
            throw std::invalid_argument("Invalid debris velocity index");
        if(part.frame<0)part.frame=dynamic_frame;
        if(part.frame<0)throw std::invalid_argument("Invalid debris animation frame");
        auto v=part_velocity[p.velocity_index];
        vx=right_facing?-v[0]:v[0];vy=v[1];
    }
    void tick() {
        visible=!visible;
        x+=vx;y+=vy;vy+=collapse_gravity;
    }
};
}
