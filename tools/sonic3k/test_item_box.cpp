// Synthetic checks of item_box.hpp: the monitors' types by the game mode, StageLoad's hitboxes and forced types, a
// roll breaking the box from above (the bounce, the contents rising, the rings given, the broken frame), the box as
// a solid object, the fall onto the tiles, the shields and timers, and the respawn after 20 seconds.
#include "item_box.hpp"

#include <cassert>
#include <cstring>
#include <deque>
#include <iostream>
#include <string>
#include <vector>

using namespace s3k_item_box;

namespace {

struct Engine {
    ItemPlayer ps[2];
    int n = 1;
    std::deque<CreatedEntity> created;
    std::vector<ItemBoxEntity*> boxes;
    int box_side = 0, badnik = 0, tile = 0, hammer = 0, resets = 0, rings = 0, ring_count = 0, shields = 0,
        lives = 0, hits = 0, jingles = 0, sounds = 0, draws = 0;
    std::uint16_t last_sound = 0;
    std::vector<std::string> loaded;
    void set_animation(ItemBoxEntity& e, int which, std::uint16_t frames, std::uint16_t anim, bool force, std::int32_t frame) {
        std::uint64_t* f[4] = {&e.box_frames, &e.contents_frames, &e.overlay_frames, &e.sparkle_frames};
        std::uint16_t* a[4] = {&e.box_anim, &e.contents_anim, &e.overlay_anim, &e.sparkle_anim};
        std::int32_t* fr[4] = {&e.box_frame, &e.contents_frame, &e.overlay_frame, &e.sparkle_frame};
        *f[which] = frames, *a[which] = anim;
        if (force) *fr[which] = frame;
    }
    void process_animation(ItemBoxEntity& e, int which) {
        if (which==kContents) ++e.contents_frame;
    }
    void draw(ItemBoxEntity&, int, bool) { ++draws; }
    void add_draw_list_ref(std::uint8_t, std::uint16_t) {}
    std::int32_t rand(std::int32_t a, std::int32_t) { return a; }
    ItemPlayer& get_entity(std::uint16_t s) { return ps[s&1]; }
    void reset_self(ItemBoxEntity&) { ++resets; }
    void reset_entity(std::uint16_t, std::uint16_t, std::uint64_t) {}
    std::uint16_t entity_slot(const ItemPlayer& p) { return static_cast<std::uint16_t>(&p-ps); }
    std::uint64_t address(const ItemPlayer& p) const { return 0x1000+static_cast<std::uint64_t>(&p-ps); }
    ItemPlayer& player_at(std::uint64_t a) { return ps[a-0x1000]; }
    CreatedEntity& create_entity(std::uint16_t, std::int64_t, std::int32_t, std::int32_t y) {
        created.emplace_back();
        created.back().y = y;
        return created.back();
    }
    void play_sfx(std::uint16_t s) { ++sounds, last_sound = s; }
    int tile_collision(ItemBoxEntity&, std::uint8_t, std::uint8_t, std::uint8_t, std::int32_t, std::int32_t) { return tile; }
    template <class F> void for_each_player(F f) {
        for (int i = 0; i<n; ++i)
            if (!f(ps[i])) return;
    }
    bool touch_circle(ItemPlayer&, std::int32_t, ItemBoxEntity&, std::int32_t) { return false; }
    bool hammer_hits(ItemBoxEntity&, const Hitbox&) { return hammer!=0; }
    int badnik_touch(ItemPlayer&, ItemBoxEntity&, const Hitbox&) { return badnik; }
    int check_box(ItemPlayer&, ItemBoxEntity&, const Hitbox&) { return box_side; }
    Hitbox player_hitbox(ItemPlayer&) { return Hitbox{-8, -16, 8, 16}; }
    void give_rings(ItemPlayer&, std::int32_t a, bool) { ++rings, ring_count += a; }
    void apply_shield(ItemPlayer&) { ++shields; }
    void give_life(ItemPlayer&) { ++lives; }
    void check_hit(ItemPlayer&, ItemBoxEntity&) { ++hits; }
    void transform(ItemPlayer&) {}
    void update_physics(ItemPlayer&) {}
    void jingle(std::int32_t) { ++jingles; }
    void music(std::int32_t, std::int32_t) {}
    void run_music_state(std::uint64_t) {}
    void achievement(std::int32_t, std::int32_t, std::int32_t, std::int32_t) {}
    std::uint16_t load_frames(const char* p) { loaded.push_back(p); return 9; }
    template <class F> void for_all_boxes(F f) {
        for (ItemBoxEntity* b : boxes) f(*b);
    }
    void reset_box(ItemBoxEntity&) { ++resets; }
    std::uint16_t get_sfx(const char* p) { loaded.push_back(p); return static_cast<std::uint16_t>(loaded.size()); }
    void rotate_palette(int, int, int, bool) {}
};

ItemBoxContext context() {
    ItemBoxContext c;
    c.ring_style = 4;
    c.draw_group_low = 2, c.draw_group_high = 5, c.draw_group_players = 4;
    c.box_hitbox = {-12, -16, 12, 16}, c.hidden_hitbox = {-12, -24, 12, 16};
    c.frames = 9, c.sfx_destroy = 30, c.sfx_blue = 31, c.sfx_hyper_ring = 32;
    c.respawn_mode = 4, c.respawn_flags = 1;
    c.screen_w = 424, c.screen_h = 240;
    return c;
}

ItemBoxEntity box(int type, Engine& g, const ItemBoxContext& c) {
    ItemBoxEntity e;
    e.type = type, e.interaction = 1, e.x = 0x1000000, e.y = 0x800000;
    create(e, 0, c, g);
    return e;
}

}  // namespace

