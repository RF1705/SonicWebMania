// Sonic 3 & Knuckles (Sonic Origins): the Animals object: the animals a destroyed badnik (or a capsule) sets free,
// falling, then hopping or flying away; placed ones wait, fly around player 1 or play the intro.
//
// Portable core reconstructed from the behaviour of SonicOrigins.exe (entity 0xb0 bytes, static 0x143db5308 of
// 0xd8 bytes; Update 0x1bdab0, Draw 0x1bdbb0):
//   0x1bdc10  the static (through 0x1bdb10): cleared, the frames 0xffff, four tables of twelve types: the hitbox's
//             half height (+0x18), the gravity (+0x48), the hop's speed up (+0x78) and the run's speed (+0xa8)
//   0x1bde60  Create (through 0x1bdb20): active 4 for behaviour 2, else 2; visible, flipped, 64 px range, the Zone's
//             draw group +0x25e. A type 0 animal turns into type 2 (data 2) one time in 256 (Zone's seed +0x890);
//             the scene's flag +0x4c33f0 bit 0 makes every animal type 2. With data (the type + 1, from a badnik):
//             4 px a frame up (down with floor mode 2), State_Fall, an 8 px wide hitbox of the type's height,
//             animation 2 × type. Without: behaviour 1 hops or flies at once (types 0, 5 and 8 fly) in the
//             direction away from player 1, its tile collisions from scene +0x4c34a8; others State_Placed, behaviour 3
//             with the intro's hop or flight; both animation 2 × type + 1. Always faced left at the end.
//   0x1bdab0  Update: the state; behaviour 0 off screen is gone (API +0x80, +0x60)
//   0x1be5e0  State_Fall: falls by 0x3800; on the ground (0x1beed0) the running animation, behaviour 1 one group
//             below player 1, hopping (State_Bounce 0x1be4d0) or flying (State_Fly 0x1be770) off
//   0x1be4d0  State_Bounce, 0x1be770 State_Fly: moves, its gravity, on the ground the next hop (CheckDirection
//             0x1bddc0: behaviour 1 away from player 1, 2 at random); the hop's frame by its direction up or down
//   0x1bea20  State_IntroBounce, 0x1beb40 State_IntroFly: falls by 0x3800 (0x1800); on the floor 8 px down a random
//             hop (1..3 px a frame) right with +0x38, else left two times in three
//   0x1bed50  State_Placed: carried by the entity in slot +0x38 at its offset +0xa8/+0xac while the timer runs;
//             then behaviour 4 flies around (State_FlyAround 0x1be840), others fall
//   0x1be840  State_FlyAround: towards player 1 by 0xc00 (at most 2.5 px a frame), 64 px over it, bobbing (Sin512)
//   0x1beed0  the ground check: the tiles (API +0x430) 8 px wide at the type's height; the Platforms (with the
//             static's +0x10) and Bridges (+0x14)
//   0x1be470  StageLoad, 0x1be410 Serialize (type, behaviour)
#pragma once

#include <cstdint>

#include "player_state_air.hpp"

namespace s3k_animals {

using s3k_player::StateSlot;
using s3k_player::state_set;

constexpr std::uint64_t kStateFall = 0x1be5e0, kStateBounce = 0x1be4d0, kStateFly = 0x1be770,
                        kStateIntroBounce = 0x1bea20, kStateIntroFly = 0x1beb40, kStatePlaced = 0x1bed50,
                        kStateFlyAround = 0x1be840;
constexpr std::uint64_t kPlatformStateA = 0x1ab6d0, kPlatformStateB = 0x1ac9c0;   // Platforms the animals ignore

struct Hitbox {
    std::int16_t left = 0, top = 0, right = 0, bottom = 0;
};

struct AnimalEntity {
    std::int32_t x = 0, y = 0;                     // +0x8, +0xc
    std::int32_t vel_x = 0, vel_y = 0;             // +0x18, +0x1c
    std::int32_t update_range_x = 0, update_range_y = 0;   // +0x20, +0x24
    std::int32_t angle = 0;                        // +0x28
    std::int32_t parent = 0;                       // +0x38 (the carrying entity's slot)
    std::int32_t tile_collisions = 0;              // +0x48
    std::uint8_t active = 0;                       // +0x54
    std::uint8_t direction = 0;                    // +0x56
    std::uint8_t draw_group = 0;                   // +0x57
    std::uint8_t collision_layers = 0;             // +0x58
    std::uint8_t draw_fx = 0;                      // +0x5b
    std::uint8_t visible = 0;                      // +0x5d
    StateSlot state;                               // +0x60
    std::int32_t timer = 0;                        // +0x70
    std::int32_t type = 0;                         // +0x74
    std::int32_t behaviour = 0;                    // +0x78
    std::int32_t frame_id = 0;                     // +0x88 (the animator at +0x80)
    Hitbox hitbox;                                 // +0xa0
    std::int32_t offset_x = 0, offset_y = 0;       // +0xa8, +0xac
};

struct AnimalsStatic {
    std::uint8_t head[0x18] = {};                  // +0: class id (+0), frames (+4), Platforms (+0x10), Bridges (+0x14)
    std::int32_t height[12] = {};                  // +0x18
    std::int32_t gravity[12] = {};                 // +0x48
    std::int32_t hop[12] = {};                     // +0x78
    std::int32_t run[12] = {};                     // +0xa8

