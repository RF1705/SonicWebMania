#include "geometry.hpp"

int main(int argc,char **argv) {
    if (argc!=2) {std::cerr<<"usage: geometry_probe fixture\n";return 2;}
    try {
        std::ifstream in(argv[1],std::ios::binary);
        Geometry g(in);
        int x=g.spawnX/65536,y=g.spawnY/65536;
        std::cout<<"Scene "<<g.w*16<<'x'<<g.h*16<<" px, spawn "<<x<<','<<y<<'\n';
        for (unsigned plane=0;plane<2;++plane) {
            auto floor=g.groundBelow(x,y,plane);
            std::cout<<"Plane "<<plane<<": ";
            if(floor) std::cout<<"first floor y="<<*floor<<" (distance "<<*floor-y<<" px)\n";
            else std::cout<<"no floor below spawn\n";
        }
        return 0;
    } catch (const std::exception &e) {std::cerr<<e.what()<<'\n';return 1;}
}
