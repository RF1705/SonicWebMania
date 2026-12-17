#pragma once
#include "mhz_outro_logic.hpp"
#include <cstdint>
namespace mhz_outro {
enum class AirState { other, attached, special };
struct AttachEvents {
    bool jump=false,attach=false,select_animation50=false,global_phase2=false;
    bool sound=false,set_special_input=false,set_air_input=false,invalid_divisor=false;
    int special_input=0;
};
struct Attachment {
    Player player{};
    Point offset{};
    AirState air_state=AirState::other;
    // 0x2b4bd8..0x2b4c69: grounded phase 2. Companion target
    // uses primary player's offset, not its own previous selection.
    AttachEvents ground(const Core& c,bool companion,int primary_offset) {
        AttachEvents e;
        if(player.phase!=2)return e;
        if(companion)player.target_offset=primary_offset-player.index*64*unit;
        if(player.position.x<=relative_target(player,c)) {
            player.velocity={};player.ground_speed=0;e.jump=true;
        }
        return e;
    }
    // 0x2b4c6e..0x2b4d8d. 'special' is the callback at 0x1e80b0;
    // 'attached' is 0x2b4430. Both identities are supplied by the adapter.
    AttachEvents air(const Core& c,int field1a8,bool companion,int scene_field14c) {
        AttachEvents e;
        if(player.phase!=2)return e;
        if(field1a8==2) {
            if(air_state==AirState::special) {
                e.set_special_input=true;e.special_input=scene_field14c%8;
            } else if(player.velocity.y>=-unit) {
                e.set_air_input=true;e.global_phase2=!companion;
            }
            return e;
        }
        if(air_state==AirState::attached||player.velocity.y<0)return e;
        const int divisor=pixel(c.velocity.x);
        if(divisor==0){e.invalid_divisor=true;return e;}
        player.position.x+=player.velocity.x;
        const int x=pixel(player.position.x);
        const int aligned=signed_word(x+x%divisor);
        player.position.x=aligned*unit+static_cast<int>(static_cast<unsigned>(player.position.x)&65535u);
        player.velocity={};
        player.phase=3;
        offset={-player.target_offset,c.position.y-player.position.y};
        air_state=AirState::attached;
        e.attach=e.select_animation50=e.global_phase2=e.sound=true;
        return e;
    }
    // 0x2b4d8f: every attached update follows the moving outro.
    // Animation 50 adds two signed sprite frame fields and half own vx,
    // then clears the fractional words of both player coordinates.
    void follow(const Core& c,int animation,int frame_field4,int frame_field8) {
        if(player.phase!=3)return;
        player.position={c.position.x-offset.x,c.position.y-offset.y};
        if(animation==50) {
            player.position.x+= (frame_field8-frame_field4)*unit+c.velocity.x/2;
            player.position.x=pixel(player.position.x)*unit;
            player.position.y=pixel(player.position.y)*unit;
        }
    }
};
struct AscentEvents { bool hover=false,transition=false,stop_sound=false,fade=false; int scene_argument=-1; };
struct Ascent {
    int timer=0,step=0x80,limit=0x2800;
    AscentEvents tick(Core& c,int global_phase) {
        AscentEvents e;
        if(global_phase<2){timer=0;e.hover=true;return e;}
        c.velocity.y=std::max(c.velocity.y-step,-limit-limit/2);
        if(timer++==64) {
            e.transition=e.stop_sound=e.fade=true;e.scene_argument=10;
        }
        return e;
    }
};
} // namespace mhz_outro
