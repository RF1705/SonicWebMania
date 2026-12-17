#pragma once
#include <cstdint>
namespace fbz_magnetic_objects {
constexpr int unit=65536,acceleration=0x3800;
struct Point { int x=0,y=0; };
enum class State { wait,fall,magnetized };
struct MotionEvents { bool ceiling_test=false,floor_test=false,sound=false; };
inline int floor_pixel(int v) {
    return static_cast<int>(v>=0?v/unit:(static_cast<std::int64_t>(v)-unit+1)/unit);
}
struct Platform {
    int origin_y=0,motion_y=0,display_y=0,vy=0,length=224*unit,active=4;
    State state=State::wait;
    explicit Platform(int y,int length_pixels):origin_y(y),motion_y(y),display_y(y),
        length(length_pixels<=0||length_pixels>224?224*unit:length_pixels*unit){}
    void magnet_overlap(bool overlap) {
        if(overlap){state=State::magnetized;active=2;}
    }
    // Ceiling query sees temporary entity position. In State_Fall the
    // motion coordinate is separate from the display position.
    template<class Ceiling>
    MotionEvents step(Ceiling ceiling) {
        MotionEvents e;
        if(state==State::wait)return e;
        motion_y+=vy;
        if(state==State::magnetized) {
            const int old=display_y;
            display_y=motion_y;vy-=acceleration;e.ceiling_test=true;
            if(ceiling(display_y,-4*unit))vy=0;
            if(motion_y<=origin_y-length) {
                motion_y=origin_y-length;e.sound=vy<-2*unit;vy=0;
            }
            display_y=old;state=State::fall;
        } else {
            vy+=acceleration;
            if(vy<=0){e.ceiling_test=true;if(ceiling(display_y,-4*unit))vy=0;}
            if(motion_y<origin_y-length){motion_y=origin_y-length;vy=0;}
            if(motion_y>=origin_y){motion_y=origin_y;vy=0;state=State::wait;active=4;}
        }
        return e;
    }
    int chain_bottom() const {
        return floor_pixel(origin_y-motion_y);
    }
};
struct Ball {
    Point position{};
    int vy=0,active=4;
    bool magnetized=false;
    void magnet_overlap(bool overlap) {
        if(overlap){magnetized=true;active=2;}
    }
    // Ordinary branch combines floor and platform collision results with
    // bitwise OR. Only a result equal to one stops the ball.
    template<class Ceiling,class Floor,class Platforms>
    MotionEvents step(Ceiling ceiling,Floor floor,Platforms platforms) {
        MotionEvents e;
        position.y+=vy;
        if(magnetized) {
            vy-=acceleration;e.ceiling_test=true;
            if(ceiling(position,-12*unit)==1)vy=0;
            magnetized=false;
        } else {
            vy+=acceleration;
            if(vy<=0){e.ceiling_test=true;if(ceiling(position,-12*unit)==1)vy=0;}
            e.floor_test=true;
            int result=floor(position,12*unit);
            result|=platforms(position);
            if(result==1){vy=0;active=4;}
        }
        return e;
    }
    bool hurt_player(bool overlap,int ground,bool protected_contact) const {
        return overlap&&((ground==1&&vy>0)||!protected_contact);
    }
};
} // namespace fbz_magnetic_objects
