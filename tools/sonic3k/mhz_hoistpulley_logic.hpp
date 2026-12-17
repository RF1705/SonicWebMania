#pragma once
#include <array>
#include <algorithm>
#include <cstdint>
#include <stdexcept>
#include <cstdlib>

namespace mhz_hoistpulley {
constexpr std::int64_t unit=65536;
struct Point {std::int64_t x=0,y=0;};
struct Box {int left,top,right,bottom;};
constexpr Box handle{-8,34,8,42};
constexpr int hang_animation=33,jump_animation=15;
struct Config {
    int limit,pull,move;
    std::array<Point,3> root,extent;
    std::array<int,3> teeth;
    void validate() const {
        if(limit<=0||limit>32767||pull<=0||pull>255||move<=0||move>255)
            throw std::invalid_argument("Invalid HoistPulley speed/limit");
        for(unsigned i=0;i<3;++i)
            if(extent[i].y<0||teeth[i]<=0||teeth[i]>255)
                throw std::invalid_argument("Invalid HoistPulley extent/teeth");
    }
};
inline std::int64_t pixel(std::int64_t x) {
    return x>=0?x/unit:-((-x+unit-1)/unit);
}
inline Box capture_box(Box p,std::int64_t vy) {
    p.top-=int(pixel(vy));p.bottom=p.top+8;return p;
}
struct Player {
    Point position{};
    std::int64_t vx=0,vy=0,ground_speed=0;
    int direction=0,collision_field=0,saved_collision=0,handle_index=-1;
    int animation_counter=0;
    bool grounded=false,hanging=false;
};
struct Jump {
    bool released=false,sound=false;
    int animation=0;
};

struct Core {
    Config cfg;
    Point origin,position;
    std::array<std::int64_t,3> extension{};
    std::array<unsigned,2> masks{};
    std::array<bool,2> pulling{};
    std::int64_t reference_y;
    int tooth_phase=0;

    Core(Point p,Config c):cfg(c),origin(p),position(p),reference_y(p.y) {
        cfg.validate();extension[2]=cfg.extent[2].y;
    }
    Point grip(unsigned i) const {
        if(i>=2)throw std::out_of_range("Invalid HoistPulley grip");
        return {position.x+cfg.root[i].x,position.y+cfg.root[i].y+extension[i]};
    }
    void pin(Player& p,int bottom) const {
        if(p.handle_index<0||p.handle_index>1)throw std::logic_error("No grip assigned");
        auto q=grip(unsigned(p.handle_index));
        p.position={q.x,(pixel(q.y)+handle.top+2*std::abs(bottom))*unit};
    }
    // A successful original overlap (engine slot 0x410) is supplied by
    // the adapter. The caller also supplies the new animation hitbox.
    bool capture(Player& p,unsigned player,unsigned i,bool overlap,int bottom) {
        if(player>=4||i>=2)throw std::out_of_range("Invalid player/grip");
        if(!overlap||p.vy<=0||p.grounded||p.hanging)return false;
        p.vx=p.vy=p.ground_speed=0;
        p.grounded=false;p.hanging=true;p.handle_index=int(i);
        p.saved_collision=p.collision_field;p.collision_field=0;
        masks[i]|=1u<<player;pin(p,bottom);return true;
    }
    // 0x292d54..0x292def. A five-update divider is used for the
    // selected hanging animation index, independently per player.
    static int animation_frame(Player& p,bool pull,int count) {
        if(count<1||count>6553)throw std::invalid_argument("Invalid animation length");
        p.animation_counter=std::clamp(p.animation_counter+(pull?1:-1),0,(count-1)*5);
        return p.animation_counter/5;
    }
    // The collision pass supplies the per-handle pull flags before
    // this fragment runs. It is not sufficient merely to have a rider.
    // 0x292fe3..0x2930bc: extend/retract and update the tooth counter.
    void tick_extensions(std::array<bool,2> flags) {
        pulling=flags;
        for(unsigned i=0;i<2;++i) {
            auto old=extension[i];
            if(pulling[i]) {
                extension[i]=std::min(cfg.extent[i].y,old+cfg.pull*unit);
                if(old<cfg.extent[i].y)tooth_phase-=cfg.move;
            } else extension[i]=std::max<std::int64_t>(0,old-cfg.pull*unit);
        }
    }
    // 0x2930bc..0x29319c, after extensions. Original tests the
    // reference's signed integer word modulo the sum of the teeth.
    // Pass the pre-collision entity y minus third extent as lower ref.
    void tick_return(std::int64_t lower_reference) {
        reference_y=std::max(reference_y,lower_reference);
        if(pulling[0]||pulling[1])return;
        const int cycle=cfg.teeth[0]+cfg.teeth[1]+cfg.teeth[2];
        if(pixel(reference_y)%cycle==0) {
            position.y-=2*cfg.move*unit;
            const auto upper_length=cfg.root[2].y+extension[2]-position.y+reference_y;
            if(upper_length>cfg.root[2].y+cfg.extent[2].y)
                position.y+=2*cfg.move*unit;
            position.y=std::max(position.y,origin.y-cfg.limit*unit);
        } else tooth_phase=int(pixel(reference_y))+cfg.move;
    }
    // PlayerState_Hangin 0x293a10. Right has priority over left.
    // Do not release secondary characters if engine disallows jump.
    Jump jump(Player& p,bool right,bool left,bool pressed,bool down,bool allowed) {
        if(!p.hanging)return {};
        if(right)p.direction=0;else if(left)p.direction=1;
        if(!pressed||!allowed)return {};
        if(!down)p.vy=-0x38000;
        p.vx=right?2*unit:left?-2*unit:0;
        p.hanging=false;
        return {true,true,jump_animation};
    }
    // The original observes the changed player state on the subsequent
    // collision pass, restores collision field and clears the rider bit.
    void detach(Player& p,unsigned player) {
        if(player>=4)throw std::out_of_range("Invalid player index");
        if(p.handle_index>=0&&p.handle_index<2)
            masks[unsigned(p.handle_index)]&=~(1u<<player);
        p.handle_index=-1;p.hanging=false;
        p.collision_field=p.saved_collision;p.saved_collision=0;
    }
};
}
