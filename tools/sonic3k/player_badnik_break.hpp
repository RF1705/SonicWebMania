#pragma once
// Sonic 3 & Knuckles (Sonic Origins) badnik break, reconstructed from the behaviour of
// SonicOrigins.exe:
//   0x1dd0d0 Player_CheckBadnikBreak(player, badnik, destroy)   (38 callers)
//   0x09d950 whether one of Amy's hammer objects has already hit an entity slot
//   0x1e2fb0 Player_GiveScore(player, score)
// The caller has already found the badnik touched (player_badnik.hpp). An attacking player
// destroys it (animal, explosion, bounce, combo score); otherwise the player is hurt.
//
// Engine requirements (template parameter), besides those of player_badnik.hpp (next,
// break_loop, entity_slot, get_entity):
//   std::int32_t rand(std::int32_t lo, std::int32_t hi);                 // API +0x180
//   Spawn* create_entity(std::uint16_t cls, const void* data, std::int32_t x, std::int32_t y);   // API +0x70
//   void play_sfx(std::uint16_t sfx);                                    // API +0x4d0, loop 0, priority 0xff
//   BreakPlayer* leader();                                               // API +0x38 with slot 0
//   std::uint16_t find_class();                                          // API +0xd8 with the name "Cyclone"
//   void reset_entity(Entity&);                                          // API +0x60 (class 0, no data)
//   bool has_achievement(); void achievement(std::int32_t id);           // API +0x608 (may be null)
//   void give_life(BreakPlayer&);                                        // 0x1e2d90
//   void hurt(BreakPlayer&, bool force_kill);                            // Player_Hurt 0x1e3360
#include <cstdint>
#include "player_badnik.hpp"

