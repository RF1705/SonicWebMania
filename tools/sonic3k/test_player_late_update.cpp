#include "player_late_update.hpp"
#include <cassert>
#include <iostream>
#include <vector>
using namespace s3k_player_late_update;

namespace {
struct Eng {
    std::vector<std::uint64_t> ran;
    std::vector<int> tail_anims;
    std::vector<std::uint16_t> sfx, resets;
    LateShield sh;
    int physics = 0, b0 = 0, time_cleared = 0, flips = 0, shield_anims = 0, music_track = -1, processed = 0;
    std::uint16_t class_1 = 0;
    std::int32_t atan = 0;
    bool range = true;
    void run_state(std::uint64_t cb, LatePlayer*) { ran.push_back(cb); }
    void try_transform(LatePlayer&) {}
    void update_physics(LatePlayer&) { ++physics; }
    std::uint16_t entity_slot(LatePlayer&) { return 0; }
    void reset_entity(std::uint16_t s) { resets.push_back(s); }
    bool in_range(LatePlayer&) { return range; }
    void play_sfx(std::uint16_t s) { sfx.push_back(s); }
    void music(int t, int) { music_track = t; }
    void api_b0(int a) { b0 = a; }
    void clear_time() { ++time_cleared; }
    std::uint16_t entity_class(std::uint16_t s) { return s==1 ? class_1 : 0; }
    LateShield& shield(std::uint16_t) { return sh; }
    void clear_210(std::uint16_t) {}
    void set_shield_animation(std::uint16_t, int, LateShield&, bool, int) { ++shield_anims; }
    void set_tail_animation(LatePlayer&, std::uint16_t f, int a) { tail_anims.push_back(f==NO_TAIL ? -1 : a); }
    std::int32_t atan2(std::int32_t, std::int32_t) { return atan; }
    void process_tail_animation(LatePlayer&) { ++processed; }
    void process_animation(LatePlayer&) { ++processed; }
    void flip_gravity() { ++flips; }
};
const std::int32_t kButtons[5][36] = {};
LateContext context() {
    static const std::int32_t tops[8] = {};
    LateContext c;
    c.game_mode = 0;
    c.zone_top = tops;
    c.buttons = kButtons;
    c.sfx_hurt = 7;
    c.sfx_drown = 9;
    c.shield_class = 4;
    return c;
}
LatePlayer player() {
    LatePlayer p;
    p.tail_frames = NO_TAIL;
    p.state.callback = 0x1e63a0;
    return p;
}
}  // namespace

