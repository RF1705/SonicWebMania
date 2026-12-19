#include "player_carry.hpp"
#include <cassert>
#include <iostream>
#include <string>
using namespace s3k_player;
struct Engine {
    std::string calls;
    Hitbox box;
    TileLayer layer;
    CarryPlayer* tails = nullptr;
    void set_animation(CarryPlayer& p, std::uint16_t, std::uint16_t a, bool force, std::int32_t frame) {
        calls += 'A';
        if (p.animation!=a||force) {p.animation = a;p.frame_id = frame;}
    }
    std::int32_t play_sfx(std::uint16_t) {calls += 'S';return 0;}
    const Hitbox* get_hitbox(CarryPlayer&, std::uint8_t) {return &box;}
    const Hitbox* default_hitbox() {return &box;}
    TileLayer& tile_layer(std::uint16_t) {calls += 'L';return layer;}
    void process_object_movement(CarryPlayer& p, const Hitbox*, const Hitbox*) {   // free movement
        calls += 'M';p.x += p.vx;p.y += p.vy;
    }
    void process_object_movement_alt(CarryPlayer& p, CarryPlayer&, const Hitbox*, const Hitbox*) {calls += 'm';(void)p;}
    CarryPlayer& player_entity(std::uint16_t) {calls += 'E';return *tails;}
};
static CarryPlayer tails() {
    CarryPlayer t;
    t.state.callback = kStateFly;t.x = 0x1000000;t.y = 0x1000000;t.vx = 0x10000;t.vy = -0x8000;
    return t;
}
static CarryPlayer sonic_below(const CarryPlayer& t) {
    CarryPlayer l;
    l.state.callback = kStateAir;l.x = t.x+0x40000;l.y = t.y+kCarryDistance-0x20000;
    return l;
}
int main() {
    CarryScene s;
    // Grab: the airborne leader within 12px of Tails' hand (28px below him) hangs on (animation 0x23).
    Engine e;CarryPlayer t = tails();CarryPlayer l = sonic_below(t);
    tails_carry(t,l,s,e);
    assert(l.state.callback==kStateCarried&&l.animation==kAnimHang&&e.calls=="ASMM");
    // Carried: the leader is put 28px below Tails' old position and moves with his velocity;
    // Tails himself is put back, his moved position is noted in the leader (+0x2ec/+0x2f0).
    assert(t.x==0x1000000&&t.y==0x1000000&&t.vx==0x10000&&t.vy==-0x8000);
    assert(l.x==0x1010000&&l.y==0x1000000+kCarryDistance-0x8000&&l.vx==0&&l.vy==0);
    assert(l.carry_x==0x1010000&&l.carry_y==static_cast<std::int32_t>(0x0ff0000u));
    // Too far, on the ground, pressing down, Tails' cooldown or a state that cannot be grabbed: no grab.
    t = tails();l = sonic_below(t);l.x += 0x90000;e = Engine();tails_carry(t,l,s,e);assert(l.state.callback==kStateAir);
    t = tails();l = sonic_below(t);l.on_ground = 1;e = Engine();tails_carry(t,l,s,e);assert(e.calls.empty());
    t = tails();l = sonic_below(t);l.input_down = 1;e = Engine();tails_carry(t,l,s,e);assert(e.calls.empty());
    t = tails();t.carry_cooldown = 2;l = sonic_below(t);e = Engine();tails_carry(t,l,s,e);
    assert(e.calls.empty()&&t.carry_cooldown==1);
    t = tails();l = sonic_below(t);l.state.callback = kStateSpindash;e = Engine();tails_carry(t,l,s,e);assert(e.calls.empty());
    // A jumping leader hangs lower by Tails' jump offset.
    t = tails();t.jump_offset = 0x50000;l = sonic_below(t);l.y += 0x50000+0x90000;l.animation = kAnimJump;
    e = Engine();tails_carry(t,l,s,e);assert(l.state.callback==kStateCarried);
    // Tails standing on a floor marks bit 0 in the leader's +0x21c; moving layers take the offsets.
    t = tails();t.on_ground = 1;t.field_26c = 0x30000;t.collision_layers = 1;l = sonic_below(t);
    l.state.callback = kStateCarried;s.zone_254 = 1;e = Engine();tails_carry(t,l,s,e);
    assert((l.field_21c&1)==1&&e.layer.offset_x==-3&&e.calls=="LMM");
    s.zone_254 = 0;

    // State_Carried: down + jump lets go with 4px (2px underwater) up.
    t = tails();e = Engine();e.tails = &t;CarryPlayer p;p.state.callback = kStateCarried;
    p.jump_press = 1;p.input_down = 1;state_carried(p,s,e);
    assert(p.state.callback==kStateAir&&p.vy==-0x40000&&p.animation==kAnimJump&&e.calls=="EA");
    p = CarryPlayer();p.state.callback = kStateCarried;p.jump_press = 1;p.input_down = 1;p.underwater = 1;
    e = Engine();e.tails = &t;state_carried(p,s,e);assert(p.vy==-0x20000);
    // Jump alone keeps hanging; Tails no longer flying drops the leader (Tails' cooldown 30).
    p = CarryPlayer();p.state.callback = kStateCarried;p.jump_press = 1;e = Engine();e.tails = &t;state_carried(p,s,e);
    assert(p.state.callback==kStateCarried);
    t.state.callback = kStateGround;e = Engine();e.tails = &t;state_carried(p,s,e);
    assert(p.state.callback==kStateAir&&t.carry_cooldown==30);
    // Tails' position no longer where noted (+0x2ec != +0x2f4): dropped as well.
    t = tails();p = CarryPlayer();p.state.callback = kStateCarried;p.carry_x = 1;e = Engine();e.tails = &t;
    state_carried(p,s,e);assert(p.state.callback==kStateAir);
    // Landing on a floor: State_Ground.
    p = CarryPlayer();p.state.callback = kStateCarried;p.on_ground = 1;e = Engine();e.tails = &t;state_carried(p,s,e);
    assert(p.state.callback==kStateGround);
    // Boss flight: a jump alone lets go, takes Tails' speed, plays the jump sound; cooldown 60.
    t = tails();t.state.callback = kStateFlyBoss;t.vx = 0x30000;p = CarryPlayer();p.state.callback = kStateCarried;
    p.jump_press = 1;e = Engine();e.tails = &t;state_carried(p,s,e);
    assert(p.state.callback==kStateAir&&p.vx==0x30000&&t.vx==0&&t.carry_cooldown==60&&t.jump_press==1);
    assert(p.jumping==1&&p.ability_timer==1&&e.calls=="ESA");
    std::cout << "player carry tests passed\n";
}
