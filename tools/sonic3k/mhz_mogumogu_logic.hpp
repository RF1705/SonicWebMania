#pragma once
#include <cstdint>

namespace mhz_mogumogu {
constexpr int unit=65536;
struct Point { int x=0,y=0; };
enum class State { init, wait, rise, throwing, retreat };
struct Events {
    bool reset_animation=false,advance_animation=false,spawn_shroom=false,sound=false;
};
struct Spawn { Point position{}; int direction=0; };
struct Core {
    Point origin{},position{};
    State state=State::init;
    int direction=0,burial_depth=0,timer=0;
    bool visible=true,thrown=false;
    explicit Core(Point p):origin(p),position(p) {}
    // Sprite hitbox height is abs(top)+abs(bottom) in the original Init.
    // The animation driver supplies the engine's frame ID and last-frame status
    // after processing the animator, not the numerical frame index as ID.
    Events tick(int target_x,int frame_id=0,bool last_frame=false,
                int top=-26,int bottom=6) {
        Events e;
        switch(state) {
        case State::init:
            burial_depth=(top<0?-top:top)+(bottom<0?-bottom:bottom);
            position.y+=burial_depth*unit;
            visible=false;state=State::wait;e.reset_animation=true;
            break;
        case State::wait: {
            if(timer>0) { --timer;break; }
            const auto dx=static_cast<std::int64_t>(target_x)-position.x;
            if(dx>=-160LL*unit&&dx<=160LL*unit) {
                visible=true;state=State::rise;
            }
            direction=dx>0?1:0;
            break;
        }
        case State::rise:
            position.y-=unit;
            if(position.y<=origin.y) {
                position.y=origin.y;thrown=false;state=State::throwing;
            }
            direction=target_x>position.x?1:0;
            break;
        case State::throwing:
            e.advance_animation=true;
            if(!thrown) {
                direction=target_x>position.x?1:0;
                if(frame_id==49) { thrown=true;e.spawn_shroom=true;e.sound=true; }
            } else if(last_frame) state=State::retreat;
            break;
        case State::retreat:
            position.y+=unit;
            if(position.y>=origin.y+burial_depth*unit) {
                position.y=origin.y+burial_depth*unit;
                timer=63;visible=false;state=State::wait;e.reset_animation=true;
            }
            break;
        }
        return e;
    }
    // Original spawn offset uses the difference of the two sprite frame
    // pivots, with horizontal sign determined by the parent's direction.
    Spawn shroom_spawn(Point offset_pivot,Point shroom_pivot) const {
        const int dx=offset_pivot.x-shroom_pivot.x;
        return {{position.x+(direction?-dx:dx)*unit,
                 position.y+(offset_pivot.y-shroom_pivot.y)*unit},direction};
    }
};
// Create selects this moving projectile branch when its engine random
// predicate returns zero. Its sibling spring state is handled externally.
struct ShroomFlight {
    Point position{},velocity{0x38000,2*unit};
    explicit ShroomFlight(Point p,int direction):position(p) {
        // Create vx=+3.5; the throw negates it for direction zero.
        if(!direction)velocity.x=-velocity.x;
    }
    // Free-flight part of State_Shroom; collision and terrain can change
    // the state/velocity between acceleration and integration.
    void accelerate() { velocity.y+=0x1c00; }
    void integrate() { position.x+=velocity.x;position.y+=velocity.y; }
};
// Additional hole collision pass: original tests the two player flags,
// strict bottom penetration and inclusive horizontal edge before extending
// the hole's top by 16 for a second engine collision call.
struct Box { int left,top,right,bottom; };
inline bool hole_second_pass(Point hole,Box h,Point player,Box p,
                             bool field50,bool field1e0) {
    if(!field50||!field1e0||player.y+p.bottom<=hole.y+h.top)return false;
    return player.x<hole.x?player.x+p.right>=hole.x+h.left:
                           player.x+p.left<=hole.x+h.right;
}
} // namespace mhz_mogumogu
