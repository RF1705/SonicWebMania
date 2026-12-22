// Synthetic checks of ring.hpp: Create by move type, the collection with its sparkles, sound pan and extra
// lives, the plane filter, a sidekick's rings, the lightning shield's pull, the moving rings and the sparkle.
#include "ring.hpp"

#include <cassert>
#include <iostream>
#include <vector>

using namespace s3k_ring;

namespace {

struct Engine {
    std::vector<RingPlayer> players;
    std::vector<int> touching, circling;
    std::vector<RingEntity> created;
    std::vector<float> pans;
    int jingles = 0, resets = 0, next_rand = 0, tx = 0, ty = 0;
    Engine() { created.reserve(16); }
    template <class F> void for_each_player(F f) {
        for (RingPlayer& p : players) if (f(p)) break;
    }
    int index(const RingPlayer& p) const { return int(&p - players.data()); }
    int touch(const RingPlayer& p, const RingEntity&) { return touching[index(p)]; }
    bool circle(const RingEntity&, const RingPlayer& p) { return circling[index(p)]!=0; }
    RingPlayer& player1() { return players[0]; }
    std::uint64_t player_id(const RingPlayer& p) { return index(p)+1; }
    RingPlayer& player_of(std::uint64_t id) { return players[id-1]; }
    void entity_position(std::uint16_t, int& x, int& y) { x = tx; y = ty; }
    int rand(int lo, int) { return lo+next_rand; }
    int sin1024(int a) { return (a&0x3ff)==0 ? 0 : 512; }
    int cos1024(int a) { return (a&0x3ff)==0 ? 1024 : 512; }
    RingEntity& create_ring(int x, int y) {
        created.emplace_back();
        created.back().x = x;
        created.back().y = y;
        return created.back();
    }
    void set_animation(RingEntity& r, std::uint16_t anim, int frame) {
        r.animation_id = static_cast<std::int16_t>(anim);
        r.frame_id = frame;
        r.frame_count = anim==2 ? 8 : 16;
    }
    void process_animation(RingEntity& r) { ++r.frame_id; }
    void reset(RingEntity&) { ++resets; }
    void ring_sound(float pan) { pans.push_back(pan); }
    void jingle_extra_life() { ++jingles; }

    // The lost rings: a floor at floor_y (the tile collision moves the ring onto it), Bridges, no Platforms or
    // Spikes; Sin256 and Cos256 of a quarter turn per 64.
    std::int32_t floor_y = 0x7fffffff;
    int tiles = 0;
    std::vector<RingBridge> bridges;
    int lost_made = 0;
    RingEntity& create_lost_ring(int x, int y) {
        ++lost_made;
        return create_ring(x, y);
    }
    int sin256(int a) { a &= 0xff; return a==64 ? 256 : a==192 ? -256 : 0; }
    int cos256(int a) { a &= 0xff; return a==0 ? 256 : a==128 ? -256 : 0; }
    int sin512(int) { return 512; }
    template <class F> void for_each_platform(F) {}
    template <class F> void for_each_spike(F) {}
    int platform_side(RingEntity&, int) { return 0; }
    int spike_box(int, RingEntity&) { return 0; }
    template <class F> void for_each_bridge(F f) { for (RingBridge& b : bridges) f(b); }
    int bridge_touch(const RingBridge&, const Hitbox&, const RingEntity&) { return 1; }
    int tile_collision(RingEntity& r, std::uint8_t, std::uint8_t mode, std::uint8_t, int, int yo) {
        ++tiles;
        if (mode==0&&r.y+yo>=floor_y) {
            r.y = floor_y-yo;
            return 1;
        }
        return 0;
    }
};

RingPlayer player(int rings = 0) {
    RingPlayer p;
    p.rings = rings;
    p.lives = 3;
    p.ring_extra_life = 100;
    return p;
}

}  // namespace

