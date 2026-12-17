#pragma once
#include <cstdint>
#include <cstdlib>
#include <stdexcept>
#include <vector>

namespace mhz_vinetrap {
constexpr std::int64_t unit=65536;
struct Point {std::int64_t x=0,y=0;};
struct Segment {Point position;int animation;};
enum class Phase {idle,attached,retract};
struct Player {
    Point position{};
    std::int64_t ground_speed=0,vertical_offset=0;
    int animation=0;
    bool grounded=false,excluded_state=false,special_state=false,
         no_vertical_offset=false;
};
struct Event {bool attached=false,retract=false,returned=false,vertical_probe=false;};
inline std::int64_t floor_pixel(std::int64_t n) {
    return n>=0?n/unit:-((-n+unit-1)/unit);
}
inline std::int64_t floor256(std::int64_t n) {
    return n>=0?n/256:-((-n+255)/256);
}

struct Core {
    Point origin,tip;
    std::int64_t vx=0,vy=0;
    int count,player_slot=-1;
    Phase phase=Phase::idle;
    explicit Core(Point p,int n):origin(p),tip(p),count(n) {
        if(n<4||n>255)throw std::invalid_argument("Unsupported VineTrap count");
    }
    Event attach(int slot,bool eligible,bool overlap) {
        Event e;
        if(phase==Phase::idle&&eligible&&overlap&&slot>=0) {
            player_slot=slot;phase=Phase::attached;e.attached=true;
        }
        return e;
    }
    // Draw uses signed division of the complete fixed-point delta.
    std::vector<Segment> segments() const {
        std::vector<Segment> out;
        const Point step{(tip.x-origin.x)/count,(tip.y-origin.y)/count};
        Point p=origin;
        for(int i=0;i<count;++i) {
            out.push_back({p,i?1:0});
            p.x+=step.x;p.y+=step.y;
        }
        out.push_back({p,2});return out;
    }
    // State_Attached: the two engine lookup samples and the actual
    // player movement/collision helper are supplied by the adapter.
    template<class Angle,class Cos,class Sin,class Move>
    Event tick_attached(Player& p,Angle angle,Cos cos,Sin sin,Move move) {
        if(phase!=Phase::attached)throw std::logic_error("VineTrap not attached");
        Event e;
        if(player_slot<0){phase=Phase::idle;return e;}
        if(p.excluded_state)return e;
        const auto dx=(origin.x-p.position.x)*(count/4);
        const auto dy=origin.y-p.position.y;
        const auto a=angle(dx,dy);
        const auto distance=std::abs(floor_pixel(dx));
        const auto mx=distance*cos(a)*4,my=distance*sin(a)*2;
        const bool was_grounded=p.grounded;
        move(p,Point{mx,0});
        p.grounded=was_grounded;
        if(was_grounded) {
            const auto sign=p.ground_speed<0?-1:1;
            auto speed=std::abs(p.ground_speed);
            if(speed>2*unit) {
                speed-=0x100;
                if(std::abs(floor256(mx))*256>speed)speed/=2;
            }
            p.ground_speed=speed*sign;
        } else if(!p.special_state&&p.animation!=17) {
            move(p,Point{0,std::abs(my)});e.vertical_probe=true;
        }
        tip=p.position;
        if(!p.no_vertical_offset)tip.y+=p.vertical_offset;
        if(p.animation==15&&std::abs(floor_pixel(p.ground_speed))>6&&
           distance>=count*32-32) {
            phase=Phase::retract;vx=0;vy=-6*unit;e.retract=true;
        }
        return e;
    }

    // State_Retract: compare the previous tip, not the integrated tip.
    // The PE replaces only the integer word of horizontal velocity.
    Event tick_retract() {
        if(phase!=Phase::retract)throw std::logic_error("VineTrap not retracting");
        const auto old=tip;
        tip.x+=vx;tip.y+=vy;
        if(old.x!=origin.x) {
            vx=vx-floor_pixel(vx)*unit+(old.x>origin.x?-3:3)*unit;
            if(old.x>origin.x?tip.x<=origin.x:tip.x>=origin.x) {
                vx=0;tip.x=origin.x;
            }
        }
        if(old.y!=origin.y) {
            vy+=old.y>origin.y?-0x3800:0x3800;
            if(old.y>origin.y?tip.y<=origin.y:tip.y>=origin.y) {
                vy=0;tip.y=origin.y;
            }
        }
        Event e;
        if(tip.x==origin.x&&tip.y==origin.y) {
            vx=vy=0;phase=Phase::idle;player_slot=-1;e.returned=true;
        }
        return e;
    }
};
}