int main() {
    // Create: the extra life by the leader's character, rings in mode 2, none without lives; the swap boxes only in
    // their modes; Idle, Falling, the doubled direction, the plane's draw group.
    {
        Engine g;
        ItemBoxContext c = context();
        g.ps[0].character = 4;
        ItemBoxEntity e = box(7, g, c);
        assert(e.type==9&&e.contents_frame==9&&e.state.callback==kStateIdle&&e.active==4&&e.draw_group==2&&e.alpha==0xff);
        c.game_mode = 2;
        assert(box(15, g, c).type==0);
        c.game_mode = 0, c.no_lives = 1;
        assert(box(16, g, c).type==0x11);
        c.no_lives = 0;
        e = box(12, g, c);
        assert(g.resets==1);
        c.options = 0x80;
        e = box(13, g, c);
        assert(g.resets==1&&e.type==13);
        e = ItemBoxEntity();
        e.is_falling = 1, e.direction = 1, e.plane_filter = 3;
        create(e, 3, c, g);
        assert(e.type==3&&e.state.callback==kStateFalling&&e.active==2&&e.direction==2&&e.draw_group==5);
        e = ItemBoxEntity();
        e.hidden = 1;
        create(e, 0, c, g);
        assert(e.state.callback==0);
    }
    // StageLoad: S3K's sprites and the narrow hitboxes; random boxes everywhere, the blue shield for the others.
    {
        Engine g;
        ItemBoxContext c = context();
        ItemBoxEntity a, b;
        a.type = 3, b.type = 0;
        g.boxes = {&a, &b};
        c.options = 0x100;
        stage_load(c, g);
        assert(g.loaded[0]=="3K_Global/ItemBox.bin"&&c.box_hitbox.left==-12&&c.hidden_hitbox.top==-24);
        assert(a.type==1&&b.type==0&&g.loaded.size()==6);
        c.options = 0x80;
        stage_load(c, g);
        assert(a.type==0xd&&b.type==0xd);
        c.ring_style = 3, c.game_mode = 3, c.competition_boxes = 2;
        stage_load(c, g);
        assert(a.type==0xc&&c.box_hitbox.left==-15);
    }
    // A roll from above breaks it: the player bounces, the box shows a broken frame, the rings rise and are given.
    {
        Engine g;
        ItemBoxContext c = context();
        ItemBoxEntity e = box(0, g, c);
        ItemPlayer& p = g.ps[0];
        p.character = 1, p.animation = 0xf, p.vel_y = 0x40000, p.y = 0x7e0000;
        g.badnik = 1;
        c.broken_counter = 2;
        update(e, c, g);
        assert(p.vel_y==-0x40000&&e.state.callback==kStateBreak&&e.box_anim==1&&e.box_frame==2&&c.broken_counter==0);
        assert(e.is_contents==1&&e.contents_speed==-0x30000&&g.created.size()==2&&g.last_sound==30&&e.alpha==0x100);
        const std::int32_t y0 = e.contents_y;
        int frames = 0;
        while (e.state.callback==kStateBreak) update(e, c, g), ++frames;
        assert(frames==32&&e.contents_y<y0&&g.rings==1&&g.ring_count==10&&e.contents_anim==5);
        e.contents_count = static_cast<std::uint16_t>(e.contents_frame+2);
        update(e, c, g);
        assert(e.state.callback==kStateDone&&e.contents_anim==0);
        // Drawn: the broken box, the contents only in the players' group.
        g.draws = 0;
        c.current_draw_group = 4;
        draw(e, c, g);
        assert(g.draws==1&&e.draw_fx==0);
    }
    // Solid: walking into it does nothing; standing on it, the player moves with it; a push from below lifts it.
    {
        Engine g;
        ItemBoxContext c = context();
        ItemBoxEntity e = box(1, g, c);
        ItemPlayer& p = g.ps[0];
        p.character = 2, p.animation = 5, p.x = 5, p.y = 7;
        g.box_side = 1;
        e.move_x = 0x10000;
        update(e, c, g);
        assert(p.x==5+0x10000&&p.y==7&&e.state.callback==kStateIdle);
        g.box_side = 4;
        update(e, c, g);
        assert(e.state.callback==kStateFalling&&e.vel_y==-0x20000&&e.is_falling==1&&p.vel_y==0x20000);
        // It falls, speeding up by 0x3800 a frame, and lands on the tiles.
        g.box_side = 0;
        update(e, c, g);
        assert(e.vel_y==-0x20000+0x3800);
        g.tile = 1;
        e.vel_y = 0x10000;
        update(e, c, g);
        assert(e.vel_y==0&&e.state.callback==kStateIdle&&e.active==4);
    }
    // The contents: the blue shield, invincibility (not when super), the speed shoes, Eggman, the hyper ring.
    {
        Engine g;
        ItemBoxContext c = context();
        ItemBoxEntity e;
        e.stored_player = g.address(g.ps[0]);
        e.type = 1;
        give_contents(e, c, g);
        assert(g.ps[0].shield==1&&g.shields==1&&g.last_sound==31);
        e.type = 5;
        give_contents(e, c, g);
        assert(g.ps[0].invincibility_timer==0x4ec&&g.jingles==1);
        g.ps[0].super_state = 1, g.ps[0].invincibility_timer = 0;
        give_contents(e, c, g);
        assert(g.ps[0].invincibility_timer==0);
        e.type = 6;
        give_contents(e, c, g);
        assert(g.ps[0].speed_shoes_timer==0x4b0);
        e.type = 10;
        give_contents(e, c, g);
        e.type = 11;
        give_contents(e, c, g);
        assert(g.hits==1&&g.ps[0].hyper_ring==1&&g.last_sound==32);
    }
    // The respawn: back after 20 seconds off screen, kept while on screen.
    {
        Engine g;
        ItemBoxContext c = context();
        ItemBoxEntity e = box(0, g, c);
        e.state.callback = kStateDone;
        e.respawn_time = 0;
        c.screen_x = 0x10000;   // the box far left of the screen
        c.seconds = 19;
        update(e, c, g);
        assert(e.state.callback==kStateDone);
        c.seconds = 20;
        update(e, c, g);
        assert(e.state.callback==kStateIdle&&e.is_contents==0&&e.box_anim==0);
        e.state.callback = kStateDone, e.respawn_time = 0;
        c.screen_x = 0x80;
        c.seconds = 10;
        update(e, c, g);
        assert(e.respawn_time==10);
    }
    std::cout << "item_box ok\n";
    return 0;
}
