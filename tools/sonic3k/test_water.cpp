// Synthetic checks of water.hpp: a player sinks below the water level, runs out of air and drowns; the splashes,
// the breath bubbles, the countdown, a pool, the shields, running on the water, Create and StageLoad.
#include "water.hpp"
#include <cassert>
#include <deque>
#include <iostream>
#include <string>
#include <vector>
using namespace s3k_water;

namespace {
struct Eng {
    std::vector<std::string> calls;
    std::deque<WaterEntity> made;
    std::deque<WaterDust> dust;
    WaterPlayer players[4];
    WaterEntity pool;
    bool has_pool = false;
    int touching = 0;
    WaterShield shield;
    std::int32_t sin(std::int32_t) {return 0;}
    WaterPlayer& player(std::uint16_t slot) {return players[slot];}
    std::uint64_t handle(const WaterPlayer& p) {return 0x1000+static_cast<std::uint64_t>(&p-players);}
    bool fly_target(WaterPlayer&, std::int32_t&, std::int32_t&) {return false;}
    std::int32_t can_act(WaterPlayer&) {return 1;}
    template <class F> void for_each_active_water(F f) {if (has_pool) f(pool, 0x2000);}
    template <class F> void for_each_water(F f) {for (WaterEntity& e : made) f(e);}
    int touch_pool(WaterEntity&, std::uint64_t, WaterPlayer&) {return touching;}
    std::uint16_t slot_of_entity(std::uint64_t) {return 40;}
    std::uint16_t slot_of(WaterPlayer& p) {return static_cast<std::uint16_t>(&p-players);}
    void update_physics(WaterPlayer&) {calls.push_back("physics");}
    WaterEntity& create_water(int data, std::int32_t x, std::int32_t y) {
        calls.push_back("water "+std::to_string(data));
        made.emplace_back();
        made.back().type = static_cast<std::uint8_t>(data);
        made.back().x = x;
        made.back().y = y;
        return made.back();
    }
    WaterDust& create_dust(std::uint16_t, std::int32_t, std::int32_t) {calls.push_back("dust"); dust.emplace_back(); return dust.back();}
    WaterShield& entity_shield(std::uint16_t) {return shield;}
    PoolRef water_at(std::uint16_t) {return PoolRef{0x2000, pool.y, pool.size_y};}
    void play_sfx(std::uint16_t id) {calls.push_back("sfx "+std::to_string(id));}
    void reset(WaterShield&) {calls.push_back("reset shield");}
    void reset(WaterEntity& e) {calls.push_back("reset "+std::to_string(e.type)); e.type = 0xff;}
    std::int32_t rand(std::int32_t, std::int32_t) {return 0;}
    std::uint32_t palette(std::uint8_t, std::uint8_t i) {return i;}
    void set_palette(std::uint8_t, std::uint8_t, std::uint32_t) {}
    void drown_jingle(int t) {calls.push_back("jingle "+std::to_string(t));}
    void music(int a, int) {calls.push_back("music "+std::to_string(a));}
    std::int16_t hitbox_bottom(WaterPlayer&) {return 20;}
    std::int16_t hitbox_bottom(RunPlayer&) {return 20;}
    void air_control(RunPlayer&) {calls.push_back("air");}
    void jump_start(RunPlayer& p) {calls.push_back("jump"); p.jumping = 1;}
    void process_animation(WaterEntity&) {}
    std::int32_t pool_surface(std::uint64_t) {return 0;}
    std::int32_t frame_id(WaterEntity&) {return 0;}
    std::uint16_t frame_count(WaterEntity&) {return 1;}
    bool check_folder(const char* s) {return std::string(s)=="AIZ";}
    void set_animation(int, std::uint16_t, std::uint16_t, bool, std::int32_t) {}
    void height_trigger(WaterEntity&) {calls.push_back("height");}
    std::uint16_t load_sprite(const char* s) {calls.push_back(std::string("load ")+s); return 3;}
    std::uint16_t get_sfx(const char*) {return 9;}
    int count(const std::string& s) const {int n = 0; for (auto& c : calls) n += c==s; return n;}
};

WaterStatic make_static() {
    WaterStatic w;
    w.class_id = 23;
    w.sfx_splash = 1;
    w.sfx_warning = 2;
    w.sfx_drown_alert = 3;
    return w;
}
}  // namespace

