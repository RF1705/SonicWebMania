// Synthetic checks of animals.hpp and score_bonus.hpp: a badnik's animal falls, lands, hops away from player 1 and
// keeps hopping; a flyer flaps; placed and intro animals; the fly-around; ground on a Platform and a Bridge; and
// the points rising and gone with S3K's and Mania's rings.
#include "animals.hpp"
#include "score_bonus.hpp"

#include <cassert>
#include <iostream>
#include <vector>

using namespace s3k_animals;

namespace {

struct P1 {
    std::int32_t x = 0, y = 0;
};

struct Engine {
    P1 p1;
    std::int32_t floor_y = 0x7fffffff;       // the tiles: a floor at this height (the animal's bottom)
    std::vector<AnimalPlatform> platforms;
    std::vector<AnimalBridge> bridges;
    std::vector<int> rands;
    std::size_t next_rand = 0;
    int resets = 0, anims = 0, processed = 0, last_anim = -1, carrier_x = 0, carrier_y = 0;
    bool screen = true;
    std::uint8_t drawn_dir = 0xff;
    void set_animation(AnimalEntity& e, std::uint16_t, std::uint16_t anim, bool, std::int32_t frame) {
        ++anims;
        last_anim = anim;
        e.frame_id = frame;
    }
    void set_animation(s3k_score_bonus::ScoreBonusEntity&, std::uint16_t anim, bool, std::int32_t) { last_anim = anim; }
    void process_animation(AnimalEntity&) { ++processed; }
    int rand(int lo, int) { return lo+(next_rand<rands.size() ? rands[next_rand++] : 0); }
    const P1* player1() { return &p1; }
    int player1_draw_group() { return 4; }
    void entity_position(std::uint16_t, int& x, int& y) { x = carrier_x; y = carrier_y; }
    int sin512(int a) { a &= 0x1ff; return a==0x80 ? 512 : a==0x180 ? -512 : 0; }
    int tile(AnimalEntity& e, std::uint8_t, std::uint8_t mode, std::uint8_t, int, int y, bool set_pos) {
        if (mode!=0) return 0;
        if (e.y+y<floor_y) return 0;
        if (set_pos) e.y = floor_y-y;
        return 1;
    }
    template <class F> void for_each_platform(F f) {
        for (auto& p : platforms) if (f(p)) break;
    }
    template <class F> void for_each_bridge(F f) {
        for (auto& b : bridges) if (f(b)) break;
    }
    Hitbox platform_hitbox(const AnimalPlatform&) { return Hitbox{-16, -8, 16, 8}; }
    int platform_box(AnimalPlatform& p, const Hitbox& h, AnimalEntity& e) {
        if (e.x<p.x+(h.left<<16)||e.x>p.x+(h.right<<16)) return 0;
        const std::int32_t top = p.y+(h.top<<16);
        if (e.y+(e.hitbox.bottom<<16)<top) return 0;
        e.y = top-(e.hitbox.bottom<<16);
        return 1;
    }
    bool platform_touch(AnimalPlatform&, AnimalEntity&) { return false; }
    int bridge_touch(const AnimalBridge& b, const Hitbox& h, AnimalEntity& e) {
        const std::int32_t bottom = e.y+(e.hitbox.bottom<<16);
        return bottom>=b.y+(h.top<<16)&&bottom<=b.y+(h.bottom<<16)+0x10000 ? 1 : 0;
    }
    void layer_scroll(std::uint16_t, int, int) {}
    bool on_screen(const AnimalEntity&) { return screen; }
    template <class E> void reset(E&) { ++resets; }
    void draw_sprite(const AnimalEntity&, std::uint8_t dir) { drawn_dir = dir; }
    void run_state(std::uint64_t) {}
    std::uint16_t load_frames(const char*) { return 7; }
    bool has_platforms() { return true; }
    bool has_bridges() { return false; }
    int editables = 0;
    void editable(int, const char*, std::uint8_t, int) { ++editables; }
};

AnimalsStatic make_static(Engine& g) {
    AnimalsStatic s;
    static_init(s);
    stage_load(s, g);
    return s;
}

void check_static() {
    Engine g;
    AnimalsStatic s = make_static(g);
    assert(s.frames()==7);
    assert(s.word(0x10)==1&&s.word(0x14)==0);
    assert(s.height[2]==0xc0000&&s.gravity[0]==0x1800&&s.gravity[1]==0x3800&&s.gravity[8]==0x1800);
    assert(s.hop[6]==-0x18000&&s.run[3]==-0x18000&&s.run[10]==-0x2c000);
    assert(table(s, 0xa8, 11)==-0x20000);
    serialize(s, g);
    assert(g.editables==2);
}

// A flicky (type 1 from data 2) from a badnik: up 4 px a frame, falling by 0x3800, on the floor it turns into a
// hopper away from player 1 (on its left: to the right) and hops 3.5 px up again at each landing.
void check_badnik_animal() {
    Engine g;
    AnimalsStatic s = make_static(g);
    AnimalsContext c;
    c.zone_25e = 3;
    AnimalEntity e;
    e.behaviour = 1;
    e.type = 4;
    e.x = 0x1000000;
    e.y = 0x800000;
    g.floor_y = 0x900000;
    g.p1.x = 0x0f00000;   // left of the animal: it runs right
    const std::int32_t data = 2;
    create(e, &data, s, c, g);
    assert(e.type==1&&e.vel_y==-0x40000&&e.state.callback==kStateFall&&e.active==2&&e.direction==1);
    assert(e.hitbox.left==-4&&e.hitbox.top==-7&&e.hitbox.right==4&&e.hitbox.bottom==7);
    assert(g.last_anim==2&&e.draw_group==3&&(e.draw_fx&1)&&e.update_range_x==0x400000);
    int frames = 0;
    while (e.state.callback==kStateFall) {
        update(e, s, c, g);
        assert(++frames<200);
    }
    assert(e.state.callback==kStateBounce&&g.last_anim==3&&e.draw_group==3);
    assert(e.direction==1&&e.vel_x==-0x28000&&e.vel_y==-0x38000);
    // Hops on.
    const std::int32_t x0 = e.x;
    update(e, s, c, g);
    assert(e.x==x0-0x28000&&e.vel_y==-0x38000+0x3800&&e.frame_id==1);
    for (int i = 0; i<200&&e.vel_y!=-0x38000; ++i) update(e, s, c, g);
    assert(e.vel_y==-0x38000);
    // Behaviour 0 off screen is gone.
    e.behaviour = 0;
    g.screen = false;
    update(e, s, c, g);
    assert(g.resets==1);
}

// The animal's behaviour 1 draws one group below player 1 on landing; on the player's right side it runs left.
void check_direction_and_group() {
    Engine g;
    AnimalsStatic s = make_static(g);
    AnimalsContext c;
    AnimalEntity e;
    e.behaviour = 1;
    e.x = 0x1000000;
    e.y = 0x8f0000;
    g.floor_y = 0x900000;
    g.p1.x = 0x1100000;
    const std::int32_t data = 1;   // type 0: a flyer
    g.rands = {0};
    create(e, &data, s, c, g);
    assert(e.type==0);
    e.vel_y = 0x10000;
    update(e, s, c, g);
    assert(e.state.callback==kStateFly&&e.draw_group==3&&e.direction==0&&e.vel_x==0x30000);
    const int p = g.processed;
    update(e, s, c, g);
    assert(g.processed==p+1);
}

// One type 0 animal in 256 is type 2 (Rand 0x15); the scene's flag makes all of them type 2.
void check_type_two() {
    Engine g;
    AnimalsStatic s = make_static(g);
    AnimalsContext c;
    AnimalEntity e;
    g.rands = {0x15};
    create(e, nullptr, s, c, g);
    assert(e.type==1&&e.state.callback==kStateFall);
    AnimalEntity f;
    f.type = 5;
    c.scene_flags = 1;
    create(f, nullptr, s, c, g);
    assert(f.type==1);
}

// Without data: behaviour 1 hops at once with the scene's tile collisions; 2 is placed (active 4), 3 plays the
// intro, 4 flies around once its timer is out.
void check_placed() {
    Engine g;
    AnimalsStatic s = make_static(g);
    AnimalsContext c;
    c.zone_25e = 2;
    c.zone_25f = 6;
    c.scene_tiles = 9;
    AnimalEntity a;
    a.type = 3;
    a.behaviour = 1;
    create(a, nullptr, s, c, g);
    assert(a.active==4&&a.state.callback==kStateBounce&&a.tile_collisions==9&&a.vel_y==-0x30000&&g.last_anim==7);
    AnimalEntity b;
    b.type = 5;
    b.behaviour = 3;
    create(b, nullptr, s, c, g);
    assert(b.active==2&&b.state.callback==kStateIntroFly&&b.direction==1);
    AnimalEntity d;
    d.type = 2;
    d.behaviour = 2;
    d.timer = 2;
    d.parent = 8;
    d.offset_x = 0x10000;
    d.offset_y = -0x20000;
    g.rands = {1};
    create(d, nullptr, s, c, g);
    assert(d.active==4&&d.state.callback==kStatePlaced);
    g.carrier_x = 0x500000;
    g.carrier_y = 0x600000;
    update(d, s, c, g);
    assert(d.timer==1&&d.x==0x510000&&d.y==0x5e0000);
    update(d, s, c, g);
    update(d, s, c, g);
    assert(d.state.callback==kStateFall&&d.draw_group==6&&d.offset_x==0);
    AnimalEntity f;
    f.type = 0;
    f.behaviour = 4;
    f.x = 0x100000;
    f.y = 0x200000;
    g.rands = {1};
    create(f, nullptr, s, c, g);
    update(f, s, c, g);
    assert(f.state.callback==kStateFlyAround&&f.angle==0xf8&&f.offset_x==0x100000&&f.offset_y==0x200000);
    assert(f.y==0x1f0000&&f.draw_group==6);
    // Towards player 1 on its right, 64 px over it.
    g.p1.x = 0x400000;
    g.p1.y = 0x800000;
    update(f, s, c, g);
    assert(f.vel_x==0xc00&&f.direction==0&&f.offset_y==0x208000&&f.angle==0x100&&f.y==0x208000);
    g.p1.x = 0x10000000;
    for (int i = 0; i<100; ++i) update(f, s, c, g);
    assert(f.vel_x==0x28000);
}

// The intro's hop: 1 px up plus the random part; one time in three right when carried, else left.
void check_intro() {
    Engine g;
    AnimalsStatic s = make_static(g);
    AnimalsContext c;
    AnimalEntity e;
    e.type = 1;
    e.behaviour = 3;
    create(e, nullptr, s, c, g);
    assert(e.state.callback==kStateIntroBounce);
    e.y = 0x800000;
    e.vel_y = 0x8000;
    g.floor_y = 0x880000;
    g.rands = {0x100, 0};
    e.parent = 1;
    update(e, s, c, g);
    assert(e.y==0x800000&&e.vel_y==-0x20000&&e.vel_x==-0x10000&&e.direction==1&&e.frame_id==0);
    e.parent = 0;
    e.vel_y = 0x8000;
    e.y = 0x800000;
    g.rands = {0, 0};
    g.next_rand = 0;
    update(e, s, c, g);
    assert(e.vel_y==-0x10000&&e.vel_x==0x10000&&e.direction==0);
    e.vel_y = 0x8000;
    e.y = 0x800000;
    g.rands = {0, 2};
    g.next_rand = 0;
    update(e, s, c, g);
    assert(e.vel_x==-0x10000&&e.direction==1);
}

// Ground on a Platform (its drawn position; restored afterwards) and on a Bridge's sag.
void check_platform_and_bridge() {
    Engine g;
    AnimalsStatic s = make_static(g);
    AnimalsContext c;
    AnimalPlatform p;
    p.center_x = 0x111;
    p.center_y = 0x222;
    p.draw_x = 0x400000;
    p.draw_y = 0x500000;
    p.collision = 0;
    g.platforms.push_back(p);
    AnimalEntity e;
    e.type = 1;
    e.x = 0x400000;
    e.y = 0x4f0000;
    e.vel_y = 0x10000;
    e.hitbox = Hitbox{-4, -7, 4, 7};
    assert(ground(e, s, c, g));
    assert(e.y==0x500000-0x80000-0x70000);
    assert(g.platforms[0].x==0x111&&g.platforms[0].y==0x222);
    g.platforms[0].state = kPlatformStateA;
    e.y = 0x4f0000;
    assert(!ground(e, s, c, g));
    // A Bridge from 0x300000 to 0x500000 with the centre 0x100000 in, 16 px deep: at its middle the full sag.
    s.head[0x14] = 1;
    AnimalBridge b;
    b.y = 0x600000;
    b.start = 0x300000;
    b.center = 0x100000;
    b.end = 0x500000;
    b.depth = 0x100000;
    g.bridges.push_back(b);
    e.x = 0x400000;
    e.vel_y = 0x10000;
    e.y = 0x600000-0x80000+0x100000-0x70000;
    assert(ground(e, s, c, g));
    assert(e.y==0x600000-0x70000-0x80000+0x100000);
    e.x = 0x300000;   // on its end: not on it
    assert(!ground(e, s, c, g));
    // Floor mode 2 draws upside down.
    c.floor_mode = 2;
    e.direction = 1;
    draw(e, c, g);
    assert(g.drawn_dir==3);
}

void check_score_bonus() {
    using namespace s3k_score_bonus;
    Engine g;
    ScoreBonusContext c;
    c.zone_25e = 5;
    ScoreBonusEntity e;
    create(e, c, g);
    assert(e.active==2&&e.visible==1&&e.draw_group==5&&e.vel_y==-0x30000&&e.timer==0x18&&e.draw_fx==0);
    int frames = 0;
    while (g.resets==0) {
        update(e, c, g);
        ++frames;
    }
    assert(frames==34&&e.y==33*-0x30000+0x1800*528&&e.vel_y==0x1800);
    ScoreBonusEntity m;
    c.ring_style = 3;
    c.mode_3510 = 3;
    create(m, c, g);
    assert(m.direction==1&&(m.draw_fx&1));
    g.resets = 0;
    for (int i = 0; i<0x18; ++i) update(m, c, g);
    assert(g.resets==1&&m.y==-0x20000*0x18);
    ScoreBonusEntity n;
    c.ring_style = 7;
    update(n, c, g);
    assert(n.y==0);
    c.in_editor = 1;
    ScoreBonusEntity o;
    create(o, c, g);
    assert(o.active==0&&o.timer==0);
    assert(sprites(2)!=nullptr&&sprites(6)==nullptr);
}

}  // namespace

int main() {
    check_static();
    check_badnik_animal();
    check_direction_and_group();
    check_type_two();
    check_placed();
    check_intro();
    check_platform_and_bridge();
    check_score_bonus();
    std::cout << "animals: all checks passed\n";
    return 0;
}
