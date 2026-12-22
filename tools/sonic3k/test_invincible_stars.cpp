#include "invincible_stars.hpp"
#include <cassert>
#include <cstring>
#include <iostream>
#include <string>
#include <vector>
using namespace s3k_invincible_stars;
struct Engine {
    std::string calls;
    StarsPlayer p;
    const Hitbox* hb = nullptr;
    std::vector<std::int32_t> drawn;
    std::vector<int> which;
    void reset_self() {calls += 'R';}
    std::uint16_t slot_of(const StarsPlayer&) {calls += 's';return 3;}
    void set_animation(StarsEntity& e, int w, std::uint16_t, std::uint16_t a, bool, std::int32_t f) {
        calls += 'A';assert(a==w);std::int32_t* fr[4] = {&e.frame0, &e.frame1, &e.frame2, &e.frame3};*fr[w] = f;
    }
    void process_animation(StarsEntity& e, int w) {calls += 'p';std::int32_t* fr[4] = {&e.frame0, &e.frame1, &e.frame2, &e.frame3};++*fr[w];}
    const StarsPlayer& player(std::uint16_t s) {assert(s==3);return p;}
    const Hitbox* hitbox(const StarsPlayer&) {return hb;}
    std::int32_t cos512(std::int32_t a) {return (a&0x1ff)==0 ? 512 : 0;}
    std::int32_t sin512(std::int32_t) {return 0;}
    void draw_sprite(StarsEntity&, int w, std::int32_t x, std::int32_t y) {drawn.push_back(x);drawn.push_back(y);which.push_back(w);}
    std::uint16_t load_frames(const char* path) {calls += 'L';return static_cast<std::uint16_t>(std::strlen(path));}
};
int main() {
    StarsContext c;c.frames = 7;
    {   // Create: on the player's slot, its position everywhere, the four animations; without a player gone.
        Engine g;g.p.x = 100;g.p.y = 200;StarsEntity e;
        create(e, &g.p, c, g);
        assert(g.calls=="sAAAA"&&e.player_slot==3&&e.active==2&&e.visible==1&&e.x7==100&&e.y4==200);
        assert(e.lead_angle==0xb4&&e.angle==0&&e.ink==2&&e.alpha==0xff&&e.draw_fx==1);
        Engine h;StarsEntity f;create(f, nullptr, c, h);assert(h.calls=="R");
        StarsContext ed = c;ed.in_editor = true;Engine k;StarsEntity q;create(q, &k.p, ed, k);assert(k.calls.empty());
        StarsContext co = c;co.competition = true;Engine m;StarsEntity r;create(r, &m.p, co, m);assert(r.ink==3);
    }
    StarsEntity e;e.player_slot = 3;e.lead_angle = 0xb4;e.x0 = 1;e.x1 = 2;e.x6 = 7;e.x7 = 8;
    {   // Update: the trail moves on, the newest at the hitbox's centre; the angles turn; the fade.
        Engine g;g.p.x = 0x100000;g.p.y = 0x200000;g.p.invincibility = 100;g.p.draw_group = 5;g.p.visible = 1;
        Hitbox h{-8, -20, 12, 10};g.hb = &h;
        update(e, c, g);
        assert(g.calls=="pppp"&&e.x7==7&&e.x2==2&&e.x1==1&&e.x0==0x100000+0x20000&&e.y0==0x200000-0x50000);
        assert(e.lead_angle==0xb4+0x90&&e.angle==0x10&&e.shift==11&&e.draw_group==5&&e.visible==1&&e.counter12==1);
        g.p.direction = 3;update(e, c, g);   // flipped: the centre mirrored; turning back
        assert(e.x0==0x100000-0x20000&&e.y0==0x200000+0x50000&&e.lead_angle==0xb4&&e.angle==0);
        g.p.field_1e4 = 1;update(e, c, g);assert(e.y0==0x200000-0x50000&&e.angle==0x1f0);
        g.p.direction = 2;update(e, c, g);assert(e.angle==0);   // bit 1 alone turns forwards
        g.hb = nullptr;StarsContext n = c;n.no_hitbox = Hitbox{0, 0, 0, 0};update(e, n, g);assert(e.x0==0x100000);
        g.p.invincibility = 0x1f;e.active = 2;update(e, c, g);assert(e.alpha==0xf8&&e.active==2);
        g.p.invincibility = 0;update(e, c, g);assert(e.alpha==0&&e.active==0);
        g.p.invincibility = 50;g.p.super_state = 2;e.active = 2;update(e, c, g);assert(e.active==0);
        StarsContext rl = c;rl.reload = true;e.frame2 = 9;g.calls.clear();update(e, rl, g);
        assert(g.calls=="AAAApppp"&&e.frame2==10);
    }
    {   // Draw: eight stars, two on each of four trail positions, 16 px out; the size follows the player's.
        Engine g;g.p.draw_fx = 4;g.p.scale_x = 0x80;g.p.scale_y = 0x90;
        StarsEntity d = e;d.draw_fx = 1;d.shift = 11;d.angle = 0;d.lead_angle = 0x100;d.x0 = 0;d.x7 = 0;
        draw(d, g);
        assert(g.which==(std::vector<int>{3, 3, 2, 2, 1, 1, 0, 0}));
        assert(g.drawn[4]==d.x5+(512<<11)&&g.drawn[0]==d.x7&&g.drawn[14]==512<<11&&g.drawn[12]==0);
        assert(d.draw_fx==5&&d.scale_x==0x80&&d.scale_y==0x90);
        g.p.field_1e8 = 1;g.p.draw_fx = 0;draw(d, g);assert(d.draw_fx==5&&d.scale_x==0x100);
        g.p.field_1e8 = 0;draw(d, g);assert(d.draw_fx==1);
    }
    {   // StageLoad: 3K's for S3K; other styles keep the sprites.
        Engine g;assert(stage_load(4, 9, g)==std::strlen("3K_Global/Invincible.bin")&&stage_load(7, 9, g)==9&&g.calls=="L");
    }
    std::cout << "invincible_stars ok\n";
}
