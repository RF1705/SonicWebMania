#pragma once
#include <cstdint>
namespace fbz_magnet {
constexpr int unit=65536;
struct Settings {
    int interval=600,interval_offset=0,duration=300,height=112,shield_range=0;
    bool invisible=false;
};
struct Box { int left,top,right,bottom; };
enum class State { wait,active };
struct Events { bool activate=false,release=false,object_pass=false,shield_pass=false,invalid_interval=false; };
struct Magnet {
    Settings settings{};
    State state=State::wait;
    int active=4,timer=0;
    bool visible=true;
    Box object_box{},shield_box{};
    int range_x=128*unit,range_y=0;
    explicit Magnet(Settings s={}):settings(s) {
        if(!settings.interval)settings.interval=600;
        visible=!settings.invisible;
        range_y=(settings.height+64)*unit;
        object_box={-64,0,64,settings.height};
        shield_box={-64,0,64,settings.shield_range};
    }
    Events tick(int scene_timer) {
        Events e;
        if(state==State::wait) {
            if(settings.interval<=0){e.invalid_interval=true;return e;}
            const int remainder=static_cast<int>((static_cast<std::int64_t>(scene_timer)+settings.interval_offset)%settings.interval);
            if(remainder<=settings.duration) {
                timer=settings.duration-remainder;active=2;state=State::active;e.activate=true;
            }
        } else if(timer>0) {
            --timer;e.object_pass=true;
            e.shield_pass=settings.shield_range!=0;
        } else {
            e.release=settings.shield_range!=0;
            active=4;state=State::wait;
        }
        return e;
    }
};
enum class PlayerState { ordinary,excluded_pair,excluded_always,magnet_state };
struct Player {
    int field1a8=0,shield=0,collision_mode=0,ground=0,magnet_flag=0;
    int vx=0,vy=0,ground_speed=0,gravity=0,rotation=0;
    PlayerState state=PlayerState::ordinary;
};
struct Pull { bool considered=false,terrain_test=false,change_state=false,animation15=false; };
template<class Terrain>
Pull pull_player(Player& p,bool overlap,Terrain terrain) {
    Pull e;
    if(!overlap)return e;
    if((p.field1a8==4&&p.state==PlayerState::excluded_pair)||p.state==PlayerState::excluded_always) {
        p.magnet_flag=0;return e;
    }
    if(p.shield!=4)return e;
    e.considered=true;
    if(p.collision_mode!=2)p.ground=0;
    p.magnet_flag=1;
    if(p.state==PlayerState::magnet_state)return e;
    if(p.vy>-0x68000)p.vy-=2*p.gravity;
    e.terrain_test=true;
    if(terrain(p)) {
        p.ground=1;p.collision_mode=2;p.ground_speed=-p.vx;p.rotation=128;
    } else {
        e.change_state=e.animation15=true;
    }
    return e;
}
inline bool release_player(Player& p,bool overlap) {
    if(!overlap||p.magnet_flag!=1)return false;
    p.magnet_flag=0;p.ground=0;return true;
}
struct Frames { int first=-1,second=-1; };
inline Frames draw_frames(State state,int scene_timer) {
    if(state!=State::active)return {};
    return {scene_timer&3,4+(scene_timer&1)};
}
} // namespace fbz_magnet
