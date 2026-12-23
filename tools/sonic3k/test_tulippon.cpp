// Synthetic checks of tulippon.hpp and player_projectile.hpp: a Bloominator waits 60 frames on screen, shoots a ball
// up to the left and one up to the right, waits again 120 frames, is made again off screen and breaks when touched;
// its balls fly and fall, vanish off screen and hurt a player, or bounce off a protected one.
#include "player_projectile.hpp"
#include "tulippon.hpp"

#include <cassert>
#include <iostream>
#include <vector>

using namespace s3k_tulippon;
namespace pp = s3k_player_projectile;

namespace {

struct Pl {
    int id = 0;
};

struct Engine {
    std::vector<Pl> players;
    std::vector<TulipponEntity> balls;
    int screen = 1, touch = 0, ptouch = 0, breaks = 0, hurts = 0, sfx = 0, resets = 0, last_anim = -1;
    TulipponStatic s;
    TulipponContext c;
    Engine() { balls.reserve(16); }

    void set_animation(TulipponEntity&, std::uint16_t, std::uint16_t anim, bool, std::int32_t) { last_anim = anim; }
    void process_animation(TulipponEntity&) {}
    template <class F> void for_each_player(F f) {
        for (auto& p : players) f(p);
    }
    int badnik_touch(Pl&, TulipponEntity&, const Hitbox&) { return touch; }
    void badnik_break(Pl&, TulipponEntity&, std::int32_t destroy) { breaks += destroy; }
    int player_touch(Pl&, TulipponEntity&, const Hitbox&) { return ptouch; }
    void projectile_hurt(Pl&, TulipponEntity&) { ++hurts; }
    int on_screen(const TulipponEntity&) { return screen; }
    TulipponEntity& create_ball(std::uint16_t, std::int32_t x, std::int32_t y) {
        balls.emplace_back();
        TulipponEntity& b = balls.back();
        b.x = x;
        b.y = y;
        int anim = last_anim;
        create(b, true, s, c, *this);
        last_anim = anim;
        return b;
    }
    void play_sfx(std::uint16_t) { ++sfx; }
    void reset(TulipponEntity&) { ++resets; }
    void draw_sprite(const TulipponEntity&) {}
    void run_state(std::uint64_t) {}
};

void shoots() {
    Engine g;
    g.c.zone_25e = 3;
    TulipponEntity e;
    e.x = 0x1000000;
    e.y = 0x800000;
    create(e, false, g.s, g.c, g);
    assert(e.state.callback==kStateInit&&e.active==4&&e.draw_group==4&&g.last_anim==0);
    e.on_screen = 1;
    update(e, g.s, g.c, g);
    assert(e.state.callback==kStateIdle&&e.active==2&&e.timer==1);
    for (int i = 0; i<59; ++i) update(e, g.s, g.c, g);
    assert(e.state.callback==kStateShoot&&e.timer==0&&g.last_anim==1);
    for (int i = 0; i<15; ++i) update(e, g.s, g.c, g);
    assert(g.balls.size()==1&&g.sfx==1);
    const TulipponEntity& left = g.balls[0];
    assert(left.x==0x1000000-0x10000&&left.y==0x800000-0x160000&&left.vel_x==-0x10000&&left.vel_y==-0x50000);
    assert(left.state.callback==kStateBall&&left.draw_group==3&&g.last_anim==1);
    for (int i = 0; i<30; ++i) update(e, g.s, g.c, g);
    assert(g.balls.size()==2&&g.balls[1].vel_x==0x10000&&g.sfx==2);
    for (int i = 0; i<5; ++i) update(e, g.s, g.c, g);
    assert(e.state.callback==kStateIdle&&e.timer==-0x3c);
    // the next salvo after 120 frames
    for (int i = 0; i<119; ++i) update(e, g.s, g.c, g);
    assert(e.state.callback==kStateIdle);
    update(e, g.s, g.c, g);
    assert(e.state.callback==kStateShoot);
    // off screen it is made again
    g.screen = 0;
    update(e, g.s, g.c, g);
    assert(e.state.callback==kStateInit&&e.active==4&&g.last_anim==0);
    // not counting while not on screen itself
    g.screen = 1;
    e.on_screen = 0;
    for (int i = 0; i<100; ++i) update(e, g.s, g.c, g);
    assert(e.state.callback==kStateIdle&&e.timer==0);
}

void breaks() {
    Engine g;
    g.players.push_back(Pl{});
    TulipponEntity e;
    create(e, false, g.s, g.c, g);
    g.touch = 2;
    update(e, g.s, g.c, g);
    assert(g.breaks==0);
    g.touch = 1;
    update(e, g.s, g.c, g);
    assert(g.breaks==1);
}

void ball_flies() {
    Engine g;
    g.players.push_back(Pl{});
    TulipponEntity b;
    create(b, true, g.s, g.c, g);
    b.vel_x = 0x10000;
    b.vel_y = -0x50000;
    update(b, g.s, g.c, g);
    assert(b.x==0x10000&&b.y==-0x50000&&b.vel_y==-0x50000+0x3800&&g.hurts==0);
    g.ptouch = 1;
    update(b, g.s, g.c, g);
    assert(g.hurts==1);
    g.screen = 0;
    const std::int32_t x = b.x;
    update(b, g.s, g.c, g);
    assert(g.resets==1&&b.x==x);
}

struct HurtEngine {
    std::uint64_t shield_state = 0;
    bool has_shield = true;
    int hurts = 0;
    const std::uint64_t* entity_state(std::uint16_t) { return has_shield ? &shield_state : nullptr; }
    int atan2(int x, int y) { return x>0 ? 0 : y>0 ? 64 : 128; }
    int cos256(int a) { return a==0 ? 256 : a==128 ? -256 : 0; }
    int sin256(int a) { return a==64 ? 256 : 0; }
    void hurt(pp::ProjPlayer&) { ++hurts; }
};

void projectile() {
    pp::ProjContext c;
    HurtEngine g;
    pp::ProjPlayer p;
    p.x = 0x100000;
    p.y = 0x100000;
    pp::Projectile b;
    b.x = 0x80000;
    b.y = 0x100000;
    b.interaction = 1;
    // unprotected: hurt, pushed away to the right
    assert(!pp::projectile_hurt(p, b, c, g));
    assert(g.hurts==1&&p.vel_x==0x20000);
    // blinking: nothing
    p.blink_timer = 10;
    assert(!pp::projectile_hurt(p, b, c, g)&&g.hurts==1);
    p.blink_timer = 0;
    // a fire shield: the ball bounces away from the player, 4 px a frame
    p.shield = 2;
    assert(pp::projectile_hurt(p, b, c, g));
    assert(b.vel_x==-0x80000&&b.vel_y==0&&b.interaction==0&&g.hurts==1);
    p.shield = 1;   // the blue shield does not
    assert(!pp::projectile_hurt(p, b, c, g)&&g.hurts==2);
    // the insta-shield's attack
    g.shield_state = pp::kInstaShield;
    assert(pp::projectile_hurt(p, b, c, g));
    g.shield_state = 0;
    // character 2 in animation 0x4c only blocks shots from above
    p.character = 2;
    p.animation = 0x4c;
    b.y = p.y-0x100000;
    assert(pp::projectile_hurt(p, b, c, g));
    b.y = p.y+0x100000;
    assert(!pp::projectile_hurt(p, b, c, g));
    c.gravity = 2;   // turned gravity: from below
    assert(pp::projectile_hurt(p, b, c, g));
}

}  // namespace

int main() {
    shoots();
    breaks();
    ball_flies();
    projectile();
    std::cout << "tulippon: ok\n";
    return 0;
}
