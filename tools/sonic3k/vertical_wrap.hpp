#pragma once
#include <cmath>
#include <stdexcept>

namespace vertical_wrap {
struct Seam {
    int period=0,buffer=0;
    void configure(unsigned height,int overlap) {
        if(height>65535 || overlap<=0 || overlap%32 || overlap>=int(height*16)/2)
            throw std::runtime_error("invalid vertical seam");
        buffer=overlap;period=int(height*16)-buffer;
    }
    // The original uses player center. The probe stores a foot sensor;
    // use its existing approximate 16-pixel center offset.
    double displacement(double feet) const {
        if(!period)return 0;
        if(!std::isfinite(feet))throw std::runtime_error("invalid wrap coordinate");
        double center=feet-16;
        if(center>=period+buffer/2.0)return -period;
        if(center<buffer/2.0)return period;
        return 0;
    }
};
}
