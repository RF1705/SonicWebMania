#include "player_roll_spindash.hpp"
#include <cassert>
#include <iostream>
#include <string>
using namespace s3k_player;
struct Engine {
    std::string calls;
    std::int32_t sin = 0;
    std::int32_t on_ground_after = 1;
    bool dust_exists = false;
    const void* dust_parent = nullptr;
    SpindashDust dust;
    float volume = 0, pan = 0, speed = 0;
    std::int32_t sin256(std::int32_t) {return sin;}
    template <class P> void set_animation(P& p, std::uint16_t, std::uint16_t a, bool force, std::int32_t frame) {
        calls += 'A';
        if (p.animation!=a||force) {p.animation = a;p.frame_id = frame;}
    }
    void smooth_rotation(RollStatePlayer&) {calls += 'r';}
    void roll_movement(RollStatePlayer& p) {calls += 'm';p.on_ground = on_ground_after;}
    void jump_start(RollStatePlayer&) {calls += 'J';}
    void leave_ground(RollMovePlayer&) {calls += 'L';}
    void roll_start(SpindashPlayer&) {calls += 'R';}
    void process_animation(SpindashPlayer&) {calls += 'P';}
    template <class F> void for_each_entity(std::uint16_t, F f) {
        calls += 'F';
        if (dust_exists) f(kDustSpinDash, dust_parent);
    }
    SpindashDust& spawn_spindash_dust(SpindashPlayer&, std::uint16_t, std::int32_t, std::int32_t) {calls += 'D';return dust;}
    std::int32_t play_sfx(std::uint16_t) {calls += 'S';return 3;}
    void stop_sfx(std::uint16_t) {calls += 's';}
    void set_channel_attributes(std::int32_t ch, float v, float p, float s) {
        calls += 'C';assert(ch==3);volume = v;pan = p;speed = s;
    }
    float spindash_pitch(std::int32_t n) {return 1.0f+n*0.0625f;}
};
static RollMovePlayer roller(std::int32_t speed) {
    RollMovePlayer p;
    p.ground_speed = speed;p.state.callback = kStateRoll;p.roll_friction = 0x800;p.roll_deceleration = 0x2000;
    p.jump_offset = 0x50000;
    return p;
}
static SpindashPlayer dasher() {
    SpindashPlayer p;
    p.state.callback = kStateSpindash;p.input_down = 1;
    return p;
}
int main() {
    // State_Roll: rotation and movement, then State_Air when the ground is lost.
    Engine e;RollStatePlayer s;s.apply_jump_cap = 1;e.on_ground_after = 0;state_roll(s,e);
    assert(e.calls=="rm"&&s.apply_jump_cap==0&&s.state.callback==kStateAir&&s.gravity_state.callback==kGravityTrue);
    // On the ground: animation speed from the ground speed, Gravityfalse and jumping.
    e = Engine();s = RollStatePlayer();s.ground_speed = -0x30000;s.jump_press = 1;state_roll(s,e);
    assert(e.calls=="rmJ"&&s.gravity_state.callback==kGravityFalse&&s.anim_speed==0x30+0x78);
    assert(roll_animation_speed(0x120000,0)==0xf0&&roll_animation_speed(0,0)==0x30&&roll_animation_speed(0x120000,2)==0x78);

    // Roll movement on a flat floor: friction toward zero.
    e = Engine();RollMovePlayer m = roller(0x10000);roll_movement(m,0,e);assert(m.ground_speed==0x10000-0x800);
    m = roller(-0x10000);roll_movement(m,0,e);assert(m.ground_speed==-0x10000+0x800);
    // Braking against the direction of travel (inputs swap on the ceiling).
    m = roller(0x10000);m.input_left = 1;roll_movement(m,0,e);assert(m.ground_speed==0x10000-0x2000-0x800);
    m = roller(0x10000);m.input_right = 1;roll_movement(m,2,e);assert(m.ground_speed==0x10000-0x2000-0x800);
    // Slope: downhill (sin same sign as speed) is << 12, uphill << 10, at most 18px.
    e.sin = 0x40;m = roller(0x10000);roll_movement(m,0,e);assert(m.ground_speed==0x10000-0x800+((0x40*5<<12)>>8));
    e.sin = -0x40;m = roller(0x10000);roll_movement(m,0,e);assert(m.ground_speed==0x10000-0x800-((0x40*5<<10)>>8));
    e.sin = 0x100;m = roller(0x120000);roll_movement(m,0,e);assert(m.ground_speed==0x120000);
    // Stopping on the floor returns to State_Ground in the idle pose, raised by the jump offset.
    e = Engine();m = roller(0x400);m.y = 0x100000;roll_movement(m,0,e);
    assert(m.ground_speed==0&&m.state.callback==kStateGround&&m.animation==kAnimIdle&&m.y==0x100000-0x50000&&e.calls=="A");
    // On the ceiling the offset goes the other way.
    e = Engine();m = roller(0x400);m.collision_mode = 2;roll_movement(m,0,e);assert(m.y==0x50000);
    // State_TubeRoll keeps at least 4px in the forced direction.
    e = Engine();m = roller(0x400);m.state.callback = kStateTubeRoll;m.flags = 2;roll_movement(m,0,e);
    assert(m.ground_speed==-0x40000&&m.state.callback==kStateTubeRoll);
    // On a wall below 2px the player falls off.
    e = Engine();m = roller(0x10000);m.collision_mode = 1;m.angle = 0x40;roll_movement(m,0,e);assert(e.calls=="L");
    e = Engine();m = roller(0x30000);m.collision_mode = 1;m.angle = 0x40;roll_movement(m,0,e);assert(e.calls.empty());

    // Spindash start: too steep goes back to State_Ground.
    SpindashScene sc;
    e = Engine();SpindashPlayer d = dasher();d.on_ground = 1;d.angle = 0x20;state_spindash(d,sc,e);
    assert(d.state.callback==kStateGround&&d.air_state.callback==kStateAir&&e.calls.empty());
    // Otherwise one dust cloud is spawned and the speed is cleared.
    e = Engine();d = dasher();d.on_ground = 1;d.ground_speed = 0x10000;d.draw_group = 4;state_spindash(d,sc,e);
    assert(e.calls=="FDA"&&e.dust.state.callback==kDustSpinDash&&e.dust.draw_group==4&&d.ground_speed==0);
    e = Engine();e.dust_exists = true;e.dust_parent = &d;d.ground_speed = 0x10000;state_spindash(d,sc,e);
    assert(e.calls=="F"&&d.ground_speed==0x10000);
    // Charging: +2px up to 9px, pitch from the charge count (at most 12).
    e = Engine();d = dasher();d.jump_press = 1;d.charge_count = 12;d.charge = 0x80000;state_spindash(d,sc,e);
    assert(d.charge==0x90000&&d.charge_count==12&&d.animation==kAnimSpindash&&e.calls=="ASC");
    assert(e.volume==1.0f&&e.pan==0.0f&&e.speed==1.75f);
    // Without input the charge decays by 1/32.
    e = Engine();d = dasher();d.charge = 0x40000;state_spindash(d,sc,e);assert(d.charge==0x40000-0x2000&&e.calls.empty());
    // Release: 8px plus half the charge, facing left negates, camera lag.
    e = Engine();d = dasher();d.input_down = 0;d.charge = 0x40000;d.flags = 1;d.has_linked = true;state_spindash(d,sc,e);
    assert(d.ground_speed==-(0x80000+((0x3e000>>1)&0x7fff8000))&&e.calls=="APsSR"&&d.camera_lag==0xf&&d.linked_state.callback==kCameraFollowY);
    assert(d.animation==kAnimJump);
    // +0x1f4 == 2 releases with 11px; scene mode 3 multiplies by 1.5.
    e = Engine();d = dasher();d.input_down = 0;d.field_1f4 = 2;state_spindash(d,sc,e);assert(d.ground_speed==0xb0000);
    sc.scene_0 = 3;e = Engine();d = dasher();d.input_down = 0;state_spindash(d,sc,e);assert(d.ground_speed==0xc0000);
    sc.scene_4c33f0 = 8;e = Engine();d = dasher();d.input_down = 0;state_spindash(d,sc,e);assert(d.ground_speed==0x80000);
    // A zone with +0x220 set leaves the camera alone.
    sc = SpindashScene();sc.zone_220 = 1;e = Engine();d = dasher();d.input_down = 0;d.has_linked = true;state_spindash(d,sc,e);
    assert(d.camera_lag==0&&d.linked_state.callback==0);
    std::cout << "player roll spindash ok\n";
}
