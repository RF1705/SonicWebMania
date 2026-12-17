#pragma once
#include "mhz_heyho_logic.hpp"
#include <algorithm>
#include <cstdint>

namespace mhz_heyho {
enum class FlightState { prep_swoop,swoop,go_offscreen,go_to_tree,wait_camera,wait_wrap,chop_in };
struct FlightEvents {
    bool advance=false,hover_call=false,hover_reset=false,sound=false;
    bool repositioned=false,setup_scene=false,player_callbacks=false;
    bool register_camera_wait=false,reset_previous_tree_frame=false;
    int animation=-1,frame=0;
};
inline int pixel_floor_flight(int v) {
    return static_cast<int>(v>=0?v/unit:(static_cast<std::int64_t>(v)-unit+1)/unit);
}
inline int integer_position(int v) {
    return pixel_floor_flight(v)*unit;
}
struct Flight {
    Point position{},velocity{};
    Hover hover{};
    FlightState state=FlightState::prep_swoop;
    int timer=0,animation=0,frame=0,field_f8=0;
    bool blocked=false;
    // State_PrepSwoop: timer is incremented before comparison. The
    // actual hover helper runs before checking its resulting turn counter.
    template<class HoverStep>
    FlightEvents prep(int screen_scalar,HoverStep hover_step) {
        FlightEvents e;
        if(++timer==32) {
            hover.reset(false);e.hover_reset=true;
        } else if(timer>32) {
            e.hover_call=true;hover_step(hover,velocity);
            if(hover.turns>3) {
                timer=0;
                velocity={static_cast<int>(static_cast<float>(screen_scalar)*-819.20001220703125f),7*unit};
                state=FlightState::swoop;e.sound=true;
            }
        }
        return e;
    }
    // State_Swoop: compare the projected y against screen_y-128.
    // Once across, clear velocities and count the post-increment gate.
    FlightEvents swoop(int screen_x,int screen_y) {
        FlightEvents e;e.advance=true;
        velocity.y=std::max(velocity.y-0x4800,-7*unit);
        const int boundary=(screen_y-128)*unit;
        if(static_cast<std::int64_t>(position.y)+velocity.y<=boundary) {
            velocity={};
            if(timer++>=16) {
                position={(screen_x+48)*unit,(screen_y-80)*unit};
                velocity={4*unit,4*unit};
                state=FlightState::go_offscreen;
                e.repositioned=e.setup_scene=e.sound=true;
            }
        }
        return e;
    }
    // Vertical and animation-independent fragment of State_GoOffscreen.
    // The animation/hover branches and signed x-alignment at transition
    // are separate adapter operations, not implicit here.
    FlightEvents offscreen_vertical(int origin_y,bool direction_nonzero) {
        FlightEvents e;
        if(static_cast<std::int64_t>(position.y)+velocity.y>=origin_y) {
            position.y=origin_y;velocity.y=0;
        } else if(velocity.y>0) {
            if(pixel_floor_flight(velocity.y)<=1&&animation!=15)e.animation=12;
            velocity.y=std::max(velocity.y-0x1000,0);
        }
        if(!direction_nonzero&&position.y>origin_y-16*unit) {
            if(++timer>=9) {
                timer=0;velocity.y=0;position.y=origin_y;field_f8=1;
                state=FlightState::go_to_tree;e.player_callbacks=true;
            }
        }
        return e;
    }
    // State_GoToTree movement after the animator branch. Screen and player
    // velocity arguments are their actual engine fields, not target speeds.
    FlightEvents tree_approach(int primary_vx,int tree_x,bool direction_nonzero) {
        FlightEvents e;
        if(!direction_nonzero) {
            ++timer;
            blocked=timer>=2*(pixel_floor_flight(velocity.x)+2*pixel_floor_flight(primary_vx));
        } else {timer=0;blocked=false;}
        if(static_cast<std::int64_t>(position.x)+velocity.x<tree_x-64*unit)return e;
        if(!blocked)velocity.x-=0x2000;
        if(animation==0)e.animation=12;
        if(velocity.x<=0) {
            position.x=integer_position(position.x);
            if(animation==15||animation==18||animation==24) {
                hover.reset();e.hover_reset=true;
            }
            state=FlightState::wait_camera;
        }
        return e;
    }
    FlightEvents camera_wait(int screen_x,int screen_width,int required_right) {
        FlightEvents e;e.hover_call=true;
        if(static_cast<std::int64_t>(screen_x)+screen_width>=required_right) {
            state=FlightState::wait_wrap;
            e.register_camera_wait=e.reset_previous_tree_frame=true;
        }
        return e;
    }
    FlightEvents wrap_wait(int registered_slot) {
        FlightEvents e;e.hover_call=true;
        if(registered_slot==0) {
            field_f8=0;state=FlightState::chop_in;e.animation=21;
        }
        return e;
    }
};
} // namespace mhz_heyho
