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
    std::deque<std::int32_t> rands;   // the next Rand results (else 0)
    std::int32_t rand(std::int32_t, std::int32_t) {
        if (rands.empty()) return 0;
        const std::int32_t v = rands.front();
        rands.pop_front();
        return v;
    }
    std::uint32_t palette(std::uint8_t, std::uint8_t i) {return i;}
    void set_palette(std::uint8_t, std::uint8_t, std::uint32_t) {}
    void drown_jingle(int t) {calls.push_back("jingle "+std::to_string(t));}
    void music(int a, int) {calls.push_back("music "+std::to_string(a));}
    std::int16_t hitbox_bottom(WaterPlayer&) {return 20;}
    std::int16_t hitbox_bottom(RunPlayer&) {return 20;}
    void air_control(RunPlayer&) {calls.push_back("air");}
    void jump_start(RunPlayer& p) {calls.push_back("jump"); p.jumping = 1;}
    int animated = 0;
    void process_animation(WaterEntity&) {++animated;}
    std::int32_t pool_surface(std::uint64_t) {return 0;}
    std::int32_t frame_id(WaterEntity&) {return 0;}
    std::uint16_t frame_count(WaterEntity&) {return 1;}
    std::string folder = "AIZ";
    bool check_folder(const char* s) {return folder==s;}
    std::int32_t play_sfx_loop(std::uint16_t id, std::int32_t loop) {
        calls.push_back("loop " + std::to_string(id) + " " + std::to_string(loop));
        return id + 40;
    }
    void stop_sfx(std::uint16_t id) {calls.push_back("stop " + std::to_string(id));}
    void set_channel(std::uint8_t ch, float v, float pan, float speed) {
        calls.push_back("channel " + std::to_string(ch) + " " + std::to_string(static_cast<int>(v*30.0f+0.5f)) + " " +
                        std::to_string(static_cast<int>(pan)) + " " + std::to_string(static_cast<int>(speed)));
    }
    void process_wake() {calls.push_back("wake animates");}
    void set_animation(int, std::uint16_t, std::uint16_t, bool, std::int32_t) {}
    // The entities the height trigger looks at: kind 0 the players, kind 1 the DebugMode objects (slot, x, y).
    struct Seen { int kind; std::uint16_t slot; std::int32_t x, y; };
    std::vector<Seen> seen;
    template <class F> void for_each_entity(int kind, F f) {
        calls.push_back("loop "+std::to_string(kind));
        for (const Seen& s : seen) if (s.kind==kind) f(s.slot, s.x, s.y);
    }
    std::uint16_t load_sprite(const char* s) {calls.push_back(std::string("load ")+s); return 3;}
    std::uint16_t get_sfx(const char*) {return 9;}
    // The bubbles and countdown numbers.
    BreathPlayer breaths[4];
    std::int16_t sprite_id = 0;
    std::int32_t cam_x = 0, cam_y = 0, drawn_x = 0, drawn_y = 0;
    BreathPlayer& breath_player(std::uint64_t link) {return breaths[link-0x1000];}
    std::uint64_t handle(const BreathPlayer& p) {return 0x1000+static_cast<std::uint64_t>(&p-breaths);}
    std::uint16_t slot_of(BreathPlayer& p) {return static_cast<std::uint16_t>(&p-breaths);}
    std::int32_t can_act(BreathPlayer&) {return 1;}
    template <class F> void for_each_active_player(F f) {for (BreathPlayer& p : breaths) f(p);}
    void set_player_animation(BreathPlayer&, std::uint16_t, std::uint16_t anim, bool, std::int32_t) {
        calls.push_back("player anim "+std::to_string(anim));
    }
    void player2_field_2e8(std::int32_t) {}
    int touch_water(WaterEntity&, std::uint64_t, WaterEntity&) {return touching;}
    bool tile_collision(WaterEntity&, std::uint8_t, std::uint8_t, std::uint8_t, std::int32_t, std::int32_t) {return false;}
    int screen_answer = 1;
    int on_screen(WaterEntity&) {return screen_answer;}
    void set_water_animation(WaterEntity&, std::uint16_t, std::uint16_t anim, bool force, std::int32_t) {
        calls.push_back("water anim " + std::to_string(anim) + (force ? " forced" : ""));
    }
    void draw_rect(std::int32_t x, std::int32_t y, std::int32_t w, std::int32_t h, std::uint32_t color, std::int32_t alpha,
                   std::int32_t ink, bool rel) {
        calls.push_back("rect " + std::to_string(x>>16) + " " + std::to_string(y>>16) + " " + std::to_string(w>>16) + " " +
                        std::to_string(h>>16) + " " + std::to_string(color) + " " + std::to_string(alpha) + " " +
                        std::to_string(ink) + " " + std::to_string(rel));
    }
    std::int16_t sprite_frame_id(WaterEntity&) {return sprite_id;}
    std::int32_t sin256(std::int32_t) {return 0;}
    void countdown_target(std::uint64_t, std::int32_t& x, std::int32_t& y) {x = cam_x; y = cam_y;}
    void draw_sprite(WaterEntity&, std::int32_t x, std::int32_t y) {drawn_x = x; drawn_y = y; waves.push_back(x);}
    WaterScreen scr;
    std::int16_t wave_width = 32;
    std::vector<std::int32_t> waves;
    std::int32_t water_draw_pos = -99;
    WaterScreen screen() {return scr;}
    std::int32_t frame_width(WaterEntity&) {return wave_width;}
    void draw_wake(WaterEntity& s, std::int32_t x, std::int32_t y) {
        calls.push_back("wake " + std::to_string(x>>16) + " " + std::to_string(y>>16) + " dir " + std::to_string(s.direction) +
                        " fx " + std::to_string(s.draw_fx) + " ink " + std::to_string(s.ink));
    }
    void set_active_palette(std::uint8_t bank, std::int32_t a, std::int32_t b) {
        calls.push_back("palette " + std::to_string(bank) + " " + std::to_string(a) + " " + std::to_string(b));
    }
    void set_water_draw_pos(std::int32_t v) {water_draw_pos = v;}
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
    {   // A breath bubble: it wobbles up; the leader just above it breathes it, then it shrinks away.
        Eng e;
        WaterStatic w = make_static();
        w.level = 100<<16;
        w.sfx_breathe = 4;
        WaterEntity b;
        b.type = kBubble;
        b.x = b.link_x = 50<<16;
        b.y = 300<<16;
        b.vy = -0x10000;
        b.animation = 5;
        b.frame_id = 4;
        BreathPlayer& p = e.breaths[0];
        p.underwater = 1;
        p.x = 50<<16;
        p.y = 310<<16;
        p.vx = 0x30000;
        p.air_timer = 900;
        p.character = 1;
        state_bubble(b, w, c, e);
        assert(b.y==(299<<16)&&b.state.callback==kStateBubbleBreathed&&b.link==0x1000&&b.breathing==1);
        assert(p.air_timer==0&&p.vx==0&&e.count("player anim 48")==1&&e.count("music 7")==1&&e.count("sfx 4")==1);
        b.scale_x = b.scale_y = 0x30;
        state_bubble_breathed(b, e);
        assert(b.scale_x==0x18&&e.count("player anim 48")==2);
        state_bubble_breathed(b, e);
        assert(b.scale_x==0&&e.count("player anim 5")==1&&e.count("reset 7")==1);
    }
    {   // Out of the water a breath bubble goes.
        Eng e;
        WaterStatic w = make_static();
        w.level = 100<<16;
        WaterEntity b;
        b.y = 100<<16;
        b.vy = -0x10000;
        b.type = kBubble;
        b.animation = 5;
        state_bubble(b, w, c, e);
        assert(e.count("reset 7")==1);
    }
    {   // A countdown number rises under water, shows its digit out of it in place on the screen, pulses and goes.
        Eng e;
        WaterStatic w = make_static();
        w.level = 100<<16;
        WaterEntity n;
        n.type = kCountdown;
        n.link = 0x1000;
        n.x = n.link_x = 40<<16;
        n.y = 102<<16;
        n.vy = -0x8800;
        n.number = 3;
        n.animation = 7;
        n.frame_count = 4;
        state_set(n.state, kStateCountdown, 0);
        state_countdown(n, w, e);
        assert(n.y==(102<<16)-0x8800&&n.state.callback==kStateCountdown&&n.angle==4);
        draw_countdown(n, c, e);
        assert(e.drawn_x==n.x&&e.drawn_y==n.y);
        e.cam_x = 10<<16;
        e.cam_y = 20<<16;
        n.y = 99<<16;
        state_countdown(n, w, e);
        assert(n.state.callback==kStateCountdownEnd&&n.size_x==(30<<16)&&n.size_y==(79<<16));
        e.cam_x = 12<<16;
        draw_countdown(n, c, e);
        assert(e.drawn_x==(42<<16)&&e.drawn_y==(99<<16));
        n.angle = 0;
        state_countdown_end(n, e);
        assert(n.scale_x==0x200&&n.angle==6);
        n.angle = 0x280;
        n.scale_x = n.scale_y = 8;
        state_countdown_end(n, e);
        assert(n.scale_x==0&&e.count("reset 8")==1);
    }
    {
        // Draw_Water: the waves from the screen's left, a frame's width apart, across the screen and two more; the wake
        // of the player running on the water flipped at its x, ink 0 while drawn, then ink 2 and draw FX 1 cleared.
        Eng e;
        WaterStatic w = make_static();
        w.level = 300<<16;
        w.run_x[2] = 77<<16;
        w.run_direction[2] = 1;
        WaterEntity self;
        self.surface_waves = 1;
        self.draw_fx = 4;
        self.ink = 3;
        e.scr.x = 100;
        e.scr.width = 424;
        draw_water(self, w, e);
        assert(e.waves.size()==15&&e.waves[0]==(112<<16)&&e.waves[1]==(144<<16)&&e.drawn_y==(300<<16));
        assert(e.count("wake 77 300 dir 1 fx 5 ink 0")==1&&self.ink==2&&self.draw_fx==4&&self.direction==1);
        e.waves.clear();
        self.surface_waves = 0;
        w.run_x[2] = 0;
        draw_water(self, w, e);
        assert(e.waves.empty()&&e.calls.size()==1);
        // The underwater palette from the level's line on the screen, clamped to the screen; bank 0 again after.
        e.scr.y = 200;
        e.scr.height = 240;
        w.palette_bank = 1;
        draw_hook_underwater(w, e);
        assert(e.count("palette 1 100 240")==1&&e.water_draw_pos==100);
        w.level = 100<<16;
        draw_hook_underwater(w, e);
        assert(e.count("palette 1 0 240")==1&&e.water_draw_pos==0);
        w.level = 900<<16;
        draw_hook_underwater(w, e);
        assert(e.count("palette 1 240 240")==1&&e.water_draw_pos==240);
        draw_hook_restore(e);
        assert(e.count("palette 0 0 240")==1);
    }
    {
        // StaticUpdate: the base level moves to its target and stops there; in HCZ, while moving, the two level
        // sounds come in with the volume, then fade out and stop. A player running on the water animates the wake
        // and loops the skim sound, which stops when nobody runs.
        Eng e;
        e.folder = "HCZ";
        WaterStatic w = make_static();
        WaterContext c;
        c.scene_state = 1;
        w.sfx_level_l = 7;
        w.sfx_level_r = 8;
        w.sfx_skim = 9;
        w.base_level = 100<<16;
        w.target_level = 102<<16;
        w.level_speed = 0x18000;
        w.level_moving = 1;
        static_update(w, c, e);
        assert(w.base_level==(100<<16)+0x18000&&w.level_volume==1&&w.level_sounds==1&&w.channel_l==47&&w.channel_r==48);
        assert(e.count("loop 7 1")==1&&e.count("channel 47 0 -1 1")==1&&e.count("loop 8 1")==1&&e.count("channel 48 0 1 1")==1);
        static_update(w, c, e);
        assert(w.base_level==(102<<16)&&w.level_volume==2&&e.count("channel 47 2 -1 1")==1&&e.count("channel 48 2 1 1")==1);
        static_update(w, c, e);
        assert(w.level_moving==0&&w.level_volume==1&&e.count("channel 47 1 -1 1")==1);
        static_update(w, c, e);
        assert(w.level_volume==0&&w.level_sounds==0&&e.count("stop 7")==1&&e.count("stop 8")==1);
        w.target_level = 90<<16;    // down, and outside HCZ no sounds
        e.folder = "AIZ";
        w.level_moving = 1;
        for (int i = 0; i<8; ++i) static_update(w, c, e);
        assert(w.base_level==(90<<16)&&w.level_volume==0&&e.count("loop 7 1")==1);
        e.calls.clear();
        w.run_x[1] = 5<<16;
        static_update(w, c, e);
        static_update(w, c, e);
        assert(e.count("wake animates")==2&&e.count("loop 9 3570")==1&&w.skim_playing==1);
        c.scene_state = 3;
        static_update(w, c, e);
        assert(e.count("wake animates")==2);
        w.run_x[1] = 0;
        static_update(w, c, e);
        assert(e.count("stop 9")==1&&w.skim_playing==0);
    }
    {
        // StaticLoad: the bubble sizes, no sprites or sounds.
        WaterStatic w;
        w.level = 5;
        static_load(w);
        assert(w.level==0&&w.bubble_sizes[0]==2&&w.bubble_sizes[1]==4&&w.bubble_sizes[17]==2&&w.ani_frames==0xffff);
        assert(w.wake_frames==0xffff&&w.sfx_splash==0xffff&&w.sfx_level_r==0xffff);
    }
    {
        // A bubbler (type 4) below the level starts a round: Rand 0x83 is -125 as a byte, -5 bubbles left (remainder
        // by 6) and row 0, so its size comes from just before the table (bubble_timer[3]: 4, animation 5 - 1); the
        // rounds to a big one run out (numDuds again). The bubble pops, and with -5 left the round ends at once.
        Eng e;
        WaterStatic w = make_static();
        static_load(w);
        w.level = 100<<16;
        w.bubble_timer[3] = 4;
        WaterContext c;
        WaterEntity b;
        b.type = kBubbler4;
        b.x = 50<<16;
        b.y = 120<<16;
        b.num_duds = 3;
        e.rands = {0x83, 7, 3, 10, 2, 5};
        state_bubbler(b, w, c, e);
        assert(b.visible==1&&e.count("water 7")==1&&e.count("water anim 4 forced")==1&&e.animated==1);
        const WaterEntity& n = e.made.back();
        assert(n.x==(53<<16)&&n.y==(118<<16)&&n.popping==1&&n.pop_timer==0x10&&n.angle==20&&n.vy==-0x8800&&n.link_x==n.x);
        assert(b.duds_left==3&&b.flags_96==0&&b.bubble_index==-6&&b.number==7+5+0x80&&b.size_offset==0);
        // A round with a big bubble: the second Rand(0, 4) is 0.
        b.number = 0;
        b.flags_96 = 3;
        b.bubble_index = 2;
        b.size_offset = 4;
        e.rands = {9, 0, 0, 0};
        state_bubbler(b, w, c, e);
        assert(e.count("water anim 3")==1&&e.made.back().field_44==1&&b.flags_96==7&&b.bubble_index==1&&b.number==9);
        // Above the water and in no pool it is not seen: no bubble, but it animates.
        b.y = 90<<16;
        b.number = 0;
        state_bubbler(b, w, c, e);
        assert(b.visible==0&&b.number==0&&e.made.size()==2&&e.animated==3);
        // In a pool it touches it is seen; off the screen it waits.
        e.has_pool = true;
        e.pool.type = kPool;
        e.touching = 1;
        e.screen_answer = 0;
        state_bubbler(b, w, c, e);
        assert(b.visible==1&&b.number==0);
    }
    {
        // A pool: its waves animate with surfaceWaves; drawn along its top from its left, then its colour subtracted.
        Eng e;
        WaterEntity pool;
        pool.type = kPool;
        state_pool(pool, e);
        assert(e.animated==0);
        pool.surface_waves = 1;
        state_pool(pool, e);
        assert(e.animated==1);
        pool.x = 200<<16;
        pool.y = 300<<16;
        pool.size_x = 64<<16;
        pool.size_y = 40<<16;
        pool.color_r = 0x10;
        pool.color_g = 0x20;
        pool.color_b = 0x30;
        e.wave_width = 16;
        draw_pool(pool, e);
        assert(e.waves.size()==4&&e.waves[0]==(176<<16)&&e.waves[3]==(224<<16)&&e.drawn_y==(280<<16));
        assert(e.count("rect 168 280 64 40 1056816 256 4 0")==1);
    }
    {
        // A height trigger (Create runs it once): player 1 inside its 64x32 box on the right sets the right height
        // and the speed << 15; player 2 there, or player 1 on the edge, does not count.
        Eng e;
        WaterStatic w;
        WaterEntity t;
        t.type = kHeightTrigger;
        t.x = 1000<<16;
        t.y = 500<<16;
        t.size_x = 64<<16;
        t.size_y = 32<<16;
        t.height_left = 700<<16;
        t.height_right = 900<<16;
        t.speed = 2;
        e.seen = {{0, 1, 1010<<16, 500<<16}, {0, 0, 1032<<16, 500<<16}};
        create(t, 0, 0, w, WaterContext{}, e);
        assert(t.active==4&&t.visible==0&&t.range_x==(32<<16)&&t.range_y==(16<<16));
        assert(t.state.callback==kStateHeightTrigger&&e.count("loop 0")==1&&e.count("loop 1")==1);
        assert(w.target_level==0&&w.level_speed==0);
        e.seen = {{0, 0, 1010<<16, 490<<16}};
        state_height_trigger(t, w, e);
        assert(w.target_level==(900<<16)&&w.level_speed==(2<<15)&&w.level==0&&w.base_level==0);
        // On the left, or right on the trigger's x, the left height. A DebugMode object counts too, the last one
        // found deciding; a speed of -1 sets the level at once and stops it, with destroyOnTrigger the trigger goes.
        e.seen = {{0, 0, 1010<<16, 500<<16}, {1, 0, 1000<<16, 500<<16}};
        t.speed = -1;
        t.destroy_on_trigger = 1;
        state_height_trigger(t, w, e);
        assert(w.target_level==(700<<16)&&w.level==(700<<16)&&w.base_level==(700<<16)&&w.level_speed==0);
        assert(e.count("reset 3")==1);
        // Another negative speed keeps the level's speed; a tagged button keeps the trigger from looking at all.
        WaterStatic w2;
        w2.level_speed = 77;
        t.type = kHeightTrigger;
        t.speed = -2;
        t.destroy_on_trigger = 0;
        e.seen = {{0, 0, 1020<<16, 500<<16}};
        state_height_trigger(t, w2, e);
        assert(w2.target_level==(900<<16)&&w2.level==(900<<16)&&w2.level_speed==77);
        t.tagged_button = 0x1234;
        e.calls.clear();
        state_height_trigger(t, w2, e);
        assert(e.calls.empty());
        // A button tag makes it a normal-priority (active 2) object.
        WaterEntity b;
        b.type = kHeightTrigger;
        b.button_tag = 1;
        create(b, 0, 0, w2, WaterContext{}, e);
        assert(b.active==2);
    }
    std::cout << "water: all checks pass\n";
}
