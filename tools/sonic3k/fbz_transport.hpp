#pragma once
#include <algorithm>
#include <cstdint>
namespace fbz_transport {
constexpr int unit=65536;
enum class LaunchState {wait,launch,retract};
struct Rider {
    int x=0,vx=0,ground_speed=0,direction=0;
    bool preserve_callback=false;
};
struct Contact {bool sound=false,request_ground_state=false;};
struct Launcher {
    int origin_x=0,motion_x=0,displacement=0,vx=0,direction=0;
    int timer=0,boost=0,active=4;
    std::uint8_t riders=0,previous_riders=0;
    LaunchState state=LaunchState::wait;
    explicit Launcher(int x=0,int dir=0):origin_x(x),motion_x(x),direction(dir){}
    void begin_contacts(){previous_riders=riders;riders=0;}
    Contact contact(Rider& p,unsigned slot,int overlap) {
        Contact e;
        if(slot>=8)return e;
        const unsigned bit=1u<<slot;
        if(overlap==1) {
            riders=static_cast<std::uint8_t>(riders|bit);
            if(state==LaunchState::wait) {
                active=2;vx=direction?-unit:unit;timer=12;boost=4;
                state=LaunchState::launch;e.sound=true;
            }
            if(state==LaunchState::retract)p.x+=displacement;
            else {
                p.x=motion_x;p.direction=direction;p.vx=0;
                p.ground_speed=std::clamp(vx,-6*unit,6*unit);
                e.request_ground_state=!p.preserve_callback;
            }
        } else if((previous_riders&bit)&&state!=LaunchState::retract) {
            p.vx=p.ground_speed=vx;
        }
        return e;
    }
    // Returns the rider bitset to which the full launch speed is applied.
    // Shared platform dispatcher owns contact/state ordering and displacement.
    std::uint8_t step() {
        if(state==LaunchState::launch) {
            if(boost-->0)vx*=2;
            if(--timer<=1){state=LaunchState::retract;return riders;}
            motion_x+=vx;
        } else if(state==LaunchState::retract) {
            motion_x+=direction?unit:-unit;
            if(motion_x==origin_x){active=4;state=LaunchState::wait;}
        }
        return 0;
    }
    void release(Rider& p,unsigned slot,std::uint8_t mask) const {
        if(slot<8&&(mask&(1u<<slot)))p.vx=p.ground_speed=vx;
    }
};
inline int floor_shift(int v,int bits) {
    const int d=1<<bits;
    return v>=0?v/d:static_cast<int>((static_cast<std::int64_t>(v)-d+1)/d);
}
struct TetherPlayer {
    int vx=0,vy=0,angle=0,ground=0,field1e0=1,field20c=0;
};
enum class SwingState {wait,swing,cooldown};
struct Tether {
    int type=0,chain_count=6,direction=0,length=0;
    int low=0,high=0,angle=0,angle_fixed=0,angular_velocity=0,timer=0;
    SwingState state=SwingState::wait;
    explicit Tether(int t=0,int count=6,int start=-512,int end=0):
        type(t),chain_count(count),direction(t==1?2:t==3?1:0),
        length(count*1024+512),low(std::min(start,end)),high(std::max(start,end)),
        angle(start),angle_fixed(start*unit){}
    bool grab(const TetherPlayer& p,int overlap) {
        if(state!=SwingState::wait||overlap!=1||p.field20c==1||p.ground!=0||p.field1e0!=1||chain_count<=0)return false;
        int source=0;
        switch(floor_shift(angle,8)&3) {
        case 0:if(p.angle<113||p.angle>143)return false;source=p.vy;break;
        case 1:if(p.angle<241||p.angle>271)return false;source=-p.vx;break;
        case 2:if(p.angle<369||p.angle>399)return false;source=-p.vy;break;
        case 3:if(p.angle>=16&&p.angle<=496)return false;source=p.vx;break;
        }
        angular_velocity=static_cast<int>(static_cast<std::int64_t>(source)*8/chain_count);
        angle_fixed=angle*unit;state=SwingState::swing;return true;
    }
    // Motion and endpoint gate only. Rider transform and actual callback
    // transitions at release are deliberately left to the engine adapter.
    bool step() {
        if(state==SwingState::cooldown) {
            if(++timer==8){timer=0;state=SwingState::wait;}
            return false;
        }
        if(state!=SwingState::swing)return false;
        angle_fixed+=angular_velocity;
        angle=floor_shift(angle_fixed,16);
        angular_velocity+=(angle>=257&&angle<=767)?-0x1800:0x1800;
        if((angular_velocity<0&&angle<=low)||(angular_velocity>=0&&angle>=high)) {
            angle=angular_velocity<0?low:high;angle_fixed=angle*unit;
            timer=0;state=SwingState::cooldown;return true;
        }
        return false;
    }
    int rider_rotation() const {return (floor_shift(angle,2)+64)&255;}
    int rider_ground_speed() const {
        return floor_shift(chain_count*angular_velocity,3);
    }
};
} // namespace fbz_transport
