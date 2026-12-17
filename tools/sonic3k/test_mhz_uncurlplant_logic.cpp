#include "mhz_uncurlplant_logic.hpp"
#include <cassert>
#include <iostream>
#include <vector>
using namespace mhz_uncurlplant;
int main() {
    Point origin{100*unit,200*unit};
    auto x=[](int){return 512;};
    auto y=[](int){return 1024;};
    for(bool flip:{false,true}) {
        Core c(origin,flip);
        c.geometry(x,y);
        for(unsigned i=0;i<8;++i) {
            assert(c.segments[i].x==origin.x+(flip?-1:1)*int(i)*512*1024LL);
            assert(c.segments[i].y==origin.y-int(i)*1024*1024LL);
        }
    }
    Core c(origin);
    std::vector<Player> players{{origin,12*unit}};
    int calls=0;
    c.tick(x,y,players,[&](Player&,Point,Box b){
        assert(b.left==-8&&b.top==-12&&b.right==8&&b.bottom==8);
        return ++calls==3?1:0;
    });
    // Rest cumulative angles 0,16,80,176; only three are tested.
    assert(calls==3&&c.contact_count==1&&c.speed_class==2&&c.previous_contact);
    assert(players[0].position.y==origin.y+4*unit);
    calls=0;
    c.tick(x,y,players,[&](Player&,Point,Box){++calls;return 0;});
    assert(c.blend==256&&c.angles[0]==leading[0]&&c.angles[1]==trailing[1]);
    assert(c.contact_count==0&&!c.previous_contact&&c.speed_class==0);
    c.tick(x,y,players,[](Player&,Point,Box){return 0;});
    assert(c.blend==240);
    for(int i=0;i<15;++i)c.tick(x,y,players,[](Player&,Point,Box){return 0;});
    assert(c.blend==0&&c.angles==rest);

    Core slow(origin);
    players[0].vx=4*unit-1;
    slow.tick(x,y,players,[](Player&,Point,Box){return 1;});
    assert(slow.speed_class==0&&slow.contact_count==1);
    slow.deform();
    assert(slow.blend==32&&slow.target[1]==-2);
    players[0].vx=-4*unit;
    slow.tick(x,y,players,[](Player&,Point,Box){return 1;});
    assert(slow.speed_class==1&&slow.contact_count==2);
    slow.deform();assert(slow.blend==96&&slow.target[1]==-24);
    players[0].vx=-12*unit;
    slow.tick(x,y,players,[](Player&,Point,Box){return 1;});
    assert(slow.speed_class==2);
    slow.deform();assert(slow.blend==256);
    std::cout<<"UncurlPlant segment geometry, collision order and speed-dependent deformation OK\n";
}
