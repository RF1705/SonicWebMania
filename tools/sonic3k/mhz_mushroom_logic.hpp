#pragma once
#include <array>
#include <cstdint>
#include <stdexcept>

namespace mhz_mushroom {
constexpr int unit=65536;
constexpr int compress_frame_id=50,release_frame_id=49;
struct Box {int left,top,right,bottom;};
constexpr Box original_hitbox{-16,-8,16,2};

inline int rebound(int incoming) {
    // The PE replaces the high word of 0x66000 with 7 or 8, retaining
    // the fractional 0x6000. The comparison is signed and inclusive.
    return incoming<=0x66000?-0x66000:
           incoming<=0x76000?-0x76000:-0x86000;
}
struct Player {
    unsigned index;
    int vy;
    bool grounded;
};
struct Contact {
    bool check=false,nudge=false,save_velocity=false,start_bounce=false;
    bool clear_fields=false,release=false,sound=false;
    Box box=original_hitbox;
    int new_vy=0;
};
struct Core {
    int variant;
    bool ignore;
    std::uint8_t touching=0;
    std::array<int,4> incoming{};
    explicit Core(int ani_id,bool ignored=false):variant(ani_id),ignore(ignored) {
        if(variant<0||variant>1)throw std::invalid_argument("Unknown Mushroom aniID");
    }
    int idle_animation() const {return 2*variant;}
    int bounce_animation() const {return idle_animation()+1;}
    bool tracked(unsigned i) const {
        if(i>=incoming.size())throw std::invalid_argument("Unknown player index");
        return (touching&(1u<<i))!=0;
    }
    // Called before the original Player collision helper. At frame ID
    // 50, the adapter must perform the engine's -4px collision move,
    // refresh the player snapshot, then test the adjusted rectangle.
    Contact inspect(Player p,int animation,int frame_id) const {
        Contact c;
        if(ignore)return c;
        const bool was=tracked(p.index);
        if(was&&animation==bounce_animation()&&(frame_id==compress_frame_id||frame_id==release_frame_id)) {
            c.box.top-=4;
            c.nudge=frame_id==compress_frame_id;
        }
        c.check=p.vy>=0&&(was||!p.grounded);
        return c;
    }
    // Apply after the nudge (if requested) and confirmed top collision.
    // incoming_vy is sampled BEFORE the collision helper changes vy.
    Contact resolve(Player p,int incoming_vy,int animation,int frame_id,bool top_contact) {
        Contact c=inspect(p,animation,frame_id);
        if(ignore)return c;
        const auto mask=static_cast<std::uint8_t>(1u<<p.index);
        if(p.vy<0) {
            touching&=static_cast<std::uint8_t>(~mask);
            incoming[p.index]=0;
            return c;
        }
        if(!c.check||!top_contact)return c;
        const bool was=tracked(p.index);
        if(!was){incoming[p.index]=incoming_vy;c.save_velocity=true;}
        c.clear_fields=true;
        if(animation==idle_animation())c.start_bounce=true;
        else if(was&&animation==bounce_animation()&&frame_id==release_frame_id) {
            c.release=c.sound=true;c.new_vy=rebound(incoming[p.index]);
        }
        touching|=mask;
        return c;
    }
    // Called after the engine has processed the animator for this pass.
    int after_animation(int animation,int frame_index,int frame_count) const {
        if(frame_count<=0||frame_index<0||frame_index>=frame_count)
            throw std::invalid_argument("Invalid Mushroom animation frame");
        return !ignore&&animation==bounce_animation()&&frame_index==frame_count-1?
            idle_animation():animation;
    }
    void reset(){touching=0;incoming.fill(0);}
};

// The original Update calls the contact/animation helper twice, once
// after moving the entity. The adapter supplies the verified state,
// player collision, and animation operations; do not guess their timing.
template<class State,class Move,class Pass>
void update(State state,Move move,Pass pass) {
    state();move();pass();pass();
}
}
