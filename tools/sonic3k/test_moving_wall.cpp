#include "geometry.hpp"
#include "moving_wall.hpp"
#include <cassert>
#include <sstream>

struct Player {Geometry &g;unsigned plane;double x,y;bool grounded=false;int riding=-1;};
static Geometry fixture() {
    std::string bytes("S3KGEO1\0",8);
    auto le=[&](unsigned v,int n){for(int i=0;i<n;++i)bytes+=char((v>>(8*i))&255);};
    le(32,2);le(32,2);le(128*65536,4);le(160*65536,4);
    std::vector<uint8_t> masks(2*1024*38);
    for(unsigned plane=0;plane<2;++plane)for(unsigned i=0;i<16;++i)masks[(plane*1024+1)*38+16+i]=1;
    bytes.append(reinterpret_cast<const char*>(masks.data()),masks.size());
    for(int layer=0;layer<2;++layer)for(int row=0;row<32;++row)for(int col=0;col<32;++col)
        le(layer==0 && (row==12 || (col==9 && row>=6 && row<12))?0xf001:0xffff,2);
    std::istringstream in(bytes);return Geometry(in);
}
int main(int argc,char **argv) {
    for(unsigned plane=0;plane<2;++plane) {
        auto g=fixture();std::istringstream data("6 6 61441 6 7 61441 6 8 61441 6 9 61441 6 10 61441 6 11 61441");
        g.configureMoving(data,6);
        assert(g.movingWallSolid(111,120,plane) && !g.movingWallSolid(112,120,plane));
        assert(g.wallSolid(111,120,plane) && !g.staticWallSolid(111,120,plane));
        assert(g.floorBetween(111,80,190,plane)==96 && !g.floorBetween(112,80,190,plane));
        Player p{g,plane,119,150};
        assert(moving_wall::advance(p,1) && p.x==120);
        assert(moving_wall::advance(p,3) && p.x==122);
        assert(g.floorBetween(114,80,190,plane)==96 && !g.floorBetween(114,97,111,plane));
        assert(g.floorAngleAt(114,96,plane)==0);
        bool invalid=false;try{moving_wall::advance(p,6);}catch(const std::runtime_error &){invalid=true;}
        assert(invalid && g.movingOffset==3 && p.x==122);
        // Static wall begins at x=144. The body can move until its right edge is x=143.
        for(int offset=4;offset<=17;++offset)assert(moving_wall::advance(p,offset));
        assert(p.x==136 && g.movingOffset==17);
        assert(!moving_wall::advance(p,18) && p.x==136);
        assert(moving_wall::advance(p,-1) && g.movingOffset==0 && p.x==136);
        // No displacement when the player is outside the layer's vertical extent.
        p.y=80;assert(moving_wall::advance(p,2) && p.x==136);
        std::cout<<"Plane "<<plane<<": wall and floor queries, one/two-pixel pushing, static obstruction/crush, reset OK\n";
    }
    for(unsigned plane=0;plane<2;++plane) {
        auto g=fixture();std::istringstream data("6 6 61441");
        g.configureMoving(data,1);
        Player p{g,plane,104,96,true,-1};
        assert(moving_wall::descend(p,1) && p.y==97);
        assert(g.floorBetween(104,96,115,plane)==97);
        assert(!g.movingWallSolid(104,96,plane) && g.movingWallSolid(104,97,plane));
        assert(g.floorAngleAt(104,97,plane)==0);
        assert(moving_wall::descend(p,3) && p.y==99);
        assert(g.floorBetween(104,98,115,plane)==99);
        bool invalid=false;try{moving_wall::descend(p,6);}catch(const std::runtime_error &){invalid=true;}
        assert(invalid && g.movingOffsetY==3);
        p.x=80;p.y=96;p.grounded=false;
        assert(moving_wall::descend(p,4) && p.y==96);
        std::cout<<"Plane "<<plane<<": vertical mask translation and floor rider transport OK\n";
    }
    if(argc==3) {
        std::ifstream in(argv[1],std::ios::binary);Geometry g(in);
        std::ifstream data(argv[2]);unsigned count;data>>count;g.configureMoving(data,count);assert(count==1024);
        for(unsigned plane=0;plane<2;++plane) {
            std::vector<bool> expected;
            for(int y=1536;y<2048;y+=3)for(int x=1024;x<1536;x+=3)expected.push_back(g.movingWallSolid(x,y,plane));
            assert(std::count(expected.begin(),expected.end(),true)>0);
            for(int offset:{1,7,512,1536}) {
                g.movingOffset=offset;size_t i=0;
                for(int y=1536;y<2048;y+=3)for(int x=1024;x<1536;x+=3)assert(g.movingWallSolid(x+offset,y,plane)==expected[i++]);
            }
            g.movingOffset=0;
            std::cout<<"Original HCZ2 plane "<<plane<<": "<<expected.size()*4<<" shifted mask comparisons OK\n";
        }
    } else assert(argc==1);
}
