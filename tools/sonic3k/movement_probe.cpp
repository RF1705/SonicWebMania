// Headless experimental movement, not an implementation of Origins physics.
#include "surface.hpp"
#include "swing_rope.hpp"
#include "bridge_platform.hpp"
#include "water_physics.hpp"
#include "current_transport.hpp"
#include "moving_wall.hpp"
#include "vertical_wrap.hpp"
#include <cmath>
#include <string>
#include <iomanip>
#include <sstream>

struct Platform { int slot; double x,y,ax,ay; int speed,left,top,right;
    double fallRate=0, fallDistance=0;
    unsigned fallStart=0;
    bool enabled=true;
    double pathDx=0,pathDy=0,pathRate=0;
    unsigned pathStart=0;
    bool pathActive=false;
    double orbitX=0,orbitY=0;
    int orbitSpeed=0,orbitPhase=0;
    unsigned orbitStart=0;
    bool iceRide=false;
    unsigned iceEpoch=0;
    void configureIceRide(unsigned clock) {
        if(iceRide||orbitSpeed||fallRate||pathActive||manualClock||speed<1||speed>16||
           std::max(std::abs(ax),std::abs(ay))>128||(!ax&&!ay)||
           std::hypot(ax,ay)*speed*6.283185307179586/1024>4)
            throw std::runtime_error("invalid ice platform motion");
        iceRide=true;iceEpoch=clock;
    }
    double orbitAngle(unsigned clock) const {
        const auto elapsed=clock>=orbitStart?clock-orbitStart:0u;
        return (orbitPhase+int(elapsed%1024)*orbitSpeed)*6.283185307179586/1024;
    }
    void configureOrbit(double rx,double ry,int rate,int phase,unsigned clock) {
        if(!std::isfinite(rx)||!std::isfinite(ry)||rx<=0||ry<=0||rx>128||ry>128||
           rate<-16||rate>16||!rate||phase<0||phase>=1024||
           std::max(rx,ry)*std::abs(rate)*6.283185307179586/1024>4||
           ax||ay||fallRate||pathActive||manualClock||orbitSpeed)
            throw std::runtime_error("invalid orbit configuration");
        orbitX=rx;orbitY=ry;orbitSpeed=rate;orbitPhase=phase;orbitStart=clock;
    }
    double orbitDx(unsigned clock) const {
        return orbitSpeed?orbitX*(std::cos(orbitAngle(clock))-std::cos(orbitAngle(orbitStart))):0;
    }
    double orbitDy(unsigned clock) const {
        return orbitSpeed?orbitY*(std::sin(orbitAngle(clock))-std::sin(orbitAngle(orbitStart))):0;
    }
    double manualY=0, previousManualY=0;
    unsigned manualClock=0;
    double manualAt(unsigned clock) const {return clock<manualClock?previousManualY:manualY;}
    void scheduleY(double offset,unsigned clock) {
        if(!std::isfinite(offset)||std::abs(offset)>128||std::abs(offset-manualAt(clock))>6||ax||ay||fallRate||pathActive||orbitSpeed)
            throw std::runtime_error("invalid controlled platform offset");
        previousManualY=manualAt(clock);manualY=offset;manualClock=clock+1;
    }
    double pathProgress(unsigned clock) const {
        if(!pathActive || clock<=pathStart)return 0;
        return std::min(1.0,double(clock-pathStart)*pathRate/std::max(std::abs(pathDx),std::abs(pathDy)));
    }
    void startPath(double dx,double dy,double rate,unsigned clock) {
        const double distance=std::max(std::abs(dx),std::abs(dy));
        if(!std::isfinite(dx)||!std::isfinite(dy)||!std::isfinite(rate)||distance<=0||distance>1024||rate<=0||rate>8||ax||ay||fallRate||pathActive||orbitSpeed)
            throw std::runtime_error("invalid platform path");
        pathDx=dx;pathDy=dy;pathRate=rate;pathStart=clock;pathActive=true;
    }
    double wave(unsigned clock) const {const auto t=iceRide?(clock>=iceEpoch?clock-iceEpoch:0u):clock;return std::sin((uint64_t(t)*unsigned(speed)%1024)*6.283185307179586/1024);}
    double px(unsigned clock) const {return x+ax*wave(clock)+pathDx*pathProgress(clock)+orbitDx(clock);}
    double py(unsigned clock) const {return y+ay*wave(clock)+pathDy*pathProgress(clock)+orbitDy(clock)+manualAt(clock)+top+(fallStart && clock>=fallStart?std::min(fallDistance,fallRate*(clock-fallStart)):0);}
};
struct PlaneSwitch { int slot; double x,y; unsigned flags,size,angle,onPath; };
struct Spring { int slot; double x,y; int kind,flip,velocity=0; };

struct Collapse {
    int slot,tx,ty,w,h,kind,delay,respawn,age=-1;
    std::vector<uint16_t> tiles;
    int threshold(int i,int j) const {return delay+3*(h+2*(kind?w-1-i:i)-j);}
};

struct Wall { int slot,tx,ty,w,h,onlyKnux,age=-1; };

struct Zip { int slot; double x,y,endX,endY; };

struct Cylinder { int slot; double x,y; int type,length,radius; };

