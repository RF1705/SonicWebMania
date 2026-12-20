#include "player_badnik_break.hpp"
#include <cassert>
#include <iostream>
#include <vector>
using namespace s3k_player_badnik;

namespace {
constexpr int PX = 1<<16;

struct Created { std::uint16_t cls; std::intptr_t data; };

struct Eng {
    std::vector<Entity*> hammers;
    std::uint16_t hammer_class = 0x10, cyclone = 0x55, badnik_slot = 40;
    BreakPlayer leader_player;
    BreakPlayer* lead = &leader_player;
    std::vector<Created> created;
    std::vector<Spawn> spawns = std::vector<Spawn>(8);
    std::vector<std::uint16_t> sfx;
    int lives = 0, hurts = 0, resets = 0, breaks = 0, achievements = 0;
    bool force = false, achievement_api = true;
    std::uint16_t entity_slot(const Entity&) { return badnik_slot; }
    bool next(std::uint16_t cls, Entity*& cur) {
        if (cls!=hammer_class) return false;
        std::size_t i = 0;
        if (cur) {
            while (hammers[i]!=cur) ++i;
            ++i;
        }
        if (i>=hammers.size()) return false;
        cur = hammers[i];
        return true;
    }
    void break_loop() { ++breaks; }
    Entity* get_entity(std::uint16_t) { return nullptr; }
    BreakPlayer* leader() { return lead; }
    std::int32_t rand(std::int32_t, std::int32_t) { return 0x10; }
    Spawn* create_entity(std::uint16_t cls, const void* data, std::int32_t, std::int32_t) {
        std::intptr_t d = data==nullptr ? 0 : data==reinterpret_cast<const void*>(std::uintptr_t(1)) ? 1
                                                                                                     : *static_cast<const std::int32_t*>(data);
        created.push_back({cls, d});
        return &spawns[created.size()-1];
    }
    void play_sfx(std::uint16_t s) { sfx.push_back(s); }
    std::uint16_t find_class() { return cyclone; }
    void reset_entity(Entity&) { ++resets; }
    bool has_achievement() { return achievement_api; }
    void achievement(std::int32_t id) { assert(id==0x84); ++achievements; }
    void give_life(BreakPlayer&) { ++lives; }
    void hurt(BreakPlayer&, bool f) { ++hurts; force = f; }
};

struct World {
    std::int32_t types[2] = {3, 7};
    std::int32_t flag = 0;
    BreakContext bc;
    World() {
        bc.touch.has_hammer_class = true;
        bc.touch.hammer_class = 0x10;
        bc.animal_class = 0x61;
        bc.animal_types = types;
        bc.explosion_class = 0x62;
        bc.sfx_explosion = 0x71;
        bc.sfx_hammer = 0x72;
        bc.score_class = 0x63;
        bc.draw_group = 5;
        bc.flag_352c = &flag;
    }
};

BreakPlayer player(int character, std::uint16_t anim) {
    BreakPlayer p;
    p.character_id = character;
    p.animation = anim;
    p.x = 100*PX;
    p.y = 100*PX;
    p.next_life_score = 50000;
    return p;
}

Entity badnik(int x, int y) {
    Entity b;
    b.body.x = x*PX;
    b.body.y = y*PX;
    b.class_id = 0x99;
    return b;
}
}  // namespace

