// Headless experimental movement, not an implementation of Origins physics.
#include "geometry.hpp"
#include <cmath>
#include <string>
#include <iomanip>

struct Player {
    const Geometry &g;
    unsigned plane;
    double x, y, vx=0, vy=0; // y is the point sensor, NOT sprite center.
    bool grounded=false;
    unsigned jumps=0, landings=0;
    static constexpr double gravity=0.21875, acceleration=0.046875, airAccel=0.09375;
    static constexpr double maxSpeed=6.0, jumpSpeed=6.5;
    Player(const Geometry &geo,unsigned p):g(geo),plane(p),x(g.spawnX/65536.0),y(g.spawnY/65536.0) {}
    // Approximate body sensors. The original Origins player uses more
    // detailed angle-aware collision; this preview intentionally does not.
    bool sideBlocked(double nx, int dir) const {
        int edge=int(std::floor(nx+dir*8));
        for(int offset: {8,16,23})
            if(g.wallSolid(edge,int(std::floor(y))-offset,plane)) return true;
        return false;
    }
    bool roofBlocked(double ny) const {
        for(int dx: {-6,0,6})
            if(g.wallSolid(int(std::floor(x))+dx,int(std::floor(ny))-24,plane)) return true;
        return false;
    }
    void tick(int dir, bool jump) {
        if (dir) vx=std::clamp(vx+dir*(grounded?acceleration:airAccel),-maxSpeed,maxSpeed);
        else if (grounded) vx=std::copysign(std::max(0.0,std::abs(vx)-acceleration),vx);
        if (jump && grounded) {vy=-jumpSpeed; grounded=false; ++jumps;}
        const int steps=std::max(1,int(std::ceil(std::abs(vx))));
        const double dx=vx/steps;
        for(int i=0;i<steps;++i) {
            double nx=std::clamp(x+dx,0.0,double(g.w*16-1));
            if(dx && sideBlocked(nx,dx>0?1:-1)) {vx=0;break;}
            x=nx;
            if(grounded) {
                int sy=int(std::lround(y));
                auto f=g.floorBetween(int(x),sy-2,sy+2,plane);
                if(f) y=*f;
                else grounded=false;
            }
        }
        if(grounded) return;
        vy+=gravity;
        double next=y+vy;
        if(vy>=0) {
            auto f=g.floorBetween(int(x),int(std::ceil(y)),int(std::floor(next)),plane);
            if(f) { y=*f; vy=0; grounded=true; ++landings; return; }
        } else {
            const int n=std::max(1,int(std::ceil(-vy)));
            const double dy=vy/n;
            for(int i=0;i<n;++i) {
                if(roofBlocked(y+dy)) {vy=0;return;}
                y+=dy;
            }
            return;
        }
        y=next;
    }

};

int main(int argc,char **argv) {
    if(argc!=4) {std::cerr<<"usage: movement_probe fixture {0|1} {idle|jump|right|left|right-jump|interactive}\n";return 2;}
    try {
        std::ifstream in(argv[1],std::ios::binary);
        Geometry g(in);
        std::string plane=argv[2], mode=argv[3];
        if(plane!="0"&&plane!="1") throw std::runtime_error("invalid plane");
        if(mode!="interactive"&&mode!="idle"&&mode!="jump"&&mode!="right"&&mode!="left"&&mode!="right-jump") throw std::runtime_error("invalid scenario");
        Player p(g,plane=="1"?1:0);
        std::cout<<"frame,x,y,vx,vy,grounded,jumps,landings\n"<<std::fixed<<std::setprecision(5);
        if(mode=="interactive") {
            auto report=[&] {std::cout<<p.x<<','<<p.y<<','<<p.vx<<','<<p.vy<<','<<p.grounded<<'\n'<<std::flush;};
            report();
            int dir,jump;
            while(std::cin>>dir>>jump) {
                if(dir < -1 || dir > 1 || (jump!=0 && jump!=1)) throw std::runtime_error("invalid input");
                p.tick(dir,jump!=0);
                if(p.y>g.h*16+128) {p.x=g.spawnX/65536.0;p.y=g.spawnY/65536.0;p.vx=p.vy=0;p.grounded=false;}
                report();
            }
            return 0;
        }
        for(int frame=0;frame<=180;++frame) {
            if(frame) {
                int dir=frame>=30?(mode=="left"?-1:(mode=="right"||mode=="right-jump"?1:0)):0;
                p.tick(dir,frame==40&&(mode=="jump"||mode=="right-jump"));
            }
            std::cout<<frame<<','<<p.x<<','<<p.y<<','<<p.vx<<','<<p.vy<<','<<p.grounded<<','<<p.jumps<<','<<p.landings<<'\n';
            if(p.y>g.h*16+128) break;
        }
        return 0;
    } catch(const std::exception &e) {std::cerr<<e.what()<<'\n';return 1;}
}
