#pragma once
#include <cstdint>

namespace mhz_jetmobile {
constexpr int unit=65536;
struct Point { int x=0,y=0; };
enum class State { wait_begin,begin,left,right,retreat };
struct Hover {
    int step=0x1000,velocity=-0xc000,limit=0xc000;
    bool positive=false;
    std::uint8_t turns=0;
    int tick() {
        const bool old=positive;
        if(positive) {
            velocity+=step;
            if(velocity>=limit){positive=false;velocity-=step;}
        } else {
            velocity-=step;
            if(velocity<=-limit){positive=true;velocity+=step;}
        }
        if(old!=positive)++turns;
        return velocity;
    }
};
struct Screen { int x=0,width=320,extra=0; };
struct Events {
    bool check_damage=false,player_callbacks=false,stop_sound=false;
    bool reset_motion=false;
};
struct Flight {
    Point origin{},offset{},position{},velocity{};
    Hover hover{};
    State state=State::wait_begin;
    int subtype=3,timer=0,field_f4=0;
    int range_x=0,range_y=0;
    int propeller_field=0;
    static int pixel_floor(int v) {
        return static_cast<int>(v>=0?v/unit:(static_cast<std::int64_t>(v)-unit+1)/unit);
    }
    void stop_x(int new_velocity) {velocity.x=new_velocity;}
    // States write the signed integer high word; low fractional word stays.
    Events tick(Screen s,bool global_nonpositive,bool mode4,bool in_range=true,
                bool field5e=false) {
        Events e;
        velocity.y=hover.tick();
        if(state==State::retreat) {
            e.stop_sound=!field5e;
            if(!in_range) {
                position={origin.x+offset.x,origin.y+offset.y};
                velocity={};timer=0;field_f4=0;hover=Hover{};propeller_field=0;
                state=State::wait_begin;e.player_callbacks=e.reset_motion=true;
            }
            return e;
        }
        e.check_damage=true;
        const int right=s.x+s.width;
        const int bonus=global_nonpositive&&mode4?1:0;
        switch(state) {
        case State::wait_begin:
            if(pixel_floor(position.x)>s.x+s.width/2+s.extra) {
                stop_x(2*unit);state=State::begin;
            }
            break;
        case State::begin:
            position.x-=2*unit;
            if(pixel_floor(position.x)<=right+64) {
                stop_x(unit);state=State::left;
            }
            break;
        case State::left:
            position.x+=(subtype-1+bonus)*unit;
            if(pixel_floor(position.x)<=right-32) {
                stop_x(2*unit);state=State::right;
            }
            break;
        case State::right:
            position.x+=(subtype+bonus)*unit;
            if(pixel_floor(position.x)>=right+64) {
                stop_x(unit);state=State::left;
            }
            break;
        case State::retreat:break;
        }
        return e;
    }
};
enum class Departure { waiting,rise,hold,retreat };
struct DepartureEvents { bool play_sound=false,linked_callback=false,visible=false; };
struct DepartureMotion {
    Departure state=Departure::waiting;
    Point position{},velocity{};
    Hover hover{};
    int timer=0,range_x=0,range_y=0,field_4c=0,propeller_field=0;
    DepartureEvents tick(bool global_trigger) {
        DepartureEvents e;
        switch(state) {
        case Departure::waiting:
            if(global_trigger&&timer==0)timer=63;
            if(timer>0) {
                --timer;field_4c=1;e.visible=true;
                if(timer==0){timer=38;state=Departure::rise;e.play_sound=e.linked_callback=true;}
            }
            break;
        case Departure::rise:
            position.y-=2*unit;
            if(timer>0&&--timer==0) {
                timer=64;hover=Hover{};propeller_field=0;state=Departure::hold;
            }
            break;
        case Departure::hold:
            velocity.y=hover.tick();
            if(timer>0&&--timer==0) {
                velocity.x=4*unit;range_x/=8;range_y/=8;
                state=Departure::retreat;e.play_sound=true;
            }
            break;
        case Departure::retreat:break;
        }
        return e;
    }
};
} // namespace mhz_jetmobile