    std::uint16_t frames() const { return static_cast<std::uint16_t>(head[4]|head[5]<<8); }
    std::int32_t word(int off) const {
        return static_cast<std::int32_t>(static_cast<std::uint32_t>(head[off])|head[off+1]<<8|head[off+2]<<16|
                                         static_cast<std::uint32_t>(head[off+3])<<24);
    }
};

/** The scene's and the Zone's values the animals read. */
struct AnimalsContext {
    std::uint8_t floor_mode = 0;          // scene +0x4c34ac (0 down, 2 up, else neither)
    std::int32_t scene_tiles = 0;         // scene +0x4c34a8 (behaviour 1's tile collisions)
    std::uint32_t scene_flags = 0;        // scene +0x4c33f0 (bit 0: every animal type 2)
    std::uint8_t zone_25e = 0, zone_25f = 0;   // Zone static +0x25e, +0x25f
    std::uint8_t collision_layers = 0;    // Zone static +0x240
    std::uint32_t zone_254 = 0;           // Zone static +0x254 (the layers a moving tile Platform carries)
    std::uint16_t zone_246 = 0;           // Zone static +0x246 (that layer)
};

/** A Platform's fields the ground check reads and writes. */
struct AnimalPlatform {
    std::int32_t x = 0, y = 0;            // +0x8, +0xc
    std::uint64_t state = 0;              // +0x60
    std::uint8_t collision = 0;           // +0x95
    std::int32_t tile_x = 0, tile_y = 0;  // +0x98, +0x9c
    std::int32_t center_x = 0, center_y = 0;   // +0xa0, +0xa4
    std::int32_t draw_x = 0, draw_y = 0;       // +0xa8, +0xac
    std::int32_t offset_x = 0, offset_y = 0;   // +0xb0, +0xb4
    Hitbox hitbox;                        // +0xc8
};

/** A Bridge's fields. */
struct AnimalBridge {
    std::int32_t y = 0;                   // +0xc
    std::int32_t center = 0;              // +0x70
    std::int32_t depth = 0;               // +0x78
    std::int32_t start = 0, end = 0;      // +0x88, +0x8c
};

namespace detail {
inline std::int32_t add(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)+static_cast<std::uint32_t>(b));
}
inline std::int32_t mul(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)*static_cast<std::uint32_t>(b));
}
inline std::int32_t shl(std::int32_t a, int n) { return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)<<n); }
inline std::int16_t hi(std::int32_t a) { return static_cast<std::int16_t>(static_cast<std::uint32_t>(a)>>16); }
}  // namespace detail

