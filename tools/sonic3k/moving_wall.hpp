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

// Experimental descending terrain. Use the same integer displacement for
// floor and wall masks; advance no more than two pixels per game tick.
template<class Player>
bool descend(Player &p,int offset) {
    auto &g=p.g;
    if(g.moving.empty() || g.movingOffset!=0 || offset<g.movingOffsetY ||
       offset>1536 || offset-g.movingOffsetY>2)
        throw std::runtime_error("invalid vertical moving layer offset");
    const int delta=offset-g.movingOffsetY;
    if(!delta)return true;
    const int x=int(std::floor(p.x)), y=int(std::lround(p.y));
    auto floor=g.surface(g.movingTile(x,y),p.plane,unsigned(x)%16);
    const bool carry=p.grounded && p.riding<0 && floor &&
        *floor==(y-g.movingOffsetY)%16;
    auto overlaps=[&](int py,bool moving) {
        for(int dx=-7;dx<=7;++dx) for(int dy=1;dy<=23;++dy)
            if(moving?g.movingWallSolid(x+dx,py-dy,p.plane):
                      g.staticWallSolid(x+dx,py-dy,p.plane))return true;
        return false;
    };
    const bool wasInside=overlaps(y,true);
    g.movingOffsetY=offset;
    if(carry) {
        auto support=g.floorBetween(x,y,y+delta,p.plane);
        if(support && !overlaps(*support,false) && !overlaps(*support,true)) {
            p.y=*support;
            return true;
        }
    }
    if(!overlaps(y,true))return true;
    if(wasInside)return false;
    for(int step=1;step<=delta;++step) {
        if(g.floorBetween(x,y,y+step-1,p.plane) || overlaps(y+step,false))return false;
        if(!overlaps(y+step,true)) {p.y+=step;return true;}
    }
    return false;
}
}
