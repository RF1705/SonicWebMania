#pragma once
#include "mhz_heyho_later_logic.hpp"
#include <cstdint>

namespace mhz_heyho {
struct ReturnEvents {
    bool advance=true,launch_sound=false,attach_sound=false;
    bool restore_parent_animation=false,increment_parent_timer=false;
    bool hide_head=false,parent_debris=false;
};
inline int pixel_floor_head(int v) {
    return static_cast<int>(v>=0?v/unit:(static_cast<std::int64_t>(v)-unit+1)/unit);
}
inline int replace_pixel_head(int v,int pixel) {
    return pixel*unit+static_cast<int>(static_cast<unsigned>(v)&0xffffu);
}
struct HeadReturn : HeadFall {
    int draw_group=0,frame_index=0;
    bool hidden=false;
    // The caller supplies the linked parent's position, group and current
    // animation metadata. The signed frame field is read at frame +0xa.
    // These are the phases following the two terrain impacts.
    ReturnEvents return_step(Point parent,int parent_group,int frame_field,
                             int frame_count,bool parent_exploding=false) {
        ReturnEvents e;
        if(hidden||phase<2){e.advance=false;return e;}
        if(parent_exploding) {
            hidden=true;e.parent_debris=e.hide_head=true;
            return e;
        }
        switch(phase) {
        case 2:
        case 3:
        case 4:
            if(phase==3)position.y-=2*unit;
            if(++timer>=32) {
                if(phase==4)draw_group=(parent_group+1)&255;
                ++phase;timer=0;
            }
            break;
        case 5: {
            const int target=replace_pixel_head(parent.x,pixel_floor_head(parent.x)-6);
            position.y-=unit;
            ++phase;
            velocity.x=static_cast<int>((static_cast<std::int64_t>(target)-position.x)/97);
            velocity.y=-3*unit;
            e.launch_sound=true;
            break;
        }
        case 6: {
            velocity.y+=0x1000;
            if(velocity.y<0)break;
            const int base=parent.y-5*unit;
            const int target_y=replace_pixel_head(base,pixel_floor_head(base)+frame_field/2);
            if(static_cast<std::int64_t>(position.y)+velocity.y>=target_y) {
                const int limit=frame_count/2+1;
                if(frame_index>=limit)frame_index=limit;
                position.y=target_y;velocity.y=0;
                const int target_x=parent.x-10*unit;
                if(velocity.x<0||position.x>=target_x) {
                    position.x=target_x;velocity={};hidden=true;
                    e.hide_head=e.restore_parent_animation=e.increment_parent_timer=e.attach_sound=true;
                }
            }
            jet_field=1;
            break;
        }
        default: break;
        }
        return e;
    }
    void integrate() {
        position.x+=velocity.x;position.y+=velocity.y;
    }
};

struct EndEvents {
    bool advance=false,hide_body=false,spawn_debris=false,impact_callback=false;
    bool scene_callback=false,conditional_global_callback=false,destroy=false;
};
struct ExplodeSequence {
    int timer=0;
    bool hidden=false,destroyed=false;
    // State at 0x290740. The actual engine callbacks and debris allocation
    // are intentionally not performed here.
    EndEvents step(int type,int animation,bool global_predicate) {
        EndEvents e;
        if(destroyed)return e;
        if(type!=0) {destroyed=true;e.destroy=true;return e;}
        e.advance=animation==6||animation==9;
        if(++timer==64) {
            hidden=true;e.hide_body=e.spawn_debris=e.impact_callback=true;
        }
        if(timer>=184) {
            e.scene_callback=true;e.conditional_global_callback=global_predicate;
            destroyed=true;e.destroy=true;
        }
        return e;
    }
};
// The explosion loop conditionally discards frame ID 53 for the headless
// body (animations 3 and 9). Separate head debris retains only that ID.
inline bool body_debris_kept(int animation,int frame_id) {
    return !((animation==3||animation==9)&&frame_id==53);
}
inline bool head_debris_kept(int frame_id) { return frame_id==53; }
} // namespace mhz_heyho
