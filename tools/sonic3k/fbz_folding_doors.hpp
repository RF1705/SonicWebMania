#pragma once
#include <cstdint>
namespace fbz_folding_doors {
constexpr int unit=65536;
enum class FoldState { idle,appear,vanish };
struct FoldSettings {
    int child_count=0,interval=480,offset=0,direction=0,duration=240;
};
struct FoldingPlatform {
    FoldSettings settings;
    FoldState state=FoldState::idle;
    int timer=0,frame=0,active=4,collision_mode=0;
    bool collision_callback=false;
    explicit FoldingPlatform(FoldSettings s={}):settings(s) {
        if(!settings.interval)settings.interval=480;
        if(!settings.duration)settings.duration=240;
    }
    // Synchronization is a distinct phase before the shared dispatcher.
    // The collision selection uses the frame at this phase, not the
    // potentially changed frame after the state callback.
    bool synchronize(int scene_timer) {
        if(settings.interval<=0)return false;
        int phase=static_cast<int>((static_cast<std::int64_t>(scene_timer)+settings.offset)%settings.interval);
        if(phase<0)return false; // preview rejects negative scene times
        if(phase<settings.duration) {
            active=2;timer=phase;frame=phase<=8?phase/2:4;state=FoldState::appear;
        } else if(phase<settings.duration+8) {
            active=2;timer=phase-settings.duration;frame=4-timer/2;state=FoldState::vanish;
        } else frame=0;
        collision_callback=frame==4;collision_mode=collision_callback?0:4;
        return true;
    }
    void state_step() {
        if(state==FoldState::appear) {
            ++timer;
            if(timer%2==0&&frame<4)++frame;
            if(timer==settings.duration)state=FoldState::vanish;
        } else if(state==FoldState::vanish) {
            --timer;
            if(timer%2==0&&frame>0)--frame;
            if(frame==0){active=4;state=FoldState::idle;}
        }
    }
};
struct Point {int x=0,y=0;};
struct DoorSettings {int type=0,button_tag=0,auto_open=0,direction=0,close=0,mirror=0;};
enum class DoorState {wait,opening,open,closing};
struct DoorEvents {bool sound=false,process_animator=false,opened=false,closed=false;};
struct Door {
    DoorSettings settings;
    Point position{},velocity{};
    int speed=0,direction=0,active=4,timer=0,frame=0;
    DoorState state=DoorState::wait;
    explicit Door(DoorSettings s={}):settings(s),direction(s.direction) {
        if(vertical()) {speed=direction?unit:-unit;direction*=2;}
        else speed=direction?-unit:unit;
    }
    bool vertical() const {return settings.type==0||settings.type==3;}
    int travel() const {return settings.type>=2?128:64;}
    int draw_direction() const {return settings.mirror?direction^(vertical()?2:1):direction;}
    void start() {timer=travel();active=2;state=DoorState::opening;}
    // Called after the shared platform dispatcher, for the primary player.
    bool proximity(Point player,bool eligible) {
        if(state!=DoorState::wait||!eligible||!settings.auto_open||settings.type<0||settings.type>3)return false;
        const std::int64_t dx=static_cast<std::int64_t>(player.x)-position.x;
        const std::int64_t dy=static_cast<std::int64_t>(player.y)-position.y;
        const auto axis=vertical()?dx:dy,other=vertical()?dy:dx;
        if(other<=-64*unit||other>=64*unit)return false;
        if(settings.auto_open==1 ? (axis>=0||axis<=-64*unit) : (axis<=0||axis>=64*unit))return false;
        start();return true;
    }
    DoorEvents step(bool button_pressed=false) {
        DoorEvents e;
        switch(state) {
        case DoorState::wait:
            if(button_pressed){start();e.sound=true;}
            velocity={};
            break;
        case DoorState::opening:
            e.process_animator=true;
            if(vertical()){velocity.y=speed;position.y+=speed;}
            else {velocity.x=speed;position.x+=speed;}
            if(--timer<=0) {
                if(settings.close==0)active=4;
                else timer=180;
                state=DoorState::open;e.opened=true;
            }
            break;
        case DoorState::open:
            if(settings.close==1&&--timer<=0){timer=travel();state=DoorState::closing;}
            velocity={};
            break;
        case DoorState::closing:
            if(--frame<0)frame=7;
            // Original velocity field retains the opening speed even
            // while the internal position is moved in reverse.
            if(vertical()){velocity.y=speed;position.y-=speed;}
            else {velocity.x=speed;position.x-=speed;}
            if(--timer<=0){active=4;state=DoorState::wait;e.closed=true;}
            break;
        }
        return e;
    }
};
} // namespace fbz_folding_doors
