#pragma once
// Sonic 3 & Knuckles (Origins) Explosion object, reconstructed from the behaviour of SonicOrigins.exe (registered as
// "Explosion": entity size 0xd0, static size 0x50 at 0x143db55d0).
//
//   0x1cb970  Create (data: the type, its low byte)
//   0x1cbf90  Update: by the type (5..10 through a table, the rest the plain explosion)
//   0x1cbb90  LateUpdate: type 6, the explosion that follows its parent or a position
//   0x1cb620  Draw: types below 7 and 10
//   0x1cbf80  StaticUpdate: the static's frame counter +0x14 counts up
//   0x1cbe30  StageLoad: the sprites and sounds by the ring style, the hurting hitbox (animation 2, hitbox 0)
//   0x1cbd40  Serialize: type, drawGroup, timer, parameter, aniID, soundID
//   0x1cb670  the static's initialiser: the chain's seven offsets at +0x18
//   0x1dd960  the fiery hurt (a player touching a hurting explosion; the fire shield protects)
//
// The static (0x50 bytes): +4 the sprites, +6 the hurting hitbox, +0xe the explosion sound, +0x10 Global/Destroy.wav,
// +0x14 the frames since the last explosion sound, +0x18 the chain's seven offsets (16.16 pairs).
//
// Types: 0..4 and 11 on: a plain explosion (animation = type below 7) that moves, speeds up by +0xc0/+0xc4 and is
// gone at its last frame, hurting players when +0xac is set; 5: delayed by +0xaa (hidden meanwhile), rising at the
// frame with id 0x31; 6: the following one (LateUpdate); 7: a spawner on its parent (+0x88, offset +0x98/+0x9c, the
// screen with +0xc8) making an explosion of type +0x85 every +0xa8 frames at a random offset (+0x92/+0x96 px) for
// +0xaa frames; 8: the chain of seven hurting explosions, one each four frames; 9: a moving spawner making +0x28 + 1
// spawners at a time; 10: placed in the scene, starting (animation aniID, sound soundID) when its timer runs out,
// unless parameter is set.
#include <cstdint>

#include "player_climb.hpp"

