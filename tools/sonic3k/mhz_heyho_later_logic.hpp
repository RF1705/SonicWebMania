#pragma once
#include "mhz_heyho_logic.hpp"
#include <cstdint>

namespace mhz_heyho {
// Standalone fragments for the later encounter states. Engine terrain queries
// may modify position before returning. Integration belongs to Update.
struct LogEvents {
    bool terrain_test=false,bounced=false,impact_fx=false,impact_sound=false,destroy=false;
};
struct LogMotion {
    Point position{},velocity{};
    std::uint32_t rotation=0;
    int gravity=0; // supplied by the spawning routine, entity field +0x34
    bool sound_enabled=false,alive=true;

    template<class Terrain,class InRange>
    LogEvents step(Terrain terrain,InRange in_range) {
        LogEvents e;
        if(!alive)return e;
        rotation+=32u;
        velocity.y+=gravity;
        if(velocity.y>0) {
            e.terrain_test=true;
            if(terrain(position)) {
                velocity.y=-velocity.y;
                e.bounced=e.impact_fx=true;
                e.impact_sound=sound_enabled;
            }
        }
        if(!in_range(position)){alive=false;e.destroy=true;}
        return e;
    }
    void integrate(bool blocked=false) {
        if(alive&&!blocked){position.x+=velocity.x;position.y+=velocity.y;}
    }
};
struct HeadEvents {
    bool advance=true,terrain_test=false,impact_fx=false,landed=false;
};
struct HeadFall {
    Point position{},velocity{};
    int phase=0,timer=0,jet_field=1;
    // Only the two initial falling phases of State_Head are modeled.
    // The parent-debris branch and later phases 2..6 are separate.
    template<class Terrain>
    HeadEvents step(Terrain terrain) {
        HeadEvents e;
        if(phase>=2){e.advance=false;return e;}
        velocity.y+=0x1c00;
        if(velocity.y<0)return e;
        e.terrain_test=true;
        if(!terrain(position))return e;
        if(phase==0) {
            velocity.x/=2;
            velocity.y=-(velocity.y/2);
            ++phase;e.impact_fx=true;
        } else {
            velocity={};timer=0;jet_field=0;++phase;e.landed=true;
        }
        return e;
    }
};
enum class ChopStage { lowering, chop_in, chop_stuck, chop_head, unstuck };
struct ChopEvents {
    int animation=-1;
    bool hover_reset=false,hover_call=false,advance=false;
};
struct Lowering {
    Point origin{},position{},velocity{};
    int chops=0,timer=0,jet_field=0;
    ChopStage stage=ChopStage::lowering;
    Hover hover{};

    ChopEvents step(bool mission_mode) {
        ChopEvents e;
        if(stage!=ChopStage::lowering)return e;
        const int target=origin.y+(chops*32-(chops>=4?16:0))*unit;
        if(position.y<target)return e;
        position.y=target;
        hover.reset();e.hover_reset=true;
        if(chops<4) {
            stage=ChopStage::chop_in;e.animation=21;
            // Do not clear vy here: the original keeps it for Update.
        } else {
            velocity.y=0;timer=0;
            stage=mission_mode?ChopStage::chop_head:ChopStage::chop_stuck;
            e.animation=mission_mode?30:27;
        }
        return e;
    }
    // State_ChopStuck after animator processing. The engine scalar is the
    // current global value used by the original float multiply.
    ChopEvents stuck(int frame_id,int engine_scalar) {
        ChopEvents e;
        if(stage!=ChopStage::chop_stuck)return e;
        e.hover_call=timer==0;e.advance=true;
        if(frame_id==50) {
            position.y=origin.y+(chops*32-16)*unit;
            velocity.y=0;timer=1;
        }
        if(frame_id==51) {
            velocity.x=static_cast<int>(static_cast<float>(engine_scalar)*-819.20001220703125f);
            velocity.y=-4*unit;jet_field=1;stage=ChopStage::unstuck;
        }
        return e;
    }
};
} // namespace mhz_heyho