int main() {
    {   // landing enters the queued ground state, Gravityfalse, and takes back the jump's lift-off
        LateContext c = context();
        Eng e;
        LatePlayer p = player();
        p.on_ground = 1;
        p.animation = ANIM_JUMP;
        p.ground_state.callback = 0x1ea160;
        p.field_214 = 0x50000;
        p.y = 0x1000000;
        late_update(p, c, e);
        assert(p.state.callback==0x1ea160 && p.ground_state.callback==0 && p.y==0x1000000-0x50000);
        assert(e.ran.size()==1 && e.ran[0]==GRAVITY_FALSE && p.gravity_state.callback==GRAVITY_FALSE);
        assert(e.processed==1);
    }
    {   // leaving the ground enters the queued air state and Gravitytrue
        LateContext c = context();
        Eng e;
        LatePlayer p = player();
        p.state.callback = 0x1ea160;
        p.air_state.callback = 0x1e63a0;
        late_update(p, c, e);
        assert(p.state.callback==0x1e63a0 && p.air_state.callback==0 && e.ran.back()==GRAVITY_TRUE);
    }
    {   // the gravity slot skips one frame after +0x1f0 was set
        LateContext c = context();
        Eng e;
        LatePlayer p = player();
        p.gravity_state.callback = GRAVITY_TRUE;
        p.field_1f0 = 1;
        late_update(p, c, e);
        assert(p.field_1f0==0 && e.ran.empty());
        late_update(p, c, e);
        assert(e.ran.size()==1);
    }
    {   // death: the leader's sound, the jump up, the death state, the stage stops
        LateContext c = context();
        Eng e;
        LatePlayer p = player();
        LateCamera cam;
        cam.state.callback = 0x1c2280;
        p.camera = &cam;
        p.death_type = 1;
        p.vx = 0x40000;
        p.invincibility = 100;
        late_update(p, c, e);
        assert(p.death_type==0 && p.state.callback==STATE_DEATH && p.gravity_state.callback==GRAVITY_NULL);
        assert(p.vy==-0x68000 && p.vx==0 && p.invincibility==0 && p.visible==1 && p.active==1);
        assert(e.sfx.size()==1 && e.sfx[0]==7 && e.b0==3 && e.time_cleared==1 && e.physics==1);
        assert(cam.state.callback==0 && p.camera_timer==2 && e.resets.size()==1);
    }
    {   // a sidekick drowning off screen: no stage stop, the drown sound all the same
        LateContext c = context();
        c.floor_mode = 2;
        Eng e;
        e.range = false;
        LatePlayer p = player();
        p.sidekick = 1;
        p.death_type = 3;
        p.invincibility = 100;
        late_update(p, c, e);
        assert(p.state.callback==STATE_DROWN && p.field_240==0x1000 && p.vy==0 && p.invincibility==1);
        assert(e.sfx.size()==1 && e.sfx[0]==9 && e.b0==0 && e.time_cleared==0);
    }
    {   // a hurt player is kept below the zone's top bound plus 16 px
        LateContext c = context();
        Eng e;
        LatePlayer p = player();
        p.state.callback = STATE_HURT;
        p.y = 0x80000;
        p.vy = -0x20000;
        late_update(p, c, e);
        assert(p.y==0x100000 && p.vy==0);
    }
    {   // landing out of the insta-shield ends its animation
        LateContext c = context();
        Eng e;
        e.sh.class_id = 4;
        e.sh.state = SHIELD_INSTA;
        LatePlayer p = player();
        p.on_ground = 1;
        p.ground_state.callback = 0x1ea160;
        p.invincibility = 5;
        late_update(p, c, e);
        assert(e.shield_anims==1 && p.invincibility==0);
    }
    {   // Tails' tail follows the body: idle, rolling (on the ground and in the air), none
        LateContext c = context();
        Eng e;
        LatePlayer p = player();
        p.tail_frames = 3;
        p.rotation = 0x40;
        p.direction = 1;
        p.animation = 0;
        late_update(p, c, e);
        assert(e.tail_anims.back()==0 && p.tail_rotation==0x40 && p.tail_direction==1 && e.processed==2);
        p.animation = ANIM_JUMP;
        p.on_ground = 0;
        e.atan = 0x20;
        late_update(p, c, e);
        assert(e.tail_anims.back()==1 && p.tail_rotation==((0x40-0x100)&0x1ff));
        p.animation = 0x30;
        late_update(p, c, e);
        assert(e.tail_anims.back()==-1);
        p.animation = 0x4c;
        p.vy = -1;
        late_update(p, c, e);
        assert(e.tail_anims.back()==8 && p.tail_speed==2);
    }
    {   // Amy's hammer states settle
        LateContext c = context();
        Eng e;
        LatePlayer p = player();
        p.hammer_state = 3;
        late_update(p, c, e);
        assert(p.hammer_state==1);
        p.hammer_state = 5;
        late_update(p, c, e);
        assert(p.hammer_state==2);
    }
    {   // debug mode: Y flips gravity
        std::int32_t buttons[5][36] = {};
        buttons[1][25] = 1;
        LateContext c = context();
        c.buttons = buttons;
        c.debug_setting = 1;
        Eng e;
        LatePlayer p = player();
        p.controller = 1;
        late_update(p, c, e);
        assert(e.flips==1);
        p.super_state = 1;
        late_update(p, c, e);
        assert(e.flips==1);
    }
    std::cout << "player late update tests passed\n";
}