namespace s3k_explosion {

using s3k_player::Hitbox;

struct ExplosionAnimator {
    std::int32_t frame_id = 0;         // +0x68 (the animator at +0x60)
    std::uint16_t animation = 0;       // +0x6c
    std::uint16_t frame_count = 0;     // +0x76
};

struct ExplosionEntity {
    std::int32_t x = 0, y = 0;         // +0x8, +0xc
    std::int32_t vx = 0, vy = 0;       // +0x18, +0x1c
    std::int32_t count = 0;            // +0x28: type 9's spawners at a time, less one
    std::uint8_t active = 0;           // +0x54
    std::uint8_t draw_group = 0;       // +0x57
    std::uint8_t visible = 0;          // +0x5d
    ExplosionAnimator anim;            // the animator at +0x60
    std::int32_t field_80 = 0;         // +0x80: with bit 1 of its value less one, the high draw group
    std::uint8_t type = 0;             // +0x84
    std::uint8_t spawn_type = 0;       // +0x85: the type a spawner makes
    std::uint64_t parent = 0;          // +0x88: the entity it follows
    std::int32_t range_x = 0;          // +0x90: a spawner's random offset (its pixel part)
    std::int32_t range_y = 0;          // +0x94
    std::int32_t offset_x = 0;         // +0x98: the offset from the parent
    std::int32_t offset_y = 0;         // +0x9c
    std::uint64_t anchor = 0;          // +0xa0: a position (two 16.16 values) it follows
    std::int16_t interval = 0;         // +0xa8: the spawners' interval; the chain's index
    std::int16_t timer = 0;            // +0xaa
    std::int32_t hurts = 0;            // +0xac
    std::int32_t silent = 0;           // +0xb0: no explosion sound from a spawner
    std::int32_t parameter = 0;        // +0xb4: type 10 waits while it is set
    std::uint16_t ani_id = 0;          // +0xb8: type 10's animation
    std::int32_t sound_id = 0;         // +0xbc: type 10's sound (1 Destroy, 2 the explosion)
    std::int32_t accel_x = 0;          // +0xc0
    std::int32_t accel_y = 0;          // +0xc4
    std::uint8_t on_screen = 0;        // +0xc8: 1, a spawner's position is relative to the screen
};

/** The entity a spawner or a following explosion is on. */
struct ExplosionParent {
    std::int32_t x = 0, y = 0;         // +0x8, +0xc
    std::uint16_t class_id = 0;        // +0x3e
    std::uint8_t draw_group = 0;       // +0x57
};

/** What the fiery hurt reads and writes of a player. */
struct ExplosionPlayer {
    std::int32_t x = 0;                // +0x8
    std::int32_t vx = 0;               // +0x18
    std::int8_t shield = 0;            // +0xe8 (3: fire)
    std::uint64_t state = 0;           // +0xf0 (the state callback)
    std::int32_t invincibility = 0;    // +0x1c4
    std::int32_t blink = 0;            // +0x1cc
};

struct ExplosionStatic {
    std::uint16_t frames = 0xffff;     // +0x4
    Hitbox hitbox{};                   // +0x6
    std::uint16_t sfx_explosion = 0xffff;   // +0xe
    std::uint16_t sfx_destroy = 0xffff;     // +0x10
    std::int32_t sound_timer = 0;      // +0x14
    std::int32_t chain[7][2] = {{-0x40000, -0x40000}, {0x40000, -0x40000}, {-0x40000, -0x140000}, {0x40000, -0x140000},
                                {-0x80000, -0x1c0000}, {0x80000, -0x1c0000}, {0, -0x240000}};   // +0x18
};

struct ExplosionContext {
    bool in_editor = false;            // SceneInfo +0x2c
    std::uint16_t class_id = 0;        // Explosion static +0
    std::uint8_t draw_group_low = 0;   // Zone static +0x25e
    std::uint8_t draw_group_high = 0;  // Zone static +0x25f
    std::int32_t screen_x = 0, screen_y = 0;   // the first screen's position (pixels)
    std::int32_t ring_style = 4;       // scene +0x4c3404
};

constexpr std::uint64_t kPlayerStateDeath = 0x1e7ac0, kPlayerStateDrown = 0x1e7f80, kPlayerStateHurt = 0x1eaa20;

namespace detail {
inline std::int32_t add(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)+static_cast<std::uint32_t>(b));
}
// Adds @p d to the pixel (upper) half of @p v.
inline std::int32_t add_px(std::int32_t v, std::int32_t d) {
    const std::uint32_t u = static_cast<std::uint32_t>(v);
    return static_cast<std::int32_t>((u&0xffffu)|(static_cast<std::uint32_t>(static_cast<std::uint16_t>((u>>16)+d))<<16));
}
inline std::int16_t px(std::int32_t v) { return static_cast<std::int16_t>(static_cast<std::uint32_t>(v)>>16); }
inline bool last_frame(const ExplosionAnimator& a) { return a.frame_id==static_cast<std::int32_t>(a.frame_count)-1; }
}  // namespace detail

/** 0x1cb670: the static's initial values (ExplosionStatic's defaults). */
inline void static_load(ExplosionStatic& s) { s = ExplosionStatic(); }

/** 0x1cb970: Create. Engine: set_animation(e, frames, animation, force, frame). */
template <class Engine>
inline void create(ExplosionEntity& e, std::uint64_t data, const ExplosionStatic& s, const ExplosionContext& c, Engine& engine) {
    if (c.in_editor) {
        e.type = 10;
        return;
    }
    if (e.type==10) {
        engine.set_animation(e, s.frames, e.ani_id, true, 0);
        e.active = 4;
        e.visible = 0;
        return;
    }
    e.active = 2;
    e.visible = 1;
    e.draw_group = (e.field_80>0&&((e.field_80-1)&2)!=0) ? c.draw_group_high : c.draw_group_low;
    e.parent = 0;
    e.type = static_cast<std::uint8_t>(data);
    e.silent = 0;
    if (e.type<7) engine.set_animation(e, s.frames, e.type, true, 0);
}

/** The explosion sound of the spawners (types 7 to 9): at most once every two frames. */
template <class Engine>
inline void spawn_sound(const ExplosionEntity& e, ExplosionStatic& s, Engine& engine) {
    if (e.silent!=0||e.spawn_type!=2||s.sound_timer<2) return;
    engine.stop_sfx(s.sfx_explosion);
    engine.play_sfx(s.sfx_explosion);
    s.sound_timer = 0;
}

/** An explosion of the spawn type at a random offset. Engine: create(class, data, x, y) gives the new entity,
 * rand(min, max) is RandSeeded with the Zone's seed (API +0x188, Zone static +0x890). */