int main() {
    WaterContext c;
    c.player_count = 1;
    c.zone_group_261 = 5;
    {   // StageLoad: the water level out of reach, the S3K sprite file.
        Eng e;
        WaterStatic w;
        c.stage_kind = 4;
        stage_load(w, c, e);
        assert(w.level==kSurfaceUnreachable&&w.base_level==w.level&&w.target_level==w.level&&w.active==1);
        assert(e.calls[0]=="load 3K_Global/Water.bin"&&w.hitbox_player[3]==1&&w.hitbox_bubble[0]==-2);
    }
    {   // Create: the water level at the entity's height, its wave height from size.x's whole pixels.
        Eng e;
        WaterStatic w = make_static();
        WaterEntity self;
        self.y = 1284<<16;
        self.size_x = 3<<16;
        self.surface_waves = 1;
        c.zone_group_262 = 9;
        c.stage_kind = 5;   // not stage kind 4: the AIZ alpha
        create(self, 0, 0, w, c, e);
        c.stage_kind = 4;
        assert(self.state.callback==kStateWater&&self.draw.callback==kDrawWater&&self.size_x==3);
        assert(w.base_level==self.y&&w.target_level==self.y&&self.draw_group==8&&self.ink==3&&self.alpha==0x60);
        WaterEntity bubble;
        create(bubble, kBubble, 0, w, c, e);
        assert(bubble.type==kBubble&&bubble.state.callback==kStateBubble&&bubble.scale_x==0x200&&bubble.draw_fx==4);
    }
    {   // A player sinks under the water level and drowns after 1800 frames.
        Eng e;
        WaterStatic w = make_static();
        w.base_level = 1000<<16;
        WaterEntity self;
        WaterPlayer& p = e.players[0];
        p.interaction = 1;
        p.x = 100<<16;
        p.y = 1010<<16;
        p.vx = 0x40000;
        p.vy = 0x80000;
        state_water(self, w, c, e);
        assert(p.underwater==1&&p.vx==0x20000&&p.vy==0x20000&&p.air_timer==0);
        assert(e.calls[0]=="physics"&&e.calls[1]=="water 6"&&e.calls[2]=="sfx 1"&&w.breath_timer[0]==0x34);
        int countdowns = 0;
        for (int frame = 1; frame<=1800; ++frame) {
            state_water(self, w, c, e);
            assert(p.air_timer==frame);
            for (auto& m : e.made) countdowns += m.type==kCountdown&&m.number==5-countdowns;
        }
        assert(e.count("sfx 2")==3&&e.count("jingle 7")==1&&countdowns==6&&p.death_type==3&&p.draw_group==5);
        assert(e.count("water 7")>0);   // breath bubbles
        // Out of the water after the countdown began: the music comes back and the numbers go.
        p.y = 900<<16;
        p.vy = -0x30000;
        state_water(self, w, c, e);
        assert(p.underwater==0&&p.air_timer==0&&p.vy==-0x60000&&e.count("music 7")==1&&e.count("reset 8")==6);
    }
    {   // A sidekick hears no warnings; the bubble shield, or +0x3a4, keeps the air.
        Eng e;
        WaterStatic w = make_static();
        w.base_level = 0;
        WaterEntity self;
        WaterPlayer& p = e.players[0];
        p.interaction = 1;
        p.y = 1<<16;
        p.underwater = 1;
        p.sidekick = 1;
        p.air_timer = kAirWarning1-1;
        state_water(self, w, c, e);
        assert(p.air_timer==kAirWarning1&&e.count("sfx 2")==0);
        p.shield = kShieldBubble;
        state_water(self, w, c, e);
        assert(p.air_timer==kAirWarning1);
    }
    {   // Under water the fire shield goes out in four dust puffs.
        Eng e;
        WaterStatic w = make_static();
        WaterEntity self;
        WaterPlayer& p = e.players[0];
        p.interaction = 1;
        p.y = 1<<16;
        p.underwater = 1;
        p.shield = kShieldFire;
        state_water(self, w, c, e);
        assert(p.shield==0&&e.count("dust")==4&&e.count("reset shield")==1&&e.dust[0].state.callback==kDustPuff);
    }
    {   // In a pool: under water at the pool's slot.
        Eng e;
        WaterStatic w = make_static();
        w.base_level = kSurfaceUnreachable;
        WaterEntity self;
        e.has_pool = true;
        e.pool.type = kPool;
        e.touching = 1;
        WaterPlayer& p = e.players[0];
        p.interaction = 1;
        state_water(self, w, c, e);
        assert(p.underwater==40&&e.pool.link==e.handle(p));
        e.touching = 0;
        state_water(self, w, c, e);
        assert(p.underwater==0&&e.pool.link==0);
    }
    {   // Fast enough on the surface: running on the water.
        Eng e;
        WaterStatic w = make_static();
        w.base_level = 500<<16;
        WaterEntity self;
        WaterPlayer& p = e.players[0];
        p.interaction = 1;
        p.y = (500-20)<<16;
        p.vx = -0x70000;
        p.x = 77;
        state_water(self, w, c, e);
        assert(p.state.callback==kPlayerRunOnWater&&(p.direction&1)&&w.run_x[0]==77&&w.run_direction[0]==1);
        p.vx = 0x60000;
        p.y = (490)<<16;
        state_water(self, w, c, e);
        assert(p.state.callback==kPlayerRunOnWater&&w.run_x[0]==77);
    }
    {   // Running on the water: it slows down without input, keeps to the surface, and leaves when too slow.
        Eng e;
        WaterStatic w = make_static();
        w.level = 500<<16;
        RunPlayer p;
        p.y = (500-20)<<16;
        p.vx = 0x80000;
        state_run_on_water(p, w, e);
        assert(p.vx==0x80000-0xc00&&p.y==(480<<16)&&p.state.callback==0&&e.count("air")==1);
        p.input_right = 1;
        p.y += 0x8000;   // within a pixel: put back on the surface, no slowing with input
        state_run_on_water(p, w, e);
        assert(p.vx==0x80000-0xc00&&p.y==(480<<16));
        p.vx = 0x6ffff;
        state_run_on_water(p, w, e);
        assert(p.state.callback==kPlayerStateGround);
        p.state = StateSlot{};
        p.vx = 0x80000;
        p.animation = 15;
        p.y = 470<<16;   // off the surface
        state_run_on_water(p, w, e);
        assert(p.state.callback==kPlayerState1eba50);
        p.state = StateSlot{};
        p.jump_press = 1;
        state_run_on_water(p, w, e);
        assert(e.count("jump")==1&&p.state.callback==0&&p.y==(470<<16));
    }
    std::cout << "water: all checks pass\n";
}
