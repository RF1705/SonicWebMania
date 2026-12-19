#include "player_glide.hpp"
#include <cassert>
#include <iostream>
#include <string>
using namespace s3k_player;
struct Engine {
    std::string calls;
    bool hit[2] = {false, false};
    std::int32_t move[2] = {0, 0};
    int probes = 0;
    std::int32_t jumping_after = 1;
    SpindashDust dust;
    template <class P> void set_animation(P& p, std::uint16_t, std::uint16_t a, bool force, std::int32_t frame) {
        calls += 'A';
        if (p.animation!=a||force) {p.animation = a;p.frame_id = frame;}
    }
    std::int32_t play_sfx(std::uint16_t) {calls += 'S';return 0;}
    std::int32_t cos512(std::int32_t a) {return (a&0x1ff)==0 ? 512 : (a&0x1ff)==0x100 ? -512 : 0;}
    bool tile_collision(GlidePlayer& p, std::uint8_t, std::uint8_t, std::uint8_t, std::int32_t, std::int32_t, bool) {
        calls += 'T';p.x += move[probes];return hit[probes++];
    }
    void camera_shake(int, int, int, int, int) {calls += 'K';}
    SpindashDust& spawn_spindash_dust(GlidePlayer&, std::uint16_t, std::int32_t, std::int32_t) {calls += 'D';return dust;}
    void air_control(GlidePlayer&) {calls += 'c';}
    void gravity_true(GlidePlayer&) {calls += 'g';}
    void jump_start(GlidePlayer& p) {calls += 'J';p.jumping = jumping_after;}
};
static GlidePlayer gliding_left() {
    GlidePlayer p;
    p.state.callback = kStateGlideLeftCb;p.jump_hold = 1;p.glide_angle = 0x100;p.ability_speed = 0x40000;p.vx = -0x40000;
    p.y = 0x1000000;
    return p;
}
int main() {
    GlideScene s;s.bounds_bottom = 0x7fffffff;
    // Full speed ahead: +0.25px per update up to 24px (+0.5px with +0x1f4 = 2), vx from the angle.
    Engine e;GlidePlayer p = gliding_left();glide_state(p,s,false,e);
    assert(p.ability_speed==0x40400&&p.vx==-0x40400&&p.anim_speed==1&&e.calls=="TT"&&p.vy==0x2000);
    p.field_1f4 = 2;e = Engine();glide_state(p,s,false,e);assert(p.ability_speed==0x40c00);
    // The vertical speed settles toward 0.5px down.
    p = gliding_left();p.vy = 0x9000;e = Engine();glide_state(p,s,false,e);assert(p.vy==0x7000);
    // Turning: the angle moves by 4 per update, speed at least 4px.
    p = gliding_left();p.glide_angle = 0x80;p.ability_speed = 0x20000;e = Engine();glide_state(p,s,false,e);
    assert(p.glide_angle==0x84&&p.ability_speed==0x21000&&p.anim_speed==0&&(p.flags&1)==1);
    p = gliding_left();p.input_right = 1;e = Engine();glide_state(p,s,false,e);assert(p.state.callback==kStateGlideRightCb);
    // Grabbing a wall from a standstill when both probes stop at the same x: State_Climb.
    p = gliding_left();p.vx = 0;p.x = 0x500000;e = Engine();e.hit[0] = true;glide_state(p,s,false,e);
    assert(p.state.callback==kStateClimb&&p.vx==0&&p.vy==0&&p.x==0x510000&&p.ability_speed==0&&e.calls=="TTS");
    p = gliding_left();p.vx = 0;e = Engine();e.hit[0] = true;e.move[1] = 0x10000;glide_state(p,s,false,e);
    assert(p.state.callback==kStateGlideDrop);
    // Super Knuckles hitting a wall fast shakes the camera.
    p = gliding_left();p.vx = 0;p.field_3a4 = 1;p.ability_speed = 0x50000;e = Engine();e.hit[1] = true;
    glide_state(p,s,false,e);assert(e.calls=="TTKSS"&&p.field_3a4==5);
    // Releasing jump: a quarter of the speed, State_GlideDrop.
    p = gliding_left();p.jump_hold = 0;p.vx = -0x80000;e = Engine();glide_state(p,s,false,e);
    assert(p.vx==-0x20000&&p.state.callback==kStateGlideDrop&&p.animation==0x48&&p.ability_speed==0);
    // Landing on the floor: slide with the glide speed and a dust trail.
    p = gliding_left();p.on_ground = 1;e = Engine();glide_state(p,s,false,e);
    assert(p.state.callback==kStateGlideSlide&&p.ground_speed==-0x40000&&e.dust.state.callback==kDustGlideTrail);
    // Near the top bound the glide stops moving sideways.
    s.bounds_top = 0xf80000;p = gliding_left();e = Engine();glide_state(p,s,false,e);assert(p.vx==0&&p.ability_speed==0);
    s.bounds_top = 0;
    // Right glide: mirror image.
    GlidePlayer q;q.state.callback = kStateGlideRightCb;q.jump_hold = 1;q.ability_speed = 0x40000;q.vx = 0x40000;q.y = 0x1000000;
    e = Engine();glide_state(q,s,true,e);assert(q.vx==0x40400&&(q.flags&1)==0);

    // Glide drop: falling with air control, then 16 updates of landing (or carried by Zone +0x220).
    GlidePlayer d;d.state.callback = kStateGlideDrop;e = Engine();state_glide_drop(d,s,e);assert(e.calls=="cgA");
    d.on_ground = 1;d.vx = 0x30000;e = Engine();state_glide_drop(d,s,e);
    assert(e.calls=="SA"&&d.vx==0&&d.animation==0x49&&d.glide_angle==1);
    d.glide_angle = 0xf;e = Engine();state_glide_drop(d,s,e);assert(d.glide_angle==0x10);
    state_glide_drop(d,s,e);assert(d.state.callback==kStateGround&&d.glide_angle==0);
    d = GlidePlayer();d.on_ground = 1;d.glide_angle = 3;d.jump_press = 1;d.input_down = 1;e = Engine();state_glide_drop(d,s,e);
    assert(d.state.callback==kStateSpindash&&e.calls=="ADAAS"&&e.dust.state.callback==kDustSpinDash);

    // Glide slide: slows by 1/8px per update, ends when released or stopped.
    GlidePlayer g;g.on_ground = 1;g.ground_speed = 0x10000;g.jump_hold = 1;g.state.callback = kStateGlideSlide;
    e = Engine();state_glide_slide(g,s,e);assert(g.ground_speed==0xe000&&g.glide_angle==1&&e.calls=="S");
    g.jump_hold = 0;state_glide_slide(g,s,e);assert(g.ground_speed==0&&g.frame_id==2);
    g.input_down = 1;g.ground_speed = 0;e = Engine();state_glide_slide(g,s,e);
    assert(g.glide_angle==1&&g.anim_speed==1&&g.state.callback==kStateCrouchCb);
    g = GlidePlayer();g.on_ground = 0;state_glide_slide(g,s,e);assert(g.state.callback==kStateGlideDrop);
    std::cout << "player glide ok\n";
}
