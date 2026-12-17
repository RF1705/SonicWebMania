#pragma once
// BigArm movement and pose reconstruction; 16.16 fixed-point coordinates.
// Only original state fragments which have been inspected are implemented.
#include <array>
#include <cstdint>
#include <stdexcept>

namespace lbz_big_arm {
constexpr int unit=65536,initial_hp=8,hit_delay=32;
constexpr std::array<int,4> entry_y{{104,24,168,136}};
constexpr std::array<int,4> entry_vy{{0,2*unit,-2*unit,0}};
struct Point {std::int64_t x=0,y=0;};
struct Camera {int left,top,width,center_x,center_y;};
struct Box {int left,top,right,bottom;};
constexpr Box cockpit{-24,-26,24,16};
constexpr Box spikes{-24,-56,32,-40};
constexpr Box grasp{-92,-20,-60,26};
constexpr Box arm_contact{-48,-11,10,11};

enum class Phase { idle,swoop,patrol,bounce_pending,grab_pending,slam,recoil,defeat_pending };
struct Pose {Point elbow,hand;};
struct Events {
    bool turned=false,stopped=false,next_attack=false;
    bool bounce=false,grab=false,defeat=false,hit=false;
};

struct Core {
    Point position{};
    std::int64_t vx=0,vy=0;
    int hp=initial_hp,cooldown=0,timer=0,pass=0,variant=0,arm_angle=0;
    int arm_bend=0x800,drop_phase=0;
    bool extra_body_draw=true;
    bool direction=false,tracking=false,animate_hands=false;
    Phase phase=Phase::idle;

    explicit Core(int x,int y):position{std::int64_t(x)*unit,std::int64_t(y)*unit} {}
    static int pixel(std::int64_t v) {
        return int(v>=0?v/unit:-((-v+unit-1)/unit));
    }
    static std::int64_t replace_pixel(std::int64_t old,int value) {
        return std::int64_t(value)*unit+old-std::int64_t(pixel(old))*unit;
    }
    static void validate(Camera c) {
        if(c.width<=0||c.center_x<0||c.center_x>c.width||c.center_y<0)
            throw std::invalid_argument("Invalid BigArm camera");
    }

    // Both original entry helpers flip direction and replace the integer
    // coordinate, retaining the fractional word of the prior position.
    void enter_side(Camera c) {
        direction=!direction;
        position.x=replace_pixel(position.x,direction?c.left-112:c.left+c.width+96);
        vx=direction?3*unit:-3*unit;
        tracking=animate_hands=true;extra_body_draw=true;
    }
    // Random selection is an explicit input from the engine (0..3).
    void start_swoop(Camera c,int choice) {
        validate(c);
        if(choice<0||choice>3)throw std::invalid_argument("Invalid BigArm swoop");
        enter_side(c);variant=choice;
        position.y=replace_pixel(position.y,c.top+entry_y[choice]);
        vy=entry_vy[choice];arm_bend=0x800;arm_angle=0;
        timer=c.width/3+208;phase=Phase::swoop;
    }
    // Called after the appropriate number of swoop passes.
    void start_patrol(Camera c,int random_delay) {
        validate(c);
        if(random_delay<0||random_delay>=128)throw std::invalid_argument("Invalid BigArm patrol delay");
        enter_side(c);
        position.y=replace_pixel(position.y,c.top+8);
        arm_angle=48;pass=0;timer=196+random_delay;
        phase=Phase::patrol;
    }

    // Original shared update decrements the hit timer before contact.
    void begin_contact_update() {if(cooldown>0)--cooldown;}
    Events confirmed_hit() {
        Events e;
        if(cooldown||hp<=0||phase==Phase::idle||phase==Phase::defeat_pending)return e;
        --hp;e.hit=true;
        if(hp==0) {
            cooldown=2;timer=0;phase=Phase::defeat_pending;e.defeat=true;
        } else cooldown=hit_delay;
        return e;
    }
    // Movement phase only. Contact updates happen after this in the
    // original; call after_contact() to model the swoop interrupt.
    Events tick_motion(Camera c,bool knuckles,int next_variant,int patrol_delay) {
        validate(c);Events e;
        if(phase==Phase::swoop) {
            if(variant==1||variant==3)vy-=0x400;
            else if(variant==2) {
                vy+=arm_bend;
                if(vy==0)arm_bend=0x200;
            }
            position.x+=vx;position.y+=vy;
            if(--timer<=0) {
                ++pass;e.next_attack=true;
                if(pass==(knuckles?4:2))start_patrol(c,patrol_delay);
                else start_swoop(c,next_variant);
            }
        } else if(phase==Phase::patrol) {
            position.x+=vx;
            const int y=pixel(position.y);
            const int limit=c.width/2-(y<=c.top+c.center_y?76:44);
            const int relative=pixel(position.x)-c.left-c.center_x;
            if((vx>0&&relative>=limit)||(vx<0&&relative<=-limit)) {
                vx=-vx;direction=!direction;e.turned=true;
            }
            --timer;
            if(timer==0){vx=0;e.stopped=true;}
            else if(timer<=-32) {
                if(y<c.top+c.center_y) {
                    vy=0;tracking=false;animate_hands=true;timer=0;
                    arm_bend=0x1c00;drop_phase=0;extra_body_draw=false;
                    phase=Phase::bounce_pending;e.bounce=true;
                } else {
                    phase=Phase::grab_pending;timer=64;e.grab=true;
                }
            }
        }
        return e;
    }
    // Shared update has completed. Swoop's post-contact branch switches
    // to the grab/retreat state whenever a surviving boss has a hit delay.
    Events after_contact() {
        Events e;
        if(phase==Phase::swoop&&hp>0&&cooldown>0) {
            ++pass;timer=64;phase=Phase::grab_pending;e.grab=true;
        }
        return e;
    }

    // The original adjusts the angle by one toward the player's y,
    // comparing the previously cached hand y. Caller supplies that pose.
    void track_player(int player_y,int previous_hand_y) {
        if(!tracking)return;
        if(previous_hand_y>player_y&&arm_angle<48)++arm_angle;
        else if(previous_hand_y<player_y&&arm_angle>0)--arm_angle;
    }

    // Shared arm calculation (0x24d5f9..0x24d765), before player contacts.
    // Use engine trig lookup values with amplitude 256. Extra offsets
    // are explicit inputs because their driving states are not ported yet.
    template<typename Cos256,typename Sin256>
    Pose arms(Cos256 cos256,Sin256 sin256,Point hand_offset={}) const {
        auto a=static_cast<std::uint8_t>(arm_angle+43);
        auto b=static_cast<std::uint8_t>(arm_angle+64+arm_angle/3);
        const int c1=cos256(a),s1=sin256(a),c2=cos256(b),s2=sin256(b);
        for(int sample:{c1,s1,c2,s2})
            if(sample<-256||sample>256)throw std::invalid_argument("Invalid trig sample");
        const int sign=direction?-1:1;
        Pose pose;
        pose.elbow={position.x+sign*(25*unit+std::int64_t(c1)*0x1400),
                    position.y-6*unit+std::int64_t(s1)*0x1400};
        pose.hand={pose.elbow.x+sign*std::int64_t(c2)*0x1100+hand_offset.x,
                   pose.elbow.y+std::int64_t(s2)*0x1600+hand_offset.y};
        return pose;
    }
};
}
