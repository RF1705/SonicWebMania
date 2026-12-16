#pragma once
#include <cmath>
#include <stdexcept>

namespace moving_wall {
// The rendered layer is rasterized at floor(offset), so its collision uses
// the same integer offset. The HCZ2 event advances by at most two pixels.
// A false return means the new wall overlaps the preview body and there
// is no free position within the swept distance. The caller handles death.
template<class Player>
bool advance(Player &p,int offset) {
    auto &g=p.g;
    if(g.moving.empty()) throw std::runtime_error("moving layer not configured");
    if(offset==-1) {g.movingOffset=0;return true;}
    if(offset<g.movingOffset || offset>1536 || offset-g.movingOffset>2)
        throw std::runtime_error("invalid moving layer offset");
    int delta=offset-g.movingOffset;
    if(!delta)return true;
    auto overlaps=[&](double x,bool moving) {
        int px=int(std::floor(x)),py=int(std::floor(p.y));
        for(int dx=-7;dx<=7;++dx) for(int dy=1;dy<=23;++dy)
            if(moving?g.movingWallSolid(px+dx,py-dy,p.plane):g.staticWallSolid(px+dx,py-dy,p.plane)) return true;
        return false;
    };
    // Do not turn preexisting overlap into a wall-induced displacement.
    bool wasInside=overlaps(p.x,true);
    g.movingOffset=offset;
    if(!overlaps(p.x,true))return true;
    if(wasInside)return false;
    for(int step=1;step<=delta;++step) {
        double nx=p.x+step;
        if(nx>=g.w*16 || overlaps(nx,false))return false;
        if(!overlaps(nx,true)) {p.x=nx;return true;}
    }
    return false;
}
}
