#pragma once
#include <algorithm>
#include <cmath>
#include <cstddef>
#include <stdexcept>

namespace current {
inline void validate(double vx,double vy) {
    if(!std::isfinite(vx) || !std::isfinite(vy) || std::abs(vx)>64 || std::abs(vy)>64)
        throw std::runtime_error("invalid current velocity");
}

// A current is a one-frame velocity override, not a position change.
template<class Player>
void prepare(Player &p,double vx,double vy) {
    validate(vx,vy);
    p.vx=vx;p.vy=vy;
    p.grounded=false;p.riding=-1;p.slopeAngle=0;
    p.charge=0;p.crouch=p.rolling=false;p.fired=-1;
    if(vx) p.facing=vx<0?-1:1;
}

// Shared with normal movement: preserve wall, floor, platform and roof
// collision; only the velocity calculation and gravity differ in currents.
template<class Player>
void moveWithCollision(Player &p,double gravity) {
    auto &g=p.g;
    auto &x=p.x;auto &y=p.y;auto &vx=p.vx;auto &vy=p.vy;
    auto &grounded=p.grounded;auto &riding=p.riding;auto &slopeAngle=p.slopeAngle;
    const auto plane=p.plane;const auto clock=p.clock;
    auto &platforms=p.platforms;
    const int steps=std::max(1,int(std::ceil(std::abs(vx))));
    const double dx=vx/steps;
    for(int i=0;i<steps;++i) {
        double nx=std::clamp(x+dx,0.0,double(g.w*16-1));
        if(dx && p.sideBlocked(nx,dx>0?1:-1)) {vx=0;break;}
        x=nx;
        if(grounded) {
            if(riding>=0) {
                const auto &platform=platforms[std::size_t(riding)];
                if(x>=platform.px(clock)+platform.left && x<=platform.px(clock)+platform.right) continue;
                riding=-1; grounded=false; continue;
            }
            int sy=int(std::lround(y));
            auto f=g.floorBetween(int(x),sy-2,sy+2,plane);
            if(f) {y=*f;slopeAngle=g.floorAngleAt(int(x),*f,plane);}
            else grounded=false;
        }
    }
    if(grounded) return;
    vy+=gravity;
    double next=y+vy;
    if(vy>=0) {
        auto f=g.floorBetween(int(x),int(std::ceil(y)),int(std::floor(next)),plane);
        double best=f?double(*f):next+1;
        int platform=-1;
        for(std::size_t i=0;i<platforms.size();++i) {
            const auto &item=platforms[i];
            if(!item.enabled) continue;
            double px=item.px(clock), top=item.py(clock);
            if(x>=px+item.left && x<=px+item.right && y<=item.py(clock-1)+0.01 && next>=top && top<best) {
                best=top; platform=int(i);
            }
        }
        if(platform>=0 || f) {
            y=best;vy=0;grounded=true;riding=platform;
            if(platform>=0 && platforms[std::size_t(platform)].fallRate>0 && !platforms[std::size_t(platform)].fallStart)
                platforms[std::size_t(platform)].fallStart=clock;
            slopeAngle=platform<0?g.floorAngleAt(int(x),int(y),plane):0;
            ++p.landings;return;
        }
    } else {
        const int n=std::max(1,int(std::ceil(-vy)));
        const double dy=vy/n;
        for(int i=0;i<n;++i) {
            if(p.roofBlocked(y+dy)) {vy=0;return;}
            y+=dy;
        }
        return;
    }
    y=next;
}
}
