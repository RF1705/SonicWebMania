#pragma once
// Experimental directional surface queries and tangent tracking. Not game logic.
#include "geometry.hpp"
#include <cmath>
#include <iomanip>
#include <string>

namespace surface {
constexpr double tau=6.283185307179586;
enum Mode { Floor, Right, Ceiling, Left };
constexpr int dx[]={0,1,0,-1}, dy[]={1,0,-1,0};
struct Hit { int x,y,angle; Mode mode; };
inline int wrap(int a) { return ((a%256)+256)%256; }
inline int distance(int a,int b) { return std::abs(wrap(a-b+128)-128); }
inline int nominal(Mode m) { return wrap(-64*int(m)); }

// A direction tests the corresponding RSDK solidity bit. Read the original
// column masks after undoing tile flips. Outside the scene is empty.
inline std::optional<int> solid(const Geometry &g,int x,int y,unsigned plane,Mode mode) {
    if(plane>1 || x<0 || y<0 || x>=int(g.w*16) || y>=int(g.h*16)) return {};
    for(const auto &layer:g.layers) {
        uint16_t t=layer[size_t(y/16)*g.w+unsigned(x)/16];
        if(t==0xffff || !(t&(1u<<(12+2*plane+(mode!=Floor))))) continue;
        const auto *m=&g.masks[(plane*1024+(t&1023))*38];
        unsigned col=unsigned(x)%16,row=unsigned(y)%16;
        if(t&0x400) col=15-col;
        if(t&0x800) row=15-row;
        if(!m[16+col] || m[col]>15 || (m[32]?row>m[col]:row<m[col])) continue;
        // Transform the four stored angles exactly as the RSDK tile flips do.
        int a[]={m[33],m[34],m[36],m[35]};
        if(t&0x800) {std::swap(a[Floor],a[Ceiling]); for(auto &v:a) v=128-v;}
        if(t&0x400) {std::swap(a[Right],a[Left]); for(auto &v:a) v=-v;}
        return wrap(a[mode]);
    }
    return {};
}
inline std::optional<Hit> edge(const Geometry &g,int x,int y,unsigned plane,Mode mode) {
    auto a=solid(g,x,y,plane,mode);
    if(!a || solid(g,x-dx[mode],y-dy[mode],plane,mode)) return {};
    return Hit{x,y,*a,mode};
}
inline std::optional<Hit> ray(const Geometry &g,int x,int y,unsigned plane,Mode mode,int range) {
    for(int i=0;i<=range;++i) {
        auto h=edge(g,x+i*dx[mode],y+i*dy[mode],plane,mode);
        if(h) return h;
    }
    return {};
}

// Single contact-point experiment. Track the tangent rather than horizontal
// speed. Search locally across all four modes to permit smooth transitions.
// This is not a full player body, sensor pair, or exact Origins physics.
struct Switch {int slot; double x,y; unsigned flags,size,angle,onPath;};
struct Rider {
    const Geometry &g; unsigned plane; double x,y,speed,vx=0,vy=0;
    int angle; Mode mode; bool attached=true;
    std::vector<Switch> switches;
    unsigned priority=0;
    Rider(const Geometry &geo,unsigned p,Hit h,double s):g(geo),plane(p),x(h.x),y(h.y),speed(s),angle(h.angle),mode(h.mode) {}
    void detach() { double a=angle*tau/256; vx=speed*std::cos(a); vy=speed*std::sin(a); attached=false; }
    void updatePlane() {
        double a=angle*tau/256;
        double cx=x+12*std::sin(a),cy=y-12*std::cos(a);
        for(const auto &s:switches) {
            double sa=s.angle*tau/256,c=std::cos(sa),sn=std::sin(sa);
            double lx=(cx-s.x)*c-(cy-s.y)*sn,ly=(cx-s.x)*sn+(cy-s.y)*c;
            double lv=speed*(std::cos(a)*c-std::sin(a)*sn);
            if(std::abs(lx)>=24 || std::abs(ly)>=s.size*8) continue;
            unsigned bits=(lx+lv>=0)?s.flags>>2:s.flags;
            plane=(bits>>1)&1;priority=bits&1;
        }
    }
    void tick(bool jump=false) {
        if(!attached) {vy+=0.21875;x+=vx;y+=vy;return;}
        if(jump) {detach();double a=angle*tau/256;vx+=6.5*std::sin(a);vy-=6.5*std::cos(a);return;}
        speed+=0.125*std::sin(angle*tau/256);
        if(distance(angle,0)>=64 && std::abs(speed)<2.5) {detach();return;}
        int steps=std::max(1,int(std::ceil(std::abs(speed))));
        for(int i=0;i<steps;++i) {
            updatePlane();
            double a=angle*tau/256, tx=std::cos(a),ty=std::sin(a);
            double px=x+tx*speed/steps,py=y+ty*speed/steps;
            std::optional<Hit> best; double cost=1e9;
            for(int iy=int(std::floor(py))-3;iy<=int(std::ceil(py))+3;++iy)
                for(int ix=int(std::floor(px))-3;ix<=int(std::ceil(px))+3;++ix)
                    for(int j=0;j<4;++j) {
                        auto h=edge(g,ix,iy,plane,Mode(j));
                        if(!h || distance(h->angle,angle)>48 || distance(h->angle,nominal(h->mode))>48) continue;
                        double ex=ix-px,ey=iy-py;
                        double score=ex*ex+ey*ey+0.01*distance(h->angle,angle)+0.01*distance(h->angle,nominal(h->mode));
                        if(score<cost) {cost=score;best=h;}
                    }
            if(!best || cost>12) {detach();return;}
            // Correct only the normal component to retain subpixel motion.
            angle=best->angle;mode=best->mode;
            a=angle*tau/256; double nx=-std::sin(a),ny=std::cos(a);
            double correction=(best->x-px)*nx+(best->y-py)*ny;
            x=px+nx*correction;y=py+ny*correction;
        }
        vx=speed*std::cos(angle*tau/256);vy=speed*std::sin(angle*tau/256);
    }
};
}