/** 0x1bdc10: the static. */
inline void static_init(AnimalsStatic& s) {
    s = AnimalsStatic{};
    s.head[4] = 0xff;
    s.head[5] = 0xff;
    const std::int32_t height[12] = {7, 7, 0xc, 0xa, 8, 8, 8, 8, 7, 5, 7, 6};
    const std::int32_t gravity[12] = {0x1800, 0x3800, 0x3800, 0x3800, 0x3800, 0x3800, 0x3800, 0x3800, 0x1800, 0x3800,
                                      0x3800, 0x3800};
    const std::int32_t hop[12] = {-0x40000, -0x38000, -0x40000, -0x30000, -0x30000, -0x30000, -0x18000, -0x30000,
                                  -0x30000, -0x20000, -0x30000, -0x38000};
    const std::int32_t run[12] = {-0x30000, -0x28000, -0x20000, -0x18000, -0x1c000, -0x20000, -0x14000, -0x20000,
                                  -0x28000, -0x14000, -0x2c000, -0x20000};
    for (int i = 0; i<12; ++i) {
        s.height[i] = height[i]<<16;
        s.gravity[i] = gravity[i];
        s.hop[i] = hop[i];
        s.run[i] = run[i];
    }
}

/** The tables read with the type as the original does (no bounds; the harness keeps the type within 0..11). */
inline std::int32_t table(const AnimalsStatic& s, int base, std::int32_t type) {
    const std::int64_t off = base+4*static_cast<std::int64_t>(type);
    const std::uint8_t* p = reinterpret_cast<const std::uint8_t*>(&s)+off;
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(p[0])|p[1]<<8|p[2]<<16|
                                     static_cast<std::uint32_t>(p[3])<<24);
}

inline std::uint16_t anim_of(std::int32_t type, int add) {
    return static_cast<std::uint16_t>(static_cast<std::uint16_t>(type)*2+add);
}

/** 0x1bddc0: CheckDirection: behaviour 1 away from player 1 (left when at or right of it), 2 at random (Zone's
 * seed); then the run's speed by the direction. Engine: player1() (null or the entity), rand(min, max). */
template <class Engine>
inline void check_direction(AnimalEntity& e, const AnimalsStatic& s, Engine& engine) {
    if (e.behaviour==1) {
        const auto* p = engine.player1();
        e.direction = (p&&e.x>=p->x) ? 1 : 0;
    } else if (e.behaviour==2) {
        e.direction = static_cast<std::uint8_t>(engine.rand(0, 2));
    }
    const std::int32_t run = table(s, 0xa8, e.type);
    e.vel_x = e.direction!=0 ? run : static_cast<std::int32_t>(0u-static_cast<std::uint32_t>(run));
}

/** The hop or flight state for a type: types 0, 5 and 8 fly (or nothing past 11). */
inline bool flies(std::int32_t type) { return type==0||type==5||type==8; }

/** 0x1beed0: whether the animal lands: the tiles (floor mode 0 falling at +height, 2 rising at -height; otherwise
 * not checked), then the Platforms and the Bridges. Engine: tile(e, layers, mode, plane, x, y, set_pos),
 * for_each_platform(f) (f returns true to stop), platform_hitbox(p), platform_box(p, hitbox, e) (API +0x428 with
 * setPos 1), touch(entity hitbox, e) via platform_touch(p, e) and bridge_touch(b, hitbox, e) (API +0x410),
 * layer_scroll(layer, field, value), for_each_bridge(f), sin512(angle). */
