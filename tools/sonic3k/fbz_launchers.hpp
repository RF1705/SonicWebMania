#pragma once
#include <array>
#include <cstdint>
namespace fbz_launchers {
constexpr int unit=65536;
struct Point {int x=0,y=0;};
struct MissileSettings {int type=0,interval=0,offset=0,direction=0,count=2,delay=16;};
struct Spawn {bool spawn=false,sound=false;int type=0,group_delta=0,direction=0;Point position{},velocity{};};
enum class LauncherState {wait,open,recoil};
struct Launcher {
    MissileSettings settings;
    Point position{};
    int timer=0,remaining=0,animation_frame=0,animation_loop=0;
    LauncherState state=LauncherState::wait;
    explicit Launcher(MissileSettings s={}):settings(s) {
        if(!settings.interval&&settings.type!=2){settings.interval=240;settings.count=2;settings.delay=16;}
    }
    // Shared stage cursor, not a random number or per-launcher counter.
    Spawn tick(int scene_timer,unsigned& cursor) {
        Spawn e;
        if(state==LauncherState::open) {
            if(--timer<0) {
                timer=settings.delay;
                constexpr std::array<int,8> drift{{0x10000,0xe000,0x12000,0x14000,0x10000,0xe000,0xc000,0xe000}};
                e={true,true,3,-1,0,position,{drift[cursor&7u],-6*unit}};
                cursor=(cursor+1)&7u;
                if(--remaining<0){state=LauncherState::wait;animation_frame=animation_loop=6;}
            }
        } else if(state==LauncherState::recoil) {
            if(--timer<=0)state=LauncherState::wait;
            else position.x+=settings.direction?0x2000:-0x2000;
        } else if(settings.interval>0) {
            if((static_cast<std::int64_t>(scene_timer)+settings.offset)%settings.interval==0) {
                if(settings.type==0) {
                    timer=41;animation_frame=animation_loop=3;state=LauncherState::open;
                } else if(settings.type==1) {
                    e={true,true,4,0,settings.direction,position,{settings.direction?4*unit:-4*unit,0}};
                    position.x+=settings.direction?-500000:500000;
                    timer=62;state=LauncherState::recoil;
                }
            }
            // HatchWait does this after the transition on even scene ticks.
            if(settings.type==0&&(scene_timer&1)==0){remaining=settings.count;timer=0;}
        }
        return e;
    }
};
enum class Flight {up,down,horizontal};
struct Missile {
    Point position{},velocity{};
    Flight state=Flight::up;
    int phase=0,frame=0;
    bool destroyed=false;
    // The full downward collision sequence remains an engine callback.
    void move() {
        if(destroyed)return;
        if(state==Flight::horizontal){position.x+=velocity.x;return;}
        position.y+=velocity.y;
        if(state==Flight::up) {
            velocity.y+=0x1800;
            if(velocity.y>=0)state=Flight::down;
            if(velocity.y>-0x1d000)position.x+=velocity.x;
        } else {
            velocity.y+=0x1000;
            if(phase==0&&frame<5)++frame;
            phase=(phase-1)&1;
            if(velocity.y<0x1d000)position.x+=velocity.x;
        }
    }
    bool visibility(bool in_range) {
        if(!in_range)destroyed=true;
        return !destroyed;
    }
};
struct SpringPlayer {int vy=0,ground=0,animation=0,saved_animation=0,field1dc=0;};
struct SpringEvents {bool launch=false,sound=false,air_state=false;};
struct FlameSpring {
    int type=0,force=0,player_ani=0,offset=0,frame=0,timer=0,vy=-10*unit;
    explicit FlameSpring(int t=0,int f=0,int a=0,int o=0):type(t%3),force(f),player_ani(a),offset(o),frame(t>2?2:0),vy((f&1)?-16*unit:-10*unit){}
    // First pass must use the original platform contact callback result.
    // Once charging, a missing eligible player cancels the charge.
    template<class Players,class Overlap>
    bool charge(Players& players,Overlap overlap) {
        bool contact=false;
        for(auto& p:players)if(overlap(p)==1&&p.vy>=0&&frame<=1) {
            if(frame==0){timer=0;frame=1;}
            contact=true;
        }
        if(frame!=1)return false;
        if(!contact){frame=0;return false;}
        return ++timer>=60;
    }
    SpringEvents launch(SpringPlayer& p,int overlap) const {
        if(frame!=1||timer<60||overlap!=1)return {};
        const auto a=static_cast<std::uint16_t>(p.animation);
        const auto diff=static_cast<std::uint16_t>(a-5);
        p.saved_animation=(((diff&0xfff9u)==0&&a!=7)||a==13)?a:5;
        p.animation=player_ani?16:17;
        p.ground=0;p.vy=p.field1dc?vy/2:vy;
        return {true,true,true};
    }
    bool fire_sound(int scene_timer) const {return frame!=1&&(scene_timer&7)==0;}
    bool fire_gate(int scene_timer) const {return frame!=1&&(scene_timer&3)==0;}
};
struct Fireball {
    Point position{};
    int vx=0;
    bool destroyed=false;
    void move(){if(!destroyed)position.x+=vx;}
    bool finish_animation(int frame,int count) {
        if(count>0&&frame==count-1)destroyed=true;
        return destroyed;
    }
};
} // namespace fbz_launchers
