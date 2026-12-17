#include "lbz_big_arm_ending.hpp"
#include <cassert>
#include <iostream>

using namespace lbz_big_arm;
int main() {
    Camera c{17000,1300,424,212,120};
    Core b(17200,1800);b.hp=0;b.phase=Phase::defeat_pending;
    EndingSequence seq(4,0);
    auto creep=[&](int player=17212){return seq.creep(b,c,240,player);};
    assert(creep(17211).move_player_right);
    assert(creep(17213).center_player);
    for(int i=3;i<210;++i)assert(!creep().paired_effects);
    assert(creep().paired_effects&&seq.timer==210);
    while(seq.timer<240)assert(!creep().falling_debris);
    for(int i=0;i<3;++i)assert(!creep().falling_debris);
    assert(creep().falling_debris&&seq.interval==6&&seq.interval_counter==0);
    for(int i=0;i<5;++i)assert(!creep().falling_debris);
    assert(creep().falling_debris&&seq.interval==8);
    while(seq.timer<299)assert(!creep().background_300);
    assert(creep().background_300);
    while(seq.timer<440)assert(!creep().background_motion);
    b.vy=0;
    auto e=creep();assert(e.background_motion&&e.background_dy==0xe0);
    while(seq.timer<599)creep();
    e=creep();assert(e.background_600&&!e.background_motion);
    while(seq.timer<769)assert(!creep().falling_debris);
    e=creep();assert(e.death_egg&&e.death_egg_position.x==17308LL*unit&&e.death_egg_position.y==1252LL*unit);
    while(seq.timer<829)assert(creep().background_motion);
    assert(!creep().background_motion);
    while(seq.timer<939)assert(!creep().begin_clear_sky);
    e=creep();assert(e.victory_music&&e.begin_clear_sky&&seq.timer==0);

    int fade=6;
    auto clear=[&](bool egg=false){return seq.clear(b,fade,900,egg);};
    e=clear();assert(e.palette_fade&&fade==2&&seq.timer==0);
    e=clear();assert(e.palette_fade&&fade==-2&&seq.timer==0);
    assert(clear().pose_players&&seq.timer==1);
    while(seq.timer<104)assert(!clear().setup_105);
    assert(clear().setup_105);
    while(seq.timer<629)assert(!clear().place_at_sky);
    e=clear();assert(e.place_at_sky&&e.wait_for_eggman&&seq.timer==629);
    assert(b.position.y==900LL*unit&&b.vy==0);
    for(int i=0;i<10;++i) {
        e=clear();assert(!e.place_at_sky&&e.wait_for_eggman&&seq.timer==629);
    }
    assert(clear(true).eggman_audio&&seq.timer==630);
    while(seq.timer<1230)assert(!clear().sky_scroll);
    e=clear();assert(e.sky_scroll&&b.vy==-0x1c00&&e.entity_dy==b.vy/2+b.vy/4);
    while(seq.timer<1289)assert(clear().sky_scroll);
    auto y=b.position.y;
    e=clear();assert(e.halfway_music&&!e.sky_scroll&&b.position.y==y);
    assert(clear().sky_scroll);
    assert(b.vy<=-3*unit&&b.vy>-3*unit-0x1c00);
    std::cout<<"BigArm ExplosionCreep and ClearSky timeline, gate, fade and scroll OK\n";
}
