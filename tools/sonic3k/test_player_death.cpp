#include "player_death.hpp"
#include <cassert>
#include <cstring>
#include <iostream>
#include <string>
#include <vector>
using namespace s3k_player_death;

namespace {
struct Eng {
    std::vector<std::string> calls;
    DeathDust dust;
    DeathSave save;
    bool has_save = false;
    std::uint64_t leader = 0x1ea160;
    std::int32_t leader_x = 0, leader_y = 0;
    std::uint16_t slot = 0;
    bool followed_self = false;
    std::uint16_t game_over_for = 0xffff;
    bool has_stats() {return false;}
    void stats(int, int, int, int) {calls.push_back("stats");}
    void mission_failed() {calls.push_back("mission");}
    DeathDust& create_dust(std::uint16_t, int, std::int32_t, std::int32_t) {calls.push_back("dust"); return dust;}
    std::uint64_t dust_ref(DeathDust&) {return 0x1234;}
    std::uint64_t leader_state() {return leader;}
    void leader_position(std::int32_t& x, std::int32_t& y) {x = leader_x; y = leader_y;}
    void remove_entity_class(int) {calls.push_back("remove1");}
    void camera_follow_self(DeathCamera&) {followed_self = true;}
    void reset_entity(std::uint16_t slot_, std::uint16_t, int) {calls.push_back("gameover"+std::to_string(slot_));}
    void reset_entity_slot(std::uint16_t slot_, std::uint16_t, int) {calls.push_back("gameover_slot"+std::to_string(slot_));}
    std::uint16_t entity_slot(DeathPlayer&) {return slot;}
    void set_game_over_player(std::uint32_t v) {game_over_for = static_cast<std::uint16_t>(v);}
    DeathSave* save_ram() {return has_save ? &save : nullptr;}
    void save_file() {calls.push_back("save");}
    void music_fade_out(float) {calls.push_back("music");}
    void restart_fade() {calls.push_back("fade");}
    void competition_reset(DeathPlayer&) {calls.push_back("competition");}
    void vs_lost(std::uint16_t) {calls.push_back("vs");}
    void bounds_apply_all(DeathPlayer&) {calls.push_back("bounds");}
    template <class F> void for_each_water(F f) {f(std::uint8_t(3), 0); f(std::uint8_t(1), 1);}
    void water_reset(int k) {calls.push_back("water"+std::to_string(k));}
    void set_animation(DeathPlayer&, std::uint16_t, std::uint16_t anim, bool, std::int32_t) {calls.push_back("anim"+std::to_string(anim));}
    void set_scene(const char* c, const char*) {calls.push_back(std::string("scene:")+c);}
    void load_scene() {calls.push_back("load");}
    void api_b0(int) {calls.push_back("b0");}
    std::int32_t fill[4] = {};
    void fill_screen(std::int32_t c, std::int32_t r, std::int32_t g, std::int32_t b) {fill[0] = c; fill[1] = r; fill[2] = g; fill[3] = b;}
};

bool has(const Eng& e, const std::string& s) {
    for (const auto& c : e.calls) if (c==s) return true;
    return false;
}

DeathContext game() {
    DeathContext c;
    c.player_class = 7;
    c.save_slot = -1;
    c.zone_draw_group = 2;
    return c;
}

DeathPlayer leader(DeathCamera* cam) {
    DeathPlayer p;
    p.class_id = 7;
    p.lives = 3;
    p.score = 1200;
    p.score_extra_life = 50000;
    p.rings = 42;
    p.gravity = 0x3800;
    p.camera = cam;
    s3k_player::state_set(p.state, kStateDeath, 0);
    return p;
}
}  // namespace

