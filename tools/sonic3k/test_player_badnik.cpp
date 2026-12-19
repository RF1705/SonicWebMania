#include "player_badnik.hpp"
#include <cassert>
#include <iostream>
#include <vector>
using namespace s3k_player_badnik;

namespace {
constexpr int PX = 1<<16;

struct Eng {
    bool screen = true;
    std::vector<Entity*> hammers, flickies;
    std::uint16_t hammer_class = 0x10, flicky_class = 0x20;
    Hitbox player0{-9, -19, 9, 19}, player2{-30, -30, 30, 30}, hammer_box{-8, -8, 8, 8};
    Entity shield, tracked;
    std::uint16_t shield_slot = 2, badnik_slot = 40;
    int breaks = 0;
    bool on_screen(const Entity&) { return screen; }
    bool next(std::uint16_t cls, Entity*& cur) {
        std::vector<Entity*>& v = cls==hammer_class ? hammers : flickies;
        std::size_t i = 0;
        if (cur) {
            while (v[i]!=cur) ++i;
            ++i;
        }
        if (i>=v.size()) return false;
        cur = v[i];
        return true;
    }
    void break_loop() { ++breaks; }
    Hitbox* get_hitbox(const Entity& e, std::uint8_t id) {
        if (!hammers.empty()&&&e==hammers[0]) return &hammer_box;
        return id==2 ? &player2 : &player0;
    }
    std::uint16_t entity_slot(const Entity&) { return badnik_slot; }
    Entity* get_entity(std::uint16_t slot) { return slot==shield_slot ? &shield : &tracked; }
};

Entity at(int x, int y) {
    Entity e;
    e.body.x = x*PX;
    e.body.y = y*PX;
    return e;
}

struct World {
    Hitbox fallback{-8, -8, 8, 8}, flicky_box{-4, -4, 4, 4};
    BadnikClass classes[1];
    Target targets[128];
    Context c;
    World() {
        c.player_count = 2;
        c.shield_class = 0x30;
        c.insta_hitbox = {-24, -24, 24, 24};
        c.default_hitbox = &fallback;
        c.has_hammer_class = c.has_flicky_class = true;
        c.hammer_class = 0x10;
        c.flicky_class = 0x20;
        c.flicky_hitbox = &flicky_box;
        classes[0].class_id = 0x99;
        c.class_count = 1;
        c.classes = classes;
        c.targets = targets;
    }
};
}  // namespace

int main() {
    const Hitbox badnik_box{-8, -8, 8, 8};
    {   // The usual hitbox; a ghost touches nothing.
        World w;
        Eng e;
        Player p;
        p.e = at(100, 100);
        Entity b = at(116, 100);   // 9 + 8 > 16
        assert(check_badnik_touch(p, b, &badnik_box, w.c, e));
        b.body.x = 117*PX;
        assert(!check_badnik_touch(p, b, &badnik_box, w.c, e));
        p.is_ghost = 1;
        b.body.x = 100*PX;
        assert(!check_badnik_touch(p, b, &badnik_box, w.c, e));
    }
    {   // The insta-shield widens the reach (halved with +0x1e8).
        World w;
        Eng e;
        e.shield.class_id = 0x30;
        e.shield.state_68 = STATE_INSTA_SHIELD;
        Player p;
        p.e = at(100, 100);
        Entity b = at(130, 100);   // 24 + 8 > 30
        assert(check_badnik_touch(p, b, &badnik_box, w.c, e));
        p.halve_insta = 1;         // 12 + 8 < 30
        assert(!check_badnik_touch(p, b, &badnik_box, w.c, e));
    }
    {   // Amy: her hammer objects count first and remember the slot once; hammer animations use hitbox 2.
        World w;
        Eng e;
        Entity hammer = at(200, 100);
        e.hammers.push_back(&hammer);
        Player p;
        p.e = at(100, 100);
        p.character_id = 8;
        Entity b = at(210, 100);
        assert(check_badnik_touch(p, b, &badnik_box, w.c, e));
        assert(check_badnik_touch(p, b, &badnik_box, w.c, e));
        assert(hammer.hit_count==1 && hammer.hit_list[0]==40 && e.breaks==2);
        e.hammers.clear();
        Entity far = at(135, 100);
        assert(!check_badnik_touch(p, far, &badnik_box, w.c, e));
        p.animation = 0x46;   // 30 + 8 > 35
        assert(check_badnik_touch(p, far, &badnik_box, w.c, e));
    }
    {   // Super forms: listed classes are touched at once for the form they allow.
        World w;
        w.classes[0].by_hyper2 = 1;
        Eng e;
        Player p;
        p.e = at(0, 0);
        p.hyper = 2;
        Entity b = at(1000, 1000);
        b.class_id = 0x99;
        assert(check_badnik_touch(p, b, &badnik_box, w.c, e));
        p.hyper = 3;
        assert(!check_badnik_touch(p, b, &badnik_box, w.c, e));
        e.screen = false;
        p.hyper = 2;
        assert(!check_badnik_touch(p, b, &badnik_box, w.c, e));
    }
    {   // Trackable classes become super flicky targets; an attacking flicky on a live target counts.
        World w;
        w.classes[0].trackable = 1;
        Eng e;
        Player p;
        p.e = at(0, 0);
        p.hyper = 1;
        Entity b = at(500, 500);
        b.class_id = 0x99;
        assert(!check_badnik_touch(p, b, &badnik_box, w.c, e));
        assert(w.targets[0].slot==40 && w.targets[0].active==0 && w.targets[0].x==500*PX && w.targets[0].field_1c==8);
        w.targets[0].active = 1;
        e.tracked.class_id = 0x99;
        Entity flicky = at(505, 500);
        flicky.state_60 = STATE_FLICKY_ATTACK;
        flicky.flicky_target = 0;
        e.flickies.push_back(&flicky);
        assert(check_badnik_touch(p, b, &badnik_box, w.c, e));
        e.tracked.class_id = 0x55;   // the target is gone: the flicky lets it go
        assert(!check_badnik_touch(p, b, &badnik_box, w.c, e));
        assert(flicky.flicky_target==-1 && flicky.flicky_timer==0x78 && w.targets[0].slot==-1);
    }
    std::cout << "player_badnik ok\n";
}