struct Player {
    Geometry &g;
    double fieldAcceleration=0;
    bool snowboard=false,iceCarry=false,frozen=false;
    struct IceRegion { double left,top,right,bottom; unsigned planes; };
    std::vector<IceRegion> iceRegions;
    void configureIce(std::istream &in,unsigned count) {
        if(count>256)throw std::runtime_error("too many ice regions");
        std::vector<IceRegion> regions;
        for(unsigned i=0;i<count;++i) {
            IceRegion r{};
            if(!(in>>r.left>>r.top>>r.right>>r.bottom>>r.planes)||
               !std::isfinite(r.left)||!std::isfinite(r.top)||!std::isfinite(r.right)||!std::isfinite(r.bottom)||
               r.left<0||r.top<0||r.right>g.w*16||r.bottom>g.h*16||r.left>=r.right||r.top>=r.bottom||r.planes<1||r.planes>3)
                throw std::runtime_error("invalid ice region");
            regions.push_back(r);
        }
        iceRegions=std::move(regions);
    }
    bool onIce() const {
        if(!grounded||riding>=0||underwater)return false;
        return std::any_of(iceRegions.begin(),iceRegions.end(),[this](const IceRegion &r){
            return (r.planes&(1u<<plane))&&x>=r.left&&x<r.right&&y>=r.top&&y<r.bottom;
        });
    }
    // Explicit, reversible boss arena destruction. Keep original tile words
    // on both foreground layers, including their collision-plane flags.
    std::vector<std::pair<size_t,std::array<uint16_t,2>>> brokenFloor;
    void breakFloor(unsigned col,unsigned row,unsigned width) {
        if(!width||width>64||col>=g.w||width>g.w-col||row>=g.h)
            throw std::runtime_error("invalid boss floor segment");
        for(unsigned i=0;i<width;++i) {
            const size_t index=size_t(row)*g.w+col+i;
            auto existing=std::find_if(brokenFloor.begin(),brokenFloor.end(),
                [index](const auto &item){return item.first==index;});
            if(existing==brokenFloor.end())
                brokenFloor.push_back({index,{g.layers[0][index],g.layers[1][index]}});
            g.layers[0][index]=g.layers[1][index]=0xffff;
        }
    }
    struct IceBlock { unsigned col,row,w,h,attacks; int age=-1; };
    std::vector<IceBlock> iceBlocks;
    unsigned iceAttack=0;
    bool iceJump=false;
    void configureIceBlocks(std::istream &in,unsigned count) {
        if(count>256||!iceBlocks.empty())throw std::runtime_error("invalid ice block count");
        std::vector<IceBlock> blocks;
        for(unsigned i=0;i<count;++i) {
            IceBlock b{};
            if(!(in>>b.col>>b.row>>b.w>>b.h>>b.attacks)||
               !b.w||!b.h||b.w>16||b.h>16||b.col>=g.w||b.row>=g.h||
               b.w>g.w-b.col||b.h>g.h-b.row||!b.attacks||b.attacks>7)
                throw std::runtime_error("invalid ice block");
            for(const auto &a:blocks)
                if(b.col<a.col+a.w&&a.col<b.col+b.w&&b.row<a.row+a.h&&a.row<b.row+b.h)
                    throw std::runtime_error("overlapping ice blocks");
            blocks.push_back(b);
        }
        iceBlocks=std::move(blocks);
    }
    void breakIceAt(int px,int py) {
        if(!iceAttack||px<0||py<0)return;
        unsigned col=unsigned(px)/16,row=unsigned(py)/16;
        for(auto &b:iceBlocks) {
            if(b.age>=0||!(b.attacks&iceAttack)||col<b.col||col>=b.col+b.w||row<b.row||row>=b.row+b.h)continue;
            for(unsigned j=0;j<b.h;++j)breakFloor(b.col,b.row+j,b.w);
            b.age=0;
            return;
        }
    }
    void moveIceAware(double gravity,unsigned attack) {
        iceAttack=attack;
        current::moveWithCollision(*this,gravity);
        iceAttack=0;
        if(grounded)iceJump=false;
    }
    std::vector<Collapse> collapses;
    std::vector<Wall> walls;
    bool knuckles=false;
    std::vector<Cylinder> cylinders;
    int cylinder=-1, cylinderPhase=0, cylinderAngle=768;
    double cylinderSpeed=0;
    unsigned cylinderPriority=0;
    std::vector<rope::Swing> ropes;
    int hanging=-1, grabDelay=0;
    std::vector<Zip> zips;
    int zip=-1;
    double zipSpeed=0;
    unsigned plane, initialPlane, priority=0;
    double checkpointX=0,checkpointY=0;
    unsigned checkpointPlane=0,checkpointPriority=0;
    int checkpointFacing=1;
    bool checkpointSaved=false,fallen=false;
    std::vector<PlaneSwitch> switches;
    double x, y, vx=0, vy=0; // y is the point sensor, NOT sprite center.
    bool grounded=false;
    unsigned jumps=0, landings=0;
    std::vector<Spring> springs;
    std::vector<Platform> platforms;
    size_t logStart=0;
    unsigned clock=0;
    int riding=-1, slopeAngle=0;
    int facing=1, charge=0, fired=-1, cooldown=0;
    bool crouch=false, rolling=false, boosted=false, surfaceEnabled=false;
    std::optional<surface::Rider> surfaceRide;
    bool underwater=false;
    vertical_wrap::Seam seam;
    void applyVerticalWrap() {
        double shift=seam.displacement(y);
        y+=shift;
        if(surfaceRide)surfaceRide->y+=shift;
    }
    Player(Geometry &geo,unsigned p):g(geo),plane(p),initialPlane(p),x(g.spawnX/65536.0),y(g.spawnY/65536.0) {}
    // Approximate body sensors. The original Origins player uses more
    // detailed angle-aware collision; this preview intentionally does not.
    bool wallBlocked(double nx, int dir) {
        double edge=nx+dir*8;
        for(auto &wall:walls) {
            if(wall.age>=0 || edge<wall.tx*16 || edge>=(wall.tx+wall.w)*16 ||
               y<=wall.ty*16 || y-24>=(wall.ty+wall.h)*16) continue;
            if(knuckles || (!wall.onlyKnux && grounded && rolling && std::abs(vx)>=4.5)) wall.age=0;
            else return true;
        }
        return false;
    }
    bool sideBlocked(double nx, int dir) {
        if(wallBlocked(nx,dir)) return true;
        int edge=int(std::floor(nx+dir*8));
        for(int offset: {8,16,23}) {
            int py=int(std::floor(y))-offset;
            if(g.wallSolid(edge,py,plane))breakIceAt(edge,py);
            if(g.wallSolid(edge,py,plane))return true;
        }
        return false;
    }
    bool roofBlocked(double ny) {
        for(int dx: {-6,0,6}) {
            int px=int(std::floor(x))+dx,py=int(std::floor(ny))-24;
            if(g.wallSolid(px,py,plane))breakIceAt(px,py);
            if(g.wallSolid(px,py,plane))return true;
        }
        return false;
    }
    void checkSprings(double oldX,double oldY) {
        if(cooldown) return;
        for(const auto &s:springs) {
            if(s.kind==0) {
                const double top=s.y-8;
                if(vy<0 || oldY>top || y<top || std::abs(x-s.x)>16) continue;
                y=top; vy=-(s.velocity?s.velocity:10); grounded=false;
            } else {
                const int dir=s.flip?-1:1;
                const double edge=s.x+dir*8;
                if((oldX-edge)*dir>8 && (x-edge)*dir>8) continue;
                if((oldX-edge)*dir<0 || (x-oldX)*dir>=0 || std::abs(y-12-s.y)>20) continue;
                x=edge+dir*9;vx=dir*(s.kind==3?16:10);rolling=true;
            }
            fired=s.slot; cooldown=12; charge=0; crouch=false; break;
        }
    }
    void updatePlane() {
        // Rotate to the switch's local coordinates (RSDK angle units, 256/turn).
        // Use the approximate body center; the preview y is a foot sensor.
        for(const auto &s:switches) {
            if(s.onPath && !grounded) continue;
            const double a=s.angle*6.283185307179586/256;
            const double c=std::cos(a), sn=std::sin(a);
            const double dx=x-s.x, dy=y-12-s.y;
            const double localX=dx*c-dy*sn, localY=dx*sn+dy*c;
            const double localV=vx*c-vy*sn;
            if(std::abs(localX)>=24 || std::abs(localY)>=s.size*8) continue;
            const unsigned bits=(localX+localV>=0)?s.flags>>2:s.flags;
            plane=(bits>>1)&1; priority=bits&1;
        }
    }
    // Keep the experimental tangent tracker opt-in. Enter near a switch
    // or on an ascending slope at speed, from a valid floor boundary.
    bool nearSwitch() const {
        for(const auto &s:switches)
            if(((s.flags>>1)&1)!=((s.flags>>3)&1) && std::abs(x-s.x)<250 && std::abs(y-s.y)<240) return true;
        return false;
    }
    void startSurface() {
        if(!surfaceEnabled || surfaceRide || !grounded || riding>=0 || std::abs(vx)<7) return;
        auto h=surface::edge(g,int(x),int(std::lround(y)),plane,surface::Floor);
        if(!h || surface::distance(h->angle,0)>=48) return;
        const bool uphill=std::sin(h->angle*surface::tau/256)*vx<0 && surface::distance(h->angle,0)>=12;
        if(!nearSwitch() && !uphill) return;
        surfaceRide.emplace(g,plane,*h,vx);
        surfaceRide->x=x;
        surfaceRide->priority=priority;
        for(const auto &s:switches) surfaceRide->switches.push_back({s.slot,s.x,s.y,s.flags,s.size,s.angle,s.onPath});
    }
    void leaveSurface() {
        if(!surfaceRide) return;
        double a=surfaceRide->angle*surface::tau/256;
        x+=12*std::sin(a);y+=12*(1-std::cos(a));
        grounded=false;slopeAngle=0;surfaceRide.reset();
    }
    bool followSurface(int dir,bool jump) {
        if(!surfaceRide) return false;
        auto &r=*surfaceRide;
        fired=-1;
        if(cooldown) --cooldown;
        // A held direction maintains momentum; opposite input brakes.
        if(dir && dir*r.speed<0) r.speed+=dir*0.125;
        else if(!dir) r.speed=std::copysign(std::max(0.0,std::abs(r.speed)-0.015625),r.speed);
        if(!jump && r.mode==surface::Floor && (std::abs(r.speed)<5 || (!nearSwitch() && surface::distance(r.angle,0)<12))) {
            vx=r.speed;vy=0;surfaceRide.reset();return false;
        }
        r.tick(jump);
        x=r.x;y=r.y;plane=r.plane;priority=r.priority;
        slopeAngle=r.angle>=128?r.angle-256:r.angle;
        vx=r.vx;vy=r.vy;grounded=r.attached;
        if(!r.attached) {
            // Rotate the old contact point into an upright foot sensor.
            if(jump) ++jumps;
            leaveSurface();
        }
        return true;
    }
    bool saveCheckpoint(int px,int py,unsigned pl,unsigned pr,int direction) {
        if(pl>1 || pr>1 || direction<0 || direction>1 || px<0 || py<0 || px>=int(g.w*16) || py>=int(g.h*16)) return false;
        auto floor=g.floorBetween(px,py,std::min(py+64,int(g.h*16)-1),pl);
        if(!floor) return false;
        checkpointX=px;checkpointY=*floor;checkpointPlane=pl;checkpointPriority=pr;
        checkpointFacing=direction?-1:1;checkpointSaved=true;return true;
    }
    void respawn() {
        fieldAcceleration=0;snowboard=false;iceCarry=false;iceAttack=0;iceJump=false;frozen=false;
        for(auto &b:iceBlocks)b.age=-1;
        for(const auto &item:brokenFloor) {
            g.layers[0][item.first]=item.second[0];
            g.layers[1][item.first]=item.second[1];
        }
        brokenFloor.clear();
        g.movingOffset=g.movingOffsetY=0;
        leaveCylinder();
        for(auto &p:platforms) {p.fallStart=0;p.pathActive=false;p.manualY=p.previousManualY=0;p.manualClock=0;p.orbitStart=clock;p.iceEpoch=clock;}
        hanging=-1;zip=-1;zipSpeed=0;grabDelay=0;
        surfaceRide.reset();plane=checkpointSaved?checkpointPlane:initialPlane;priority=checkpointSaved?checkpointPriority:0;
        x=checkpointSaved?checkpointX:g.spawnX/65536.0;y=checkpointSaved?checkpointY:g.spawnY/65536.0;
        facing=checkpointSaved?checkpointFacing:1;vx=vy=0;grounded=false;riding=-1;slopeAngle=0;
        charge=0;crouch=rolling=false;cooldown=0;fired=-1;boosted=false;underwater=false;
    }
    void updateCollapses() {
        for(auto &c:collapses) {
            if(c.age>=0) {
                ++c.age;
                if(c.respawn && c.age>c.delay+3*(c.h+2*c.w)+45 &&
                    (std::abs(x-(c.tx+c.w*.5)*16)>256 || std::abs(y-(c.ty+c.h*.5)*16)>256)) c.age=-1;
            }
            for(int j=0;j<c.h;++j) for(int i=0;i<c.w;++i)
                g.layers[2][size_t(c.ty+j)*g.w+c.tx+i]=(c.age>=c.threshold(i,j))?0xffff:c.tiles[j*c.w+i];
        }
    }
    void triggerCollapses() {
        if(!grounded || riding>=0 || surfaceRide || x<0 || y<0) return;
        int tx=int(x)/16, ty=int(std::lround(y))/16;
        for(auto &c:collapses) {
            if(c.age>=0 || tx<c.tx || ty<c.ty || tx>=c.tx+c.w || ty>=c.ty+c.h) continue;
            auto f=g.surface(g.layers[2][size_t(ty)*g.w+tx],plane,unsigned(x)%16);
            if(f && std::abs(y-(ty*16+*f))<.01) c.age=0;
        }
    }
    bool followRope(int dir,bool jump) {
        if(grabDelay) --grabDelay;
        if(zip>=0) {
            const auto &z=zips[size_t(zip)];
            const double slope=(z.endY-z.y)/(z.endX-z.x);
            zipSpeed=std::min(8.0,zipSpeed+.125);
            x=std::min(z.endX,x+zipSpeed);y=z.y+(x-z.x)*slope+34;
            grounded=false;riding=-1;slopeAngle=0;fired=-1;facing=1;vx=vy=0;
            if(jump || x>=z.endX) {
                zip=-1;grabDelay=30;vx=zipSpeed;vy=zipSpeed*slope-(jump?4.5:0);
                if(jump) ++jumps;
            }
            return true;
        }
        if(hanging<0) return false;
        const auto &r=ropes[size_t(hanging)];
        auto h=r.handle(clock), prev=r.handle(clock-1);
        x=h.first;y=h.second+34;grounded=false;riding=-1;slopeAngle=0;
        vx=vy=0;fired=-1;
        if(dir) facing=dir;
        if(jump) {
            hanging=-1;grabDelay=30;
            vx=dir?dir*2:(h.first-prev.first)*.5;
            vy=(h.second-prev.second)*.5-3.5;
            ++jumps;
        }
        return true;
    }
    void grabRope() {
        if(grounded || surfaceRide || grabDelay || hanging>=0 || zip>=0) return;
        for(size_t i=0;i<zips.size();++i) {
            const auto &z=zips[i];
            if(std::abs(x-z.x)>18 || y-12<z.y-8 || y-12>z.y+24) continue;
            zip=int(i);zipSpeed=std::max(2.0,std::min(8.0,vx));x=z.x;y=z.y+34;vx=vy=0;
            charge=0;crouch=rolling=false;riding=-1;slopeAngle=0;return;
        }
        for(size_t i=0;i<ropes.size();++i) {
            auto h=ropes[i].handle(clock);
            if(std::abs(x-h.first)>18 || y-12<h.second-8 || y-12>h.second+24) continue;
            hanging=int(i);x=h.first;y=h.second+34;vx=vy=0;
            charge=0;crouch=rolling=false;riding=-1;slopeAngle=0;break;
        }
    }
    // Type 8 is the AIZ rising spiral. Its entry bounds, speed threshold,
    // phase advance and rise are derived from the inspected Origins callback.
    // The approach and exit are simplified for this point-sensor preview.
    void leaveCylinder() {
        if(cylinder>=0) priority=cylinderPriority;
        cylinder=-1;cylinderPhase=0;
    }
    void startCylinder() {
        if(cylinder>=0 || !grounded || riding>=0) return;
        double speed=surfaceRide?surfaceRide->speed:vx;
        if(speed<=3) return;
        for(size_t i=0;i<cylinders.size();++i) {
            const auto &c=cylinders[i];
            if(x<c.x-c.radius-112 || x>c.x-c.radius || y-12<c.y+c.length-64 || y-12>c.y+c.length) continue;
            cylinder=int(i);cylinderPhase=1;cylinderSpeed=speed;cylinderAngle=768;cylinderPriority=priority;
            surfaceRide.reset();slopeAngle=0;rolling=crouch=false;charge=0;vy=0;break;
        }
    }
    bool followCylinder(int dir,bool jump) {
        if(cylinder<0) return false;
        const auto &c=cylinders[size_t(cylinder)];
        if(dir<0) cylinderSpeed-=.125;
        if(jump || cylinderSpeed<=3) {
            vx=cylinderSpeed;vy=jump?-6.5:0;grounded=false;
            if(jump) ++jumps;
            leaveCylinder();return true;
        }
        vx=cylinderSpeed;vy=0;grounded=true;facing=1;fired=-1;
        if(cylinderPhase==1) {
            x=std::min(c.x,x+cylinderSpeed);
            // Follow the entrance slope where available, then enter the shaft.
            if(auto f=g.floorBetween(int(x),int(y)-8,int(y)+12,plane)) y=*f;
            if(x>=c.x) cylinderPhase=2;
        } else if(cylinderPhase==2) {
            cylinderAngle=(cylinderAngle+int(cylinderSpeed*2))&1023;
            x=c.x+(c.radius-24)*std::cos(cylinderAngle*surface::tau/1024);
            y=std::max(c.y-c.length+64,y-std::floor(cylinderSpeed*2)/8);
            priority=cylinderAngle>=512?0:1;
            if(y<=c.y-c.length+64) cylinderPhase=3;
        } else {
            // Finish across the open top passage before restoring ordinary
            // terrain collision. Exact Origins exit/body handling is pending.
            x=std::min(c.x+c.radius+24,x+cylinderSpeed);
            if(x>=c.x+c.radius+24) {
                auto f=g.floorBetween(int(x),int(y)-8,int(y)+16,plane);
                if(f) y=*f;
                else grounded=false;
                leaveCylinder();
            }
        }
        return true;
    }
    void tick(int dir, bool jump, bool down=false) {
        ++clock;
        for(auto &b:iceBlocks)if(b.age>=0&&b.age<45)++b.age;
        for(auto &wall:walls) if(wall.age>=0 && wall.age<45) ++wall.age;
        updateCollapses();
        if(followRope(dir,jump)) return;
        startCylinder();
        if(followCylinder(dir,jump)) return;
        double launchX=0;
        if(riding>=0) {
            const auto &p=platforms[size_t(riding)];
            const double dx=p.px(clock)-p.px(clock-1);
            if(p.iceRide)launchX=dx;
            if((p.orbitSpeed||p.iceRide) && dx) {
                const double targetX=x+dx;
                while(std::abs(targetX-x)>1e-8) {
                    const double nx=x+std::clamp(targetX-x,-1.0,1.0);
                    if(nx<0||nx>=g.w*16||sideBlocked(nx,dx>0?1:-1)) {respawn();fallen=true;return;}
                    x=nx;
                }
            } else x+=dx;
            const double target=p.py(clock);
            if((p.manualClock==clock || p.orbitSpeed || p.iceRide) && target!=y) {
                if(target<y) {
                    const double old=y;
                    for(double test=old;test>target;) {
                        test=std::max(target,test-1);
                        if(roofBlocked(test)) {respawn();fallen=true;return;}
                    }
                } else {
                    auto floor=g.floorBetween(int(x),int(std::ceil(y)),int(std::floor(target)),plane);
                    if(floor && *floor<target) {y=*floor;riding=-1;}
                }
            }
            if(riding>=0)y=target;
        }
        startSurface();
        if(followSurface(dir,jump)) return;
        updatePlane();
        double ox=x,oy=y;
        step(dir,jump,down,riding>=0?launchX:0);
        checkSprings(ox,oy);
        triggerCollapses();
        grabRope();
        if(!grounded) {riding=-1;slopeAngle=0;}
    }
    void tickCurrent(double dx,double dy) {
        current::validate(dx,dy);
        ++clock;
        for(auto &wall:walls) if(wall.age>=0 && wall.age<45) ++wall.age;
        updateCollapses();
        if(cooldown) --cooldown;
        leaveSurface();leaveCylinder();
        hanging=-1;zip=-1;zipSpeed=0;
        current::prepare(*this,dx,dy);
        updatePlane();
        current::moveWithCollision(*this,0);
    }
    void step(int dir, bool jump, bool down,double launchX=0) {
        const double pull=fieldAcceleration;
        fieldAcceleration=0;
        const auto phys=water::physics(underwater);
        fired=-1;
        if(frozen) {
            if(cooldown)--cooldown;
            vx=0;charge=0;crouch=rolling=false;iceJump=false;
            moveIceAware(phys.gravity,0);
            return;
        }
        if(snowboard) {
            if(cooldown) --cooldown;
            charge=0;crouch=rolling=false;facing=1;
            if(grounded) {
                slopeAngle=g.floorAngleAt(int(x),int(std::lround(y)),plane);
                const double slope=std::abs(slopeAngle)<48 ? .20*std::sin(slopeAngle*6.283185307179586/256) : 0;
                vx=std::clamp(vx+(dir<0||down?-.24:dir>0?.30:.16)+slope,2.0,12.0);
                if(jump) {vx=std::clamp(vx+launchX,-12.0,12.0);vy=-6;grounded=false;riding=-1;++jumps;}
            } else vx=std::clamp(vx+dir*.06,0.0,12.0);
            moveIceAware(phys.gravity,std::abs(vx)>=4.5?4u:0u);
            return;
        }
        const bool ice=onIce();
        if(ice)iceCarry=true;
        const double maxSpeed=phys.maxSpeed*(boosted?2:1);
        if(iceCarry&&!ice&&std::abs(vx)<=maxSpeed)iceCarry=false;
        if(cooldown) --cooldown;
        if(dir) facing=dir;
        if(grounded && down && std::abs(vx)<(ice?.1:1.0) && !rolling && !pull) {
            crouch=true; vx=0;
            if(jump) charge=std::min(8,charge+2);
            return;
        }
        if(crouch) {
            crouch=false;
            if(charge) {vx=facing*(7.0+charge*0.5)*(underwater?0.5:1.0);rolling=true;}
            charge=0;
        }
        if(rolling) {
            if(grounded) vx=std::copysign(std::max(0.0,std::abs(vx)-(ice?.0078125:phys.friction)),vx);
            if(std::abs(vx)<1.0) rolling=false;
        } else
        if (dir) {
            const double accel=(ice?(vx*dir<0?.03125:.0234375):(grounded?phys.acceleration:phys.airAccel))*(boosted?2:1);
            if(iceCarry && std::abs(vx)>maxSpeed) {
                // Keep excess momentum after ice, including in the air.
                // Holding the direction cannot increase an overspeed value.
                if(vx*dir<0)vx+=dir*accel;
                else if(grounded&&!ice)vx=std::copysign(std::max(maxSpeed,std::abs(vx)-phys.acceleration),vx);
            } else vx=std::clamp(vx+dir*accel,-maxSpeed,maxSpeed);
        } else if (grounded) vx=std::copysign(std::max(0.0,std::abs(vx)-(ice?.0078125:phys.acceleration)),vx);
        // Ground acceleration from the signed surface angle. Restrict this
        // preview to floor-like slopes; walls/ceilings need another mode.
        if(grounded && riding<0) {
            slopeAngle=g.floorAngleAt(int(x),int(std::lround(y)),plane);
            if(std::abs(slopeAngle)<48) {
                const double factor=(rolling?0.1875:0.125)*(underwater?0.5:1.0);
                const double limit=std::max(std::abs(vx),phys.maxSpeed*(boosted?2:1));
                vx=std::clamp(vx+factor*std::sin(slopeAngle*6.283185307179586/256),-limit,limit);
            }
        } else slopeAngle=0;
        if (jump && grounded) {vx+=launchX;if(launchX)iceCarry=true;vy=-phys.jumpSpeed; grounded=false; riding=-1; ++jumps;iceJump=true;}
        if(grounded && pull)vx=std::clamp(vx+pull,-8.0,8.0);
        moveIceAware(phys.gravity,(rolling&&std::abs(vx)>=4.5?1u:0u)|(iceJump?2u:0u));
    }

};

