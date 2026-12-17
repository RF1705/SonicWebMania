#include "lbz_beam_collision.hpp"
#include <cassert>
#include <cmath>
#include <iostream>

using namespace lbz_beam;
// Test lookup provider. The real adapter must use the engine's tables.
static int sine(int a) {return int(std::sin(a*6.283185307179586/256)*256);}
static int cosine(int a) {return sine((a+64)&255);}
int main() {
    Core b(100,200);
    SpikeOrbit orbit;
    orbit.angle=1;
    orbit.advance(b,0,5,cosine,sine);
    assert(orbit.angle==0&&orbit.position.x==132*unit&&orbit.position.y==180*unit);
    auto spike=spike_region(orbit);
    assert(spike.local.left==-6&&spike.local.right==6&&spike.local.top==-6&&spike.local.bottom==6);
    assert(overlaps(spike,{131,175,139,185}));
    assert(!overlaps(spike,{138,175,145,185}));
    orbit.advance(b,4,5,cosine,sine);
    assert(orbit.angle==255&&orbit.flip==1);
    // The final frame is tested before advancing the animator.
    for(int i=0;i<3;++i)orbit.advance(b,4,5,cosine,sine);
    assert(orbit.flip==0);
    orbit.angle=65;
    orbit.advance(b,1,5,cosine,sine);
    assert(orbit.position.x==100*unit&&orbit.position.y==212*unit);
    orbit.angle=129;
    orbit.advance(b,1,5,cosine,sine);
    assert(orbit.position.x==68*unit&&orbit.position.y==180*unit);
    orbit.angle=193;
    orbit.advance(b,1,5,cosine,sine);
    assert(orbit.position.x==100*unit&&orbit.position.y==148*unit);
    const auto saved=orbit.position;
    b.y+=unit;
    auto debris=orbit.detach(b,3);
    assert(debris.x==saved.x&&debris.y==saved.y&&debris.part.animation==3&&debris.part.frame==3);
    for(int i=0;i<256;++i)orbit.advance(b,0,5,cosine,sine);
    assert(orbit.angle==192&&orbit.position.y==149*unit);
    for(int hp : {9,5,1}) {
        b.hp=hp;
        auto layout=collision_layout(b,orbit);
        assert(layout.core.kind==ContactKind::attack_core);
        assert(layout.core.local.left==-24&&layout.core.local.bottom==24);
        assert(layout.count==unsigned(hp>5?4:hp>1?3:2));
        for(unsigned i=0;i<layout.count;++i) {
            assert(layout.regions[i].center.y==b.y+(8+40*i)*unit);
            assert(layout.regions[i].local.left==-32&&layout.regions[i].local.bottom==24);
            assert(layout.regions[i].kind==(i+1==layout.count?ContactKind::lower_special:ContactKind::damage_segment));
        }
    }
    b.hp=0;assert(collision_layout(b,orbit).count==0);
    bool rejected=false;
    try{orbit.advance(b,5,5,cosine,sine);}catch(const std::invalid_argument&){rejected=true;}
    assert(rejected);
    std::cout<<"BeamRocket spike orbit, flip, debris anchor and ordered body hitboxes OK\n";
}
