#pragma once
#include <cmath>
#include <utility>

namespace rope {
struct Swing {
    int slot; double x,y; unsigned length,phase;
    std::pair<double,double> handle(unsigned clock) const {
        constexpr double tau=6.283185307179586;
        int wave=11*int(512*std::sin((phase+3u*(clock%512))%512*tau/512));
        const int offset=int(std::floor(wave/8.0));
        double px=x,py=y;
        for(unsigned i=0;i<=length;++i) {
            int a=int(std::floor(wave/64.0))&511;
            px-=16*std::sin(a*tau/512);py+=16*std::cos(a*tau/512);
            wave+=offset;
        }
        return {px,py};
    }
};
}
