#pragma once
#include "mhz_jetmobile_logic.hpp"
#include <cstdint>

namespace mhz_jetmobile {
// Collision helper at RVA 0x2944a0. Keep engine overlap and attack
// callbacks external: a body overlap alone does not count as a hit.
enum class ContactPart { body,secondary,beam };
struct DamageEvents {
    bool hit=false,hurt_player=false,sound=false,zero_scene_field=false;
    bool optional_feedback=false;
    int player_vx_delta=0;
};
struct Damage {
    int health=8,cooldown=0;
    int type=0,field4c=1,field5d=1,fieldf4=0;
    bool begin_pass() {
        if(!field4c||!field5d||type!=0)return false;
        if(cooldown>0)--cooldown;
        return health>0;
    }
    template<class Overlap,class Attack>
    DamageEvents contact(int vx_high,int scene_player_delta,bool force_zero,
                         bool feedback_available,Overlap overlap,Attack attack) {
        DamageEvents e;
        if(!field4c||!field5d||type!=0||health<=0||cooldown>0)return e;
        if(overlap(ContactPart::body)||overlap(ContactPart::secondary)) {
            if(!attack())return e;
            e.hit=e.sound=true;e.player_vx_delta=scene_player_delta;
            --health;cooldown=32;
            if(force_zero)health=0;
            if(fieldf4&&health<=0)health=1;
            if(health<=0) {
                e.zero_scene_field=true;e.optional_feedback=feedback_available;
            }
        } else if(vx_high>=2&&overlap(ContactPart::beam))e.hurt_player=true;
        return e;
    }
    // Runtime type 4 follows the linked body and uses its signed vx high
    // word, not the child object's speed. Independent of body cooldown.
    template<class Overlap>
    bool linked_beam_contact(int parent_vx_high,Overlap overlap) const {
        return field4c&&type==4&&parent_vx_high>=2&&overlap(ContactPart::beam);
    }
    // Called in the flight state before Update runs the collision pass.
    bool defeat_ready() const { return health<=0&&cooldown==1; }
};
// The first defeat pass iterates all visible type 2 objects at positive
// depth strictly below the static depth limit. Hidden objects are disabled
// too, but do not spawn debris.
struct Part {
    int type=2,depth=0;
    bool enabled=true;
    Point position{};
    int stored_x=0;
    int animation=0,frame=0,draw_group=0;
};
struct PartEvent {
    bool disabled=false,spawn=false;
    Point position{};
    int animation=0,frame=0,draw_group=0,gravity=0,ordinal=0;
};
inline PartEvent disable_part(Part& p,int depth_limit,int& spawned) {
    PartEvent e;
    if(p.type!=2||p.depth<=0||p.depth>=depth_limit)return e;
    e.disabled=true;
    if(p.enabled) {
        p.position.x=p.stored_x;
        e.spawn=true;e.position=p.position;e.animation=p.animation;
        e.frame=p.frame;e.draw_group=p.draw_group;e.gravity=0x3800;
        e.ordinal=spawned++;
    }
    p.enabled=false;
    return e;
}
struct DefeatEvents {
    bool release_players=false,change_linked_state=false,linked_animation=false;
    bool enter_defeated_state=false,invoke_immediately=false,zero_scene_field=false;
    int linked_animation_id=11,linked_resource_index=6,score_argument=1000;
};
// Shared defeat routine 0x294150. The player iteration, allocation and
// engine callbacks are performed by an adapter in the documented order.
inline DefeatEvents defeat_events(const Damage& damage,bool mode4) {
    DefeatEvents e;
    if(!damage.defeat_ready())return e;
    e.release_players=e.change_linked_state=e.linked_animation=true;
    e.enter_defeated_state=e.invoke_immediately=e.zero_scene_field=true;
    e.linked_resource_index=mode4?8:6;
    return e;
}
struct LinkedBeam {
    Point position{};
    std::uint8_t draw_group=0;
    bool follow(Point parent,std::uint8_t group,bool parent_defeat_state,
                int parent_field50,int own_fieldf0) {
        position=parent;draw_group=static_cast<std::uint8_t>(group-1);
        return parent_defeat_state&&parent_field50!=0&&own_fieldf0==63;
    }
};
} // namespace mhz_jetmobile
