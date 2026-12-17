#include "mhz_flingramp_logic.hpp"
#include <cassert>
#include <iostream>
using namespace mhz_flingramp;
int main() {
    for(auto d:{Direction::omni,Direction::right,Direction::left}) {
        for(int facing:{0,1,2}) {
            for(int speed:{-8,-4,-3,0,3,4,8}) {
                Core r(d);Player p;
                p.direction=facing;p.vx=speed*unit;p.grounded=true;p.field_30=123;
                int calls=0;
                auto result=r.tick(p,[&](Player&,Box b){
                    ++calls;assert(b.left==-16&&b.top==-16&&b.right==16&&b.bottom==16);
                    return 1;
                });
                const bool right=facing==0&&speed>=4&&d!=Direction::left;
                const bool left=facing==1&&speed<=-4&&d!=Direction::right;
                assert(result.launched==(right||left));
                assert(calls==int(right||left));
                if(right||left) {
                    assert(p.vx==(speed+(right?4:-4))*unit);
                    assert(p.vy==-7*unit&&!p.grounded&&p.field_30==0);
                    assert(result.animation==28);
                } else assert(p.vx==speed*unit&&p.grounded&&p.field_30==123);
            }
        }
    }
    Core r(Direction::right);Player p;
    p.vx=4*unit;p.grounded=false;
    assert(!r.tick(p,[](Player&,Box){assert(false);return 1;}).launched);
    p.grounded=true;
    for(int result:{0,2,-1}) {
        assert(!r.tick(p,[=](Player&,Box){return result;}).launched);
        assert(p.grounded&&p.vx==4*unit);
    }
    assert(r.tick(p,[](Player&,Box){return 1;}).launched);
    assert(!r.tick(p,[](Player&,Box){assert(false);return 1;}).launched);

    Core special(Direction::right,true);Player q;
    q.direction=1;q.vx=4*unit;q.grounded=true;q.special_state=true;
    q.y=100*unit;q.vertical_offset=5*unit;
    assert(special.tick(q,[](Player&,Box){return 1;}).launched);
    assert(q.vx==8*unit&&q.y==95*unit);
    Core left(Direction::left,true);q.grounded=true;q.direction=0;q.vx=-4*unit;
    assert(left.tick(q,[](Player&,Box){return 1;}).launched&&q.vx==-8*unit);
    std::cout<<"FlingRamp direction gates, strict overlap result, launch and stage branch OK\n";
}