template <class Engine>
inline bool ground(AnimalEntity& e, const AnimalsStatic& s, const AnimalsContext& c, Engine& engine) {
    using namespace detail;
    const std::int32_t height = table(s, 0x18, e.type);
    if (c.floor_mode==0) {
        if (e.vel_y<=0) return false;
        if (engine.tile(e, c.collision_layers, 0, 0, 0, height, false)==1) return true;
    } else if (c.floor_mode==2) {
        if (e.vel_y>=0) return false;
        if (engine.tile(e, c.collision_layers, 2, 0, 0, static_cast<std::int32_t>(0u-static_cast<std::uint32_t>(height)), false)==1)
            return true;
    }
    bool landed = false;
    if (s.word(0x10)==1) {
        engine.for_each_platform([&](AnimalPlatform& p) {
            if (p.state==kPlatformStateA||p.state==kPlatformStateB) return false;
            p.x = static_cast<std::int32_t>(static_cast<std::uint32_t>(p.draw_x)-static_cast<std::uint32_t>(p.offset_x));
            p.y = static_cast<std::int32_t>(static_cast<std::uint32_t>(p.draw_y)-static_cast<std::uint32_t>(p.offset_y));
            int hit = 0;
            const std::uint8_t type = p.collision;
            if (type<=1||static_cast<std::uint8_t>(type-5)<=0xe) {
                hit = engine.platform_box(p, engine.platform_hitbox(p), e);
            } else if (type==2) {
                if (engine.platform_touch(p, e)) {
                    if ((c.zone_254&e.collision_layers)!=0) {
                        engine.layer_scroll(c.zone_246, 0xc,
                                            static_cast<std::int32_t>(0u-static_cast<std::uint32_t>(add(p.tile_x, p.draw_x)))>>16);
                        engine.layer_scroll(c.zone_246, 0x10,
                                            static_cast<std::int32_t>(0u-static_cast<std::uint32_t>(add(p.tile_y, p.draw_y)))>>16);
                    }
                    if (c.floor_mode==0) hit = e.vel_y>=0x3800;
                    else if (c.floor_mode==2) hit = e.vel_y<=0x3800;
                }
            }
            p.x = p.center_x;
            p.y = p.center_y;
            if (hit==1) {
                landed = true;
                return true;
            }
            return false;
        });
        if (landed) return true;
    }
    if (s.word(0x14)!=1) return false;
    engine.for_each_bridge([&](AnimalBridge& b) {
        if (!(e.x>b.start&&e.x<b.end)) return false;
        if (c.floor_mode!=0&&c.floor_mode!=2) return false;
        if (c.floor_mode==0 ? e.vel_y<0 : e.vel_y>0) return false;
        const std::int32_t dist = static_cast<std::int32_t>(static_cast<std::uint32_t>(e.x)-static_cast<std::uint32_t>(b.start));
        std::int32_t angle;
        if (dist>b.center) {
            const std::int32_t den = static_cast<std::int32_t>(static_cast<std::uint32_t>(b.end)-static_cast<std::uint32_t>(b.center)-
                                                               static_cast<std::uint32_t>(b.start));
            const std::int32_t num = shl(static_cast<std::int32_t>(static_cast<std::uint32_t>(b.end)-static_cast<std::uint32_t>(e.x)), 7);
            angle = num/den;
        } else {
            angle = shl(dist, 7)/b.center;
        }
        const std::int32_t sag = mul(engine.sin512(angle), b.depth)>>9;
        Hitbox h;
        h.left = static_cast<std::int16_t>(0xfc00);
        h.right = 0x400;
        if (c.floor_mode==0) {
            const std::int32_t off = add(sag, -0x80000);
            const std::int16_t px = hi(off);
            h.top = px;
            if (e.vel_y>=0x8000) {
                h.bottom = static_cast<std::int16_t>(px+8);
            } else {
                h.bottom = px;
                h.top = static_cast<std::int16_t>(px-8);
            }
            if (engine.bridge_touch(b, h, e)!=1) return false;
            e.y = static_cast<std::int32_t>(static_cast<std::uint32_t>(b.y)-(static_cast<std::uint32_t>(static_cast<std::int32_t>(e.hitbox.bottom))<<16)+
                                            static_cast<std::uint32_t>(off));
        } else {
            const std::int32_t off = add(sag, 0x80000);
            const std::int16_t px = hi(off);
            h.bottom = px;
            if (e.vel_y>0x8000) h.bottom = static_cast<std::int16_t>(px+8);
            else h.top = static_cast<std::int16_t>(px-8);
            if (engine.bridge_touch(b, h, e)!=1) return false;
            e.y = static_cast<std::int32_t>((static_cast<std::uint32_t>(static_cast<std::int32_t>(e.hitbox.top))<<16)+
                                            static_cast<std::uint32_t>(b.y)-static_cast<std::uint32_t>(off));
        }
        landed = true;
        return true;
    });
    return landed;
}

/** The running animation on landing and the hop or flight (by type), with the direction and the hop's speed. */
template <class Engine>
inline void hop_off(AnimalEntity& e, const AnimalsStatic& s, const AnimalsContext& c, Engine& engine) {
    if (static_cast<std::uint32_t>(e.type)<=11) state_set(e.state, flies(e.type) ? kStateFly : kStateBounce);
    check_direction(e, s, engine);
    if (c.floor_mode==0) e.vel_y = table(s, 0x78, e.type);
    else if (c.floor_mode==2) e.vel_y = static_cast<std::int32_t>(0u-static_cast<std::uint32_t>(table(s, 0x78, e.type)));
}