template <class Engine>
inline void spawn_random(ExplosionEntity& e, ExplosionStatic& s, const ExplosionContext& c, Engine& engine) {
    ExplosionEntity& n = engine.create(c.class_id, e.spawn_type, e.x, e.y);
    const std::int32_t rx = detail::px(e.range_x);
    n.x = detail::add_px(n.x, engine.rand(-rx, rx));
    const std::int32_t ry = detail::px(e.range_y);
    n.y = detail::add_px(n.y, engine.rand(-ry, ry));
    n.draw_group = static_cast<std::uint8_t>(e.draw_group+1);
    n.type = e.spawn_type;
    spawn_sound(e, s, engine);
}

/** 0x1dd960: the fiery hurt. Not with the fire shield, hurt, dead or drowning, invincible or blinking. */
template <class Engine>
inline bool fire_hurt(ExplosionPlayer& p, const ExplosionEntity& e, Engine& engine) {
    if (p.shield==3||p.state==kPlayerStateHurt||p.state==kPlayerStateDeath||p.state==kPlayerStateDrown) return false;
    if (p.invincibility!=0||p.blink!=0) return false;
    p.vx = p.x<=e.x ? -0x20000 : 0x20000;
    engine.hurt(p);
    return true;
}

/** A hurting explosion's players: each the active iterator gives (Player class) that touches it (0x1dff50 with the
 * static's hitbox) gets the fiery hurt. Engine: for_each_player(f), touch(p, e, hitbox), hurt(p) (0x1e3360, 0). */
template <class Engine>
inline void hurt_players(ExplosionEntity& e, const ExplosionStatic& s, Engine& engine) {
    if (e.hurts==0) return;
    engine.for_each_player([&](ExplosionPlayer& p) {
        if (engine.touch(p, e, s.hitbox)==1) fire_hurt(p, e, engine);
    });
}

/** 0x1cbf90: Update. Engine besides the above: process_animation(e), frame_id(e) (API +0x3c8, +0x3b8 on +0x60),
 * parent(address) (the entity at +0x88), anchor(address, x, y) (the position at +0xa0), reset_self(e) (ResetEntity,
 * 0, null: gone; the update ends), stop_sfx(sfx), play_sfx(sfx). */
template <class Engine>
inline void update(ExplosionEntity& e, ExplosionStatic& s, const ExplosionContext& c, Engine& engine) {
    using detail::add;
    switch (e.type) {
    case 5:
        if (e.timer>0) {
            --e.timer;
            e.visible = 0;
            if (e.timer!=0) return;
            e.visible = 1;
        }
        e.x = add(e.x, e.vx);
        e.y = add(e.y, e.vy);
        engine.process_animation(e);
        if (engine.frame_id(e)==0x31) {
            e.vy = add(e.vy, -0x8000);
            return;
        }
        break;
    case 6:
        return;
    case 7:
        --e.timer;
        if (e.parent!=0) {
            ExplosionParent* p = engine.parent(e.parent);
            if (p->class_id==0) {
                engine.reset_self(e);
                return;
            }
            e.x = add(e.offset_x, p->x);
            e.y = add(e.offset_y, p->y);
            if (e.on_screen==1) {
                e.x = add(static_cast<std::int32_t>(static_cast<std::uint32_t>(c.screen_x)<<16), e.x);
                e.y = add(e.y, static_cast<std::int32_t>(static_cast<std::uint32_t>(c.screen_y)<<16));
            }
        }
        if (e.timer%e.interval==0) spawn_random(e, s, c, engine);
        if (e.timer>0) return;
        engine.reset_self(e);
        return;
    case 8:
        ++e.timer;
        if (e.timer%4==0) {
            ExplosionEntity& n = engine.create(c.class_id, 2, e.x, e.y);
            n.x = add(n.x, s.chain[e.interval][0]);
            n.y = add(n.y, s.chain[e.interval][1]);
            n.hurts = 1;
            n.draw_group = static_cast<std::uint8_t>(e.draw_group+1);
            ++e.interval;
            spawn_sound(e, s, engine);
        }
        if (e.interval<7) return;
        engine.reset_self(e);
        return;
    case 9:
        --e.timer;
        e.x = add(e.x, e.vx);
        e.y = add(e.y, e.vy);
        if (e.timer%e.interval==0)
            for (std::int32_t i = 0; i<e.count+1; ++i) spawn_random(e, s, c, engine);
        if (e.timer>0) return;
        engine.reset_self(e);
        return;
    case 10:
        if (e.parameter!=0) return;
        if (e.timer>=0) {
            if (--e.timer>=0) return;
            engine.set_animation(e, s.frames, e.ani_id, true, 0);
            e.visible = 1;
            e.active = 2;
            if (e.sound_id==1) engine.play_sfx(s.sfx_destroy);
            else if (e.sound_id==2) engine.play_sfx(s.sfx_explosion);
        }
        engine.process_animation(e);
        e.x = add(e.x, e.vx);
        e.y = add(e.y, e.vy);
        break;
    default:
        engine.process_animation(e);
        e.x = add(e.x, e.vx);
        e.y = add(e.y, e.vy);
        e.vx = add(e.vx, e.accel_x);
        e.vy = add(e.vy, e.accel_y);
        if (detail::last_frame(e.anim)) {
            engine.reset_self(e);
            return;
        }
        hurt_players(e, s, engine);
        return;
    }
    if (detail::last_frame(e.anim)) engine.reset_self(e);
}

