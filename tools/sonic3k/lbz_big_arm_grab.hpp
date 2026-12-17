#pragma once
#include "lbz_big_arm_logic.hpp"

namespace lbz_big_arm {
// State_Grab, State_Slam, State_Recoil. Engine callbacks remain explicit:
// shared_update(Core&) recomputes arms and performs original contacts;
// pin_player(Point) updates held player; floor_probe(Point,int) checks
// terrain at a 15px vertical offset, using the player's collision plane.
// The adapter must keep held() synchronized with the actual Player state.
struct GrabEvents {
    bool carried=false,side_changed=false,impact=false,release=false;
    bool fallback_airborne=false,next_attack=false;
    int fallback_vy=0;
};
struct GrabSequence {
    int grip_offset=0;
    int front_frame=0,back_frame=0;
    Point hand_offset{};
    bool hand_extension=false;
    static constexpr int hold_ticks=64,escape_ticks=184;
    static constexpr int launch_at=16,flight_end=80,restart_at=260;

    static Point held_position(const Core& b,Point hand,bool subsequent) {
        hand.x+=(b.direction?76:-76)*unit;
        if(subsequent)hand.y-=unit;
        return hand;
    }
    // Call only after the actual engine reports an eligible successful
    // grasp contact. Player state/animation and sound are adapter work.
    Point capture(Core& b,Point hand) {
        if(b.hp<=0||b.cooldown||b.phase==Phase::idle||b.phase==Phase::recoil||
           b.phase==Phase::bounce_pending||b.phase==Phase::defeat_pending)
            throw std::logic_error("BigArm grasp not eligible");
        b.timer=0;b.phase=Phase::grab_pending;
        b.tracking=b.animate_hands=false;
        return held_position(b,hand,false);
    }

    static int closing_frame(int frame) {
        if(frame<0||frame>5)throw std::invalid_argument("Invalid hand frame");
        return frame<=3?(frame?frame-1:0):(frame+1)%6;
    }

    template<typename Held,typename Shared,typename Pin,typename Floor,typename Hurt>
    GrabEvents tick(Core& b,Camera c,bool knuckles,bool odd_stage_tick,
                    int next_variant,int patrol_delay,
                    Held held,Shared shared_update,Pin pin_player,
                    Floor floor_probe,Hurt hurt_player) {
        Core::validate(c);
        GrabEvents e;
        if(b.phase==Phase::grab_pending) {
            if(held()) {
                if(grip_offset<8)grip_offset+=2;
                if(odd_stage_tick) {
                    front_frame=closing_frame(front_frame);
                    back_frame=closing_frame(back_frame);
                }
            }
            if(b.timer>=hold_ticks) {
                b.position.x+=(b.direction?3:-3)*unit;
                b.position.y-=4*unit;
                if(Core::pixel(b.position.y)<=c.top-244) {
                    if(held()) {
                        const bool old=b.direction;
                        b.direction=!old;
                        b.position.y=Core::replace_pixel(b.position.y,c.top-96);
                        b.position.x=Core::replace_pixel(b.position.x,
                            old?c.left+c.width-96:c.left+96);
                        b.arm_angle=0;hand_extension=false;
                        b.phase=Phase::slam;e.side_changed=true;
                    } else if(b.timer>=escape_ticks) {
                        if(b.pass==(knuckles?4:2)) {
                            b.pass=0;b.start_patrol(c,patrol_delay);
                        } else b.start_swoop(c,next_variant);
                        e.next_attack=true;
                    } else ++b.timer;
                }
            } else ++b.timer;
            Point hand=shared_update(b);
            if(held()) {
                pin_player(held_position(b,hand,true));e.carried=true;
            }
        } else if(b.phase==Phase::slam) {
            b.position.y+=8*unit;
            Point hand=shared_update(b);
            if(held()) {
                Point p=held_position(b,hand,true);
                pin_player(p);e.carried=true;
                if(floor_probe(p,15)) {
                    b.timer=0;b.phase=Phase::recoil;
                    e.impact=true;
                }
            }
        } else if(b.phase==Phase::recoil) {
            ++b.timer;
            if(b.timer>=1&&b.timer<=4) {
                b.position.y+=4*unit;
                hand_offset.y-=4*unit;
            }
            if(b.timer==launch_at) {
                // Return value of the original shared damage callback
                // determines whether an explicit airborne fallback is needed.
                const bool damaged=hurt_player();
                e.release=true;
                if(!damaged){e.fallback_airborne=true;e.fallback_vy=-4*unit;}
                b.vx=(b.direction?-4:4)*unit;b.vy=-6*unit;
            } else if(b.timer>launch_at&&b.timer<flight_end) {
                if(hand_offset.y<=0) {
                    hand_offset.y+=4*unit;
                    if(hand_offset.y>=0)hand_offset.y=0;
                }
                b.position.x+=b.vx;b.position.y+=b.vy;b.vy+=0x3800;
            } else if(b.timer>=restart_at) {
                if(b.pass==0)b.start_patrol(c,patrol_delay);
                else {b.pass=0;b.start_swoop(c,next_variant);}
                e.next_attack=true;
            }
            shared_update(b);
        }
        return e;
    }
};
}
