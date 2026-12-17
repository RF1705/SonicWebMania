#pragma once
#include "lbz_beam_parts.hpp"

namespace lbz_beam {

struct Point {
    std::int64_t x=0,y=0;
};

// One update of the original shared boss state, before body movement.
// The engine supplies its signed 256-angle sine/cosine lookup functions
// (amplitude 256), and the animation frame before ProcessAnimation.
struct SpikeOrbit {
    std::uint8_t angle=0,flip=0;
    Point position{};
    bool initialized=false;

    template<typename Cos256,typename Sin256>
    void advance(const Core& parent,int frame,int frame_count,Cos256 cos256,Sin256 sin256) {
        if(frame_count<=0||frame<0||frame>=frame_count)
            throw std::invalid_argument("Invalid spike animation frame");
        const auto next=static_cast<std::uint8_t>(angle-1);
        const int c=cos256(next),s=sin256(next);
        if(c<-256||c>256||s<-256||s>256)
            throw std::invalid_argument("Invalid RSDK trigonometric sample");
        angle=next;
        // The PE multiplies the integer lookup samples by 8192; do not
        // left-shift signed negative values in portable C++.
        position={parent.x+std::int64_t(c)*8192,
                  parent.y-20*unit+std::int64_t(s)*8192};
        if(frame==frame_count-1)flip=static_cast<std::uint8_t>((flip+1)&3);
        initialized=true;
    }

    static constexpr Box hitbox() {return {-6,-6,6,6};}
    // The stored pose is also the original defeat debris spawn anchor.
    Debris detach(const Core& parent,int frame) const {
        if(!initialized)throw std::logic_error("Spike pose not computed");
        return Debris(defeat_parts.back(),parent,position.x,position.y,frame);
    }
};

enum class ContactKind { attack_core, damage_segment, lower_special, spike };
struct ContactRegion {
    ContactKind kind=ContactKind::attack_core;
    Point center{};
    Box local{};
};

struct ContactLayout {
    ContactRegion core;
    std::array<ContactRegion,4> regions{};
    unsigned count=0;
};

// Reconstruct only the ordered hitbox geometry of the original shared
// update. The original tries core contact first, conditionally checks
// lower sections if that fails, and checks the spike separately. The
// lower_special region uses a different engine callback; do not silently
// translate it into generic damage. The caller handles Player arbitration.
inline ContactLayout collision_layout(const Core& parent,const SpikeOrbit& spike) {
    if(!spike.initialized)throw std::logic_error("Spike pose not computed");
    ContactLayout layout{{ContactKind::attack_core,{parent.x,parent.y},{-24,-24,24,24}},{},0};
    std::int64_t y=parent.y+8*unit;
    auto append=[&](ContactKind kind) {
        layout.regions[layout.count++]={kind,{parent.x,y},{-32,-24,32,24}};
        y+=40*unit;
    };
    if(parent.hp>5)append(ContactKind::damage_segment);
    if(parent.hp>1)append(ContactKind::damage_segment);
    if(parent.hp>0) {
        append(ContactKind::damage_segment);
        append(ContactKind::lower_special);
        // Keep the spike separate from the conditional body chain below.
    }
    return layout;
}

inline ContactRegion spike_region(const SpikeOrbit& spike) {
    if(!spike.initialized)throw std::logic_error("Spike pose not computed");
    return {ContactKind::spike,spike.position,SpikeOrbit::hitbox()};
}

inline bool overlaps(const ContactRegion& r,Box player) {
    const auto x=Core::pixel(r.center.x),y=Core::pixel(r.center.y);
    return player.left<x+r.local.right&&player.right>x+r.local.left&&
           player.top<y+r.local.bottom&&player.bottom>y+r.local.top;
}
}
