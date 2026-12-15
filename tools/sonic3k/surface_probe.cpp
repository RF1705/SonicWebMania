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
int wrap(int a) { return ((a%256)+256)%256; }
int distance(int a,int b) { return std::abs(wrap(a-b+128)-128); }
int nominal(Mode m) { return wrap(-64*int(m)); }

// A direction tests the corresponding RSDK solidity bit. Read the original
// column masks after undoing tile flips. Outside the scene is empty.
std::optional<int> solid(const Geometry &g,int x,int y,unsigned plane,Mode mode) {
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
std::optional<Hit> edge(const Geometry &g,int x,int y,unsigned plane,Mode mode) {
    auto a=solid(g,x,y,plane,mode);
    if(!a || solid(g,x-dx[mode],y-dy[mode],plane,mode)) return {};
    return Hit{x,y,*a,mode};
}
std::optional<Hit> ray(const Geometry &g,int x,int y,unsigned plane,Mode mode,int range) {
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

int main(int argc,char **argv) {
    using namespace surface;
    if(argc!=9 && argc!=11 && argc!=12) {std::cerr<<"usage: surface_probe fixture plane x y mode range ray|ride jump-frame [speed frames [switch-fixture]]\n";return 2;}
    try {
        std::ifstream in(argv[1],std::ios::binary);Geometry g(in);
        int p=std::stoi(argv[2]),x=std::stoi(argv[3]),y=std::stoi(argv[4]),m=std::stoi(argv[5]),r=std::stoi(argv[6]);
        // argv[7] is action; argv[8] is jump frame (-1 disables).
        std::string action=argv[7];int jump=std::stoi(argv[8]);
        if(p<0||p>1||m<0||m>3||r<0||r>4096||x<0||y<0||x>=int(g.w*16)||y>=int(g.h*16)) throw std::runtime_error("invalid query");
        auto h=ray(g,x,y,unsigned(p),Mode(m),r);
        if(!h) {std::cout<<"none\n";return 0;}
        if(action=="ray" && argc==9) {std::cout<<h->x<<','<<h->y<<','<<h->angle<<','<<h->mode<<'\n';return 0;}
        if(action!="ride" || (argc!=11 && argc!=12)) throw std::runtime_error("invalid action");
        double s=std::stod(argv[9]);int frames=std::stoi(argv[10]);
        if(!std::isfinite(s)||std::abs(s)>32||frames<0||frames>10000) throw std::runtime_error("invalid ride");
        Rider rider(g,unsigned(p),*h,s);
        if(argc==12) {
            std::ifstream input(argv[11]);
            if(!input) throw std::runtime_error("cannot open switch fixture");
            Switch sw{};
            while(input>>sw.slot>>sw.x>>sw.y>>sw.flags>>sw.size>>sw.angle>>sw.onPath) {
                if(sw.slot<0 || !std::isfinite(sw.x)||!std::isfinite(sw.y)||sw.flags>15||!sw.size||sw.size>255||sw.angle>255||sw.onPath>1||rider.switches.size()>=2048) throw std::runtime_error("invalid switch");
                rider.switches.push_back(sw);
            }
            if(!input.eof()) throw std::runtime_error("invalid switch fixture");
        }
        std::cout<<"frame,x,y,speed,angle,mode,attached,vx,vy,plane,priority\n"<<std::fixed<<std::setprecision(5);
        for(int i=0;i<=frames;++i) {
            if(i) rider.tick(i==jump);
            std::cout<<i<<','<<rider.x<<','<<rider.y<<','<<rider.speed<<','<<rider.angle<<','<<rider.mode<<','<<rider.attached<<','<<rider.vx<<','<<rider.vy<<','<<rider.plane<<','<<rider.priority<<'\n';
            if(!std::isfinite(rider.x)||!std::isfinite(rider.y)||std::abs(rider.x)>1e7||std::abs(rider.y)>1e7) break;
        }
        return 0;
    } catch(const std::exception &e) {std::cerr<<e.what()<<'\n';return 1;}
}
