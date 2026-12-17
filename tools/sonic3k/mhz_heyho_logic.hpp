#pragma once
#include <cstdint>

namespace mhz_heyho {
constexpr int unit=65536;
struct Point { int x=0,y=0; };
enum class State { init, wait_start, descend, wait_hover, go_offscreen, turnaround,
    rise, wait_for_head, prep_swoop, chop_in, chop_out, lower_chop, tree, test, log, head };
struct Events {
    int animation=-1,frame=0,advance=0;
    bool started=false,sound=false,tree_hit=false,spawn_head=false,tree_lookup=false;
    bool change_tefutefu=false,hover_call=false;
};
struct Hover {
    int velocity=0x8000,limit=0x8000,step=0x1000;
    bool positive=true;
    int turns=0;
    void reset(bool rising=true) { velocity=limit=0x8000;step=0x1000;positive=rising;turns=0; }
    // Shared helper 0x28edb0. Animator gate uses the pre-call direction.
    int tick(int animation,int frame,int frame_count) {
        const bool old=positive;
        if(old) {
            velocity+=step;
            if(velocity>=limit){positive=false;velocity-=step;}
        } else {
            velocity-=step;
            if(velocity<=-limit){positive=true;velocity+=step;}
        }
        if(old!=positive)++turns;
        if(animation!=0&&animation!=3)return 0;
        return (old?(frame!=0&&frame<=frame_count-1):(frame<=frame_count/2))?2:0;
    }
};
struct Core {
    Point origin{},position{},velocity{};
    State state=State::init;
    Hover hover{};
    int kind=0,animation=0,active=4,timer=0,chops=0;
    bool test_mode=false,visible=true;
    Core(Point p,int type,bool test):origin(p),position(p),kind(type),test_mode(test) {
        switch(type){
        case 1:state=State::tree;animation=36;break;
        case 2:state=State::log;animation=35;active=2;break;
        case 3:state=State::head;animation=33;active=2;break;
        default:break;
        }
    }
    Events init_body(bool found_test_tree) {
        Events e;
        visible=true;active=2;
        if(test_mode)state=State::test;
        else {
            visible=false;state=State::wait_start;e.tree_lookup=found_test_tree;
        }
        return e;
    }
    // State_WaitStart compares the camera right edge and top with supplied
    // scene bounds. Only integer high word of entity y is replaced.
    Events wait_start(int camera_x,int camera_y,int width,int height,int start_x,int start_y) {
        Events e;
        if(camera_x+width<start_x||camera_y>start_y)return e;
        visible=true;
        const int y=camera_y-height/2+height/16;
        position.y=y*unit+(static_cast<unsigned>(position.y)&0xffffu);
        hover.reset();state=State::descend;
        e.started=true;e.change_tefutefu=true;
        return e;
    }
    Events descend() {
        Events e;e.advance=1;position.y+=unit;
        if(position.y>=origin.y) {
            position.y=origin.y;hover.reset();state=State::wait_hover;
        }
        return e;
    }
    Events wait_hover(int frame,int frame_count) {
        Events e;e.advance=hover.tick(animation,frame,frame_count);velocity.y=hover.velocity;
        if(hover.turns>=5) {
            position.x=(position.x>>16)*unit;velocity.x=4*unit;timer=0;
            state=State::go_offscreen;e.sound=true;
        }
        return e;
    }
    Events turnaround(bool last_frame) {
        Events e;e.advance=1;
        if(last_frame){animation=3;e.animation=3;state=State::rise;}
        return e;
    }
    Events rise() {
        Events e;e.advance=1;position.y-=unit/2;
        if(++timer>=56) {
            timer=0;hover.reset();state=State::wait_for_head;
        }
        return e;
    }
    // WaitForHead has two distinct branches. The zero-timer branch just
    // invokes the shared hover helper. The other rises to the camera bound.
    Events wait_for_head(int camera_y,int frame,int frame_count) {
        Events e;
        if(!timer) {
            e.advance=hover.tick(animation,frame,frame_count);velocity.y=hover.velocity;
            return e;
        }
        e.advance=1;velocity={};position.y-=2*unit;
        if((position.y>>16)<=camera_y+48) {
            timer=31;position.y=(camera_y+48)*unit;hover.reset();state=State::prep_swoop;
        }
        return e;
    }
    // ChopIn / ChopHead: compare the engine frame ID, not frame index.
    // The adapter is responsible for linked tree slot validity and actual
    // debris/head spawning. The original does not use a one-shot flag here.
    Events chop(bool head_chop,int frame_id,bool last_frame) {
        Events e;e.hover_call=true;e.advance=1;
        if(frame_id==(head_chop?50:49)) {
            ++chops;e.tree_hit=true;e.spawn_head=head_chop;
        }
        if(last_frame) {
            if(head_chop){timer=0;animation=9;state=State::turnaround;}
            else {animation=24;state=State::chop_out;}
            e.animation=animation;
        }
        return e;
    }
    Events chop_out(bool last_frame) {
        Events e;e.advance=1;e.hover_call=true;
        if(last_frame){velocity={0,2*unit};state=State::lower_chop;}
        return e;
    }
    void integrate(bool blocked) {
        if(!blocked){position.x+=velocity.x;position.y+=velocity.y;}
    }
};
} // namespace mhz_heyho
