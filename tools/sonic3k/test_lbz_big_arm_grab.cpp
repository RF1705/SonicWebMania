#include "lbz_big_arm_grab.hpp"
#include <cassert>
#include <iostream>
using namespace lbz_big_arm;

int main() {
    Camera camera{17000,1300,424,212,120};
    Core b(17200,1400);b.start_swoop(camera,0);
    b.position={17200LL*unit,1400LL*unit};
    GrabSequence g;g.front_frame=5;g.back_frame=3;
    bool held=true,hit_floor=false,damaged=false;
    int shared_calls=0,pins=0,hurts=0;
    Point player{};
    auto shared=[&](Core& boss) {
        ++shared_calls;return Point{boss.position.x,boss.position.y+20*unit+g.hand_offset.y};
    };
    auto pin=[&](Point p){++pins;player=p;};
    auto floor=[&](Point p,int offset){
        assert(p.x==player.x&&p.y==player.y&&offset==15);return hit_floor;
    };
    auto hurt=[&](){++hurts;held=false;return damaged;};
    auto tick=[&](bool odd=true) {
        return g.tick(b,camera,false,odd,1,7,[&](){return held;},shared,pin,floor,hurt);
    };

    auto initial=g.capture(b,{17200LL*unit,1420LL*unit});
    assert(initial.x==17276LL*unit&&initial.y==1420LL*unit);
    assert(b.timer==0&&!b.tracking&&!b.animate_hands);
    const auto start=b.position;
    for(int i=0;i<64;++i)assert(tick().carried);
    assert(b.position.x==start.x&&b.position.y==start.y&&b.timer==64);
    assert(g.grip_offset==8&&g.front_frame==0&&g.back_frame==0);
    assert(tick().carried&&b.position.x==start.x+3*unit&&b.position.y==start.y-4*unit);
    assert(b.timer==64);
    assert(player.x==b.position.x+76*unit&&player.y==b.position.y+19*unit);
    for(int i=0;i<100&&b.phase!=Phase::slam;++i)tick();
    assert(b.phase==Phase::slam&&!b.direction);
    assert(Core::pixel(b.position.x)==17328&&Core::pixel(b.position.y)==1204);
    assert(player.x==b.position.x-76*unit);

    const auto slam_start=b.position.y;
    assert(!tick().impact&&b.position.y==slam_start+8*unit);
    hit_floor=true;
    assert(tick().impact&&b.phase==Phase::recoil&&b.timer==0);
    auto recoil_start=b.position.y;
    for(int i=0;i<4;++i)assert(!tick().release);
    assert(b.position.y==recoil_start+16*unit&&g.hand_offset.y==-16*unit);
    for(int i=4;i<15;++i)assert(!tick().release);
    auto e=tick();
    assert(e.release&&e.fallback_airborne&&e.fallback_vy==-4*unit&&hurts==1);
    assert(b.vx==4*unit&&b.vy==-6*unit);
    const auto fly_start=b.position;
    tick();assert(b.position.x==fly_start.x+4*unit&&b.position.y==fly_start.y-6*unit);
    assert(b.vy==-6*unit+0x3800&&g.hand_offset.y==-12*unit);
    for(int i=17;i<79;++i)tick();
    const auto stop=b.position;
    tick();assert(b.timer==80&&b.position.x==stop.x&&b.position.y==stop.y);
    for(int i=80;i<259;++i)assert(!tick().next_attack);
    assert(tick().next_attack&&b.phase==Phase::patrol&&b.timer==203);
    assert(hurts==1&&shared_calls>0&&pins>64);

    // Non-grabbing hit retreat follows the same state but never pins
    // the player. The counter waits until above the top threshold.
    b.start_swoop(camera,0);b.phase=Phase::grab_pending;b.timer=64;b.pass=1;
    b.position.y=1056LL*unit;const int old_pins=pins;
    for(int i=0;i<120;++i)assert(!tick().next_attack);
    assert(b.timer==184&&b.phase==Phase::grab_pending);
    assert(tick().next_attack&&b.phase==Phase::swoop&&b.variant==1&&pins==old_pins);
    b.phase=Phase::grab_pending;b.timer=184;b.pass=2;b.position.y=1056LL*unit;
    assert(tick().next_attack&&b.phase==Phase::patrol&&b.pass==0);

    // A successful original damage callback does not need the fallback.
    b.phase=Phase::recoil;b.timer=15;damaged=true;
    e=tick();assert(e.release&&!e.fallback_airborne&&hurts==2);
    std::cout<<"BigArm capture, carry, slam, recoil and unheld retreat OK\n";
}
