#include "player_abilities.hpp"
#include <cassert>
#include <iostream>
#include <string>
using namespace s3k_player;
struct Engine {
    std::string calls;
    std::int32_t p1 = 1;
    ShieldEntity shield;
    template <class P> void set_animation(P& p, std::uint16_t, std::uint16_t a, bool force, std::int32_t frame) {
        calls += 'A';
        if (p.animation!=a||force) {p.animation = a;p.frame_id = frame;p.anim_speed = 1;}
    }
    std::int32_t play_sfx(std::uint16_t) {calls += 'S';return 0;}
    void stop_sfx(std::uint16_t) {calls += 's';}
    std::uint16_t entity_slot(AbilityPlayer&) {return 3;}
    std::int32_t character_at(std::uint16_t) {return p1;}
    ShieldEntity& shield_at(std::uint16_t slot) {assert(slot==0x23);return shield;}
    void reset_entity(ShieldEntity&, std::uint16_t, AbilityPlayer&) {calls += 'R';}
    void report_stat(std::int32_t, std::int32_t, std::int32_t, std::int32_t) {calls += 'H';}
    void super_dash(AbilityPlayer&) {calls += 'D';}
    void try_transform(AbilityPlayer&) {calls += 'T';}
};
static AbilityPlayer ready() {
    AbilityPlayer p;
    p.jump_press = 1;p.jump_hold = 1;p.ability_timer = 1;p.state.callback = kStateAir;
    return p;
}
int main() {
    AbilityScene s;s.shield_slot_base = 0x20;s.flags_c2cb4 = 8;s.stat_hook = true;
    // Sonic without a shield: insta-shield (scene bit 3), short invincibility, drop dash armed.
    Engine e;AbilityPlayer p = ready();action_dbljump_sonic(p,s,e);
    assert(e.calls=="SRA"&&p.invincibility==-8&&e.shield.state.callback==kShieldInsta&&e.shield.anim.animation==0xb);
    assert(p.ability_timer==2);
    s.flags_c2cb4 = 0x10;e = Engine();p = ready();action_dbljump_sonic(p,s,e);assert(e.calls.empty()&&p.ability_timer==0);
    s.flags_c2cb4 = 0;
    // Drop dash: charges while jump is held, State_DropDash after 21 updates.
    e = Engine();p = ready();p.ability_timer = 0x14;action_dbljump_sonic(p,s,e);assert(p.ability_timer==0x15&&e.calls.empty());
    action_dbljump_sonic(p,s,e);assert(p.state.callback==kStateDropDash&&p.animation==0x46&&e.calls=="AS");
    p = ready();p.ability_timer = 5;p.jump_hold = 0;action_dbljump_sonic(p,s,e);assert(p.ability_timer==5);
    // Shields: bubble bounce down, fire dash forward, lightning jump up.
    e = Engine();p = ready();p.shield = 2;p.vx = 0x30000;action_dbljump_sonic(p,s,e);
    assert(p.vy==0x80000&&p.vx==0&&p.state.callback==kStateBubbleBounce&&e.shield.state.callback==kShieldBubbleBounce);
    assert(e.shield.anim2.animation==7&&e.shield.anim.animation==8&&p.ability_timer==1);
    e = Engine();p = ready();p.shield = 3;p.flags = 1;p.vy = 0x10000;p.has_linked = true;p.linked_state.callback = 5;
    action_dbljump_sonic(p,s,e);
    assert(p.vx==-0x80000&&p.vy==0&&p.ability_timer==0&&e.shield.flags==1&&p.camera_lag==0xf&&p.linked_state.callback==kCameraFollowY);
    e = Engine();p = ready();p.shield = 4;action_dbljump_sonic(p,s,e);assert(p.vy==-0x58000&&e.shield.state.callback==kShieldLightning);
    s.floor_mode = 2;e = Engine();p = ready();p.shield = 4;action_dbljump_sonic(p,s,e);assert(p.vy==0x58000);s.floor_mode = 0;
    // Up held with a shield blocks the move (Sonic ignores bit 2: the lightning shield still works).
    e = Engine();p = ready();p.shield = 2;p.input_up = 1;action_dbljump_sonic(p,s,e);assert(p.state.callback==kStateAir);
    e = Engine();p = ready();p.shield = 4;p.input_up = 1;action_dbljump_sonic(p,s,e);assert(p.vy==-0x58000);
    // Super dash when +0x3a4 is set and jump held.
    e = Engine();p = ready();p.field_3a4 = 1;action_dbljump_sonic(p,s,e);assert(e.calls=="D"&&p.ability_timer==2);
    // No jump: the transform button.
    e = Engine();p = ready();p.jump_press = 0;s.transform_button = 2;action_dbljump_sonic(p,s,e);assert(e.calls=="T");
    s.transform_button = 0;

    // Tails starts flying; the sidekick needs up held.
    e = Engine();e.p1 = 2;p = ready();action_dbljump_tails(p,s,e);
    assert(e.calls=="HA"&&p.state.callback==kStateFly&&p.gravity_state.callback==kGravityNull&&p.ability_speed==0x800);
    assert(p.animation==0x4b&&p.ability_timer==0);
    e = Engine();p = ready();p.input_callback = kInputAIFollow;action_dbljump_tails(p,s,e);assert(p.state.callback==kStateAir);
    p.input_up = 1;action_dbljump_tails(p,s,e);assert(p.state.callback==kStateFly);

    // Knuckles glides in the facing direction at 4px; the vertical speed gets +2px, a rise ends.
    e = Engine();p = ready();p.vy = 0x30000;action_dbljump_knux(p,s,e);
    assert(p.state.callback==kStateGlideRight&&p.vx==0x40000&&p.vy==0x50000&&p.animation==0x47&&p.frame_id==2);
    e = Engine();p = ready();p.vy = -0x30000;p.flags = 1;action_dbljump_knux(p,s,e);
    assert(p.state.callback==kStateGlideLeft&&p.vx==-0x40000&&p.vy==0&&p.field_1ac==0x100);
    e = Engine();p = ready();p.swap_inputs = 1;action_dbljump_knux(p,s,e);assert(p.ability_timer==1&&e.calls.empty());

    // Amy: hammer drop, keeping the animator position.
    e = Engine();p = ready();p.frame_id = 4;p.anim_speed = 9;p.hammer_timer = 7;action_dbljump_amy(p,s,e);
    assert(e.calls=="SsA"&&p.state.callback==kStateHammerDrop&&p.animation==0x46&&p.frame_id==4&&p.anim_speed==9);
    assert(p.hammer_timer==0&&p.hammer_flag==1);
    std::cout << "player abilities ok\n";
}
