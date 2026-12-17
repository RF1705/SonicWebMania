#pragma once
#include "mhz_jetmobile_logic.hpp"
#include <cstdint>

namespace mhz_jetmobile {
// Partial State_AutoScroll (RVA 0x2955a0). Fields with unknown
// engine semantics keep their original offsets in the portable model.
struct ScrollScreen { int x=0,width=320,field10=0; };
inline int scroll_pixel(int value) {
    return static_cast<int>(value>=0?value/unit:(static_cast<std::int64_t>(value)-unit+1)/unit);
}
inline int scroll_replace_pixel(int value,int pixel) {
    // Replace the signed high word, retaining the fractional low word.
    const auto high=static_cast<std::uint32_t>(pixel)&0xffffu;
    const auto bits=(high<<16)|(static_cast<std::uint32_t>(value)&0xffffu);
    return static_cast<int>(static_cast<std::int64_t>(bits)-(bits>=0x80000000u?0x100000000LL:0LL));
}
struct ScrollEvents {
    bool started=false,lookup_markers=false,load_pillar=false,register_slot=false,finished=false;
};
struct Scroll {
    int x=0,subtype=3,active=0,phase=0,scene_delta=0;
    int origin_x=0,offset_x=0,offset_y=0,static50=0,static54=0;
    ScrollEvents advance(ScrollScreen screen,bool mode4,int linked_marker_x) {
        ScrollEvents e;
        if(!active) {
            const int midpoint=screen.x+screen.width/2;
            if(midpoint<scroll_pixel(x))return e;
            active=1;x=scroll_replace_pixel(x,midpoint);
            scene_delta=(subtype+(mode4?1:0))*unit;
            static50=origin_x+offset_x;static54=offset_y;
            e.started=e.lookup_markers=e.load_pillar=true;
        }
        x=scroll_replace_pixel(x,scroll_pixel(x)+subtype+(phase<=0&&mode4?1:0));
        if(phase<=0&&scroll_pixel(x)>=linked_marker_x-screen.field10+32)e.register_slot=true;
        return e;
    }
    // Called in the player-iteration branch after the movement callback,
    // not unconditionally from advance().
    ScrollEvents finish(ScrollScreen screen) {
        ScrollEvents e;
        if(phase==3&&scroll_pixel(x)>=screen.x+screen.width+96) {
            x=scroll_replace_pixel(0,screen.x+screen.width+96);
            subtype=0;phase=4;scene_delta=0;e.finished=true;
        }
        return e;
    }
};
struct ScrollPlayerFields {
    int left=0,right=0,field190=0,field1a0=0;
};
inline void update_bounds(ScrollPlayerFields& b,int phase,int scroll_x,int width) {
    if(phase>=4)return;
    b.left=scroll_pixel(scroll_x)-width/2;
    if(phase<3)b.right=scroll_pixel(scroll_x)+width/2;
    b.field190=(b.left+24)*unit;
    if(phase==0)b.field1a0=(b.right-16)*unit;
}
struct ScrollCorrection {
    bool move=false;
    int delta_x=0,field34=0;
};
inline ScrollCorrection player_correction(int scroll_x,int player_x,int slot,int field34,int cap) {
    const auto edge=static_cast<std::int64_t>(scroll_x)+(2LL-slot)*16*unit;
    if(player_x<=edge)return {false,0,field34};
    return {true,static_cast<int>(edge-player_x),field34>cap?cap:field34};
}
inline bool update_right_after_movement(ScrollPlayerFields& b,int& phase,int player_x,int field19e) {
    if(phase!=1&&phase!=2)return false;
    const int limit=scroll_pixel(player_x)-32+field19e;
    if(b.right<limit)return false;
    b.right=limit;phase=3;return true;
}
} // namespace mhz_jetmobile