int main(int argc,char **argv) {
    if(argc<4 || argc>13) {std::cerr<<"usage: movement_probe fixture {0|1} {idle|jump|right|left|right-jump|interactive} [spring-fixture [platform-fixture [switch-fixture [collapse-fixture [wall-fixture [rope-fixture [zip-fixture [log-fixture [cylinder-fixture]]]]]]]]]\n";return 2;}
    try {
        std::ifstream in(argv[1],std::ios::binary);
        Geometry g(in);
        std::string plane=argv[2], mode=argv[3];
        if(plane!="0"&&plane!="1") throw std::runtime_error("invalid plane");
        if(mode!="interactive"&&mode!="idle"&&mode!="jump"&&mode!="right"&&mode!="left"&&mode!="right-jump") throw std::runtime_error("invalid scenario");
        Player p(g,plane=="1"?1:0);
        if(argc>=5) {
            std::ifstream objects(argv[4]);
            if(!objects) throw std::runtime_error("cannot open spring fixture");
            Spring s{};
            std::string line;
            while(std::getline(objects,line)) {
                if(line.find_first_not_of(" \t\r")==std::string::npos) continue;
                std::istringstream row(line);
                s.velocity=0;
                if(!(row>>s.slot>>s.x>>s.y>>s.kind>>s.flip)) throw std::runtime_error("invalid spring row");
                row>>std::ws;
                if(!row.eof() && !(row>>s.velocity)) throw std::runtime_error("invalid spring velocity");
                row>>std::ws;
                if(!row.eof()) throw std::runtime_error("extra spring data");
                if(s.slot<0 || !std::isfinite(s.x) || !std::isfinite(s.y) || (s.kind!=0 && s.kind!=2 && s.kind!=3) || s.flip<0 || s.flip>1 || s.velocity<0 || s.velocity>32 || (s.velocity && (s.kind!=0 || s.flip!=0)) || p.springs.size()>=2048) throw std::runtime_error("invalid spring");
                p.springs.push_back(s);
            }
            if(!objects.eof()) throw std::runtime_error("invalid spring fixture");
        }
        if(argc>=6) {
            std::ifstream objects(argv[5]);
            if(!objects) throw std::runtime_error("cannot open platform fixture");
            Platform obj{};
            while(objects>>obj.slot>>obj.x>>obj.y>>obj.ax>>obj.ay>>obj.speed>>obj.left>>obj.top>>obj.right) {
                if(!std::isfinite(obj.x)||!std::isfinite(obj.y)||!std::isfinite(obj.ax)||!std::isfinite(obj.ay)||obj.speed<0||obj.speed>1024||obj.left>=obj.right||p.platforms.size()>=2048) throw std::runtime_error("invalid platform");
                p.platforms.push_back(obj);
            }
            if(!objects.eof()) throw std::runtime_error("invalid platform fixture");
        }
        if(argc>=7) {
            std::ifstream objects(argv[6]);
            if(!objects) throw std::runtime_error("cannot open switch fixture");
            PlaneSwitch obj{};
            while(objects>>obj.slot>>obj.x>>obj.y>>obj.flags>>obj.size>>obj.angle>>obj.onPath) {
                if(obj.slot<0 || !std::isfinite(obj.x)||!std::isfinite(obj.y)||obj.flags>15||!obj.size||obj.size>255||obj.angle>255||obj.onPath>1||p.switches.size()>=2048) throw std::runtime_error("invalid switch");
                p.switches.push_back(obj);
            }
            if(!objects.eof()) throw std::runtime_error("invalid switch fixture");
        }
        if(argc>=8) {
            std::ifstream objects(argv[7]);
            if(!objects) throw std::runtime_error("cannot open collapse fixture");
            Collapse c{};
            while(objects>>c.slot>>c.tx>>c.ty>>c.w>>c.h>>c.kind>>c.delay>>c.respawn) {
                if(c.tx<0||c.ty<0||c.w<1||c.h<1||c.w>64||c.h>64||c.tx>int(g.w)-c.w||c.ty>int(g.h)-c.h||c.kind<0||c.kind>1||c.delay<0||c.delay>600||c.respawn<0||c.respawn>1||p.collapses.size()>=128) throw std::runtime_error("invalid collapse region");
                c.tiles.clear();c.age=-1;
                for(int j=0;j<c.h;++j) for(int i=0;i<c.w;++i) {
                    unsigned tile;
                    if(!(objects>>tile)||tile>65535) throw std::runtime_error("invalid collapse tile");
                    for(const auto &old:p.collapses) if(c.tx+i>=old.tx&&c.tx+i<old.tx+old.w&&c.ty+j>=old.ty&&c.ty+j<old.ty+old.h) throw std::runtime_error("overlapping collapse region");
                    c.tiles.push_back(uint16_t(tile));
                }
                p.collapses.push_back(c);
            }
            if(!objects.eof()) throw std::runtime_error("invalid collapse fixture");
            p.updateCollapses();
        }
        if(argc>=9) {
            std::ifstream objects(argv[8]);
            int character;
            if(!(objects>>character) || character<0 || character>1) throw std::runtime_error("invalid wall character");
            p.knuckles=character!=0;
            Wall wall{};
            while(objects>>wall.slot>>wall.tx>>wall.ty>>wall.w>>wall.h>>wall.onlyKnux) {
                if(wall.slot<0 || wall.tx<0 || wall.ty<0 || wall.w<1 || wall.h<1 || wall.w>64 || wall.h>64 || wall.tx>int(g.w)-wall.w || wall.ty>int(g.h)-wall.h || wall.onlyKnux<0 || wall.onlyKnux>1 || p.walls.size()>=128) throw std::runtime_error("invalid wall region");
                p.walls.push_back(wall);
            }
            if(!objects.eof()) throw std::runtime_error("invalid wall fixture");
        }
        if(argc>=10) {
            std::ifstream objects(argv[9]);
            if(!objects) throw std::runtime_error("cannot open rope fixture");
            rope::Swing r{};
            while(objects>>r.slot>>r.x>>r.y>>r.length>>r.phase) {
                if(r.slot<0 || !std::isfinite(r.x)||!std::isfinite(r.y)||r.x<0||r.y<0||r.x>=g.w*16||r.y>=g.h*16||r.length<1||r.length>32||r.phase>511||p.ropes.size()>=128) throw std::runtime_error("invalid rope");
                p.ropes.push_back(r);
            }
            if(!objects.eof()) throw std::runtime_error("invalid rope fixture");
        }
        if(argc>=11) {
            std::ifstream objects(argv[10]);
            if(!objects) throw std::runtime_error("cannot open zip fixture");
            Zip z{};
            while(objects>>z.slot>>z.x>>z.y>>z.endX>>z.endY) {
                if(z.slot<0 || !std::isfinite(z.x)||!std::isfinite(z.y)||!std::isfinite(z.endX)||!std::isfinite(z.endY)||z.x<0||z.y<0||z.endX<=z.x||z.endY<z.y||z.endX>=g.w*16||z.endY>=g.h*16||p.zips.size()>=128) throw std::runtime_error("invalid zip");
                p.zips.push_back(z);
            }
            if(!objects.eof()) throw std::runtime_error("invalid zip fixture");
        }
        p.logStart=p.platforms.size();
        if(argc>=12) {
            std::ifstream objects(argv[11]);
            if(!objects) throw std::runtime_error("cannot open log fixture");
            Platform obj{}; int bottom;
            while(objects>>obj.slot>>obj.x>>obj.y>>obj.fallRate>>obj.left>>obj.top>>obj.right>>bottom) {
                if(obj.slot<0 || !std::isfinite(obj.x)||!std::isfinite(obj.y)||!std::isfinite(obj.fallRate)||obj.x<0||obj.y<0||obj.x>=g.w*16||obj.y>=g.h*16||obj.fallRate<=0||obj.fallRate>8||obj.left>=obj.right||obj.left<-128||obj.right>128||obj.top<-128||obj.top>0||bottom<0||bottom>128||p.platforms.size()-p.logStart>=128) throw std::runtime_error("invalid log");
                // Stop at the first floor under the log, on either plane.
                int limit=int(g.h*16)-1;
                for(unsigned pl=0;pl<2;++pl) for(int dx=obj.left;dx<obj.right;++dx) {
                    auto f=g.groundBelow(int(obj.x)+dx,int(obj.y)+bottom,pl);
                    if(f) limit=std::min(limit,*f);
                }
                obj.fallDistance=std::max(0.0,limit-obj.y-bottom);
                p.platforms.push_back(obj);
            }
            if(!objects.eof()) throw std::runtime_error("invalid log fixture");
        }
        if(argc==13) {
            std::ifstream objects(argv[12]);
            if(!objects) throw std::runtime_error("cannot open cylinder fixture");
            Cylinder c{};
            while(objects>>c.slot>>c.x>>c.y>>c.type>>c.length>>c.radius) {
                if(c.slot<0 || !std::isfinite(c.x)||!std::isfinite(c.y)||c.type!=8||c.length<64||c.length>1024||c.radius<32||c.radius>512||c.x-c.radius-112<0||c.x+c.radius+24>=g.w*16||c.y-c.length<0||c.y+c.length>=g.h*16||p.cylinders.size()>=128) throw std::runtime_error("invalid cylinder");
                p.cylinders.push_back(c);
            }
            if(!objects.eof()) throw std::runtime_error("invalid cylinder fixture");
        }
        std::cout<<"frame,x,y,vx,vy,grounded,jumps,landings\n"<<std::fixed<<std::setprecision(5);
        if(mode=="interactive") {
            auto report=[&] {std::cout<<p.x<<','<<p.y<<','<<p.vx<<','<<p.vy<<','<<p.grounded<<','<<p.charge<<','<<p.crouch<<','<<p.rolling<<','<<p.fired<<','<<p.clock<<','<<p.riding<<','<<p.plane<<','<<p.priority<<','<<p.slopeAngle<<','<<bool(p.surfaceRide)<<','<<(p.surfaceRide?int(p.surfaceRide->mode):0)<<','<<(p.surfaceRide?p.surfaceRide->speed:p.vx)<<','<<p.checkpointSaved<<','<<p.fallen<<','<<(p.zip>=0?p.zips[size_t(p.zip)].slot:(p.hanging<0?-1:p.ropes[size_t(p.hanging)].slot))<<','<<(p.cylinder<0?-1:p.cylinders[size_t(p.cylinder)].slot)<<','<<p.cylinderPhase<<','<<p.cylinderAngle;for(const auto &c:p.collapses) std::cout<<','<<c.age;for(const auto &w:p.walls) std::cout<<','<<w.age;for(size_t i=p.logStart;i<p.platforms.size();++i) std::cout<<','<<p.platforms[i].py(p.clock)-p.platforms[i].top;for(const auto &b:p.iceBlocks)std::cout<<','<<b.age;std::cout<<'\n'<<std::flush;};
            report();
            int dir,jump;
            while(std::cin>>dir>>jump) {
                if(dir < -1 || dir > 1 || (jump<0 || (jump>64 && jump!=128 && jump!=256 && jump!=512 && jump!=1024 && jump!=2048 && jump!=4096 && jump!=8192 && jump!=16384 && jump!=32768 && jump!=65536 && jump!=131072 && jump!=262144 && jump!=524288 && jump!=1048576 && jump!=2097152 && jump!=4194304 && jump!=8388608 && jump!=16777216 && jump!=33554432 && jump!=67108864))) throw std::runtime_error("invalid input");
                if(jump==16777216) {
                    int x,top,bottom;unsigned plane;
                    if(!(std::cin>>x>>top>>bottom>>plane)||plane>1||x<0||x>=int(g.w*16)||top<0||bottom<top||bottom-top>64)
                        throw std::runtime_error("invalid hazard floor query");
                    auto floor=g.floorBetween(x,top,bottom,plane);
                    for(const auto &platform:p.platforms) {
                        if(!platform.iceRide||!platform.enabled||x<platform.px(p.clock)+platform.left||x>platform.px(p.clock)+platform.right)continue;
                        const int y=int(std::ceil(platform.py(p.clock)));
                        if(y>=top&&y<=bottom&&(!floor||y<*floor))floor=y;
                    }
                    std::cout<<(floor?*floor:-1)<<'\n'<<std::flush;
                    continue;
                }
                p.fallen=false;
                if(jump==67108864) {
                    int enabled;
                    if(!(std::cin>>enabled)||(enabled!=0&&enabled!=1))throw std::runtime_error("invalid frozen state");
                    p.frozen=bool(enabled);
                    if(p.frozen) {p.vx=0;p.charge=0;p.crouch=p.rolling=false;p.iceJump=false;}
                    report();continue;
                }
                if(jump==33554432) {
                    unsigned index;
                    if(!(std::cin>>index)||index>=p.platforms.size())throw std::runtime_error("invalid ice platform index");
                    p.platforms[index].configureIceRide(p.clock);
                    report();continue;
                }
                if(jump==8388608) {
                    unsigned count;
                    if(!(std::cin>>count))throw std::runtime_error("invalid ice block configuration");
                    p.configureIceBlocks(std::cin,count);
                    report();continue;
                }
                if(jump==4194304) {
                    unsigned count;
                    if(!(std::cin>>count))throw std::runtime_error("invalid ice configuration");
                    p.configureIce(std::cin,count);
                    report();continue;
                }
                if(jump==2097152) {
                    int enabled;
                    if(!(std::cin>>enabled)||(enabled!=0&&enabled!=1))
                        throw std::runtime_error("invalid snowboard state");
                    p.snowboard=bool(enabled);
                    if(p.snowboard) {p.charge=0;p.crouch=p.rolling=false;}
                    report();continue;
                }
                if(jump==1048576) {
                    double acceleration;
                    if(!(std::cin>>acceleration)||!std::isfinite(acceleration)||std::abs(acceleration)>1)
                        throw std::runtime_error("invalid ground field acceleration");
                    p.fieldAcceleration=acceleration;
                    report();continue;
                }
                if(jump==524288) {
                    unsigned col,row,width;
                    if(!(std::cin>>col>>row>>width))throw std::runtime_error("invalid boss floor command");
                    p.breakFloor(col,row,width);
                    report();continue;
                }
                if(jump==262144) {
                    unsigned index;double rx,ry;int rate,phase;
                    if(!(std::cin>>index>>rx>>ry>>rate>>phase)||index>=p.platforms.size())
                        throw std::runtime_error("invalid orbit command");
                    p.platforms[index].configureOrbit(rx,ry,rate,phase,p.clock);
                    report();continue;
                }
                if(jump==131072) {
                    double vx,vy;
                    if(!(std::cin>>vx>>vy) || !std::isfinite(vx) || !std::isfinite(vy) ||
                       std::abs(vx)>32 || std::abs(vy)>32)
                        throw std::runtime_error("invalid launch velocity");
                    p.leaveSurface();p.leaveCylinder();
                    p.hanging=-1;p.zip=-1;p.zipSpeed=0;p.grabDelay=30;
                    current::prepare(p,vx,vy);p.iceJump=false;
                    report();continue;
                }
                if(jump==65536) {
                    unsigned index;double offset;
                    if(!(std::cin>>index>>offset) || index>=p.platforms.size())
                        throw std::runtime_error("invalid controlled platform command");
                    p.platforms[index].scheduleY(offset,p.clock);
                    report();continue;
                }
                if(jump==32768) {
                    int offset;
                    if(!(std::cin>>offset))throw std::runtime_error("invalid vertical moving offset command");
                    if(!moving_wall::descend(p,offset)) {p.respawn();p.fallen=true;}
                    report();continue;
                }
                if(jump==16384) {
                    int dismount;
                    if(!(std::cin>>dismount) || (dismount!=0 && dismount!=1))
                        throw std::runtime_error("invalid Koma ride command");
                    // Prototype: retain normal collision and slope handling.
                    p.crouch=p.rolling=false;p.charge=0;
                    p.boosted=true;
                    p.tick(dir,dismount!=0,false);
                    p.boosted=false;
                    p.applyVerticalWrap();
                    if(p.y>g.h*16+128) {p.respawn();p.fallen=true;}
                    report();continue;
                }
                if(jump==8192) {
                    unsigned index;double dx,dy,rate;
                    if(!(std::cin>>index>>dx>>dy>>rate) || index>=p.platforms.size())
                        throw std::runtime_error("invalid platform path command");
                    p.platforms[index].startPath(dx,dy,rate,p.clock);
                    report();continue;
                }
                if(jump==4096) {
                    int buffer;
                    if(!(std::cin>>buffer)) throw std::runtime_error("invalid vertical seam command");
                    p.seam.configure(g.h,buffer);
                    report();continue;
                }
                if(jump==1024) {
                    unsigned count;
                    if(!(std::cin>>count)) throw std::runtime_error("invalid moving layer command");
                    g.configureMoving(std::cin,count);
                    report();continue;
                }
                if(jump==2048) {
                    int offset;
                    if(!(std::cin>>offset)) throw std::runtime_error("invalid moving offset command");
                    if(!moving_wall::advance(p,offset)) {p.respawn();p.fallen=true;}
                    report();continue;
                }
                if(jump==512) {
                    double vx,vy;
                    if(!(std::cin>>vx>>vy)) throw std::runtime_error("invalid current command");
                    p.tickCurrent(vx,vy);
                    p.applyVerticalWrap();
                    if(p.y>g.h*16+128) {p.respawn();p.fallen=true;}
                    report();continue;
                }
                if(jump==256) {
                    int wet;
                    if(!(std::cin>>wet)) throw std::runtime_error("invalid water state command");
                    water::setUnderwater(p,wet);
                    report();continue;
                }
                if(jump==128) {
                    int index,enabled;
                    if(!(std::cin>>index>>enabled)) throw std::runtime_error("invalid platform enable command");
                    bridge::setEnabled(p,index,enabled);
                    report();continue;
                }
                if(jump==64) {
                    int x,y,pl,pr,face;
                    if(!(std::cin>>x>>y>>pl>>pr>>face)) throw std::runtime_error("invalid checkpoint command");
                    if(!p.saveCheckpoint(x,y,unsigned(pl),unsigned(pr),face)) throw std::runtime_error("invalid checkpoint floor");
                    report();continue;
                }
                p.boosted=(jump&16)!=0;
                p.surfaceEnabled=(jump&32)!=0;
                if(!p.surfaceEnabled) p.leaveSurface();
                if(jump&4) p.respawn();
                else if(jump&8) {p.iceJump=false;p.hanging=-1;p.zip=-1;p.leaveCylinder();p.grabDelay=30;p.leaveSurface();p.vx=dir*3;p.vy=-4;p.grounded=false;p.riding=-1;p.slopeAngle=0;p.charge=0;p.crouch=p.rolling=false;p.fired=-1;}
                else p.tick(dir,(jump&1)!=0,(jump&2)!=0);
                if(!(jump&4))p.applyVerticalWrap();
                if(p.y>g.h*16+128) {p.respawn();p.fallen=true;}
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
