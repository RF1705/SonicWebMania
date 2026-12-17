#include "fbz_magnet_logic.hpp"
#include <cassert>
#include <iostream>
using namespace fbz_magnet;
int main() {
    Magnet m;assert(m.visible&&m.range_x==128*unit&&m.range_y==176*unit);
    assert(m.object_box.left==-64&&m.object_box.top==0&&m.object_box.bottom==112);
    assert(!m.tick(301).activate);
    assert(m.tick(0).activate&&m.timer==300&&m.active==2);
    for(int i=0;i<300;++i)assert(m.tick(i+1).object_pass);
    assert(m.timer==0&&m.state==State::active);
    assert(!m.tick(301).release&&m.state==State::wait&&m.active==4);
    assert(m.tick(300).activate&&m.timer==0);
    assert(!m.tick(301).object_pass&&m.state==State::wait);
    Settings s;s.interval=0;s.interval_offset=10;s.shield_range=80;s.invisible=true;
    Magnet n(s);assert(n.settings.interval==600&&!n.visible&&n.shield_box.bottom==80);
    assert(n.tick(589).activate==false);
    assert(n.tick(590).activate&&n.timer==300);
    assert(n.tick(591).shield_pass);
    n.timer=0;assert(n.tick(0).release);
    auto f=draw_frames(State::active,7);assert(f.first==3&&f.second==5);
    assert(draw_frames(State::wait,7).first==-1);
    Player p;p.shield=4;p.vx=2*unit;p.gravity=0x1000;p.ground=1;
    auto miss=[](Player&){return false;};auto hit=[](Player&){return true;};
    assert(!pull_player(p,false,miss).considered);
    auto e=pull_player(p,true,miss);
    assert(e.considered&&e.terrain_test&&e.change_state&&e.animation15);
    assert(p.vy==-0x2000&&p.ground==0&&p.magnet_flag==1);
    p.vy=-0x68000;e=pull_player(p,true,hit);
    assert(p.vy==-0x68000&&p.ground==1&&p.collision_mode==2&&p.ground_speed==-2*unit&&p.rotation==128);
    p.state=PlayerState::magnet_state;assert(!pull_player(p,true,miss).terrain_test);
    assert(release_player(p,true)&&p.ground==0&&p.magnet_flag==0);
    p.magnet_flag=1;p.state=PlayerState::excluded_pair;p.field1a8=4;
    assert(!pull_player(p,true,miss).considered&&p.magnet_flag==0);
    std::cout<<"FBZ ElectroMagnet timing, shield and draw gates OK\n";
}
