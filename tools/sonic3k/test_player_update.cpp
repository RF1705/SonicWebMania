#include "player_update.hpp"
#include <cassert>
#include <iostream>
#include <vector>
using namespace s3k_player_update;

namespace {
struct Eng {
    std::vector<std::uint64_t> ran;
    std::vector<UpdatePlayer*> players;
    int music_track = 0, physics = 0, shields = 0, moves = 0, movement = 0, resets = 0, anims = 0;
    std::uint16_t lead_class = 0x40;
    bool collide = false, hammer = true;
    Hitbox boxes[2] = {{-9, -20, 9, 20}, {-8, -16, 8, 16}};
    TileLayer layer;
    void run_state(std::uint64_t cb, UpdatePlayer*) { ran.push_back(cb); }
    std::uint16_t entity_class(int) { return lead_class; }
    template <class F> void for_each_player(std::uint16_t, F f) { for (UpdatePlayer* p : players) f(*p); }
    void restore_shield(UpdatePlayer&) { ++shields; }
    void music(int t, int) { music_track = t; }
    void update_physics(UpdatePlayer&) { ++physics; }
    void super_form(UpdatePlayer&) {}
    bool hammer_allowed() { return hammer; }
    void hammer_queue() {}
    void set_animation(std::uint16_t, int, UpdatePlayer&, bool, int) { ++anims; }
    TileLayer& tile_layer(std::uint16_t) { return layer; }
    const Hitbox* hitbox(UpdatePlayer&, int i) { return &boxes[i]; }
    bool tile_collision(UpdatePlayer&, std::uint16_t, std::int32_t, std::int32_t) { return collide; }
    void move(UpdatePlayer&, std::int32_t, std::int32_t) { ++moves; }
    void process_movement(UpdatePlayer&, const Hitbox*, const Hitbox*, bool) { ++movement; }
    void reset_entity(int) { ++resets; }
    void stop_sfx(std::uint16_t) {}
};

struct World {
    std::int32_t buttons[5][36] = {};
    UpdateContext c;
    StateSlot music;
    World() {
        c.buttons = buttons;
        c.player_class = 0x40;
        c.screen_x = 0; c.screen_y = 0; c.screen_w = 424; c.screen_cx = 212; c.screen_cy = 120;
        c.music_slot = &music;
    }
};

UpdatePlayer player() {
    UpdatePlayer p;
    p.class_id = 0x40;
    p.character_id = 1;
    p.x = 200<<16;
    p.y = 100<<16;
    p.state.callback = STATE_GROUND;
    p.on_ground = 1;
    return p;
}
}  // namespace

int main() {
    {   // the state and both input slots run; ground contact is noted by collision mode
        World w; Eng e;
        UpdatePlayer p = player();
        p.input.callback = 0x1e42a0;
        update(p, w.c, e);
        assert(e.ran.size()==2 && e.ran[0]==0x1e42a0 && e.ran[1]==STATE_GROUND);
        assert(e.movement==1 && p.field_21c==1 && p.outer_box==nullptr && p.inner_box==&e.boxes[1]);
        assert(w.c.frame_flag==0);
    }
    {   // a sidekick off screen for 240 frames respawns
        World w; Eng e;
        UpdatePlayer p = player();
        p.sidekick = 1;
        p.x = 2000<<16;
        w.c.offscreen_timer = 0xee;
        update(p, w.c, e);
        assert(w.c.offscreen_timer==0xef && p.respawn==0);
        p.x = 2000<<16;
        update(p, w.c, e);
        assert(w.c.offscreen_timer==0 && p.respawn==1 && p.x==-0x400000 && p.state.callback==STATE_RESPAWN);
        assert(p.gravity_state.callback==STATE_GRAVITY_NULL && p.input.callback==STATE_DELAYED_INPUTS && p.visible==1);
        p = player();
        p.sidekick = 1;
        update(p, w.c, e);   // back on screen
        assert(w.c.offscreen_timer==0);
    }
    {   // invincibility ends: shield back, music back when nobody else is invincible
        World w; Eng e;
        UpdatePlayer p = player(), other = player();
        p.invincibility = 1;
        other.invincibility = 5;
        e.players = {&p, &other};
        update(p, w.c, e);
        assert(p.invincibility==0 && e.shields==1 && e.music_track==0);
        p.invincibility = 1;
        other.invincibility = 0;
        update(p, w.c, e);
        assert(e.music_track==1);
    }
    {   // speed shoes end: physics again; the music slot runs when nobody else has them
        World w; Eng e;
        UpdatePlayer p = player();
        p.speed_shoes = 1;
        e.players = {&p};
        w.music.callback = 0x1d68c0;
        update(p, w.c, e);
        assert(p.speed_shoes==0 && e.physics==1 && e.ran.size()==2 && e.ran[0]==0x1d68c0);
        p.speed_shoes = -1;   // slowed down
        update(p, w.c, e);
        assert(p.speed_shoes==0 && e.physics==2);
        p.speed_shoes = 1;
        w.c.scene_4c3408 = 3;
        update(p, w.c, e);
        assert(e.music_track==2);
    }
    {   // blinking after a hit
        World w; Eng e;
        UpdatePlayer p = player();
        p.blink_timer = 5;
        update(p, w.c, e);
        assert(p.blink_timer==4 && p.visible==0);
        update(p, w.c, e);
        assert(p.blink_timer==3 && p.visible==1);
        p.state.callback = STATE_HURT;   // frozen while hurt
        update(p, w.c, e);
        assert(p.blink_timer==3);
        p.blink_timer = -2;
        update(p, w.c, e);
        assert(p.blink_timer==-1 && p.visible==1);
    }
    {   // the camera's look offset eases back, except while looking up or crouching
        World w; Eng e;
        UpdateCamera cam;
        cam.look_offset = 5;
        UpdatePlayer p = player();
        p.camera = &cam;
        update(p, w.c, e);
        assert(cam.look_offset==3);
        p.state.callback = STATE_CROUCH;
        update(p, w.c, e);
        assert(cam.look_offset==3);
        p.camera_timer = 10;   // a running timer releases the camera at the screen's right edge
        p.vx = 0x10000;
        p.x = 380<<16;
        update(p, w.c, e);
        assert(cam.state.callback==0 && p.camera_timer==9);
        p.x = 392<<16;
        update(p, w.c, e);
        assert(cam.state.callback==STATE_CAMERA_1C2280);
    }
    {   // super Amy starts her hammer from standing
        World w; Eng e;
        UpdatePlayer p = player();
        p.character_id = 8;
        p.super_state = 2;
        p.field_3a4 = 1;
        p.controller = 1;
        p.animation = 0;
        w.buttons[1][25] = 1;
        update(p, w.c, e);
        assert(e.anims==1 && p.state.callback==STATE_HAMMER_START);
    }
    {   // plane switching: no tile under the player puts it on the other layer
        World w; Eng e;
        UpdatePlayer p = player();
        p.collision_layers = 1;
        w.c.zone_layers_254 = 1;
        w.c.zone_layers_250 = 2;
        w.c.zone_layer_246 = 5;
        update(p, w.c, e);
        assert(p.collision_layers==2);
    }
    {   // Tails' flight acceleration is cleared outside flight
        World w; Eng e;
        UpdatePlayer p = player();
        p.character_id = 2;
        p.fly_accel = 8;
        update(p, w.c, e);
        assert(p.fly_accel==0);
    }
    std::cout << "player update tests passed\n";
}
