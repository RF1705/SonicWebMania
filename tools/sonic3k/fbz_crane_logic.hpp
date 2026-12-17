#pragma once
#include <cstdint>
namespace fbz_crane {
constexpr int unit=65536,acceleration=0x1000;
struct Point {int x=0,y=0;};
struct Settings {int direction=0;std::uint16_t distance=357;int start_type=0,player_type=0;};
enum class State {init,wait,extend,grab_wait,retract_holding,transport_speed,transport_slow,drop,return_speed,return_slow,hold};
struct Rider {
    Point position{},velocity{};
    int ground_speed=0,ground=0,direction=0,animation=0,rotation=0,field20c=0;
    bool valid=true;
};
struct Events {bool grab_sound=false,chain_sound=false,grab_state=false,air_state=false,reset=false;};
struct Inputs {
    bool trigger=false,secondary_present=false;
    Rider* candidate=nullptr;
    int overlap=0;
    int current_range=1,origin_range=1;
};
struct Crane {
    Settings settings;
    Point origin{},position{};
    int direction=0,active=4,velocity=0,timer=0,delay=0;
    int front_animation=0,back_animation=1;
    bool visible=true,closed=false;
    Rider* rider=nullptr;
    State state=State::init;
    explicit Crane(Point p={},Settings s={}):settings(s),origin(p),position(p),direction(s.direction){}
    int signed_distance() const {return static_cast<int>(settings.distance)*32768;}
    bool at_midpoint(bool returning) const {
        const auto delta=static_cast<std::int64_t>(position.x)-origin.x;
        const auto travel=direction?-delta:delta;
        return returning?travel<=signed_distance():travel>=signed_distance();
    }
    void move_x(int delta) {position.x+=direction?-delta:delta;}
    void sync_rider() {
        if(rider&&rider->valid) {
            rider->rotation=0;
            rider->position={position.x+(direction?2:-2)*unit,position.y+14*unit};
        }
    }
    void grab(const Inputs& in,Events& e) {
        if(settings.player_type==1)visible=in.secondary_present||(in.candidate&&in.candidate->field20c!=0);
        auto* p=in.candidate;
        if(rider||!p||in.overlap!=1)return;
        if(!((settings.player_type==0&&p->field20c!=1)||(settings.player_type==1&&p->field20c!=0)))return;
        rider=p;state=State::retract_holding;closed=true;front_animation=0;back_animation=1;
        p->velocity={};p->ground_speed=0;p->ground=0;p->direction=direction;p->animation=30;p->rotation=0;
        e.grab_sound=e.grab_state=true;
        // The original leaves the extension timer untouched on capture.
    }
    void check_range(const Inputs& in,Events& e) {
        if(in.current_range!=0||in.origin_range==1)return;
        position=origin;visible=false;rider=nullptr;delay=timer=0;direction=settings.direction;
        state=State::hold;e.reset=true;
    }
    Events tick(const Inputs& in={}) {
        Events e;
        switch(state) {
        case State::init:
            active=2;
            if(settings.start_type==0) {
                state=State::wait;
                if(in.trigger){timer=32;state=State::extend;}
            } else {
                position.y+=64*unit;timer=-1;state=State::grab_wait;
                grab(in,e);
            }
            break;
        case State::wait:
            if(in.trigger){timer=32;state=State::extend;}
            break;
        case State::extend:
            grab(in,e);
            check_range(in,e);
            --timer;
            if(state==State::extend) {
                if(timer<0)state=State::grab_wait;
                else position.y+=2*unit;
            }
            return e;
        case State::grab_wait:
            grab(in,e);
            break;
        case State::retract_holding:
            if(++timer>=32){delay=1;timer=16;velocity=0;state=State::transport_speed;}
            else {position.y-=2*unit;sync_rider();}
            break;
        case State::transport_speed:
            velocity+=acceleration;move_x(velocity);
            if(at_midpoint(false))state=State::transport_slow;
            sync_rider();
            break;
        case State::transport_slow:
            velocity-=acceleration;move_x(velocity);
            if(velocity<=0) {
                e.air_state=rider&&rider->valid;
                closed=false;front_animation=2;back_animation=3;
                delay=30;state=State::drop;e.chain_sound=true;
            }
            sync_rider();
            break;
        case State::drop:
            if(--delay<=0)state=State::return_speed;
            grab(in,e);
            break;
        case State::return_speed:
            velocity-=acceleration;move_x(velocity);
            if(at_midpoint(true))state=State::return_slow;
            break;
        case State::return_slow:
            velocity+=acceleration;move_x(velocity);
            if(velocity>=0) {
                rider=nullptr;
                if(settings.start_type==0)state=State::wait;
                else {timer=32;state=State::extend;}
            }
            break;
        case State::hold:
            if(in.current_range==0) {
                // Create is called again at the saved origin. Engine
                // animation resources and draw group are adapter-owned.
                visible=true;active=4;front_animation=0;back_animation=1;state=State::init;
            }
            return e;
        }
        check_range(in,e);
        return e;
    }
};
} // namespace fbz_crane
