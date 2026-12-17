#pragma once
#include "lbz_big_arm_defeat.hpp"

namespace lbz_big_arm {
// State_ExplosionCreep (0x24ef10) and State_ClearSky (0x24e820).
// Values come from the inspected PE; the engine owns scene entities,
// player states, palette calls, audio, random sampling and camera bounds.
enum class EndingPhase { explosion_creep, clear_sky };
struct EndingEvents {
    bool center_player=false,move_player_left=false,move_player_right=false;
    bool falling_debris=false,paired_effects=false,background_300=false;
    bool background_600=false,background_motion=false,death_egg=false;
    bool victory_music=false,begin_clear_sky=false;
    bool palette_fade=false,pose_players=false,setup_105=false;
    bool place_at_sky=false,wait_for_eggman=false,eggman_audio=false;
    bool halfway_music=false,sky_scroll=false;
    std::int64_t background_dy=0,entity_dy=0;
    int fade_value=0;
    Point death_egg_position{};
};
struct EndingSequence {
    EndingPhase phase=EndingPhase::explosion_creep;
    int timer=0,interval,interval_counter;
    bool approached_from_left=false,approached_from_right=false,sky_placed=false;

    // Fields 0x154/0x158 on entry. Supply live values from original
    // initialization; do not assume that every stage initializes them alike.
    EndingSequence(int effect_interval,int effect_counter)
        :interval(effect_interval),interval_counter(effect_counter) {
        if(interval<0||interval_counter<0)throw std::invalid_argument("Invalid effect counters");
    }

    EndingEvents creep(Core& b,Camera c,int height,int player_x) {
        Core::validate(c);
        if(phase!=EndingPhase::explosion_creep||height<=0)
            throw std::logic_error("Invalid ExplosionCreep update");
        EndingEvents e;
        const int center=c.left+c.center_x;
        if(player_x==center||(player_x<center&&approached_from_right)||
           (player_x>center&&approached_from_left))e.center_player=true;
        else if(player_x<center){approached_from_left=true;e.move_player_right=true;}
        else {approached_from_right=true;e.move_player_left=true;}
        if(Core::pixel(b.position.y)<c.top+height+192) {
            b.position.x+=b.vx;b.position.y+=b.vy;b.vy+=0x3800;
        }
        // This block tests the OLD timer, not the incremented timer.
        if(timer>=240&&timer<600) {
            if(++interval_counter>=interval) {
                interval_counter=0;interval+=2;e.falling_debris=true;
            }
        }
        ++timer;
        if(timer==210)e.paired_effects=true;
        else if(timer==300)e.background_300=true;
        else if(timer==600)e.background_600=true;
        else if(timer>440&&timer<830) {
            b.vy+=0xe0;
            if(b.vy>0x3800)b.vy=0x3800;
            e.background_motion=true;e.background_dy=b.vy;
            if(timer==770) {
                e.death_egg=true;
                e.death_egg_position={(std::int64_t(c.left)+c.width+96)*unit,std::int64_t(c.top-48)*unit};
            }
        } else if(timer==940) {
            timer=0;phase=EndingPhase::clear_sky;
            e.victory_music=e.begin_clear_sky=true;
        }
        return e;
    }

    // fade_field is the original signed field 0x2c. While it is positive
    // no sky timer advancement occurs. sky_y comes from the live stage.
    EndingEvents clear(Core& b,int& fade_field,int sky_y,bool fleeing_eggman_present) {
        if(phase!=EndingPhase::clear_sky)throw std::logic_error("Invalid ClearSky update");
        EndingEvents e;
        if(fade_field>0) {
            fade_field-=4;e.palette_fade=true;e.fade_value=fade_field;return e;
        }
        e.pose_players=timer==0;
        ++timer;
        if(timer==105)e.setup_105=true;
        else if(timer==600)return e; // original explicit no-op
        else if(timer==630) {
            if(!sky_placed) {
                sky_placed=true;b.vy=0;b.position.y=std::int64_t(sky_y)*unit;
                e.place_at_sky=true;
            }
            if(fleeing_eggman_present)e.eggman_audio=true;
            else {--timer;e.wait_for_eggman=true;}
        } else if(timer>1230) {
            if(timer==1290)e.halfway_music=true;
            else {
                // The original checks BEFORE subtracting, so may overshoot -3.
                if(b.vy>-3*unit)b.vy-=0x1c00;
                b.position.y+=b.vy;
                e.sky_scroll=true;e.background_dy=b.vy;
                // Two signed divisions, truncating toward zero independently.
                e.entity_dy=b.vy/2+b.vy/4;
            }
        }
        return e;
    }
};
}
