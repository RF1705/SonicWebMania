#pragma once
#include <array>
#include <cstdint>

namespace fbz_propeller {
constexpr int unit=65536;
struct Point { int x=0,y=0; };
struct Box { int left,top,right,bottom; };
inline int floor_div16(std::int64_t n) {
    return static_cast<int>(n>=0?n/16:(n-15)/16);
}
struct Player {
    Point position{},velocity{};
    int ground_speed=0,ground=0,animation=0,group=0;
    int field140=0;
    bool field36c=false,up=false,down=false,left=false,jump=false;
};
struct FanEvents {
    bool lift=false,sound=false,hurt=false,air_state=false;
    int animation=-1;
};
struct Fan {
    Point position{};
    int enabled=0;
    Box lift_box{-104,-64,104,-8},sound_box{-104,-96,104,-8};
    std::uint8_t sounded=0;
    // The engine trigonometric helper's signed output is an input.
    void update_boxes(int wave) {
        lift_box.top=floor_div16(wave)-64;
    }
    // Call after animator processing. Overlap results are those of the
    // separate lift, sound and current harmful-frame collision calls.
    FanEvents contact(Player& p,unsigned slot,int lift_overlap,int sound_overlap,int harmful_overlap) {
        FanEvents e;
        if(p.animation!=39&&p.animation!=22&&enabled==1&&lift_overlap==1) {
            e.lift=e.air_state=true;e.animation=30;
            p.ground=0;p.velocity.y=0;
            p.position.y+=floor_div16(static_cast<std::int64_t>(position.y)+lift_box.top*unit-p.position.y);
        }
        if(slot<8) {
            const unsigned bit=1u<<slot;
            if(sound_overlap!=1)sounded=static_cast<std::uint8_t>(sounded&~bit);
            else if(!(sounded&bit)&&e.lift) {
                sounded=static_cast<std::uint8_t>(sounded|bit);e.sound=true;
            }
        }
        e.hurt=harmful_overlap==1;
        return e;
    }
    static bool special_harmful_box(int animation) {return animation==39;}
};
struct ShaftEvents {
    bool attach=false,release=false,sound=false,air_state=false,shaft_state=false;
    int animation=-1;
};
struct Shaft {
    Point position{};
    int size=28;
    std::uint32_t attached=0;
    std::array<int,32> cooldown{};
    Box box() const {return {-8,-size,8,size};}
    // Original has a per-slot bitset and cooldown. The bounded arrays
    // here reject out-of-range slot IDs rather than aliasing memory.
    ShaftEvents contact(Player& p,unsigned slot,int overlap,int scene_group) {
        ShaftEvents e;
        if(slot>=cooldown.size())return e;
        const std::uint32_t bit=std::uint32_t(1)<<slot;
        if(!(attached&bit)) {
            if(p.animation==22)return e;
            if(cooldown[slot]!=0){--cooldown[slot];return e;}
            if(overlap!=1)return e;
            attached|=bit;e.attach=e.sound=e.shaft_state=true;e.animation=39;
            p.velocity={};p.ground_speed=0;p.ground=0;
            p.position.x=position.x;
            const int old=p.position.y;
            const int lo=position.y+(9-size)*unit,hi=position.y+(size-9)*unit;
            if(old<lo)p.position.y=lo;
            if(old>hi)p.position.y=hi;
            return e;
        }
        if(overlap!=1) {
            attached&=~bit;cooldown[slot]=30;e.release=true;
            e.air_state=p.animation!=22;return e;
        }
        if(p.up&&p.position.y>position.y+(8-size)*unit)p.position.y-=unit;
        if(p.down&&p.position.y<position.y+(size-8)*unit)p.position.y+=unit;
        if(p.jump) {
            attached&=~bit;cooldown[slot]=30;
            p.velocity={p.left?-16*unit:16*unit,-unit};
            p.group=scene_group;e.release=e.air_state=true;e.animation=15;
        }
        return e;
    }
    // LateUpdate changes draw group only for currently attached players.
    void late(Player& p,unsigned slot,int scene_group) const {
        if(slot<32&&(attached&(std::uint32_t(1)<<slot)))
            p.group=static_cast<std::uint8_t>(scene_group-(p.field140>(p.field36c?5:2)?3:0));
    }
};
} // namespace fbz_propeller
