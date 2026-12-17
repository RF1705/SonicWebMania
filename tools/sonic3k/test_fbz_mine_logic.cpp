#include "fbz_mine_logic.hpp"
#include <cassert>
#include <array>
#include <iostream>
using namespace fbz_mine;
int main() {
    Mine m;m.position={100*unit,200*unit};
    std::array<Target,2> targets{{{1,5},{2,2}}};
    std::array<Player,2> players{{{0,0},{16,2}}};
    auto no_target=[](Target&){return false;};
    auto target=[](Target&){return true;};
    auto yes=[](Player&){return true;};
    auto no=[](Player&){return false;};
    auto shield=[](Player& p){return p.field1a8==16;};
    assert(!m.tick(targets,players,no_target,no,no,no).armed);
    assert(m.tick(targets,players,no_target,yes,no,no).armed&&m.timer==31&&m.active==2);
    for(int i=1;i<=30;++i) {
        assert(!m.tick(targets,players,no_target,no,no,no).detonated);
        assert(m.timer==31-i&&m.draw_frame()==i%2);
    }
    auto e=m.tick(targets,players,no_target,yes,shield,no);
    assert(e.detonated&&e.explosion_sound&&e.destroy&&e.explosion_type==1);
    assert(e.explosion_position.y==197*unit&&e.player_hurt==1&&e.player_ground_clear==1);
    assert(!m.tick(targets,players,target,yes,yes,yes).detonated);
    Mine quick;
    assert(quick.tick(targets,players,no_target,yes,no,yes).armed&&quick.timer==1);
    e=quick.tick(targets,players,target,yes,no,yes);
    assert(e.hit_target&&e.explosion_type==3&&e.explosion_position.y==3*unit);
    assert(!e.destroy_target&&targets[1].health==1&&targets[0].health==5&&e.skip_final_pass);
    assert(e.player_hurt==0);
    Mine second;second.timer=1;
    e=second.tick(targets,players,target,yes,no,yes);
    assert(e.destroy_target&&e.target_sound&&targets[1].health==0);
    Mine special;assert(!special.tick(targets,players,no_target,no,no,yes).armed&&special.timer==1);
    std::cout<<"FBZ Mine fuse, flash, target priority and player gates OK\n";
}
