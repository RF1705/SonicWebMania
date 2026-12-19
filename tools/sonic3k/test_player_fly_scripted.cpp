#include "player_fly_scripted.hpp"
#include <cassert>
#include <iostream>
#include <string>
using namespace s3k_player;
struct Engine {
    std::string calls;
    FlyPartner leader, zone;
    bool carry_grabs = false;
    int sin = 0;
    void air_control(FlyScriptPlayer&) {calls += 'c';}
    FlyPartner& leader_entity(std::uint16_t) {calls += 'L';return leader;}
    FlyPartner& zone_player() {return zone;}
    void carry(FlyScriptPlayer&, FlyPartner& l) {calls += 'C';if (carry_grabs) l.state.callback = kStateCarried;}
    void restore_input(FlyPartner&) {calls += 'I';}
    void camera_set_target(std::int32_t, FlyMarker&) {calls += 'T';}
    void arrive(FlyScriptPlayer&, FlyPartner&) {calls += 'R';}
    std::int32_t sin512(std::int32_t) {return sin;}
    void set_animation(FlyScriptPlayer& p, std::uint16_t, std::uint16_t a, bool force, std::int32_t frame) {
        calls += 'A';
        if (p.animation!=a||force) {p.animation = a;p.frame_id = frame;}
    }
    std::int32_t play_sfx(std::uint16_t) {calls += 'S';return 0;}
};
static std::int32_t px(std::int32_t v) {return v * 0x10000;}
int main() {
    // Boss flight: screen y 0, height 224 -> turn back above 168, bottom at 288.
    FlyBossScene b;
    for (int i = 0; i < 4; ++i) {b.fly.bounds_top[i] = 0;b.fly.bounds_bottom[i] = 0x7fffffff;}
    b.screen_h = 224;
    {   // Alone (no leader): phase 0 sinks to bottom - 24 and goes to phase 2.
        Engine e;FlyScriptPlayer p;p.state.callback = kStateFlyBoss;p.y = px(300);p.fly_accel = 0x800;
        state_fly_boss(p,b,e);
        assert(fly_ypix(p.y)==264&&p.field_30c==2&&p.hover_timer==0x63&&p.fly_timer==0x79);   // State_Fly counts once
        // Phase 2 presses jump until above 168, then phase 3.
        p.y = px(160);e = Engine();state_fly_boss(p,b,e);assert(p.field_30c==3&&p.jump_press==1);
        // Phase 3: past the bottom it snaps back and rises again.
        p.y = px(290);e = Engine();state_fly_boss(p,b,e);assert(p.field_30c==2&&fly_ypix(p.y)<=288);
        // Falling 32px below the bottom resets the script.
        p.field_30c = 2;p.y = px(330);p.input_up = 1;e = Engine();state_fly_boss(p,b,e);
        assert(p.field_30c==0&&fly_ypix(p.y)==288+0x20&&p.input_up==0);
    }
    {   // With the leader: phase 0 picks him up below Tails, restores his input, State_Air, phase 1.
        Engine e;FlyScriptPlayer p;p.field_196 = 1;p.y = px(300);p.fly_accel = 0x800;
        e.leader.x = px(50);e.leader.state.callback = kStateGround;
        state_fly_boss(p,b,e);
        assert(e.calls.substr(0,2)=="LI"&&e.leader.field_30c==1&&e.leader.state.callback==kStateAir);
        assert(fly_ypix(e.leader.y)==264+0xe&&p.x==px(50));
        // Phase 1: a leader below the bottom is moved under Tails and carried; then phase 2 with a jump.
        e = Engine();e.leader.field_30c = 1;e.leader.y = px(289);e.carry_grabs = true;e.leader.state.callback = kStateAir;
        state_fly_boss(p,b,e);
        assert(e.leader.field_30c==2&&p.jump_press==1&&p.field_5d==1&&fly_ypix(e.leader.y)==264+0x12);
        // Phase 3: the leader steers; nothing held caps the fall at 0x10c00 and lifts.
        e = Engine();e.leader.field_30c = 3;e.leader.state.callback = kStateCarried;e.leader.y = px(200);
        p.y = px(200);p.vy = 0x20000;state_fly_boss(p,b,e);
        assert(e.leader.field_30c==3&&p.jump_press==1);
        // Past the bottom: boss sound, phase 4 (then within 48px of the bottom, back to rising).
        e = Engine();e.leader.field_30c = 3;e.leader.state.callback = kStateCarried;e.leader.y = px(200);
        p.y = px(289);state_fly_boss(p,b,e);
        assert(e.calls.find('S')!=std::string::npos&&e.leader.field_30c==2);
        // A leader 32px below the bottom is frozen: State_Static, Input_NULL (old input saved).
        e = Engine();e.leader.field_30c = 4;e.leader.y = px(330);e.leader.input_state.callback = 0x1e3a90;
        e.leader.input_up = 1;p.y = px(288);state_fly_boss(p,b,e);
        assert(e.leader.state.callback==kStateStatic&&e.leader.input_state.callback==kInputNull&&
               e.leader.saved_input.callback==0x1e3a90&&e.leader.gravity_state.callback==kGravityNull&&
               e.leader.input_up==0&&e.leader.field_30c==0&&fly_ypix(e.leader.y)==288+0x20);
    }
    // Flying to the player.
    FlyToScene s;
    s.screen_w = 424;s.screen_h = 224;s.center_x = 212;s.center_y = 112;s.zone_261 = 3;
    {   // Tails flies 1/16 of the distance, at most 12px, plus 1px; 1px vertical.
        Engine e;FlyMarker m{px(100), px(100)};FlyScriptPlayer p;p.character_id = 2;p.marker = &m;p.animation = 0x4b;
        e.zone.x = px(100);e.zone.y = px(100);e.zone.field_3e = 1;
        s.dest_x = px(300);s.dest_y = px(50);s.static_1218 = 7;
        state_fly_to_player(p,s,e);
        assert(s.static_1218==0&&m.x==px(113)&&m.y==px(99)&&(p.flags&1)&&p.anim_speed==2);
        assert(p.x==e.zone.x&&e.calls=="A");
        // Close to the destination (within 32px each way) and on the same act: arrive.
        m.x = px(299);m.y = px(51);e = Engine();e.zone.x = px(299);e.zone.y = px(51);state_fly_to_player(p,s,e);
        assert(e.calls.back()=='R');
        // A different act (+0x3e) does not arrive.
        e = Engine();e.zone.x = px(299);e.zone.y = px(51);e.zone.field_3e = 1;s.static_0 = 0;
        m.x = px(299);m.y = px(51);state_fly_to_player(p,s,e);
        assert(e.calls.find('R')==std::string::npos);
    }
    {   // A marker off-screen restarts at the target, 128px above the screen.
        Engine e;FlyMarker m{px(5000), px(0)};FlyScriptPlayer p;p.character_id = 2;p.marker = &m;
        e.zone.x = px(100);e.zone.y = px(100);s.screen_y = 40;s.dest_x = px(100);s.dest_y = px(-88);
        state_fly_to_player(p,s,e);
        assert(m.x==px(100)&&m.y==px(40-0x80));
    }
    {   // Sonic drops in: scaled from 0x2000, three angle steps per frame, done at angle 0x200.
        Engine e;FlyMarker m{0, 0};FlyScriptPlayer p;p.character_id = 1;p.marker = &m;
        s.screen_y = 0;s.dest_x = px(77);e.zone.y = px(1000);
        state_fly_to_player(p,s,e);
        assert(m.x==px(77)&&p.scale_x==0x2000&&p.angle==3&&(p.draw_flags&4)&&p.animation==kAnimJump&&p.draw_group==3);
        p.angle = 0x1fe;e = Engine();e.zone.y = px(1000);state_fly_to_player(p,s,e);
        assert(p.arrived==1&&p.scale_x==0x200&&!(p.draw_flags&4)&&p.x==m.x&&p.y==m.y);
    }
    {   // Camera: retargets to the marker once.
        Engine e;FlyMarker m{0, 0};FlyCamera cam;FlyScriptPlayer p;p.character_id = 2;p.marker = &m;p.camera = &cam;
        state_fly_to_player(p,s,e);
        assert(e.calls.find('T')!=std::string::npos);
        cam.targets_marker = true;e = Engine();state_fly_to_player(p,s,e);assert(e.calls.find('T')==std::string::npos);
    }
    std::cout << "player fly scripted tests passed\n";
}
