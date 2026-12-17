#pragma once
#include <array>
#include <cstddef>
#include <cstdint>

namespace mhz_tonba {
constexpr int unit=65536;
struct Point { int x=0,y=0; };
struct Segment { Point position{}; int flip=0; };
struct Motion {
    Point origin{}, body{};
    std::array<Segment,7> tail{};
    int direction=0, distance=64, speed=4;
    int horizontal_phase=0, vertical_phase=0;
    int body_animation=0;
    bool alive=true;

    // The editor path defaults both serialized fields if speed is zero.
    // Runtime Create retains the serialized values.
    Motion(Point p, std::uint8_t dir, std::uint8_t dist, std::uint8_t spd, bool editor_defaults=false)
        : origin(p),body(p),direction(dir),distance(editor_defaults&&!spd?64:dist),
          speed(editor_defaults&&!spd?4:spd) {
        reset();
    }
    void reset() {
        body=origin;
        horizontal_phase=vertical_phase=direction?512:0;
        body_animation=direction?1:0;
    }
    // Lookup callbacks correspond to engine API +0x138 and +0x108.
    // State_Init selects last body frame, then immediately invokes State_Move.
    // Animator frame/timer processing belongs to the engine adapter.
    template<class X, class Y>
    bool tick(X x_lookup,Y y_lookup) {
        if(!alive)return false;
        horizontal_phase=(horizontal_phase+2*speed)&1023;
        const int v=vertical_phase;
        const bool slow=(v>=226&&v<=286)||(v>=738&&v<=798);
        vertical_phase=(v+(slow?speed/2:speed))&1023;
        body={origin.x+x_lookup(horizontal_phase+64)*3072,
              origin.y+y_lookup(vertical_phase)*distance*64};
        for(std::size_t i=0;i<tail.size();++i) {
            const int offset=13*static_cast<int>(i);
            const int hp=horizontal_phase-25+offset;
            const int vp=vertical_phase-103+offset;
            tail[i]={{origin.x+x_lookup(hp)*3072,
                      origin.y+y_lookup(vp)*distance*64},
                     ((vp+256)&1023)<512?2:0};
        }
        const int next=((vertical_phase+256)&1023)<512?0:1;
        const bool changed=next!=body_animation;
        body_animation=next;
        return changed;
    }
    // The original checks the current entity and the saved origin separately.
    // Reinitialization happens after animation and collision processing.
    bool reset_if_inactive(bool body_on_screen,bool origin_in_range) {
        if(!alive||body_on_screen||origin_in_range)return false;
        reset();
        return true;
    }
};

inline int pixel_floor(int v) {
    return v>=0?v/unit:static_cast<int>((static_cast<std::int64_t>(v)-unit+1)/unit);
}
inline bool tail_can_hurt(Point body,Point segment) {
    const int dy=pixel_floor(segment.y)-pixel_floor(body.y);
    return dy<=-16||dy>=16;
}
struct ContactResult { bool destroyed=false; int hurt_calls=0; };
// Engine contact and defeat functions must be supplied by the adapter.
// On successful body break, emit the seven tail debris in original order.
template<class TailOverlap,class Hurt,class Debris>
ContactResult contact(Motion& m,bool body_overlap,bool break_confirmed,
                      TailOverlap tail_overlap,Hurt hurt,Debris debris) {
    ContactResult result;
    if(!m.alive)return result;
    if(body_overlap) {
        if(break_confirmed) {
            for(std::size_t i=0;i<m.tail.size();++i)
                debris(m.tail[i],i==0,0x3800);
            m.alive=false;
            result.destroyed=true;
        }
        return result;
    }
    for(const auto& segment:m.tail) {
        if(tail_can_hurt(m.body,segment.position)&&tail_overlap(segment.position)) {
            hurt(segment.position);
            ++result.hurt_calls;
        }
    }
    return result;
}
} // namespace mhz_tonba
