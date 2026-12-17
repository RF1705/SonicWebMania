#pragma once
#include <array>
#include <cstdint>

namespace mhz_kekko {
constexpr int unit=65536;
struct Point { int x=0,y=0; };
struct Box { int left=-8,top=-10,right=8,bottom=10; };
enum class State { init,idle,inhale,exhale,wait_out,wait_reborn,destroyed };
struct Events {
    int animation=-1;
    bool advance=false,sound=false,wind=false,particle_due=false,reset=false,stop_sound=false;
};
inline int pixel_floor(int v) {
    return static_cast<int>(v>=0?v/unit:(static_cast<std::int64_t>(v)-unit+1)/unit);
}
inline int distance_pixels(int a,int b) {
    auto d=static_cast<std::int64_t>(a)-b;
    return static_cast<int>((d<0?-d:d)/unit);
}
struct Particle {
    bool spawn=false;
    Point position{},velocity{};
    int rotation_step=0;
};
constexpr std::array<std::array<Point,8>,4> offsets{{
    {{{16,40},{32,40},{48,40},{64,40},{80,40},{96,40},{112,40},{128,40}}},
    {{{16,40},{24,40},{48,72},{64,72},{80,72},{96,72},{112,72},{128,72}}},
    {{{16,40},{20,40},{24,40},{28,40},{32,40},{0,0},{0,0},{0,0}}},
    {{{16,40},{24,40},{32,40},{48,72},{64,72},{80,72},{96,72},{128,104}}}
}};
inline Particle particle(Point p,int direction,int parameter,unsigned random) {
    if(parameter<0||parameter>=4)return {};
    const auto offset=offsets[parameter][(random&28u)/4u];
    if(!offset.y)return {};
    const int sign=direction?1:-1;
    const int vx=sign*static_cast<int>(6+(random&3u));
    constexpr int vy_table[]{-384,-512,-640,-768};
    return {true,{p.x+sign*offset.x*unit,p.y+offset.y*unit},
        {vx*unit,vy_table[static_cast<unsigned>(vx)&3u]*256},direction?-32:32};
}
inline bool wind_after_particle(bool wind,bool due,const Particle& p) { return wind&&(!due||p.spawn); }
struct Wind { bool apply=false; Point displacement{}; };
inline Wind player_wind(Point p,int direction,Point player,Box frame_box,
                        unsigned player_animation,bool excluded_state,int field50) {
    // The animation exclusion is the original 16-bit mask test.
    if(((player_animation-4u)&0xffefu)==0||excluded_state)return {};
    const auto dx=static_cast<std::int64_t>(player.x)-p.x;
    if((!direction&&dx>frame_box.right*unit)||(direction==1&&dx<frame_box.left*unit))return {};
    const int x=distance_pixels(player.x,p.x),y=distance_pixels(player.y,p.y);
    if(x>=256||y>=64)return {};
    const int band=(x/16)&15;
    return {true,{(direction?16-band:band-16)*unit,field50*4*unit}};
}
struct Core {
    Point origin{},position{};
    int direction=0,parameter=0,active=4,counter=0;
    bool visible=true;
    State state=State::init;
    std::uint32_t wait_start=0;
    Core(Point p,int dir,int param):origin(p),position(p),direction(dir),parameter(param){}
    // Frame values are supplied after the original animator update.
    Events step(Point primary,int frame,int frame_count,Box idle_box={},
                std::uint32_t clock=0,bool screen_predicate=false) {
        Events e;
        switch(state) {
        case State::init:visible=true;active=2;state=State::idle;break;
        case State::idle: {
            const int py=pixel_floor(primary.y),y=pixel_floor(position.y);
            const auto dx=static_cast<std::int64_t>(primary.x)-position.x;
            if(py<y-72||py>y+72)break;
            if(direction?(dx>=idle_box.left*unit&&dx<=128*unit):
                          (dx>=-128*unit&&dx<=idle_box.right*unit)) {
                state=State::inhale;e.animation=1;
            }
            break;
        }
        case State::inhale:
            e.advance=true;
            if(frame_count>0&&frame==frame_count-1) {
                counter=0;state=State::exhale;e.animation=2;e.sound=true;
            }
            break;
        case State::exhale:
            e.advance=true;
            if(frame_count>0&&frame==frame_count-1){state=State::idle;e.animation=0;}
            else if(frame<frame_count-3) {
                e.particle_due=counter%7==0;e.wind=true;
            }
            ++counter;
            break;
        case State::wait_out:
            if(!screen_predicate){wait_start=clock;active=4;state=State::wait_reborn;}
            break;
        case State::wait_reborn:
            if(clock-wait_start>20u&&!screen_predicate) {
                state=State::init;visible=true;active=4;e.animation=0;e.reset=true;
            }
            break;
        case State::destroyed:break;
        }
        return e;
    }
    Events defeat(bool confirmed,bool mission_mode,bool reborn) {
        Events e;
        if(!confirmed||state==State::destroyed||state==State::wait_out||state==State::wait_reborn)return e;
        e.stop_sound=true;
        if(mission_mode&&reborn) {
            position=origin;visible=false;active=1;state=State::wait_out;e.reset=true;
        } else state=State::destroyed;
        return e;
    }
    bool finish_update(bool current_in_range,bool origin_in_range) {
        if(active!=2||state==State::destroyed||current_in_range||origin_in_range)return false;
        position=origin;visible=false;active=4;state=State::init;return true;
    }
};
} // namespace mhz_kekko
