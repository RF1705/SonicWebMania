#pragma once
// Portable BeamRocket state core. 16.16 world coordinates; no PE dependency.
// Animation, random side selection, collision and stage events are supplied
// by the caller, not simulated with invented timers.
#include <cstdint>
#include <array>
#include <stdexcept>

namespace lbz_beam {
constexpr int unit=65536;
constexpr int hp_initial=9;
constexpr int hit_delay=32;
constexpr int laser_charge=96;
constexpr int laser_fire=16;
constexpr int collapse_distance=40*unit;
constexpr int collapse_gravity=0x3800;

enum class Phase { normal, collapse, retreat, complete };
struct Camera { int left,top,width,height; };
// Debris spawn parameters from BeamRocket's shared update; the caller
// supplies the current animation frame for dynamic turret/spike pieces.
enum class PartAnchor { body, spike };
struct Part {
    int animation,frame,velocity_index;
    PartAnchor anchor=PartAnchor::body;
};
constexpr std::array<Part,5> collapse_parts{{
    {0,5,2},{0,6,3},{0,7,0},{0,8,1},{1,-1,6}
}};
constexpr std::array<Part,7> defeat_parts{{
    {0,9,4},{0,10,5},{0,3,2},{0,4,3},{0,12,0},{0,13,1},{3,-1,6,PartAnchor::spike}
}};

struct Events {
    int lasers=0;
    bool collapse=false, defeated=false, explosion=false, handoff=false;
    bool turret_reset=false, initial_pose=false, side_changed=false;
    int debris_count=0;
};
struct Core {
    int hp=hp_initial, cooldown=0, charge=0, intro=32, retreat_age=0;
    int charge_flash_period=16,charge_flash_timer=0;
    std::int64_t x,y,vy=-unit,fall_speed=0,fall_left=0;
    bool right_facing=false;
    Phase phase=Phase::normal;

    Core(int px,int py):x(std::int64_t(px)*unit),y(std::int64_t(py)*unit) {}

    static int pixel(std::int64_t v) {
        return int(v>=0?v/unit:-((-v+unit-1)/unit));
    }

    // Only call for a confirmed original-style successful player attack.
    Events hit() {
        Events e;
        if(cooldown||phase==Phase::retreat||phase==Phase::complete)return e;
        --hp;
        if(!hp) {
            phase=Phase::retreat;cooldown=2;charge=0;retreat_age=0;
            e.defeated=true;e.debris_count=int(defeat_parts.size());
        } else {
            cooldown=hit_delay;
            vy=vy>0?4*unit:-4*unit;
            if(hp==5||hp==1) {
                phase=Phase::collapse;fall_left=collapse_distance;fall_speed=0;
                e.collapse=true;e.debris_count=int(collapse_parts.size());
            }
        }
        return e;
    }

    Events tick(Camera c,bool next_side,bool wide_mode,int turret_frame) {
        if(c.width<=0||c.height<=0)throw std::invalid_argument("Invalid camera");
        Events e;
        if(phase==Phase::complete)return e;
        if(phase==Phase::retreat) {
            y-=unit;
            if(pixel(y)>c.top-32 && retreat_age%3==0)e.explosion=true;
            ++retreat_age;
            if(pixel(y)<c.top-196) {phase=Phase::complete;e.handoff=true;}
            return e;
        }
        // Shared boss update decrements hit cooldown before movement.
        if(cooldown>0)--cooldown;
        // The real turret animation is supplied by the caller. The original
        // arms the charge when frame 8 is reached, only above 1 remaining HP.
        if(hp>1) {
            if(charge>0) {
                --charge;
                if(charge>laser_fire) {
                    if(++charge_flash_timer>charge_flash_period/2) {
                        charge_flash_timer=0;--charge_flash_period;
                    }
                }
                if(charge==laser_fire)e.lasers=hp>5?2:1;
                if(charge==0)e.turret_reset=true;
            } else if(turret_frame==8) {
                charge=laser_charge;charge_flash_period=16;charge_flash_timer=0;
            }
        }
        if(phase==Phase::collapse) {
            y+=fall_speed;
            fall_left-=fall_speed;
            fall_speed+=collapse_gravity;
            if(fall_left<=0) {
                y+=fall_left;fall_left=fall_speed=0;phase=Phase::normal;
            }
            return e;
        }
        if(!cooldown) {
            y+=vy;
            if(vy<0 && pixel(y)<c.top-196) {
                vy=unit;right_facing=next_side;
                const int margin=wide_mode&&c.width==424?100:48;
                x=std::int64_t(right_facing?c.left+margin:c.left+c.width-margin)*unit;
                e.side_changed=true;
            } else if(vy>=0 && pixel(y)>c.top+c.height+64)vy=-unit;
        }
        if(intro>0 && --intro==0)e.initial_pose=true;
        return e;
    }

    // Original laser anchor: 40 pixels to the facing side; second turret
    // starts 40 pixels below the first. Frame index controls beam length.
    int laser_x() const {return pixel(x)+(right_facing?40:-40);}
    bool charge_flash_visible() const {return hp>1&&charge>laser_fire&&charge_flash_timer==0;}
    static int laser_length(int frame) {
        if(frame<0||frame>5)throw std::invalid_argument("Invalid laser frame");
        return 8*(frame+1);
    }
};
}
