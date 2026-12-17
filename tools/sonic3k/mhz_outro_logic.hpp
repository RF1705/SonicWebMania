#pragma once
#include <algorithm>
#include <cstdint>
namespace mhz_outro {
constexpr int unit=65536;
struct Point { int x=0,y=0; };
inline int signed_word(int v) {
    unsigned w=static_cast<unsigned>(v)&65535u;
    return w>=32768?static_cast<int>(w)-65536:static_cast<int>(w);
}
inline int pixel(int v) {
    return static_cast<int>(v>=0?v/unit:(static_cast<std::int64_t>(v)-unit+1)/unit);
}
struct Settings {
    int layer=7,front_size=16,prop_count=8,prop_spacing=256;
    Point player_target{1633*unit,0};
};
inline int first_prop(const Settings& s,int layer_width,int frame_field) {
    return signed_word((s.front_size-layer_width)*8-frame_field);
}
struct Events { bool advance=false,spawn=false; Point spawn_position{}; int spawn_vx=0; };
struct Core {
    Settings settings{};
    Point position{},origin{},velocity{};
    bool spawned=false;
    int hover_step=0x2800,hover_limit=0x80;
    void init() { origin=position;velocity={unit,0};spawned=false; }
    // State at 0x2b47f0, verified acceleration and one-shot spawn fragment.
    // screen_extent is the actual engine screen field +0x96010.
    Events step(int layer_width,int frame_field,int screen_x,int screen_y,int screen_extent) {
        Events e;e.advance=true;
        velocity.x=std::min(velocity.x+0xc0,3*unit);
        if(!spawned) {
            int edge=signed_word(first_prop(settings,layer_width,frame_field)+pixel(position.x));
            if(settings.prop_count>1)
                edge=signed_word(edge+(settings.prop_count-1)*settings.prop_spacing);
            if(edge>=screen_x+screen_extent) {
                spawned=true;e.spawn=true;
                e.spawn_position={signed_word(screen_x-32)*unit,signed_word(screen_y+64)*unit};
                e.spawn_vx=3*unit;
            }
        }
        return e;
    }
    void integrate() {position.x+=velocity.x;position.y+=velocity.y;}
};
struct Player {
    Point position{},velocity{};
    int index=0,phase=0,timer=0,ground_speed=0,target_offset=0;
};
inline int approach_target(const Core& c,int index) {
    return c.origin.x+c.settings.player_target.x-index*24*unit;
}
inline bool approach(Player& p,const Core& c) {
    if(p.phase!=0)return false;
    int target=approach_target(c,p.index);
    if(p.position.x<target)return false;
    p.position.x=target;p.phase=1;p.timer=0;p.velocity.x=0;p.ground_speed=0;
    return true;
}
inline bool select_prop(Player& p,const Core& c,int layer_width,int frame_field) {
    if(p.phase!=1)return false;
    if(++p.timer<1)return false;
    int offset=first_prop(c.settings,layer_width,frame_field);
    for(int i=0;i<c.settings.prop_count;++i) {
        if(p.position.x<=c.position.x+offset*unit) {
            offset=signed_word(offset-c.settings.prop_spacing);break;
        }
        offset=signed_word(offset+c.settings.prop_spacing);
    }
    p.target_offset=offset*unit-p.index*64*unit;
    p.phase=2;p.timer=0;return true;
}
inline int relative_target(const Player& p,const Core& c) {
    return c.position.x-16*unit+p.target_offset;
}
} // namespace mhz_outro
