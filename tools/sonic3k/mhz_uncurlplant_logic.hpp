#pragma once
#include <array>
#include <cstdint>
#include <stdexcept>

namespace mhz_uncurlplant {
constexpr std::int64_t unit=65536;
struct Point {std::int64_t x=0,y=0;};
struct Box {int left,top,right,bottom;};
constexpr Box collision_box{-8,-12,8,8};
using Angles=std::array<int,8>;
constexpr Angles rest{{0,16,64,96,112,144,160,192}};
constexpr Angles trailing{{0,-8,32,64,64,64,64,64}};
constexpr Angles leading{{0,-24,8,8,8,8,8,8}};
inline int floor_div(int a,int b) {return a>=0?a/b:-((-a+b-1)/b);}
struct Player {Point position{};std::int64_t vx=0;};

struct Core {
    Point origin;
    bool flipped;
    Angles target{},angles=rest;
    std::array<Point,8> segments{};
    int blend=0,contact_count=0,speed_class=0;
    bool previous_contact=false;
    explicit Core(Point p,bool flip=false):origin(p),flipped(flip) {}

    // Geometry helper 0x29ce70: accumulate relative joint angles,
    // use the two original engine lookup functions (slots 0x110/0x108).
    template<class X,class Y>
    void geometry(X lookup_x,Y lookup_y) {
        segments[0]=origin;
        int angle=angles[0];
        for(unsigned i=1;i<segments.size();++i) {
            angle+=angles[i];
            segments[i]={segments[i-1].x+(flipped?-1:1)*std::int64_t(lookup_x(angle))*1024,
                         segments[i-1].y-std::int64_t(lookup_y(angle))*1024};
        }
    }

    // Update 0x29d4c0..0x29d784 uses the previous contact result.
    void deform() {
        if(previous_contact) {
            for(int i=0;i<8;++i) {
                const int desired=i<contact_count?leading[i]:trailing[i];
                if(speed_class>0)target[i]=desired;
                else target[i]+=floor_div(desired-target[i],4);
            }
            if(speed_class>1)blend=256;
            else if(blend<256)blend+=32;
        } else if(blend>0)blend-=16;
        for(unsigned i=0;i<angles.size();++i)
            angles[i]=rest[i]+floor_div((target[i]-rest[i])*blend,256);
    }

    // 0x29d800..0x29d938: collision callback performs the real top
    // collision against a temporarily relocated entity. Player vx
    // is sampled after the helper. No invented roll-state change.
    template<class X,class Y,class Players,class Collide>
    void tick(X lookup_x,Y lookup_y,Players& players,Collide collide) {
        deform();geometry(lookup_x,lookup_y);
        const int old_count=contact_count;
        int furthest=-1;
        previous_contact=false;speed_class=0;
        for(auto& p:players) {
            int sum=0;
            for(unsigned i=0;i<segments.size();++i) {
                sum+=angles[i];
                if(sum>=144)break;
                if(collide(p,segments[i],collision_box)!=1)continue;
                p.position.y+=4*unit;
                previous_contact=true;
                if(int(i)>furthest) {
                    const auto vx=p.vx;
                    if(vx>=12*unit||vx<=-12*unit)speed_class=2;
                    else if(vx>=4*unit||vx<=-4*unit)speed_class=1;
                    furthest=int(i);
                }
            }
        }
        contact_count=furthest+1;
        if(previous_contact) {
            if(old_count>contact_count)contact_count=old_count-1;
            else if(old_count<contact_count)contact_count=old_count+1;
        }
    }
};
}