/** 0x1bde60: Create. @p data: null, or the type + 1. Engine: set_animation(e, frames, anim, force, frame),
 * rand(min, max), player1(). */
template <class Engine>
inline void create(AnimalEntity& e, const std::int32_t* data, const AnimalsStatic& s, const AnimalsContext& c,
                   Engine& engine) {
    using namespace detail;
    e.active = e.behaviour==2 ? 4 : 2;
    e.visible = 1;
    e.draw_fx |= 1;
    e.update_range_x = 0x400000;
    e.update_range_y = 0x400000;
    static const std::int32_t kTwo = 2;
    e.draw_group = c.zone_25e;
    if (e.type==0) {
        if (engine.rand(0, 0x100)==0x15) data = &kTwo;
    }
    if (c.scene_flags&1) data = &kTwo;
    if (data) {
        e.type = add(*data, -1);
        if (c.floor_mode==0) e.vel_y = -0x40000;
        else if (c.floor_mode==2) e.vel_y = 0x40000;
        state_set(e.state, kStateFall);
        const std::int32_t height = table(s, 0x18, e.type);
        e.hitbox.left = -4;
        e.hitbox.top = static_cast<std::int16_t>(static_cast<std::int32_t>(0u-static_cast<std::uint32_t>(height))>>16);
        e.hitbox.right = 4;
        e.hitbox.bottom = hi(height);
        engine.set_animation(e, s.frames(), anim_of(e.type, 0), true, 0);
    } else if (e.behaviour==1) {
        e.active = 4;
        if (static_cast<std::uint32_t>(e.type)<=11) state_set(e.state, flies(e.type) ? kStateFly : kStateBounce);
        check_direction(e, s, engine);
        if (c.floor_mode==0) e.vel_y = table(s, 0x78, e.type);
        else if (c.floor_mode==2) e.vel_y = static_cast<std::int32_t>(0u-static_cast<std::uint32_t>(table(s, 0x78, e.type)));
        e.tile_collisions = c.scene_tiles;
        const std::int32_t run = table(s, 0xa8, e.type);
        e.vel_x = e.direction!=0 ? run : static_cast<std::int32_t>(0u-static_cast<std::uint32_t>(run));
        engine.set_animation(e, s.frames(), anim_of(e.type, 1), true, 0);
    } else {
        state_set(e.state, kStatePlaced);
        if (e.behaviour==3) {
            if (static_cast<std::uint32_t>(e.type)<=11) state_set(e.state, flies(e.type) ? kStateIntroFly : kStateIntroBounce);
            engine.set_animation(e, s.frames(), anim_of(e.type, 1), true, 0);
            e.draw_group = c.zone_25e;
        }
    }
    e.direction = 1;
}

/** 0x1be5e0: State_Fall. Engine: process_animation(e). */
template <class Engine>
inline void state_fall(AnimalEntity& e, const AnimalsStatic& s, const AnimalsContext& c, Engine& engine) {
    using namespace detail;
    if (c.floor_mode==0) {
        e.y = add(e.y, e.vel_y);
        e.vel_y = add(e.vel_y, 0x3800);
    } else if (c.floor_mode==2) {
        e.y = add(e.y, e.vel_y);
        e.vel_y = add(e.vel_y, -0x3800);
    }
    engine.process_animation(e);
    if (!ground(e, s, c, engine)) return;
    engine.set_animation(e, s.frames(), anim_of(e.type, 1), true, 0);
    if (e.behaviour==1) e.draw_group = static_cast<std::uint8_t>(engine.player1_draw_group()-1);
    hop_off(e, s, c, engine);
}