/** 0x1cbb90: LateUpdate, type 6: after its delay (+0xaa, counting down) it follows its parent or position (the
 * offset moving by its velocity) or moves, animates, is gone at its last frame and hurts players. */
template <class Engine>
inline void late_update(ExplosionEntity& e, const ExplosionStatic& s, Engine& engine) {
    using detail::add;
    if (e.type!=6) return;
    if (e.timer>0) {
        --e.timer;
        return;
    }
    e.visible = 1;
    if (e.parent!=0) {
        e.offset_x = add(e.offset_x, e.vx);
        e.offset_y = add(e.offset_y, e.vy);
        ExplosionParent* p = engine.parent(e.parent);
        std::int32_t bx = p->x, by = p->y;
        if (e.anchor!=0) engine.anchor(e.anchor, bx, by);
        e.y = add(by, e.offset_y);
        e.x = add(bx, e.offset_x);
        e.draw_group = engine.parent(e.parent)->draw_group;
    } else if (e.anchor!=0) {
        e.offset_x = add(e.offset_x, e.vx);
        e.offset_y = add(e.offset_y, e.vy);
        std::int32_t bx = 0, by = 0;
        engine.anchor(e.anchor, bx, by);
        e.y = add(by, e.offset_y);
        e.x = add(bx, e.offset_x);
    } else {
        e.x = add(e.x, e.vx);
        e.y = add(e.y, e.vy);
    }
    engine.process_animation(e);
    if (detail::last_frame(e.anim)) {
        engine.reset_self(e);
        return;
    }
    hurt_players(e, s, engine);
}

/** 0x1cb620: Draw (types below 7 and 10). Engine: draw_sprite(e). */
template <class Engine>
inline void draw(ExplosionEntity& e, Engine& engine) {
    if (e.type<7||e.type==10) engine.draw_sprite(e);
}

/** 0x1cbf80: StaticUpdate. */
inline void static_update(ExplosionStatic& s) { ++s.sound_timer; }

/** 0x1cbe30: StageLoad. Engine: load_frames(path) (API +0x378, scope 2), get_sfx(path) (+0x4c8), hitbox(frames)
 * (animation 2 forced on a temporary animator, its hitbox 0: +0x388, +0x3b0). Ring styles over 5 keep the static's
 * sprites and explosion sound. */
template <class Engine>
inline void stage_load(ExplosionStatic& s, const ExplosionContext& c, Engine& engine) {
    switch (c.ring_style) {
    case 0: case 1:
        s.frames = engine.load_frames("S1_Global/Explosions.bin");
        s.sfx_explosion = engine.get_sfx("Stage/Explosion.wav");
        break;
    case 2:
        s.frames = engine.load_frames("S2_Global/Explosions.bin");
        s.sfx_explosion = engine.get_sfx("Stage/Explosion.wav");
        break;
    case 3:
        s.frames = engine.load_frames("Global/Explosions.bin");
        s.sfx_explosion = engine.get_sfx("Stage/Explosion2.wav");
        break;
    case 4: case 5:
        s.frames = engine.load_frames("3K_Global/Explosions.bin");
        s.sfx_explosion = engine.get_sfx("Stage/Explosion2.wav");
        break;
    default:
        break;
    }
    s.sound_timer = 0;
    s.hitbox = engine.hitbox(s.frames);
    s.sfx_destroy = engine.get_sfx("Global/Destroy.wav");
}

}  // namespace s3k_explosion
