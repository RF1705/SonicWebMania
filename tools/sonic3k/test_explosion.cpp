#include "explosion.hpp"
#include <cassert>
#include <cstring>
#include <deque>
#include <iostream>
#include <string>
using namespace s3k_explosion;
struct Engine {
    std::string calls;
    std::int32_t steps = 1, frame = 0, rnd = 0, touched = 1;
    std::deque<ExplosionEntity> made;
    ExplosionParent par;
    std::int32_t ax = 0, ay = 0;
    ExplosionPlayer players[2];
    int np = 0, hurts = 0;
    void set_animation(ExplosionEntity& e, std::uint16_t, std::uint16_t a, bool, std::int32_t f) {calls += 'A';e.anim.animation = a;e.anim.frame_id = f;e.anim.frame_count = 4;}
    void process_animation(ExplosionEntity& e) {calls += 'p';e.anim.frame_id += steps;}
    std::int32_t frame_id(ExplosionEntity&) {return frame;}
    void draw_sprite(ExplosionEntity&) {calls += 'd';}
    void reset_self(ExplosionEntity&) {calls += 'R';}
    ExplosionEntity& create(std::uint16_t, std::int64_t data, std::int32_t x, std::int32_t y) {
        calls += 'C';made.emplace_back();made.back().x = x;made.back().y = y;made.back().type = static_cast<std::uint8_t>(data);return made.back();
    }
    std::int32_t rand(std::int32_t, std::int32_t) {return rnd;}
    void stop_sfx(std::uint16_t) {calls += 's';}
    void play_sfx(std::uint16_t s) {calls += s==0x22 ? 'D' : 'P';}
    ExplosionParent* parent(std::uint64_t) {return &par;}
    void anchor(std::uint64_t, std::int32_t& x, std::int32_t& y) {x = ax;y = ay;}
    template <class F> void for_each_player(F f) {for (int i = 0; i<np; ++i) f(players[i]);}
    int touch(ExplosionPlayer&, ExplosionEntity&, const Hitbox&) {return touched;}
    void hurt(ExplosionPlayer&) {++hurts;calls += 'H';}
    std::uint16_t load_frames(const char* p) {calls += 'L';return static_cast<std::uint16_t>(std::strlen(p));}
    std::uint16_t get_sfx(const char* p) {calls += 'S';return std::strcmp(p, "Global/Destroy.wav")==0 ? 0x22 : 0x11;}
    Hitbox hitbox(std::uint16_t) {return Hitbox{-8, -8, 8, 8};}
};
int main() {
    ExplosionContext c;c.class_id = 9;c.draw_group_low = 2;c.draw_group_high = 6;
    {   // StageLoad: 3K sprites, Explosion2 and Destroy; the counter restarts.
        ExplosionStatic s;s.sound_timer = 9;Engine g;stage_load(s, c, g);
        assert(g.calls=="LSS"&&s.frames==std::strlen("3K_Global/Explosions.bin")&&s.sfx_explosion==0x11&&s.sfx_destroy==0x22);
        assert(s.sound_timer==0&&s.hitbox.left==-8&&s.hitbox.bottom==8);
        c.ring_style = 7;ExplosionStatic t;Engine h;stage_load(t, c, h);
        assert(h.calls=="S"&&t.frames==0xffff&&t.sfx_explosion==0xffff);
        c.ring_style = 4;
        static_update(t);assert(t.sound_timer==1);
        assert(t.chain[6][1]==-0x240000&&t.chain[0][0]==-0x40000);
    }
    ExplosionStatic s;s.sfx_explosion = 0x11;s.sfx_destroy = 0x22;
    {   // Create: the data's type and its animation; the placed type 10 waits hidden; the editor marks type 10.
        ExplosionEntity e;Engine g;create(e, 0x103, s, c, g);
        assert(e.type==3&&e.active==2&&e.visible==1&&e.draw_group==2&&g.calls=="A"&&e.anim.animation==3);
        ExplosionEntity f;f.field_80 = 3;Engine h;create(f, 8, s, c, h);
        assert(f.type==8&&f.draw_group==6&&h.calls.empty());
        ExplosionEntity p;p.type = 10;p.ani_id = 5;Engine k;create(p, 0, s, c, k);
        assert(p.active==4&&p.visible==0&&p.anim.animation==5);
        ExplosionContext ed = c;ed.in_editor = true;ExplosionEntity q;Engine m;create(q, 2, s, ed, m);
        assert(q.type==10&&m.calls.empty());
    }
    {   // A plain explosion moves, speeds up, hurts a touching player (pushed away) and is gone at its last frame.
        ExplosionEntity e;e.type = 2;e.vx = 0x10000;e.accel_x = 0x100;e.hurts = 1;e.anim.frame_count = 4;
        Engine g;g.np = 2;g.players[0].x = -5;g.players[1].shield = 3;
        update(e, s, c, g);
        assert(e.x==0x10000&&e.vx==0x10100&&g.hurts==1&&g.players[0].vx==-0x20000&&g.calls=="pH");
        e.anim.frame_id = 2;g.calls.clear();update(e, s, c, g);
        assert(g.calls=="pR");
        ExplosionPlayer p;p.x = 0;p.invincibility = -1;Engine h;assert(!fire_hurt(p, e, h));
        p.invincibility = 0;p.state = kPlayerStateHurt;assert(!fire_hurt(p, e, h));
        p.state = 0;assert(fire_hurt(p, e, h)&&p.vx==-0x20000);
    }
    {   // Type 5: hidden while its delay runs, then rising at frame 0x31.
        ExplosionEntity e;e.type = 5;e.timer = 2;Engine g;
        update(e, s, c, g);assert(e.timer==1&&e.visible==0&&g.calls.empty());
        g.frame = 0x31;update(e, s, c, g);assert(e.visible==1&&e.vy==-0x8000&&g.calls=="p");
    }
    {   // Type 7: on its parent (and the screen), an explosion of the spawn type every interval, gone at the end.
        ExplosionEntity e;e.type = 7;e.spawn_type = 2;e.interval = 2;e.timer = 3;e.parent = 1;e.offset_x = 0x10000;
        e.on_screen = 1;e.range_x = 0x80000;e.draw_group = 4;
        ExplosionStatic t = s;t.sound_timer = 2;Engine g;g.par.class_id = 3;g.par.x = 0x20000;g.rnd = -3;
        ExplosionContext k = c;k.screen_x = 1;
        update(e, t, k, g);
        assert(e.timer==2&&e.x==0x40000&&g.calls=="CsP"&&g.made[0].x==0x10000&&g.made[0].draw_group==5&&t.sound_timer==0);
        update(e, t, k, g);update(e, t, k, g);assert(g.calls=="CsPCR");   // the second sound waits for the counter
        g.par.class_id = 0;g.calls.clear();update(e, t, k, g);assert(g.calls=="R");
    }
    {   // Type 8: seven hurting explosions, one each four frames, at the chain's offsets.
        ExplosionEntity e;e.type = 8;e.timer = 3;e.x = 0x1000000;Engine g;
        update(e, s, c, g);
        assert(g.made.size()==1&&g.made[0].type==2&&g.made[0].hurts==1&&g.made[0].x==0x1000000-0x40000&&e.interval==1);
        e.interval = 6;e.timer = 7;update(e, s, c, g);
        assert(g.made.back().y==-0x240000&&g.calls.back()=='R');
    }
    {   // Type 9: count + 1 explosions at a time while it moves.
        ExplosionEntity e;e.type = 9;e.timer = 5;e.interval = 4;e.count = 2;e.vy = 0x100;Engine g;
        update(e, s, c, g);assert(g.made.size()==3&&e.y==0x100&&e.timer==4);
    }
    {   // Type 10: waits while parameter is set, starts with its sound when the timer runs out.
        ExplosionEntity e;e.type = 10;e.parameter = 1;e.timer = 0;Engine g;update(e, s, c, g);assert(e.timer==0);
        e.parameter = 0;e.sound_id = 1;e.ani_id = 3;update(e, s, c, g);
        assert(e.timer==-1&&e.visible==1&&e.active==2&&g.calls=="ADp");
        g.calls.clear();update(e, s, c, g);assert(g.calls=="p");
    }
    {   // Type 6 (LateUpdate): after its delay, it follows its parent, or a position, by a moving offset.
        ExplosionEntity e;e.type = 6;e.timer = 1;e.parent = 1;e.vx = 2;Engine g;g.par.x = 100;g.par.draw_group = 7;
        late_update(e, s, g);assert(e.timer==0&&g.calls.empty());
        late_update(e, s, g);assert(e.visible==1&&e.offset_x==2&&e.x==102&&e.draw_group==7&&g.calls=="p");
        e.anchor = 1;g.ax = 1000;late_update(e, s, g);assert(e.x==1004);
        e.parent = 0;late_update(e, s, g);assert(e.x==1006);
        ExplosionEntity f;f.type = 5;late_update(f, s, g);assert(f.visible==0);
    }
    {   // Draw: below 7 and type 10.
        Engine g;ExplosionEntity e;
        for (int t : {0, 6, 7, 9, 10, 11}) {e.type = static_cast<std::uint8_t>(t);draw(e, g);}
        assert(g.calls=="ddd");
    }
    std::cout << "explosion ok\n";
}