/** 0x1be4d0: State_Bounce: the frame 1 while rising (floor mode 2: while sinking). */
template <class Engine>
inline void state_bounce(AnimalEntity& e, const AnimalsStatic& s, const AnimalsContext& c, Engine& engine) {
    using namespace detail;
    e.x = add(e.x, e.vel_x);
    e.y = add(e.y, e.vel_y);
    const std::int32_t g = table(s, 0x48, e.type);
    if (c.floor_mode==0) {
        e.vel_y = add(e.vel_y, g);
        if (ground(e, s, c, engine)) {
            check_direction(e, s, engine);
            e.vel_y = table(s, 0x78, e.type);
        }
        e.frame_id = e.vel_y<0 ? 1 : 0;
    } else if (c.floor_mode==2) {
        e.vel_y = static_cast<std::int32_t>(static_cast<std::uint32_t>(e.vel_y)-static_cast<std::uint32_t>(g));
        if (ground(e, s, c, engine)) {
            check_direction(e, s, engine);
            e.vel_y = static_cast<std::int32_t>(0u-static_cast<std::uint32_t>(table(s, 0x78, e.type)));
        }
        e.frame_id = e.vel_y>0 ? 1 : 0;
    }
}

/** 0x1be770: State_Fly: the ground checked in every floor mode. */
template <class Engine>
inline void state_fly(AnimalEntity& e, const AnimalsStatic& s, const AnimalsContext& c, Engine& engine) {
    using namespace detail;
    e.x = add(e.x, e.vel_x);
    e.y = add(e.y, e.vel_y);
    const std::int32_t g = table(s, 0x48, e.type);
    if (c.floor_mode==0) e.vel_y = add(e.vel_y, g);
    else if (c.floor_mode==2) e.vel_y = static_cast<std::int32_t>(static_cast<std::uint32_t>(e.vel_y)-static_cast<std::uint32_t>(g));
    if (ground(e, s, c, engine)) {
        check_direction(e, s, engine);
        if (c.floor_mode==0) e.vel_y = table(s, 0x78, e.type);
        else if (c.floor_mode==2) e.vel_y = static_cast<std::int32_t>(0u-static_cast<std::uint32_t>(table(s, 0x78, e.type)));
    }
    engine.process_animation(e);
}

/** The intro's hop on the floor 8 px down (API +0x430 with setPos): up 1 px plus Rand(0, 0x201) × 256; one time in
 * three (Rand(0, 3) 0) right with +0x38 set, else left. */
template <class Engine>
inline void intro_hop(AnimalEntity& e, const AnimalsContext& c, Engine& engine) {
    if (e.vel_y<=0) return;
    if (engine.tile(e, c.collision_layers, 0, 0, 0, 0x80000, true)==0) return;
    e.vel_y = static_cast<std::int32_t>(0xffff0000u-(static_cast<std::uint32_t>(engine.rand(0, 0x201))<<8));
    if (engine.rand(0, 3)==0) {
        e.vel_x = e.parent!=0 ? -0x10000 : 0x10000;
        e.direction = e.parent!=0 ? 1 : 0;
    } else {
        e.vel_x = -0x10000;
        e.direction = 1;
    }
}

/** 0x1bea20: State_IntroBounce. */
template <class Engine>
inline void state_intro_bounce(AnimalEntity& e, const AnimalsContext& c, Engine& engine) {
    using namespace detail;
    e.x = add(e.x, e.vel_x);
    e.y = add(e.y, e.vel_y);
    e.vel_y = add(e.vel_y, 0x3800);
    intro_hop(e, c, engine);
    e.frame_id = e.vel_y>=0 ? 1 : 0;
}

/** 0x1beb40: State_IntroFly: the frame from the timer (two each, four). */
template <class Engine>
inline void state_intro_fly(AnimalEntity& e, const AnimalsContext& c, Engine& engine) {
    using namespace detail;
    e.x = add(e.x, e.vel_x);
    e.y = add(e.y, e.vel_y);
    e.vel_y = add(e.vel_y, 0x1800);
    intro_hop(e, c, engine);
    e.frame_id = e.timer>>1;
    e.timer = add(e.timer, 1)&3;
}

/** 0x1bed50: State_Placed. Engine: entity_position(slot, x, y) (API +0x38). */
template <class Engine>
inline void state_placed(AnimalEntity& e, const AnimalsStatic& s, const AnimalsContext& c, Engine& engine) {
    using namespace detail;
    if (e.timer>0) {
        --e.timer;
        if (e.parent==0) return;
        std::int32_t px = 0, py = 0;
        engine.entity_position(static_cast<std::uint16_t>(e.parent), px, py);
        e.x = add(px, e.offset_x);
        e.y = add(py, e.offset_y);
        return;
    }
    e.draw_group = c.zone_25e;
    e.offset_x = 0;
    e.offset_y = 0;
    if (e.behaviour==4) {
        e.offset_x = e.x;
        e.offset_y = e.y;
        e.vel_y = 0;
        e.angle = 0xf8;
        engine.set_animation(e, s.frames(), anim_of(e.type, 1), true, 0);
        state_set(e.state, kStateFlyAround);
        e.y = add(e.y, -0x10000);
        e.draw_group = c.zone_25f;
        return;
    }
    e.draw_group = c.zone_25f;
    state_set(e.state, kStateFall);
}

