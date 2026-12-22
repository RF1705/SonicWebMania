#include "starpost.hpp"
#include <cassert>
#include <cstring>
#include <iostream>
#include <string>
#include <vector>
using namespace s3k_starpost;
struct Engine {
    StarPostEntity posts[8];
    StarPostPlayer players[4];
    int nplayers = 1;
    bool touching = false;
    std::string calls;
    std::vector<int> anims;
    std::vector<std::string> frames;
    StarPostSave sv;
    void reset_self(StarPostEntity&) {calls += 'R';}
    void set_animation(StarPostEntity& e, int which, std::uint16_t, std::uint16_t anim, bool, std::int32_t) {
        anims.push_back(which*16+anim);(void)e;
    }
    void process_animation(StarPostEntity&, int) {}
    void draw_sprite(StarPostEntity&, int, std::int32_t, std::int32_t) {calls += 'D';}
    std::int32_t sin1024(std::int32_t) {return 0;}
    std::int32_t cos1024(std::int32_t) {return 0x400;}
    std::int32_t sin512(std::int32_t) {return 0;}
    std::int32_t cos512(std::int32_t) {return 0x200;}
    template <class F> void for_each_player(F f) {for (int i = 0; i<nplayers; ++i) f(players[i]);}
    template <class F> void for_each_post(F f) {for (auto& p : posts) f(p);}
    std::uint16_t slot_of(const StarPostPlayer& p) {return static_cast<std::uint16_t>(&p-players);}
    std::uint16_t post_slot(const StarPostEntity& e) {return static_cast<std::uint16_t>(&e-posts+60);}
    StarPostPlayer* player(std::uint16_t slot) {return &players[slot];}
    StarPostEntity& post(std::uint16_t slot) {return posts[slot-60];}
    Hitbox last{};
    int touch(StarPostPlayer*, StarPostEntity&, const Hitbox& h) {last = h;return touching;}
    void play_sfx(std::uint16_t sfx, int, int) {calls += sfx==9 ? 'W' : 'S';}
    void api_b0(int) {calls += 'B';}
    void bonus_stage(std::uint64_t rva) {calls += rva==kBonusGachapon ? 'G' : 'b';}
    void store_for_bonus() {calls += 'F';}
    void stat(int) {}
    StarPostSpz* spz() {return nullptr;}
    StarPostSave& save() {return sv;}
    void save_progress() {calls += 'P';}
    bool save_check() {return false;}
    void store_globals() {}
    void load_progress() {calls += 'L';}
    bool aiz_setup() {return false;}
    void set_scene(const char*, const char*) {}
    void load_scene() {}
    std::uint16_t load_frames(const char* path) {frames.push_back(path);return 4;}
    void debug_add(std::uint16_t) {}
    std::uint16_t get_sfx(const char* path) {return std::strcmp(path, "Global/SpecialWarp.wav")==0 ? 9 : 8;}
};
int main() {
    Engine g;StarPostStatic s;static_init(s);
    assert(s.frames==0xffff&&s.sfx_starpost==0xffff);
    StarPostScene c;c.player_count = 1;c.zone_draw_group = 2;
    {   // StageLoad: S3K's frames and sounds, player 1's bit, no post yet.
        stage_load(s, c, g);
        assert(g.frames.back()=="3K_Global/StarPost.bin"&&s.frames==4&&s.sfx_starpost==8&&s.sfx_warp==9);
        assert(s.interactable==1&&s.hitbox.left==-8&&s.loaded==1&&s.post_ids[0]==0);
    }
    for (int i = 0; i<8; ++i) {
        StarPostEntity& p = g.posts[i];p.id = i+1;p.x = 0x1000000*(i+1);p.y = 0x200000;p.direction = i&1;
        create(p, s, c, g);
        assert(p.active==4&&p.visible==1&&p.draw_group==2&&p.angle==0x100&&p.state.callback==kStateIdle);
        assert(p.ball_y==0x200000-0x180000);
    }
    {   // Competition (mode 3) with vsRemove: the post goes.
        StarPostScene v = c;v.game_mode = 3;StarPostEntity p;p.vs_remove = 1;g.calls.clear();
        create(p, s, v, g);assert(g.calls=="R");
    }
    StarPostEntity& post = g.posts[4];
    {   // Touched (rings under 20, no stars): it spins, the earlier posts are passed, the post and time kept.
        g.touching = true;g.anims.clear();g.calls.clear();
        c.entity_slot = 64;c.minutes = 1;c.seconds = 23;c.ms = 45;
        g.players[0].velocity_x = 0x60000;g.players[0].rings = 10;
        update(post, s, c, g);
        assert(g.last.top==-44&&g.last.bottom==20);
        assert(post.state.callback==kStateSpinning&&post.interactions==1&&post.active==2&&post.ball_speed==-0x40);
        for (int i = 0; i<4; ++i) assert(g.posts[i].interactions==1);
        assert(g.posts[5].interactions==0);
        assert(s.post_ids[0]==64&&s.pos_x[0]==post.x&&s.dirs[0]==post.direction);
        assert(s.stored_minutes==1&&s.stored_seconds==23&&s.stored_ms==45&&g.sv.post_id==5);
        assert(g.calls.find('P')!=std::string::npos&&g.calls.back()=='S'&&post.bonus_stage==0);
        // A second touch does nothing.
        g.calls.clear();update(post, s, c, g);assert(g.calls.empty());
    }
    {   // Spinning: two turns, then idle again.
        g.touching = false;
        int frames = 0;
        while (post.state.callback==kStateSpinning&&frames<200) update(post, s, c, g), ++frames;
        assert(post.state.callback==kStateIdle&&post.angle==0x100&&post.ball_speed==0&&post.active==4&&post.turns==2);
    }
    {   // After a death: the reload puts the player at the post, the time back, the earlier posts passed.
        for (auto& p : g.posts) p.interactions = 0;
        g.players[0] = StarPostPlayer{};
        StarPostScene r = c;r.minutes = r.seconds = r.ms = 0;
        stage_load(s, r, g);
        assert(g.players[0].x==post.x&&g.players[0].y==post.y+0x100000&&g.players[0].direction==post.direction);
        assert(r.minutes==1&&r.seconds==23&&r.ms==45);
        assert(post.interactions==1&&g.posts[0].interactions==1&&g.posts[7].interactions==0);
        assert(g.players[1].x==post.x+(post.direction==0 ? -0x100000 : 0x100000)&&r.leader_x[15]==post.x);
        // ResetStarPosts: none kept.
        reset_star_posts(s, r);assert(s.post_ids[0]==0&&s.stored_minutes==0);
    }
    {   // From the save (a new start): the post with the save's id, the time capped from 10 minutes.
        static_init(s);g.sv.post_id = 3;g.sv.minutes = 12;g.sv.direction = 1;g.sv.lives = 7;g.calls.clear();
        for (auto& p : g.posts) p.interactions = 0;
        StarPostScene n = c;
        stage_load(s, n, g);
        assert(s.post_ids[0]==62&&g.players[0].x==g.posts[2].x&&g.players[0].direction==1&&n.saved_lives==7);
        assert(s.stored_minutes==9&&s.stored_seconds==59&&s.stored_ms==99&&n.time_capped==1&&n.minutes==9);
        assert(g.posts[2].interactions==1&&g.posts[0].interactions==1&&g.posts[3].interactions==0&&g.calls=="L");
    }
    {   // The bonus stars (kind 4, 50 rings): stage (50-20)/15%3+1 = 3, warping after 0x3c frames.
        StarPostScene b = c;b.bonus_kind = 4;
        StarPostEntity& p = g.posts[6];p.interactions = 0;g.touching = true;g.players[0].rings = 50;
        update(p, s, b, g);
        assert(p.bonus_stage==3&&p.star_timer==1); // the stars' first frame in the same update
        g.touching = false;g.calls.clear();
        p.state.callback = kStateIdle;
        for (int i = 1; i<0x3c; ++i) check_bonus_stage_entry(p, s, b, g);
        assert(g.calls.empty()&&p.star_timer==0x3c&&p.star_radius==0x3c&&p.bonus_right==0xf&&p.bonus_top==-0x30);
        g.touching = true;
        check_bonus_stage_entry(p, s, b, g);
        assert(g.calls=="FWBG"&&g.last.left==-0xf&&g.last.bottom==-0x28);
        // The stars gone after 600 frames.
        StarPostEntity q = p;q.star_timer = 0x257;q.bonus_stage = 2;g.touching = false;
        check_bonus_stage_entry(q, s, b, g);assert(q.star_timer==0&&q.bonus_stage==0&&q.active==4);
    }
    {   // Draw: the pole, the ball 40 pixels up its arm, no stars without a bonus stage.
        StarPostEntity d = g.posts[0];d.bonus_stage = 0;g.calls.clear();
        draw(d, g);
        assert(g.calls=="DD"&&d.ball_x==d.x-0x280*0x400&&d.ball_y==d.y-0xe0000);
        d.bonus_stage = 1;g.calls.clear();draw(d, g);assert(g.calls=="DDDDDD");
    }
    std::cout<<"starpost tests passed\n";
}
