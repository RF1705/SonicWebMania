#pragma once
#include "mhz_jetmobile_logic.hpp"
#include <cstdint>

namespace mhz_jetmobile {
struct EndingEvents {
    bool advance_secondary=false,terrain_test=false,landed=false;
    bool stop_sound=false,landing_callback=false,adjust_groups=false;
    bool linked_release=false,change_global_state=false,destroy=false;
    int linked_animation=-1,linked_resource_index=6,body_animation=-1;
    int debris_count=0;
};
struct Ending {
    Point position{},velocity{},linked_position{},linked_velocity{},linked_offset{};
    Hover hover{};
    int type=0,subtype=3,timer=0,direction=0;
    std::uint8_t group=0,linked_group=0;
    bool grounded_phase=false,destroyed=false,field115=false;

    template<class Terrain>
    EndingEvents step(bool global_nonpositive,bool mode4,std::uint8_t scene_group,
                      int debris_frames,bool global_predicate,Terrain terrain) {
        EndingEvents e;
        if(destroyed)return e;
        if(type!=0) {destroyed=true;e.destroy=true;return e;}
        if(!grounded_phase) {
            velocity.y=hover.tick();
            position.x+=(subtype+(global_nonpositive&&mode4?1:0))*unit;
            position.x+=velocity.x;
            const int saved_x=position.x;
            e.advance_secondary=e.terrain_test=true;
            if(terrain(position)) {
                group=scene_group;linked_group=static_cast<std::uint8_t>(group-1);
                grounded_phase=true;velocity={};timer=0;field115=true;
                e.landed=e.stop_sound=e.landing_callback=e.adjust_groups=true;
            }
            // The original restores x after the terrain query, retaining y.
            position.x=saved_x;
        }
        // Linked object receives the current position, mirrored offsets and
        // projected velocity. Direction values 1/3 flip x and 2/3 flip y.
        linked_position={position.x+((direction&1)?-linked_offset.x:linked_offset.x)+velocity.x,
                         position.y+((direction&2)?-linked_offset.y:linked_offset.y)+velocity.y};
        if(!grounded_phase)return e;
        if(timer==0) {
            e.linked_animation=12;e.linked_resource_index=mode4?8:6;
        }
        if(++timer>=64) {
            linked_velocity={0,-2*unit};
            e.linked_release=true;e.body_animation=7;
            e.debris_count=debris_frames;
            e.change_global_state=global_predicate;
            destroyed=true;e.destroy=true;
        }
        return e;
    }
};
inline int debris_spawn_argument(int descending_frame) { return descending_frame+2; }
inline bool adjust_landing_group(int object_field84) {
    return object_field84==2||object_field84==7;
}

struct DishEvents {
    bool advance_all=true,sound=false,destroy=false,flash=false;
    bool set_global_timer=false;
    int global_timer=0;
    int first_debris_animation=-1,second_debris_animation=-1;
    int first_debris_argument=0,second_debris_argument=0;
    int gravity=0,first_field110=0,second_field110=0;
};
struct Dish {
    int timer=0;
    bool destroyed=false;
    // random_sample is supplied by engine random(0,16) only when due.
    DishEvents step(int random_sample,bool confirmed_attack,bool has_scene_object) {
        DishEvents e;
        if(destroyed){e.advance_all=false;return e;}
        if(timer<=0){timer=random_sample+8;e.sound=true;}
        else --timer;
        // The engine checks overlap and attack for each player, stopping at
        // first success. The adapter supplies the confirmed result.
        if(confirmed_attack) {
            e.first_debris_animation=4;e.second_debris_animation=2;
            e.first_debris_argument=4;e.second_debris_argument=2;
            e.gravity=0x3800;e.first_field110=2;e.second_field110=64;
            e.flash=true;e.set_global_timer=has_scene_object;e.global_timer=16;
            destroyed=true;e.destroy=true;
        }
        return e;
    }
};
} // namespace mhz_jetmobile
