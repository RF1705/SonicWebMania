#include "bridge_platform.hpp"
#include <cassert>
#include <iostream>
#include <vector>

struct Platform { bool enabled=true; };
struct Player {
    std::vector<Platform> platforms=std::vector<Platform>(3);
    int riding=1, slopeAngle=12;
    bool grounded=true;
    double x=100, y=50, vx=2, vy=0;
    unsigned clock=42;
};

int main() {
    Player p;
    bridge::setEnabled(p,0,0);
    assert(!p.platforms[0].enabled && p.grounded && p.riding==1);
    bridge::setEnabled(p,1,0);
    assert(!p.platforms[1].enabled && !p.grounded && p.riding==-1 && p.slopeAngle==0);
    assert(p.x==100 && p.y==50 && p.vx==2 && p.vy==0 && p.clock==42);
    bridge::setEnabled(p,1,1);
    assert(p.platforms[1].enabled && !p.grounded && p.riding==-1);
    for(auto invalid:std::vector<int>{-1,3}) {
        bool caught=false;
        try {bridge::setEnabled(p,invalid,0);} catch(const std::runtime_error &) {caught=true;}
        assert(caught);
    }
    bool caught=false;
    try {bridge::setEnabled(p,0,2);} catch(const std::runtime_error &) {caught=true;}
    assert(caught && !p.platforms[0].enabled);
    std::cout << "Platform enable command: release, isolation, restore and validation OK\n";
}
