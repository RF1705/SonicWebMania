#include "surface.hpp"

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