int main() {
    {   // A rolling Sonic breaks it: animal, explosion, score bonus, bounce, score and statistics.
        World w;
        Eng e;
        e.lead = nullptr;
        w.bc.game_mode = 3;   // the player scores itself
        BreakPlayer p = player(1, 0x14);
        p.vy = 3*PX;
        p.state = STATE_SONIC_1EBA50;
        Entity b = badnik(100, 110);
        assert(check_badnik_break(p, b, 1, w.bc, e));
        assert(e.created.size()==3);
        assert(e.created[0].cls==0x61&&e.created[0].data==8);   // types[0x10>>4] + 1
        assert(e.created[1].cls==0x62&&e.created[1].data==1&&e.spawns[1].draw_group==5);
        assert(e.created[2].cls==0x63&&e.created[2].data==0&&e.spawns[2].draw_group==5&&e.spawns[2].field_70==0);
        assert(e.sfx.size()==1&&e.sfx[0]==0x71);
        assert(p.vy==-3*PX);   // from above: reflected
        assert(p.score==100&&p.combo==1);
        assert(p.stat_390==1&&p.stat_394==1&&p.stat_398==0);
        assert(e.resets==1&&b.field_54==0xff);
        assert(e.hurts==0);
    }
    {   // Chained hits score 100, 200, 500, 1000 ... 10000, then 1000 again; the combo stops at 15.
        World w;
        Eng e;
        w.bc.game_mode = 3;
        BreakPlayer p = player(1, 0x14);
        p.next_life_score = 0x7fffffff;
        const int want[] = {100, 200, 500, 1000, 1000, 1000, 1000, 1000, 1000, 1000, 1000, 1000, 1000, 1000, 1000, 10000, 10000};
        for (int s : want) {
            Entity b = badnik(100, 100);
            const int before = p.score;
            e.created.clear();
            assert(check_badnik_break(p, b, 0, w.bc, e));
            assert(p.score-before==s);
            assert(e.resets==0&&b.field_54==0);   // destroy 0 leaves the badnik
        }
        assert(p.combo==15);
        p.combo = -1;   // out of the table: no score, then counts up again
        Entity b = badnik(100, 100);
        const int before = p.score;
        assert(check_badnik_break(p, b, 0, w.bc, e));
        assert(p.score==before&&p.combo==0);
    }
    {   // The leader scores outside game mode 3; an extra life every 50000; the score caps at 9999999.
        World w;
        Eng e;
        BreakPlayer p = player(1, 0x14);
        e.leader_player.score = 49950;
        e.leader_player.next_life_score = 50000;
        Entity b = badnik(100, 100);
        assert(check_badnik_break(p, b, 1, w.bc, e));
        assert(p.score==0&&p.combo==0&&p.stat_390==0);
        assert(e.leader_player.score==50050&&e.leader_player.next_life_score==100000&&e.lives==1);
        assert(e.leader_player.stat_390==1);
        e.leader_player.score = 9999950;
        e.leader_player.next_life_score = 9999999;
        e.leader_player.combo = 0;
        Entity c = badnik(100, 100);
        assert(check_badnik_break(p, c, 1, w.bc, e));
        assert(e.leader_player.score==9999999&&e.leader_player.next_life_score==10049999&&e.lives==2);
        e.leader_player.sidekick = 1;   // a sidekick leader passes its score on, but counts nothing
        e.lead = &e.leader_player;
        Entity d = badnik(100, 100);
        const int stats = e.leader_player.stat_390;
        assert(check_badnik_break(p, d, 1, w.bc, e));
        assert(e.leader_player.stat_390==stats);
    }
    {   // Not attacking: hurt and pushed away, unless hurt already, invincible or blinking.
        World w;
        Eng e;
        BreakPlayer p = player(1, 0);
        Entity b = badnik(120, 100);
        assert(!check_badnik_break(p, b, 1, w.bc, e));
        assert(e.hurts==1&&!e.force&&p.vx==-2*PX&&e.created.empty());
        b.body.x = 90*PX;
        assert(!check_badnik_break(p, b, 1, w.bc, e));
        assert(e.hurts==2&&p.vx==2*PX);
        p.blink_timer = 5;
        p.vx = 0;
        assert(!check_badnik_break(p, b, 1, w.bc, e));
        assert(e.hurts==2&&p.vx==0);
        p.blink_timer = 0;
        p.state = STATE_HURT;
        assert(!check_badnik_break(p, b, 1, w.bc, e));
        assert(e.hurts==2);
        p.state = 0;
        w.bc.mode_3510 = 4;   // in mode 4 nothing breaks while the setting is 0, and sub-mode 8 forces the hurt
        w.bc.mode_3534 = 8;
        p.animation = 0x14;
        assert(!check_badnik_break(p, b, 1, w.bc, e));
        assert(e.hurts==3&&e.force);
        w.bc.settings_3c = 1;
        assert(check_badnik_break(p, b, 1, w.bc, e));
        assert(w.flag==1);
        w.bc.mode_3534 = 0xb;
        Entity c = badnik(100, 100);
        assert(check_badnik_break(p, c, 1, w.bc, e));
        assert(e.achievements==1);
    }
    {   // Attacking animations per character.
        struct Case { int ch; std::uint16_t anim; bool breaks; };
        const Case cases[] = {{1, 0x46, true}, {1, 0x47, false}, {4, 0x4a, true}, {4, 0x47, true}, {4, 0x46, false},
                              {8, 0x46, true}, {8, 0x47, true}, {8, 0x4a, false}, {1, 0xf, true}, {2, 0xf, true}};
        for (const Case& k : cases) {
            World w;
            Eng e;
            BreakPlayer p = player(k.ch, k.anim);
            Entity b = badnik(100, 100);
            assert(check_badnik_break(p, b, 1, w.bc, e)==k.breaks);
        }
    }
    {   // Tails' tail attack (0x4b..0x4e) only from below the badnik, or from above with gravity flipped.
        World w;
        Eng e;
        BreakPlayer p = player(2, 0x4c);
        Entity above = badnik(100, 90), below = badnik(100, 110), level = badnik(100, 100);
        assert(check_badnik_break(p, above, 0, w.bc, e));
        assert(!check_badnik_break(p, below, 0, w.bc, e));
        assert(!check_badnik_break(p, level, 0, w.bc, e));
        w.bc.floor_mode = 2;
        p.blink_timer = 1;   // no hurt in between
        assert(!check_badnik_break(p, above, 0, w.bc, e));
        assert(check_badnik_break(p, below, 0, w.bc, e));
        assert(!check_badnik_break(p, level, 0, w.bc, e));
        w.bc.floor_mode = 1;
        assert(check_badnik_break(p, level, 0, w.bc, e));
        p.animation = 0x4f;
        assert(!check_badnik_break(p, level, 0, w.bc, e));
    }
    {   // Amy: a hammer that already hit the badnik's slot breaks it without a bounce, with the hammer sound.
        World w;
        Eng e;
        Entity h1, h2;
        h2.hit_count = 2;
        h2.hit_list[0] = 3;
        h2.hit_list[1] = e.badnik_slot;
        e.hammers = {&h1, &h2};
        BreakPlayer p = player(8, 0);
        p.vy = 3*PX;
        Entity b = badnik(100, 110);
        assert(check_badnik_break(p, b, 1, w.bc, e));
        assert(e.breaks==1&&p.vy==3*PX&&e.sfx.back()==0x72);
        h2.hit_count = 1;   // the slot is past the count now: the hammer animation still breaks it, with a bounce
        p.animation = 0x46;
        assert(check_badnik_break(p, b, 1, w.bc, e));
        assert(e.breaks==1&&p.vy==-3*PX&&e.sfx.back()==0x72);
    }
    {   // Bounces: from below the speed is reflected or slowed; with gravity flipped the other way round.
        World w;
        Eng e;
        BreakPlayer p = player(1, 0x14);
        Entity b = badnik(100, 90);   // the player is below
        p.vy = 3*PX;
        assert(check_badnik_break(p, b, 0, w.bc, e));
        assert(p.vy==2*PX);
        p.vy = -3*PX;
        assert(check_badnik_break(p, b, 0, w.bc, e));
        assert(p.vy==-2*PX);
        w.bc.floor_mode = 2;
        Entity c = badnik(100, 110);
        p.vy = -3*PX;   // rising toward a badnik "above" it with gravity flipped: reflected
        assert(check_badnik_break(p, b, 0, w.bc, e));
        assert(p.vy==3*PX);
        p.vy = -3*PX;   // otherwise slowed
        assert(check_badnik_break(p, c, 0, w.bc, e));
        assert(p.vy==-2*PX);
        p.vy = 3*PX;
        assert(check_badnik_break(p, c, 0, w.bc, e));
        assert(p.vy==2*PX);
        p.vy = 3*PX;
        assert(check_badnik_break(p, b, 0, w.bc, e));
        assert(p.vy==3*PX);
    }
    {   // Destroying a Cyclone counts in its own statistic.
        World w;
        Eng e;
        w.bc.game_mode = 3;
        BreakPlayer p = player(4, 0x4a);
        Entity b = badnik(100, 100);
        b.class_id = e.cyclone;
        assert(check_badnik_break(p, b, 1, w.bc, e));
        assert(p.stat_398==1&&p.stat_390==1&&p.stat_394==0);
    }
    std::cout << "player badnik break tests passed\n";
}
