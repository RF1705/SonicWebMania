#pragma once
#include "mhz_jetmobile_logic.hpp"
#include <array>
#include <cstdint>

namespace mhz_jetmobile {
inline int high_word(int v) {
    return static_cast<int>(v>=0?v/unit:(static_cast<std::int64_t>(v)-unit+1)/unit);
}
struct FallEvents { bool remove_scene_type7=false,destroy=false; int global_phase=-1; };
struct SpecialFall {
    Point position{},velocity{};
    bool destroyed=false;
    // 0x2951e0: integration precedes acceleration; the crossing uses
    // old and new signed integer high words of vy.
    FallEvents tick(int screen_y,int screen_height) {
        FallEvents e;
        if(destroyed)return e;
        position.x+=velocity.x;position.y+=velocity.y;
        const int old=high_word(velocity.y);
        velocity.y+=0x3800;
        e.remove_scene_type7=old<2&&high_word(velocity.y)>=2;
        if(high_word(position.y)>=screen_y+screen_height+32) {
            e.global_phase=5;e.destroy=true;destroyed=true;
        }
        return e;
    }
};
struct Background {
    Point position{};
    int stored_x=0,field50=0;
    std::uint8_t visible=1;
    // 0x295e80: use original unshifted x only for player contact.
    // The overlap callback sees this temporary position; preserve the
    // display position even if engine contact modifies both coordinates.
    template<class Players,class Overlap,class Contact>
    int contacts(const Players& players,Overlap overlap,Contact contact) {
        if(field50==0||visible!=1)return 0;
        const Point saved=position;
        position.x=stored_x;
        int n=0;
        for(const auto& player:players) {
            if(overlap(player,position)){contact(player,position);++n;}
        }
        position=saved;
        return n;
    }
};
enum class Animator { primary,secondary,beam,temporary_dish };
struct DrawPlan {
    std::array<Animator,3> order{};
    unsigned count=0;
    bool palette_swap=false;
};
// 0x294c30: only the simple draw branches are represented. Type 1
// needs the repeated coil plan below and an external temporary animator.
inline DrawPlan draw_plan(int type,int vx_high,int parent_vx_high,bool scene_bit,
                          bool own_flash,bool parent_flash) {
    DrawPlan d;
    d.palette_swap=own_flash||parent_flash;
    auto push=[&](Animator a){d.order[d.count++]=a;};
    switch(type) {
    case 0:
        push(Animator::primary);push(Animator::secondary);
        if(vx_high>=2&&!scene_bit)push(Animator::beam);
        break;
    case 2:case 3:push(Animator::primary);break;
    case 4:
        push(Animator::primary);
        if(parent_vx_high>=2&&scene_bit)push(Animator::beam);
        break;
    default:break;
    }
    return d;
}
struct CoilDraw { Point position{}; int frame=0; };
inline std::array<CoilDraw,3> coil_draws(Point start,Point offset,int frame,int frame_count) {
    std::array<CoilDraw,3> out{};
    for(auto& d:out) {
        d={start,frame};
        start.x+=offset.x;start.y+=offset.y;
        frame+=frame_count/2;
        if(frame>frame_count-1)frame-=frame_count;
    }
    return out;
}
inline Point background_draw_position(Point current,int stored_x) {return {stored_x,current.y};}
// 0x297a90 pre-state player bounds copy (type 0, static +0x30==0).
struct PreBounds { int field190=0,field1a0=0; };
inline PreBounds initial_player_bounds(int left,int right) {
    return {left*unit,(right-14)*unit};
}
} // namespace mhz_jetmobile