/** 0x1be840: State_FlyAround. Engine: player1() (not null here), sin512(angle). */
template <class Engine>
inline void state_fly_around(AnimalEntity& e, Engine& engine) {
    using namespace detail;
    const auto* p = engine.player1();
    std::int32_t px = 0, py = 0;
    if (p) px = p->x, py = p->y;
    if (e.x>px) {
        e.vel_x = add(e.vel_x, -0xc00);
        if (e.vel_x<-0x28000) e.vel_x = -0x28000;
    } else {
        e.vel_x = add(e.vel_x, 0xc00);
        if (e.vel_x>0x28000) e.vel_x = 0x28000;
    }
    e.direction = e.vel_x<=0 ? 1 : 0;
    e.x = add(e.x, e.vel_x);
    const std::int32_t target = add(py, -0x400000);
    if (e.offset_y>target) e.offset_y = add(e.offset_y, -0x8000);
    if (e.offset_y<target) e.offset_y = add(e.offset_y, 0x8000);
    e.y = add(shl(engine.sin512(e.angle), 10), e.offset_y);
    e.angle = add(e.angle, 8)&0x1ff;
    e.frame_id = e.timer>>2;
    e.timer = add(e.timer, 1)&7;
}

/** 0x1bdab0: Update: the state, then behaviour 0 off screen is gone. Engine: on_screen(e), reset(e). */
template <class Engine>
inline void update(AnimalEntity& e, const AnimalsStatic& s, const AnimalsContext& c, Engine& engine) {
    if (e.state.timer!=0) --e.state.timer;
    switch (e.state.callback) {
        case 0: break;
        case kStateFall: state_fall(e, s, c, engine); break;
        case kStateBounce: state_bounce(e, s, c, engine); break;
        case kStateFly: state_fly(e, s, c, engine); break;
        case kStateIntroBounce: state_intro_bounce(e, c, engine); break;
        case kStateIntroFly: state_intro_fly(e, c, engine); break;
        case kStatePlaced: state_placed(e, s, c, engine); break;
        case kStateFlyAround: state_fly_around(e, engine); break;
        default: engine.run_state(e.state.callback); break;
    }
    if (e.behaviour==0&&!engine.on_screen(e)) engine.reset(e);
}

/** 0x1bdbb0: Draw: the animator at the position, flipped upside down too in floor mode 2. Engine:
 * draw_sprite(e, direction). */
template <class Engine>
inline void draw(const AnimalEntity& e, const AnimalsContext& c, Engine& engine) {
    engine.draw_sprite(e, c.floor_mode==2 ? static_cast<std::uint8_t>(e.direction^2) : e.direction);
}

/** 0x1be470: StageLoad. Engine: load_frames(path) (stage scope), has_platforms(), has_bridges(). */
template <class Engine>
inline void stage_load(AnimalsStatic& s, Engine& engine) {
    const std::uint16_t f = engine.load_frames("3K_Global/Animals.bin");
    s.head[4] = static_cast<std::uint8_t>(f);
    s.head[5] = static_cast<std::uint8_t>(f>>8);
    if (engine.has_platforms()) s.head[0x10] = 1, s.head[0x11] = s.head[0x12] = s.head[0x13] = 0;
    if (engine.has_bridges()) s.head[0x14] = 1, s.head[0x15] = s.head[0x16] = s.head[0x17] = 0;
}

/** 0x1be410: Serialize (API +0x30): type, behaviour (both enums). */
template <class Engine>
inline void serialize(const AnimalsStatic& s, Engine& engine) {
    const std::uint8_t id = s.head[0];
    engine.editable(5, "type", id, 0x74);
    engine.editable(5, "behaviour", id, 0x78);
}

}  // namespace s3k_animals