namespace s3k_player_badnik {

constexpr std::uint64_t STATE_HURT = 0x1eaa20, STATE_DEATH = 0x1e7ac0, STATE_DROWN = 0x1e7f80,
                        STATE_SONIC_1EBA50 = 0x1eba50;

struct BreakPlayer {
    std::int32_t x = 0, y = 0;          // +0x8, +0xc
    std::int32_t vx = 0, vy = 0;        // +0x18, +0x1c
    std::int32_t score = 0;             // +0xd8
    std::int32_t next_life_score = 0;   // +0xe0
    std::uint64_t state = 0;            // +0xf0 state callback (RVA)
    std::uint16_t animation = 0;        // +0x144
    std::int32_t character_id = 0;      // +0x1a8 (1 Sonic, 2 Tails, 4 Knuckles, 8 Amy)
    std::int32_t invincible_timer = 0;  // +0x1c4
    std::int32_t blink_timer = 0;       // +0x1cc
    std::int32_t sidekick = 0;          // +0x20c
    std::int32_t combo = 0;             // +0x210 (badniks in a row)
    std::int32_t field_368 = 0;         // +0x368 (nonzero: not hurt)
    std::int32_t stat_390 = 0;          // +0x390 badniks destroyed
    std::int32_t stat_394 = 0;          // +0x394 of those in Sonic's state 0x1eba50
    std::int32_t stat_398 = 0;          // +0x398 Cyclone badniks destroyed
    std::int32_t hyper = 0;             // +0x3a4
};

// An entity created by the break (animal, explosion, score bonus).
struct Spawn {
    std::uint8_t draw_group = 0;        // +0x57
    std::int32_t field_70 = 0;          // +0x70 (score bonus: the combo)
};

struct BreakContext {
    Context touch;                      // class list, targets, flicky and hammer classes
    std::uint16_t animal_class = 0;     // Animals static 0x143db5308: class
    const std::int32_t* animal_types = nullptr;   // that static +8 (indexed by rand >> 4)
    std::uint16_t explosion_class = 0;  // *0x143db55d0
    std::uint16_t sfx_explosion = 0;    // that static +0x10
    std::uint16_t sfx_hammer = 0;       // Player static +0x128e
    std::uint16_t score_class = 0;      // *0x143db5a18
    std::uint8_t draw_group = 0;        // Zone static +0x25f
    std::int32_t game_mode = 0;         // scene +0
    std::uint8_t floor_mode = 0;        // scene +0x4c34ac
    std::int32_t mode_3510 = 0;         // scene +0x4c3510 (4: a special mode)
    std::int32_t mode_3534 = 0;         // scene +0x4c3534
    std::int32_t* flag_352c = nullptr;  // scene +0x4c352c
    std::int32_t settings_3c = 0;       // *0x142e70188 +0x3c (mode 4: no breaking while 0)
};

constexpr std::int32_t combo_score(std::int32_t combo) {
    return combo==0 ? 100 : combo==1 ? 200 : combo==2 ? 500 : combo==15 ? 10000 : 1000;
}

// 0x1e2fb0: a sidekick's score goes to the player in slot 0. Capped at 9999999; reaching the next
// extra life score gives a life (0x1e2d90) and moves that score up in steps of 50000 past it.
template <class Engine>
inline void give_score(BreakPlayer* p, std::int32_t score, Engine& engine) {
    if (p->sidekick==1) p = engine.leader();
    p->score = static_cast<std::int32_t>(static_cast<std::uint32_t>(p->score)+static_cast<std::uint32_t>(score));
    if (p->score>9999999) p->score = 9999999;
    if (p->score>=p->next_life_score) {
        engine.give_life(*p);
        if (p->next_life_score<=p->score) {
            std::int32_t n = p->next_life_score;
            do n += 50000; while (n<=p->score);
            p->next_life_score = n;
        }
    }
}

// 0x09d950: whether a hammer object's hit list holds the slot (ends the iteration then).
template <class Engine>
inline bool hammer_has_hit(std::uint16_t slot, const Context& c, Engine& engine) {
    Entity* h = nullptr;
    const std::uint16_t cls = c.has_hammer_class ? c.hammer_class : 0;
    while (engine.next(cls, h)) {
        for (std::int32_t i = 0; i<h->hit_count; ++i) {
            if (h->hit_list[i]==slot) {
                engine.break_loop();
                return true;
            }
        }
    }
    return false;
}

// 0x1dd0d0. Returns 1 when the badnik was broken (destroyed when `destroy` is 1), 0 when not
// (the player is hurt unless already hurt, dead, drowning, invincible or blinking).
template <class Engine>
inline bool check_badnik_break(BreakPlayer& p, Entity& b, std::int32_t destroy, BreakContext& bc, Engine& engine) {
    const Context& c = bc.touch;
    bool attacking = p.animation==0x14||p.invincible_timer!=0||p.animation==0xf;
    bool flash = false, hammer = false, sonic_state = false;
    if (p.hyper) {
        for (std::int32_t i = 0; i<c.class_count; ++i) {
            const BadnikClass& k = c.classes[i];
            if (k.class_id!=b.class_id) continue;
            if (p.hyper==2) {
                if (k.by_hyper2) flash = true;
            } else if (p.hyper==3) {
                if (k.by_hyper3) flash = true;
            }
            engine.entity_slot(b);   // unused
            if (!k.trackable) continue;
            Entity* f = nullptr;
            const std::uint16_t fcls = c.has_flicky_class ? c.flicky_class : 0;
            while (engine.next(fcls, f)) {
                if (f->state_60!=STATE_FLICKY_ATTACK||f->flicky_timer!=0||f->flicky_target==-1) continue;
                Target& g = c.targets[f->flicky_target];
                if (!g.active) continue;
                const Entity* tracked = engine.get_entity(static_cast<std::uint16_t>(g.slot));
                if (tracked->class_id==g.class_id) {
                    if (!oc::check_touch(&f->body, c.flicky_hitbox, &b.body, &g.hitbox)) continue;
                    flash = true;
                    detail::clear(c.targets[f->flicky_target]);
                    f->flicky_c8 = 0;
                } else {
                    detail::clear(c.targets[f->flicky_target]);
                }
                f->flicky_timer = 0x78;
                f->flicky_target = -1;
            }
        }
    }
    if (p.character_id==8) {
        flash = hammer_has_hit(engine.entity_slot(b), c, engine);   // replaces a super flash
        hammer = flash||p.animation==0x46||p.animation==0x47;
    }
    if (flash) {
        attacking = true;
    } else {
        switch (p.character_id) {
        case 1:
            attacking = attacking||p.animation==0x46;
            sonic_state = p.state==STATE_SONIC_1EBA50;
            break;
        case 2:
            if (!attacking) {
                attacking = p.animation>=0x4b&&p.animation<=0x4e;
                if (bc.floor_mode==0) {
                    if (p.y<=b.body.y) attacking = false;   // only from below
                } else if (bc.floor_mode==2) {
                    if (p.y>=b.body.y) attacking = false;
                }
            }
            break;
        case 4: attacking = attacking||p.animation==0x4a||p.animation==0x47; break;
        case 8: attacking = attacking||p.animation==0x47||p.animation==0x46; break;
        default: break;
        }
    }
    const bool blocked = bc.mode_3510==4&&bc.settings_3c==0;
    if (blocked||!attacking) {
        if (p.state==STATE_HURT||p.state==STATE_DEATH||p.state==STATE_DROWN||p.invincible_timer||p.blink_timer||
            p.field_368)
            return false;
        p.vx = p.x<=b.body.x ? -0x20000 : 0x20000;
        engine.hurt(p, bc.mode_3510==4&&bc.mode_3534==8);
        return false;
    }
    const std::int32_t r = engine.rand(0, 0x20);
    std::int32_t animal = bc.animal_types[r>>4]+1;
    engine.create_entity(bc.animal_class, &animal, b.body.x, b.body.y);
    engine.create_entity(bc.explosion_class, reinterpret_cast<const void*>(std::uintptr_t(1)), b.body.x, b.body.y)
        ->draw_group = bc.draw_group;
    engine.play_sfx(hammer ? bc.sfx_hammer : bc.sfx_explosion);
    if (!flash) {   // bounce off the badnik
        const std::uint32_t vy = static_cast<std::uint32_t>(p.vy);
        if (bc.floor_mode==0) {
            if (p.vy>0)
                p.vy = static_cast<std::int32_t>(p.y<b.body.y ? 0u-vy : vy-0x10000u);
            else if (p.y>b.body.y)
                p.vy = static_cast<std::int32_t>(vy+0x10000u);
        } else if (bc.floor_mode==2) {
            if (p.vy<0)
                p.vy = static_cast<std::int32_t>(p.y<=b.body.y ? vy+0x10000u : 0u-vy);
            else if (p.y<b.body.y)
                p.vy = static_cast<std::int32_t>(vy-0x10000u);
        }
    }
    BreakPlayer* scorer = bc.game_mode==3 ? &p : engine.leader();
    Spawn* bonus = engine.create_entity(bc.score_class, nullptr, b.body.x, b.body.y);
    bonus->draw_group = bc.draw_group;
    bonus->field_70 = scorer->combo;
    if (static_cast<std::uint32_t>(scorer->combo)<=15) give_score(scorer, combo_score(scorer->combo), engine);
    if (scorer->combo<15) ++scorer->combo;
    if (destroy==1) {
        if (scorer->sidekick==0) {
            if (b.class_id==engine.find_class()) ++scorer->stat_398;
            if (sonic_state) ++scorer->stat_394;
            ++scorer->stat_390;
        }
        engine.reset_entity(b);
        b.field_54 = 0xff;
    }
    if (bc.mode_3510==4) {
        if (engine.has_achievement()&&bc.mode_3534==0xb) engine.achievement(0x84);
        if (bc.mode_3534==8) *bc.flag_352c = 1;
    }
    return true;
}

}  // namespace s3k_player_badnik
