#pragma once
#include <algorithm>
#include <cstdint>

namespace mhz_tefutefu {
constexpr int unit=65536;
struct Point { int x=0,y=0; };
enum class State { init, move, wait_out_of_screen, wait_reborn, destroyed };
struct Settings {
    Point accel{1024,1024},cap{unit,unit};
    // Create sign-extends the integer high word of the serialized acceleration.
    static int runtime_accel(int raw) {
        return raw>=0?raw/unit:static_cast<int>((static_cast<std::int64_t>(raw)-unit+1)/unit);
    }
    static Settings from_scene(Point acceleration,Point speed_cap) {
        return {{runtime_accel(acceleration.x),runtime_accel(acceleration.y)},speed_cap};
    }
};
struct Events {
    bool reset_animation=false,advance_animation=false,collision_pass=false;
    bool destroyed=false,reset_position=false,mission_wait=false;
};
struct Core {
    Point origin{},position{},velocity{};
    Settings settings{};
    State state=State::init;
    int direction=0,active=4;
    bool visible=true;
    std::uint32_t wait_start=0;
    explicit Core(Point p,Settings s={}) : origin(p),position(p),settings(s) {}

    static int chase_axis(int pos,int target,int v,int accel,int cap) {
        // Original compares positions before integration; equality takes positive branch.
        return pos>target?std::max(v-accel,-cap):std::min(v+accel,cap);
    }
    // The visibility predicate used in mission wait states is supplied by the adapter.
    // The clock is the engine seconds + 60*minutes, not a frame counter.
    Events tick(Point primary,std::uint32_t clock,bool wait_predicate) {
        Events e;
        switch(state) {
        case State::init:
            visible=true;active=2;state=State::move;e.reset_animation=true;
            break;
        case State::move:
            velocity.x=chase_axis(position.x,primary.x,velocity.x,settings.accel.x,settings.cap.x);
            velocity.y=chase_axis(position.y,primary.y,velocity.y,settings.accel.y,settings.cap.y);
            direction=primary.x>=position.x?1:0;
            e.advance_animation=true;
            break;
        case State::wait_out_of_screen:
            if(!wait_predicate) {
                wait_start=clock;active=4;state=State::wait_reborn;
            }
            return e;
        case State::wait_reborn:
            if(clock-wait_start>20u&&!wait_predicate) {
                visible=true;state=State::init;
                // Update continues after this state transition in the original.
            } else return e;
            break;
        case State::destroyed:
            return e;
        }
        position.x+=velocity.x;position.y+=velocity.y;
        e.collision_pass=true;
        return e;
    }
    // Call once per engine player in the collision pass. The overlap and
    // defeat callbacks are external. Mission mode and respawn flag are inputs.
    Events contact(bool overlap,bool defeated,bool mission_mode,bool reborn_flag) {
        Events e;
        if(state==State::destroyed||!overlap||!defeated)return e;
        if(mission_mode&&reborn_flag) {
            position=origin;visible=false;active=1;state=State::wait_out_of_screen;
            e.reset_position=true;e.mission_wait=true;
        } else {
            state=State::destroyed;e.destroyed=true;
        }
        return e;
    }
    Events finish_update(bool current_in_range,bool origin_in_range) {
        Events e;
        if(state!=State::destroyed&&active==2&&!current_in_range&&!origin_in_range) {
            position=origin;visible=false;active=4;state=State::init;e.reset_position=true;
            // Velocity is deliberately retained: this branch does not clear it.
        }
        return e;
    }
    // Separately observed State_Orkal; no normal transition into it was found.
    void orkal_step() {
        velocity.x=std::max(velocity.x-settings.accel.x,-settings.cap.x);
        velocity.y=std::max(velocity.y-settings.accel.y,-settings.cap.y);
        direction=velocity.x>0?1:0;
    }
};
} // namespace mhz_tefutefu
