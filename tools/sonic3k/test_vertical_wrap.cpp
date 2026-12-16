#include "vertical_wrap.hpp"
#include <cassert>
#include <iostream>
#include <limits>

int main() {
    vertical_wrap::Seam seam;
    assert(seam.displacement(5000)==0);
    seam.configure(288,512);
    assert(seam.period==4096 && seam.buffer==512);
    assert(seam.displacement(3840)==0);
    assert(seam.displacement(4367.75)==0);
    assert(seam.displacement(4368)==-4096);
    assert(seam.displacement(4372.25)==-4096);
    assert(seam.displacement(272)==0);
    assert(seam.displacement(271.75)==4096);
    for(double y:{4368.0,4372.25,271.75,268.0}) {
        double next=y+seam.displacement(y);
        assert(seam.displacement(next)==0);
    }
    for(int overlap:{0,-32,31,2304,4608}) {
        bool rejected=false;
        try {seam.configure(288,overlap);}catch(const std::runtime_error &) {rejected=true;}
        assert(rejected && seam.period==4096 && seam.buffer==512);
    }
    bool rejected=false;
    try {seam.displacement(std::numeric_limits<double>::quiet_NaN());}catch(const std::runtime_error &) {rejected=true;}
    assert(rejected);
    std::cout<<"Vertical seam: original period, boundaries, fractional position, no ping-pong and validation OK\n";
}