int main() {
    RingContext c;
    c.zone_25e = 2;
    c.zone_25f = 8;
    c.ring_frame = 5;
    c.game_mode = 0;

    // Create: a still ring keeps its origin and draws at its place; a big one is flipped and worth 5.
    {
        Engine e;
        RingEntity r;
        r.x = 100 << 16; r.y = 50 << 16;
        create(r, false, c, e);
        assert(r.visible==1&&r.active==4&&r.draw_group==3&&r.state.callback==kStateNormal);
        assert(r.draw.callback==kDrawNormal&&r.origin_x==r.x&&r.update_range_x==0x400000);
        RingEntity big; big.type = 1; big.plane_filter = 3;   // (3 - 1) & 2: the high group
        create(big, false, c, e);
        assert(big.ring_amount==5&&(big.draw_fx&1)&&big.draw_group==9&&big.animation_id==1);
        RingEntity lost; lost.type = 1;
        create(lost, true, c, e);
        assert(lost.active==2&&lost.animation_id==0&&lost.state.callback==0);
        const std::int32_t kinds[4][2] = {{4, 10}, {5, 10}, {6, 9}, {7, 0}};
        const std::uint64_t states[4] = {kStateLinear, kStateCircular, kStateTrack, kStatePath};
        for (int k = 0; k<4; ++k) {
            RingEntity m; m.move_type = kinds[k][0]; m.amplitude_x = -(64 << 10); m.amplitude_y = 32 << 10;
            create(m, false, c, e);
            assert(m.state.callback==states[k]&&m.draw.callback==kDrawOscillating&&m.amplitude_x==-64);
            if (kinds[k][1]) assert(m.update_range_x==(64 << kinds[k][1])+0x400000);
            else assert(m.active==0&&m.update_range_x==0x400000);
        }
    }

    // Collecting: one ring, a sparkle at the ring, the sound to the right then the left, the ring gone.
    {
        Engine e;
        e.players = {player(0)};
        e.touching = {1};
        e.circling = {0};
        RingEntity r; r.x = 10 << 16; r.y = 20 << 16; r.draw_group = 3;
        RingContext cc = c;
        state_normal(r, cc, e);
        assert(e.players[0].rings==1&&e.resets==1&&r.group==0x8000&&e.pans.size()==1&&e.pans[0]>0);
        assert(e.created.size()==1&&e.created[0].x==r.x&&e.created[0].state.callback==kStateSparkle);
        assert(e.created[0].max_frame==7&&e.created[0].draw_group==8&&cc.pan_left==1);
        RingEntity r2 = RingEntity();
        state_normal(r2, cc, e);
        assert(e.pans.size()==2&&e.pans[1]<0&&cc.pan_left==0);
    }
    // The 100th ring gives a life and moves the next to 200; 999 at most.
    {
        Engine e;
        e.players = {player(99), player(998)};
        RingContext cc = c;
        give_rings(&e.players[0], 1, true, cc, e);
        assert(e.players[0].rings==100&&e.players[0].lives==4&&e.players[0].ring_extra_life==200&&e.jingles==1);
        e.players[1].ring_extra_life = 1000;
        give_rings(&e.players[1], 5, false, cc, e);
        assert(e.players[1].rings==999&&e.pans.size()==1);
        cc.game_mode = 2;   // no life in the modes 1 and 2
        e.players[0].rings = 199;
        give_rings(&e.players[0], 1, false, cc, e);
        assert(e.players[0].lives==4&&e.players[0].ring_extra_life==300&&e.jingles==1);
    }
    // The plane filter: a ring on plane 1 ((2 - 1) & 1) is not taken by a player on plane 0; a sidekick's ring
    // goes to player 1; Mania's style scatters four sparkles, a big ring eight.
    {
        Engine e;
        e.players = {player(0), player(0)};
        e.players[1].sidekick = 1;
        e.touching = {1, 1};
        e.circling = {0, 0};
        RingEntity r; r.plane_filter = 2;
        e.players[0].collision_plane = 0;
        e.players[1].collision_plane = 1;
        RingContext cc = c;
        cc.ring_style = 3;
        state_normal(r, cc, e);
        assert(e.players[0].rings==1&&e.created.size()==4&&e.created[3].timer==6&&e.created[0].alpha==0xe0);
        RingEntity big; big.type = 1; big.ring_amount = 5;
        e.created.clear();
        state_normal(big, cc, e);
        assert(e.players[0].rings==6&&e.created.size()==8);
    }
    // A lightning shield (4) within reach draws the ring in; it moves to the player and is lost without it.
    {
        Engine e;
        e.players = {player(0)};
        e.players[0].shield = 4;
        e.players[0].x = 100 << 16;
        e.touching = {0};
        e.circling = {1};
        RingEntity r; r.x = 50 << 16; r.draw_x = 60 << 16; r.draw_y = 7;
        state_set(r.state, kStateNormal);
        state_normal(r, c, e);
        assert(r.state.callback==kStateAttracted&&r.active==2&&r.stored_player==1&&r.draw_x==0&&r.x==(60 << 16));
        RingContext cc = c;
        state_attracted(r, cc, e);
        assert(r.vel_x==0x3000&&r.x==(60 << 16)+0x3000);
        e.players[0].shield = 0;
        state_attracted(r, cc, e);
        assert(r.state.callback==kStateLost&&r.alpha==0x100&&r.ink_effect==2);
    }
    // Moving rings: drawn about their place; the track turns with the timer; a path stops at its target.
    {
        Engine e;
        e.touching = {};
        RingContext cc = c;
        RingEntity lin; lin.x = 1000; lin.y = 2000; lin.amplitude_x = 3; lin.amplitude_y = 4; lin.speed = 1;
        cc.zone_timer = 5;
        state_linear(lin, cc, e);
        assert(lin.draw_x==512*3+1000&&lin.draw_y==512*4+2000&&lin.frame_id==5);
        RingEntity circ; circ.amplitude_x = 2; circ.amplitude_y = 2;
        cc.zone_timer = 0;
        state_circular(circ, cc, e);
        assert(circ.draw_x==2048&&circ.draw_y==0);
        RingEntity track; track.amplitude_x = 1;
        cc.zone_timer = 0;
        state_track(track, cc, e);
        assert(track.draw_x==-(1 << 15));
        track.direction = 1;
        state_track(track, cc, e);
        assert(track.draw_x==(1 << 15));
        RingEntity path; path.vel_x = 0x10000; path.draw_x = 0x5000; e.tx = 0x8000;
        state_path(path, cc, e);
        assert(path.draw_x==0x8000);
    }
    // The sparkle: hidden while its timer runs, then animated to its last frame and gone.
    {
        Engine e;
        RingEntity s; s.timer = 1; s.max_frame = 2;
        state_sparkle(s, e);
        assert(s.visible==0&&s.timer==0);
        state_sparkle(s, e);
        state_sparkle(s, e);
        assert(s.visible==1&&s.frame_id==2&&e.resets==1);
    }
    // Losing rings: 20 make a fast circle of 16 and a slow one of 4, all lost, half the auto scroll added.
    {
        Engine e;
        RingContext cc = c;
        cc.auto_scroll = 0x20000;
        lose_rings(100 << 16, 50 << 16, 20, 1, 4, cc, e);
        assert(e.lost_made==20&&e.created.size()==20);
        for (const RingEntity& r : e.created)
            assert(r.state.callback==kStateLost&&r.collision_plane==1&&r.draw_group==4&&r.anim_speed==0x200&&
                   r.alpha==0x100&&r.ink_effect==2&&r.is_permanent==1&&r.x==(100 << 16));
        // the slow circle first (4 rings centred on 0xc0 - 0x40 = straight up at speed << 9), then the fast one
        assert(e.created[0].vel_x==0x10000&&e.created[3].vel_y==0);
        RingContext comp = cc;
        comp.competition = 1;
        Engine e2;
        lose_rings(0, 0, 40, 0, 0, comp, e2);
        assert(e2.created.size()==40&&e2.created[39].state.callback==kStateLostFX&&e2.created[39].draw_fx==5);
        Engine e3;
        lose_rings(0, 0, 40, 0, 0, cc, e3);
        assert(e3.created.size()==32);
    }
    // Hyper rings: 40 rings make 8 big rings of 5.
    {
        Engine e;
        lose_hyper_rings(0, 0, 40, 0, e);
        assert(e.created.size()==8&&e.created[0].ring_amount==5&&e.created[0].type==1&&
               e.created[7].state.callback==kStateCombi&&e.created[7].angle==7 << 6);
    }
    // A lost ring falls, bounces off the floor at a quarter less speed (at least 1 px up), is collected only after
    // 64 frames, fades from 240 and goes after 256.
    {
        Engine e;
        e.players = {player(0)};
        e.touching = {1};
        e.circling = {0};
        e.floor_y = 100 << 16;
        RingEntity r;
        r.y = 90 << 16;
        r.vel_y = 0x40000;
        r.alpha = 0x100;
        r.anim_speed = 0x200;
        state_set(r.state, kStateLost);
        RingContext cc = c;
        state_lost(r, cc, e);
        assert(r.vel_y==((0x41800 >> 2)-0x41800)&&r.y==(100 << 16)-0x80000&&e.players[0].rings==0);
        r.timer = 63;
        state_lost(r, cc, e);
        assert(e.players[0].rings==1&&e.resets==1);
        RingEntity fade;
        fade.timer = 239;
        fade.alpha = 0x100;
        fade.anim_speed = 0x48;
        e.touching = {0};
        state_lost(fade, cc, e);
        assert(fade.alpha==0xf0&&fade.anim_speed==0x38);
        fade.timer = 255;
        state_lost(fade, cc, e);
        assert(e.resets==2);
    }
    // A bridge holds a falling ring on its sagging top.
    {
        Engine e;
        RingBridge b;
        b.y = 200 << 16; b.start = 0; b.end = 100 << 16; b.center = 50 << 16; b.depth = 0x100000;
        e.bridges = {b};
        RingEntity r;
        r.x = 50 << 16; r.y = 199 << 16; r.vel_y = 0x20000;
        RingContext cc = c;
        bounce(r, 0x80000, 0x80000, cc, e);
        assert(r.y==(200 << 16)-(8 << 16)+0x80000&&r.vel_y==(0x20000 >> 2)-0x20000);
    }
    // A mission's collected ring comes back 20 seconds after it was last on screen.
    {
        Engine e;
        RingContext cc = c;
        cc.screen_x = 0; cc.screen_y = 0; cc.clip_x2 = 424; cc.clip_y2 = 240;
        cc.scene_minutes = 1; cc.scene_seconds = 10;   // 70 s
        RingEntity r;
        r.x = 100 << 16; r.y = 50 << 16; r.reborn_timer = 60;
        state_set(r.state, kStateMissionWait);
        state_mission_wait(r, cc, e);                  // on screen: waits again from now
        assert(r.reborn_timer==70&&r.state.callback==kStateMissionWait);
        cc.screen_x = 109;                             // its right edge (108) just off the screen's left
        cc.scene_seconds = 29;
        state_mission_wait(r, cc, e);
        assert(r.reborn_timer==70&&r.state.callback==kStateMissionWait);
        cc.screen_x = 108;                             // just on it
        state_mission_wait(r, cc, e);
        assert(r.reborn_timer==89);
        cc.screen_x = 1000;
        cc.scene_seconds = 48;                         // 108 s: 19 seconds off screen
        state_mission_wait(r, cc, e);
        assert(r.reborn_timer==89&&r.state.callback==kStateMissionWait);
        cc.scene_seconds = 49;                         // 109 s: 20 seconds, made again
        state_mission_wait(r, cc, e);
        assert(r.state.callback==kStateNormal&&r.active==4&&r.visible==1);
    }
    std::cout << "ring: all checks pass\n";
}