int main() {
    // The body falls: no x speed, gravity added, the death animation, held 384 px below the camera's top.
    {
        DeathCamera cam;
        cam.y = s3k_player_death::px(1000);
        cam.offset_y = 0;
        DeathPlayer p = leader(&cam);
        p.vx = 0x40000;
        p.vy = -0x68000;
        p.y = s3k_player_death::px(1500);
        p.blink_timer = 30;
        p.super_state = 2;
        DeathContext c = game();
        Eng e;
        state_death(p, c, e);
        assert(p.vx==0 && p.vy==-0x68000+0x3800 && p.y==s3k_player_death::px(1384));
        assert(p.blink_timer==0 && p.visible==1 && p.super_state==3 && p.camera_lock==2);
        assert(e.calls.size()==1 && e.calls[0]=="anim23");
        assert(p.lives==3 && p.class_id==7);   // still falling
        // Past 16 px a frame the death is handled: a life lost, the act restarts.
        p.vy = 0x100000-0x3800;
        state_death(p, c, e);
        assert(p.vy==0x100000 && p.lives==3);   // exactly 16 px: not yet
        state_death(p, c, e);
        assert(p.lives==2 && c.saved_lives==2 && c.saved_score==1200 && c.saved_score_extra_life==50000);
        assert(p.rings==0 && c.lives_of[0]==2 && c.ring_bonus_next==100);
        assert(has(e, "music") && has(e, "fade") && p.class_id==0);
        assert(!has(e, "bounds") && !has(e, "gameover16"));   // removed: no tail
    }
    // Drowning: the same fall in the drowning animation, held 256 px below the camera's top.
    {
        DeathCamera cam;
        cam.y = s3k_player_death::px(1000);
        DeathPlayer p = leader(&cam);
        p.gravity = 0x1000;
        p.y = s3k_player_death::px(1500);
        DeathContext c = game();
        Eng e;
        state_drown(p, c, e);
        assert(p.vy==0x1000 && p.y==s3k_player_death::px(1256) && p.camera_lock==2);
        assert(e.calls.size()==1 && e.calls[0]=="anim24");
        int frames = 1;
        while (p.lives==3) {
            state_drown(p, c, e);
            ++frames;
        }
        assert(frames==257 && p.lives==2 && has(e, "fade"));   // 0x1000 a frame: past 16 px after 257 frames
    }
    // Reversed gravity: held 384 px above, dies rising faster than 16 px.
    {
        DeathCamera cam;
        cam.y = s3k_player_death::px(1000);
        DeathPlayer p = leader(&cam);
        p.gravity = -0x3800;
        p.y = s3k_player_death::px(100);
        p.vy = -0x100000;
        DeathContext c = game();
        c.floor_mode = 2;
        Eng e;
        state_death(p, c, e);
        assert(p.y==s3k_player_death::px(616) && p.lives==2);
    }
    // The last life: the game is over, the camera stays, a GameOver entity in slot 16 for the player's screen.
    {
        DeathCamera cam;
        cam.screen = 1;
        DeathPlayer p = leader(&cam);
        p.lives = 1;
        DeathContext c = game();
        Eng e;
        e.slot = 0;
        handle_death(p, c, e);
        assert(p.lives==0 && c.saved_lives==0 && p.class_id==0);
        assert(e.followed_self && has(e, "gameover16") && e.game_over_for==0 && c.game_over_mask==2u);
        assert(!has(e, "fade"));
    }
    // With the infinite lives option no life is lost and the game goes on.
    {
        DeathPlayer p = leader(nullptr);
        p.lives = 0;
        DeathContext c = game();
        c.options = 0x40;
        Eng e;
        handle_death(p, c, e);
        assert(p.lives==0 && has(e, "fade") && !has(e, "gameover16"));
    }
    // The lives, score and next life go to the save RAM, written for a save slot.
    {
        DeathPlayer p = leader(nullptr);
        DeathContext c = game();
        c.save_slot = 2;
        c.continues = 4;
        Eng e;
        e.has_save = true;
        handle_death(p, c, e);
        assert(e.save.lives==2 && e.save.score==1200 && e.save.score_extra_life==50000 && e.save.continues==4);
        assert(has(e, "save") && has(e, "fade"));
    }
    // A sidekick comes back on the leader, hidden, with a Dust entity above the screen.
    {
        DeathPlayer p = leader(nullptr);
        p.sidekick = 1;
        p.vx = p.vy = 0x10000;
        DeathContext c = game();
        c.screen_y = 300;
        c.field_1218 = 50;
        Eng e;
        e.leader_x = s3k_player_death::px(640);
        e.leader_y = s3k_player_death::px(480);
        handle_death(p, c, e);
        assert(p.lives==3 && c.field_1218==0);
        assert(e.dust.y==s3k_player_death::px(172) && e.dust.field_44==1 && p.dust==0x1234);
        assert(p.state.callback==kStateRespawn && p.state_input.callback==kStateRespawnInput);
        assert(p.x==e.leader_x && p.y==e.leader_y && p.vx==0 && p.vy==0 && p.visible==0 && p.active==2);
        assert(p.draw_fx==0x80 && p.draw_group==2);
        // In the character-swap mode with the leader dead it holds far away.
        DeathPlayer q = leader(nullptr);
        q.sidekick = 1;
        c.game_mode = 1;
        e.leader = kStateDeath;
        handle_death(q, c, e);
        assert(q.state.callback==kStateDeathHold && q.x==static_cast<std::int32_t>(0xffe00000u) && q.vx==0);
    }
    // The character-swap mode: the dead character leaves the flags, the next comes in.
    {
        DeathPlayer p = leader(nullptr);
        p.character = 2;
        DeathContext c = game();
        c.game_mode = 1;
        c.character_flags = 3;
        c.character_queue = 0x0104;
        Eng e;
        handle_death(p, c, e);
        assert(c.character_flags==1 && c.character_queue==1 && p.class_id==7 && p.rings==42);
        assert(has(e, "bounds") || !c.bounds_markers);
        // The last character: game over.
        DeathPlayer q = leader(nullptr);
        q.character = 1;
        handle_death(q, c, e);
        assert(c.character_flags==0 && has(e, "gameover16"));
    }
    // With the Zone's +0x228 set the player is removed and a GameOver entity made (data 1) with a save.
    {
        DeathPlayer p = leader(nullptr);
        p.player_id = 1;
        DeathContext c = game();
        c.zone_228 = 1;
        Eng e;
        e.has_save = true;
        handle_death(p, c, e);
        assert(p.class_id==0 && has(e, "gameover_slot16") && e.game_over_for==1 && c.game_over_mask==2u);
        assert(c.scene_info_3c==0 && !has(e, "fade"));
    }
    // A player that stays: the BoundsMarkers again, the Water of type 3 reset.
    {
        DeathPlayer p = leader(nullptr);
        DeathContext c = game();
        c.game_mode = 3;
        c.bounds_markers = true;
        std::int32_t level = 0;
        c.water_level = &level;
        c.water_level_init = 0x500;
        Eng e;
        handle_death(p, c, e);
        assert(p.class_id==7 && has(e, "bounds") && has(e, "water0") && !has(e, "water1") && level==0x500);
    }
    // Scene +0x4c3510 4: the mission fails.
    {
        DeathPlayer p = leader(nullptr);
        DeathContext c = game();
        c.field_4c3510 = 4;
        Eng e;
        handle_death(p, c, e);
        assert(has(e, "mission") && p.state.callback==kStateDeathHold && p.lives==3);
        state_death_hold(c);
        assert(c.global_hold==1);
    }
    // The Zone's fade: started at 0, 16 a frame, the scene reloaded past 0x400.
    {
        ZoneFade z;
        z.fade = 0x300;
        FadeScene s;
        s.field_18 = 5;
        start_fade_out(z, s, 16, 0);
        assert(z.fade==0 && z.speed==16 && z.timer==4 && z.state.callback==kZoneStateFade && z.draw.callback==kZoneDrawFade);
        assert(z.visible==1 && z.draw_group==15 && s.field_18==0);
        Eng e;
        int frames = 0;
        while (!has(e, "load")) {
            state_fade(z, s, e);
            ++frames;
        }
        assert(frames==65 && z.fade==0x410);
        draw_fade(z, e);
        assert(e.fill[0]==0 && e.fill[1]==0x410 && e.fill[2]==0x390 && e.fill[3]==0x310);
        // "Boss Attack" only with scene +0x4c34f8 and the leader dead.
        Eng f;
        f.leader = kStateDrown;
        s.field_4c34f8 = 1;
        state_fade(z, s, f);
        assert(f.calls.size()==2 && f.calls[0]=="scene:Boss Attack" && f.calls[1]=="load");
    }
    std::cout << "test_player_death: ok\n";
    return 0;
}
