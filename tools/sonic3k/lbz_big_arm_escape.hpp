#pragma once
#include "lbz_big_arm_ending.hpp"
#include <algorithm>
#include <vector>

namespace lbz_big_arm {
// Independent ending entities. All positions, velocities, and changes
// are signed 16.16 unless a field is explicitly an animation/scale value.
struct EggEffect {
    Point position{};
    int animation=0,frame=0,draw_group=2;
    std::int64_t vy=0;
    int field_10c=0;
};
struct FallingEvents {
    bool effects=false;
    std::array<EggEffect,2> pair{};
};

struct FallingDeathEgg {
    Point position{};
    int timer=0;
    static constexpr int animation=0;
    explicit FallingDeathEgg(Point p):position(p) {}
    static FallingDeathEgg spawn(Camera c) {
        Core::validate(c);
        return FallingDeathEgg({(std::int64_t(c.left)+c.width+96)*unit,
                                (std::int64_t(c.top)-48)*unit});
    }
    // Random callback follows RSDK Rand(min, max), exclusive upper bound.
    template<class Rand>
    FallingEvents tick(Rand random) {
        position.y+=0x1c00;
        FallingEvents e;
        if(++timer%16!=0)return e;
        const int ry=random(-12,13),rx=random(-12,13);
        if(ry<-12||ry>=13||rx<-12||rx>=13)
            throw std::invalid_argument("Invalid Death Egg effect random value");
        const Point p{position.x+std::int64_t(rx)*unit,position.y+std::int64_t(ry)*unit};
        e.effects=true;
        e.pair={{{p,3,0,2,0,0},{p,4,0,2,-0x4000,128}}};
        return e;
    }
};

struct EscapeEvents {
    bool active=false,play_flyaway=false,pose_players=false;
    bool positive_vx=false,process_animation=false,update_player_frames=false;
};
struct FleeingEggman {
    Point position{},base{};
    std::int64_t vx=-8*unit,vy=-0x4a000;
    int delay=32,age=0,scale_x=0x300,scale_y=0x300;
    int animation=5;
    bool visible=false;
    explicit FleeingEggman(Point p,bool knuckles):position(p),base(p),animation(knuckles?6:5) {}
    static FleeingEggman spawn(Camera c,bool knuckles) {
        Core::validate(c);
        return FleeingEggman({(std::int64_t(c.left)+c.width+20)*unit,
                              (std::int64_t(c.top)+288)*unit},knuckles);
    }

    // Player pose selection at 0x24fa30. The alternate flag represents
    // the original player's nonzero field at 0x36c, not character identity.
    int player_frame(bool alternate) const {
        return alternate?std::clamp((age-15)/20,0,19):
            11-std::clamp((age-15)/10,0,9);
    }

    EscapeEvents tick(const std::vector<std::int64_t>& death_egg_y) {
        EscapeEvents e;
        if(delay>0) {
            if(--delay!=0)return e;
            e.play_flyaway=e.pose_players=true;
            // Base coordinate initialization is owned by spawn/adapter.
        }
        visible=true;e.active=true;
        if(vx<0x8000)vx+=0x2800;
        if(vy<0x4000)vy+=0xc00;
        e.positive_vx=vx>0;
        ++age;
        base.x+=vx;base.y+=vy;
        const int offset=100/(age+4);
        position={base.x-offset,base.y-offset};
        if(scale_x>0x1c0){scale_x-=3;scale_y-=3;}
        if(scale_x>0){--scale_x;--scale_y;}
        // Original uses the rendered position for the upper test and
        // adjusts the cached base, after computing the current pose.
        if(scale_x<0x100) {
            for(const auto target:death_egg_y) {
                if(position.y>target+4*unit)base.y=std::max(base.y-0x4000,target);
                else if(base.y<target)base.y=std::min(base.y+0x4000,target);
            }
        }
        e.process_animation=e.update_player_frames=true;
        return e;
    }
};
}
