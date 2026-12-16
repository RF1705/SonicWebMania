#include "geometry.hpp"
#include "current_transport.hpp"
#include <cassert>
#include <limits>
#include <sstream>

struct Platform {
    double x,y;
    int left=-16,right=16;
    bool enabled=true;
    double fallRate=0;
    unsigned fallStart=0;
    double px(unsigned) const {return x;}
    double py(unsigned) const {return y;}
};
struct Player {
    Geometry &g;
    unsigned plane,clock=1,landings=0;
    double x,y,vx=0,vy=0;
    bool grounded=false,crouch=false,rolling=false;
    int riding=-1,slopeAngle=0,charge=0,fired=-1,facing=1;
    std::vector<Platform> platforms;
    Player(Geometry &geo,unsigned pl,double px,double py):g(geo),plane(pl),x(px),y(py) {}
    bool sideBlocked(double nx,int dir) const {
        int edge=int(std::floor(nx+dir*8));
        for(int offset:{8,16,23}) if(g.wallSolid(edge,int(std::floor(y))-offset,plane)) return true;
        return false;
    }
    bool roofBlocked(double ny) const {
        for(int dx:{-6,0,6}) if(g.wallSolid(int(std::floor(x))+dx,int(std::floor(ny))-24,plane)) return true;
        return false;
    }
    void transport(double dx,double dy) {
        current::prepare(*this,dx,dy);
        current::moveWithCollision(*this,0);
    }
};

static Geometry fixture() {
    std::string bytes("S3KGEO1\0",8);
    auto le=[&](unsigned v,int n){for(int i=0;i<n;++i) bytes+=char((v>>(8*i))&255);};
    le(32,2);le(32,2);le(100*65536,4);le(120*65536,4);
    std::vector<unsigned char> masks(2*1024*38);
    for(int plane=0;plane<2;++plane)
        for(int i=0;i<16;++i) masks[(plane*1024+1)*38+16+i]=1;
    bytes.append(reinterpret_cast<const char*>(masks.data()),masks.size());
    for(int layer=0;layer<2;++layer)
        for(int row=0;row<32;++row)
            for(int col=0;col<32;++col)
                le(layer==0 && (row==3 || row==12 || (col==12 && row>3 && row<12))?0xf001:0xffff,2);
    std::istringstream in(bytes);return Geometry(in);
}

int main(int argc,char **argv) {
    auto g=fixture();
    for(unsigned plane=0;plane<2;++plane) {
        Player p(g,plane,100,120);p.grounded=true;p.riding=0;p.charge=8;p.crouch=p.rolling=true;
        p.transport(12.5,-4.25);
        assert(std::abs(p.x-112.5)<1e-8 && std::abs(p.y-115.75)<1e-8 && p.vx==12.5 && p.vy==-4.25);
        assert(!p.grounded && p.riding==-1 && !p.charge && !p.crouch && !p.rolling && p.clock==1);
        p.transport(0,0);assert(std::abs(p.x-112.5)<1e-8 && std::abs(p.y-115.75)<1e-8 && p.vy==0);
        p.x=178;p.y=120;p.transport(20,0);assert(p.x<184 && p.vx==0);
        p.x=220;p.y=120;p.transport(-20,0);assert(p.x>=216 && p.vx==0 && p.facing==-1);
        p.x=100;p.y=96;p.transport(0,-30);assert(p.y==88 && p.vy==0);
        p.x=100;p.y=170;p.transport(0,30);assert(p.y==192 && p.grounded && p.vy==0);
        p.platforms.push_back({100,150});p.x=100;p.y=130;p.transport(0,30);
        assert(p.y==150 && p.riding==0 && p.grounded);
        p.platforms[0].enabled=false;p.x=100;p.y=130;p.transport(0,30);
        assert(p.y==160 && !p.grounded && p.riding==-1);
        p.x=100;p.y=120;p.vx=2;p.vy=1;
        current::moveWithCollision(p,0.21875);assert(p.x==102 && p.y==121.21875);
        for(double invalid:{65.0,-65.0,std::numeric_limits<double>::quiet_NaN(),std::numeric_limits<double>::infinity()}) {
            bool rejected=false;try {p.transport(invalid,0);} catch(const std::runtime_error &) {rejected=true;}
            assert(rejected && p.x==102 && p.y==121.21875 && p.vx==2);
        }
        std::cout<<"Plane "<<plane<<": current motion, no gravity, side/roof/floor/platform collision, dry gravity and validation OK\n";
    }
    if(argc==3) {
        std::ifstream in(argv[1],std::ios::binary);Geometry real(in);
        std::ifstream vectors(argv[2]);int slot;double x,y,vx,vy;int count=0;
        while(vectors>>slot>>x>>y>>vx>>vy) {
            for(unsigned plane=0;plane<2;++plane) {
                // Find an open point close to the original current center.
                bool moved=false;
                for(int oy=-24;oy<=24 && !moved;oy+=4) for(int ox=-24;ox<=24 && !moved;ox+=4) {
                    Player p(real,plane,x+ox,y+oy);
                    if(p.sideBlocked(p.x,1)||p.sideBlocked(p.x,-1)||p.roofBlocked(p.y))continue;
                    double px=p.x,py=p.y;p.transport(vx,vy);
                    if(std::abs(p.x-px-vx)<1e-8 && std::abs(p.y-py-vy)<1e-8 && p.vx==vx && p.vy==vy) moved=true;
                }
                assert(moved);++count;
            }
            std::cout<<"Original current "<<slot<<": vector applied on both planes\n";
        }
        assert(vectors.eof() && count==32);
        std::cout<<count<<" original geometry/vector cases passed\n";
    } else assert(argc==1);
}
