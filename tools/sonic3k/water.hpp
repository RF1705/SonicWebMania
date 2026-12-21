// Sonic 3 & Knuckles (Sonic Origins): the Water object: the water level, the players under water, the air
// countdown that drowns, and the water entities it makes (splashes, breath bubbles, countdown numbers).
//
// Portable core reconstructed from the behaviour of SonicOrigins.exe (registered at 0x140032f02, entity 0x128 bytes,
// static 0x143db5258 of 0x518 bytes; its Update and Draw run the state slots +0x60 and +0x70):
//   0x1b7ad0  Create (0x1b7390 reads SceneInfo's entity): the type (+0x80, or the data passed) sets the entity up:
//             0 the water level, 1 a pool, 2 and 4 a bubbler, 3 a height trigger, 5, 6 a splash, 7 a breath
//             bubble, 8 a countdown number (see create below)
//   0x1b9050  StageLoad: the sprites, the sounds, the hitboxes, the water level out of reach (0x7fffffff)
//   0x1ba610  State_Water, the water level's state: the level waves with the Zone's timer; every player that
//             can act is under water below it or in a pool (type 1) it touches; entering and leaving splash,
//             slow the player and change its physics; under water the fire shield goes out (four dust puffs),
//             the lightning shield flashes the palette white, and without the bubble shield the air runs out:
//             warnings at 360, 660 and 960 frames, the countdown 5..0 from 1080 every 120 frames (the
//             drowning music or, in modes 1 and 3, the alert sound), drowned (+0x2fc 3) at 1800; on the surface
//             a fast enough player may run on the water (0x1b8d50)
//   0x1b8b40  the breath bubbles a player under water lets out
//   0x1b7a20  a countdown number above a player
//   0x1ba580  State_Splash: the splash follows the surface and goes when its animation ends
//   0x1b8d50  the player's state running on the water (State_Water starts it)
//
// The engine API used: GetEntity +0x38, GetEntitySlot +0x40, the active and all entity loops +0x18/+0x20,
// ResetEntity +0x60, CreateEntity +0x70, CheckSceneFolder +0xc8, Sin +0x130, Rand +0x180, the palette
// +0x278/+0x280, SetSpriteAnimation +0x388, ProcessAnimation +0x3c8, LoadSpriteAnimation +0x378, GetHitbox +0x3b0,
// CheckCollisionTouchBox +0x410, GetSfx +0x4c8, PlaySfx +0x4d0; the routines called: whether a player can act
// 0x1df450, Player_UpdatePhysicsState 0x1e5670, the drowning jingle 0x1d50a0, the music 0x1d6e70, the height
// trigger 0x1ba310; running on the water calls the air control 0x1deb50 and the jump start 0x1ddbb0. Each state also stores its name ("State_Water", "State_Splash") in a debug global
// (0x142e8c1d0); that is left out.
#pragma once

#include <cstdint>
#include <string>

#include "player_state_air.hpp"

namespace s3k_water {

using s3k_player::StateSlot;
using s3k_player::state_set;

// The states and draws Create sets, and the other entities' states the water sets.
constexpr std::uint64_t kStateWater = 0x1ba610, kDrawWater = 0x1b82e0, kStatePool = 0x1ba550, kDrawPool = 0x1b81a0,
                        kStateBubbler = 0x1b9c60, kDrawSprite = 0x1b80b0, kStateHeightTrigger = 0x1ba310,
                        kStateType5 = 0x1b93d0, kStateSplash = 0x1ba580, kStateBubble = 0x1b93e0,
                        kStateCountdown = 0x1ba020, kDrawCountdown = 0x1b80d0;
constexpr std::uint64_t kPlayerFlyToPlayer = 0x1e89e0, kPlayerFlyCarryTail = 0x1ec560, kPlayerRunOnWater = 0x1b8d50,
                        kDustPuff = 0x1c74b0, kShieldLightningFlash = 0x1f3b50, kPlayerStateGround = 0x1ea160,
                        kPlayerState1eba50 = 0x1eba50;
enum Type : std::uint8_t { kWaterLevel = 0, kPool = 1, kBubbler = 2, kHeightTrigger = 3, kBubbler4 = 4, kType5 = 5,
                           kSplash = 6, kBubble = 7, kCountdown = 8 };
enum Shield : std::uint8_t { kShieldBubble = 2, kShieldFire = 3, kShieldLightning = 4 };
/** Which animator SetSpriteAnimation gets: the entity's (+0x108) or the static's wake (+0x4f0). */
enum Animator { kEntityAnimator, kWakeAnimator };
constexpr std::int32_t kSurfaceUnreachable = 0x7fffffff;
constexpr std::int32_t kAirWarning1 = 360, kAirWarning2 = 660, kAirWarning3 = 960, kAirCountdown = 1080,
                       kAirDrowned = 1800;

inline std::int32_t add32(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)+static_cast<std::uint32_t>(b));
}
inline std::int32_t sub32(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)-static_cast<std::uint32_t>(b));
}
inline std::int32_t mul32(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)*static_cast<std::uint32_t>(b));
}
inline std::int32_t px(std::int32_t v) {return static_cast<std::int32_t>(static_cast<std::uint32_t>(v)<<16);}

/** A Water entity's fields: the one updated, a pool, or one the water makes. */
struct WaterEntity {
    std::int32_t x = 0, y = 0;                  // +0x8, +0xc
    std::int32_t scale_x = 0, scale_y = 0;      // +0x10, +0x14
    std::int32_t vy = 0;                        // +0x1c
    std::int32_t range_x = 0, range_y = 0;      // +0x20, +0x24
    std::int32_t angle = 0;                     // +0x28
    std::int32_t alpha = 0;                     // +0x2c
    std::int32_t field_44 = 0;                  // +0x44
    std::uint8_t active = 0;                    // +0x54
    std::uint8_t direction = 0;                 // +0x56
    std::uint8_t draw_group = 0;                // +0x57
    std::uint8_t draw_fx = 0;                   // +0x5b
    std::uint8_t ink = 0;                       // +0x5c
    std::uint8_t visible = 0;                   // +0x5d
    StateSlot state;                            // +0x60
    StateSlot draw;                             // +0x70
    std::uint8_t type = 0;                      // +0x80
    std::uint64_t link = 0;                     // +0x88: a player or a pool (an entity's address; 1 for none)
    std::int32_t link_x = 0;                    // +0x90: the x a bubble or number started at
    std::int32_t number = 0;                    // +0x9c: a countdown number's digit
    std::int32_t size_x = 0, size_y = 0;        // +0xa4, +0xa8
    std::int32_t button_tag = 0;                // +0xb8
    std::uint8_t priority = 0;                  // +0xc4
    std::int16_t hitbox_l = 0, hitbox_t = 0, hitbox_r = 0, hitbox_b = 0;   // +0xcc, +0xce, +0xd0, +0xd2
    std::int32_t surface_waves = 0;             // +0x100
};

/** The player fields the water uses. */
struct WaterPlayer {
    std::int32_t x = 0, y = 0;                  // +0x8, +0xc
    std::int32_t vx = 0, vy = 0;                // +0x18, +0x1c
    std::int32_t interaction = 0;               // +0x4c
    std::uint8_t direction = 0;                 // +0x56
    std::uint8_t draw_group = 0;                // +0x57
    std::uint8_t shield = 0;                    // +0xe8
    StateSlot state;                            // +0xf0
    StateSlot next_air_state;                   // +0x100
    std::int32_t air_timer = 0;                 // +0x1c0
    std::int32_t invincible_timer = 0;          // +0x1c4
    std::int32_t underwater = 0;                // +0x1dc: 1 under the water level, else the pool's slot
    std::int32_t sidekick = 0;                  // +0x20c
    std::uint8_t death_type = 0;                // +0x2fc
    std::int32_t field_304 = 0;                 // +0x304: 1 never under water
    std::int32_t field_3a4 = 0;                 // +0x3a4: set, the air does not run out
};

/** The player fields running on the water uses. */
struct RunPlayer {
    std::int32_t y = 0;                         // +0xc
    std::int32_t vx = 0;                        // +0x18
    StateSlot state;                            // +0xf0
    std::uint16_t animation = 0;                // +0x144: the body animator's animation
    std::int32_t jumping = 0;                   // +0x1f0
    std::int32_t input_left = 0;                // +0x2b0
    std::int32_t input_right = 0;               // +0x2b4
    std::int32_t jump_press = 0;                // +0x2b8
};

/** A dust puff the fire shield leaves. */
struct WaterDust {
    std::int32_t vy = 0;                        // +0x1c
    std::uint8_t draw_group = 0;                // +0x57
    StateSlot state;                            // +0x60
    std::uint16_t frame = 0;                    // +0x92
};

/** A player's shield entity. */
struct WaterShield {
    StateSlot state;                            // +0x68
};

/** The Water static's fields. */
struct WaterStatic {
    std::uint16_t class_id = 0;                 // +0
    std::uint8_t active = 0;                    // +2
    std::int32_t level = 0;                     // +4: the surface, with its waves
    std::int32_t base_level = 0;                // +8
    std::int32_t target_level = 0;              // +0xc
    std::int32_t breath_timer[4] = {};          // +0x14: frames to the next round of breath bubbles
    std::int32_t bubble_timer[4] = {};          // +0x24: frames to the next breath bubble
    std::int32_t field_34[4] = {};              // +0x34
    std::uint16_t ani_frames = 0;               // +0x8c
    std::uint16_t big_bubble_frames = 0;        // +0x8e
    std::uint16_t wake_frames = 0;              // +0x90
    std::int16_t hitbox_bubble[4] = {};         // +0x92
    std::int16_t hitbox_player[4] = {};         // +0x9a
    std::uint16_t sfx_splash = 0;               // +0xa2
    std::uint16_t sfx_breathe = 0;              // +0xa4
    std::uint16_t sfx_warning = 0;              // +0xa6
    std::uint16_t sfx_drown_alert = 0;          // +0xa8
    std::uint16_t sfx_drown = 0;                // +0xaa
    std::uint16_t sfx_skim = 0;                 // +0xac
    std::uint16_t sfx_dna_grab = 0;             // +0xae
    std::uint16_t sfx_dna_burst = 0;            // +0xb0
    std::uint16_t sfx_level_l = 0;              // +0xb2
    std::uint16_t sfx_level_r = 0;              // +0xb4
    std::uint8_t palette_bank = 0;              // +0xd0
    std::uint32_t saved_palette[256] = {};      // +0xd4
    std::uint8_t palette_flash = 0;             // +0x4d4
    std::uint8_t no_splash = 0;                 // +0x4d5
    std::int32_t run_x[4] = {};                 // +0x4d8: a player running on the water (its x), else 0
    std::uint8_t run_direction[4] = {};         // +0x4e8
};

/** The other statics and scene values the water reads. */
struct WaterContext {
    std::int32_t game_mode = 0;                 // scene +0
    std::int32_t stage_kind = 0;                // scene +0x4c3404 (4..6: the S3K stages)
    std::int32_t field_4c34dc = 0;              // scene +0x4c34dc
    std::int32_t zone_timer = 0;                // Zone static +0x14c
    std::uint8_t zone_group_25e = 0, zone_group_260 = 0, zone_group_261 = 0, zone_group_262 = 0;
    std::int32_t player_count = 0;              // Player static +0x1170
    std::uint16_t shield_slot = 0;              // Player static +0x1174: a player's shield is in this slot + its own
    std::uint16_t dust_class = 0;               // Dust static +0
};

/** Where a splash goes: its pool, or the water level. */
struct PoolRef {
    std::uint64_t handle = 0;
    std::int32_t y = 0, size_y = 0;
};

namespace detail {

inline bool mode_1_or_3(std::int32_t mode) {return (static_cast<std::uint32_t>(mode-1)&~2u)==0;}

// The x of a breath bubble or a number: 6 px ahead of the player.
inline void ahead(WaterEntity& e, const WaterPlayer& p) {
    if (p.direction==0) {
        e.x = add32(e.x, 0x60000);
    } else {
        e.x = add32(e.x, -0x60000);
        e.angle = 0x100;
    }
}

template <class Engine>
inline void splash(WaterPlayer& p, const WaterStatic& w, const PoolRef* pool, bool group_first, Engine& engine) {
    if (!pool) {
        engine.create_water(kSplash, p.x, w.level);
    } else {
        WaterEntity& e = engine.create_water(kSplash, p.x, sub32(pool->y, pool->size_y>>1));
        // Entering sets the draw group first, leaving the link first: the same result.
        if (group_first) {
            e.draw_group = p.draw_group;
            e.link = pool->handle;
        } else {
            e.link = pool->handle;
            e.draw_group = p.draw_group;
        }
    }
    engine.play_sfx(w.sfx_splash);
}

}  // namespace detail

// 0x1b8b40: a player under water lets out a round of breath bubbles every 60 frames, one every 512 frames or, at
// random one round in four, after 8..24 frames.
template <class Engine>
inline void breathe(WaterPlayer& p, WaterStatic& w, const WaterContext& c, std::int32_t slot, Engine& engine) {
    std::int32_t& round = w.breath_timer[slot];
    std::int32_t& next = w.bubble_timer[slot];
    const bool new_round = round<=0;
    if (!new_round) {
        --round;
        if (next>0) {
            --next;
            return;
        }
    } else {
        if (engine.rand(0, 3)==1) next = engine.rand(0, 16)+8;
        else next = 0x200;
        round = 0x3c;
    }
    WaterEntity& e = engine.create_water(kBubble, p.x, p.y);
    detail::ahead(e, p);
    e.vy = c.field_4c34dc!=0 ? -0x8800 : -0x10000;
    e.link_x = e.x;
    e.link = engine.handle(p);
    e.draw_group = static_cast<std::uint8_t>(p.draw_group+1);
    if (!new_round) next = 0x200;
}

// 0x1b7a20: the countdown number n above a player.
template <class Engine>
inline void countdown(WaterPlayer& p, const WaterContext& c, std::int32_t n, Engine& engine) {
    WaterEntity& e = engine.create_water(kCountdown, p.x, p.y);
    detail::ahead(e, p);
    e.vy = -0x8800;
    e.link = engine.handle(p);
    e.link_x = e.x;
    e.number = n;
    e.draw_group = static_cast<std::uint8_t>(c.zone_group_261+1);
}

// 0x1ba610, State_Water (the water level, type 0).
template <class Engine>
inline void state_water(WaterEntity& self, WaterStatic& w, const WaterContext& c, Engine& engine) {
    engine.process_animation(self);
    w.level = add32(w.base_level, mul32(engine.sin(add32(c.zone_timer, c.zone_timer)), self.size_x));
    for (std::uint16_t slot = 0; static_cast<std::int32_t>(slot)<c.player_count; ++slot) {
        WaterPlayer& p = engine.player(slot);
        if (p.interaction==0) continue;
        if (p.state.callback==kPlayerFlyToPlayer) {
            std::int32_t tx, ty;
            if (engine.fly_target(p, tx, ty)) {
                p.x = tx;
                p.y = ty;
            }
        }
        w.run_x[slot] = 0;   // the arrays hold four players
        const std::int32_t acts = engine.can_act(p);
        if (!((acts==1&&p.state.callback!=kPlayerFlyCarryTail)||p.state.callback==kPlayerFlyToPlayer)) continue;

        std::uint16_t underwater = 0;
        PoolRef pool_found;
        bool has_pool = false;
        engine.for_each_active_water([&](WaterEntity& e, std::uint64_t handle) {
            if (e.type!=kPool) return;
            if (engine.touch_pool(e, handle, p)==1) {
                e.link = engine.handle(p);
                pool_found = PoolRef{handle, e.y, e.size_y};
                has_pool = true;
                underwater = engine.slot_of_entity(handle);
            } else if (e.link==engine.handle(p)) {
                e.link = 0;
                if (!has_pool) {
                    pool_found = PoolRef{handle, e.y, e.size_y};
                    has_pool = true;
                }
            }
        });
        if (p.y>w.level) underwater = 1;
        if (engine.can_act(p)==0&&p.state.callback!=kPlayerFlyToPlayer) underwater = 0;
        const std::uint16_t now = p.field_304!=1 ? underwater : 0;
        const std::int32_t before = p.underwater;

        if (now!=0) {
            p.underwater = now;
            if (before==0) {   // entering the water
                engine.update_physics(p);
                if (p.vy!=0) {
                    if (w.no_splash==0) detail::splash(p, w, has_pool ? &pool_found : nullptr, true, engine);
                    p.vy >>= 2;
                }
                p.vx >>= 1;
                p.air_timer = 0;
                w.breath_timer[slot] = 0x34;
                w.field_34[slot] = 0;
                continue;
            }
            if (p.invincible_timer<=0) {
                std::uint8_t shield = p.shield;
                if (shield==kShieldFire) {
                    WaterShield& sh = engine.entity_shield(static_cast<std::uint16_t>(c.shield_slot+engine.slot_of(p)));
                    p.shield = 0;
                    engine.reset(sh);
                    std::int32_t dx = static_cast<std::int16_t>((p.x>>16)-12);
                    for (int k = 0; k<4; ++k) {
                        const std::int32_t x = static_cast<std::int32_t>((static_cast<std::uint32_t>(p.x)&0xffffu)|
                                                                         (static_cast<std::uint32_t>(dx)<<16));
                        WaterDust& d = engine.create_dust(c.dust_class, x, w.level);
                        state_set(d.state, kDustPuff, 0);
                        d.draw_group = p.draw_group;
                        d.vy = -0x20000;
                        d.frame = static_cast<std::uint16_t>(engine.rand(0, 3));
                        dx = static_cast<std::int16_t>(dx+12);
                    }
                    shield = p.shield;
                }
                if (shield==kShieldLightning) {
                    WaterShield& sh = engine.entity_shield(static_cast<std::uint16_t>(c.shield_slot+engine.slot_of(p)));
                    p.shield = 0;
                    const std::uint32_t white = engine.palette(0, 0x10);
                    for (int i = 0; i<0x100; ++i) {
                        w.saved_palette[i] = engine.palette(w.palette_bank, static_cast<std::uint8_t>(i));
                        engine.set_palette(w.palette_bank, static_cast<std::uint8_t>(i), white);
                    }
                    state_set(sh.state, kShieldLightningFlash, 0);
                    w.palette_flash = 1;
                }
            }
            if (p.shield==kShieldBubble||p.field_3a4!=0) continue;
            breathe(p, w, c, slot, engine);
            const std::int32_t t = ++p.air_timer;
            const bool alert = detail::mode_1_or_3(c.game_mode);
            switch (t) {
            case kAirWarning1: case kAirWarning2: case kAirWarning3:
                if (p.sidekick==0) engine.play_sfx(w.sfx_warning);
                break;
            case kAirCountdown:
                countdown(p, c, 5, engine);
                if (alert) engine.play_sfx(w.sfx_drown_alert);
                else if (p.sidekick==0) engine.drown_jingle(7);
                break;
            case 1200: case 1320: case 1440: case 1560: case 1680:
                countdown(p, c, (1680-t)/120, engine);
                if (alert) engine.play_sfx(w.sfx_drown_alert);
                break;
            case 1140: case 1260: case 1380: case 1500: case 1620: case 1740:
                if (alert) engine.play_sfx(w.sfx_drown_alert);
                break;
            case kAirDrowned:
                p.death_type = 3;
                p.draw_group = c.zone_group_261;
                break;
            default:
                break;
            }
            continue;
        }

        if (before!=0) {   // leaving the water
            PoolRef left;
            const bool has_left = before>1;
            if (has_left) left = engine.water_at(static_cast<std::uint16_t>(before));
            p.underwater = 0;
            engine.update_physics(p);
            if (p.vy!=0) {
                if (w.no_splash==0) {
                    detail::splash(p, w, has_left ? &left : nullptr, false, engine);
                    engine.for_each_water([&](WaterEntity& e) {
                        if (e.type==kCountdown&&e.link==engine.handle(p)) engine.reset(e);
                    });
                }
                if (p.vy>=-0x40000) {
                    p.vy = add32(p.vy, p.vy);
                    if (p.vy<-0x100000) p.vy = -0x100000;
                }
            }
        } else if (p.state.callback==kPlayerRunOnWater) {
            w.run_x[slot] = p.x;
            w.run_direction[slot] = p.direction&1;
        } else {
            const std::int16_t bottom = engine.hitbox_bottom(p);
            const std::int32_t speed = p.vx<0 ? sub32(0, p.vx) : p.vx;   // 32 bits: -0x80000000 stays negative
            if (p.vy==0&&speed>=0x70000) {
                std::int32_t d = add32(sub32(px(bottom), w.level), p.y);
                if (d<0) d = sub32(sub32(w.level, p.y), px(bottom));
                if (static_cast<std::int32_t>(static_cast<std::uint32_t>(d)&0xffff0000u)<=0) {
                    p.y = sub32(w.level, px(bottom));
                    state_set(p.state, kPlayerRunOnWater, 0);
                    state_set(p.next_air_state, 0, 0);
                    p.direction = p.vx<=0 ? static_cast<std::uint8_t>(p.direction|1)
                                          : static_cast<std::uint8_t>(p.direction&0xfe);
                    w.run_x[slot] = p.x;
                    w.run_direction[slot] = p.direction&1;
                }
            }
        }
        if (p.sidekick==0&&p.air_timer>=kAirCountdown) {
            p.air_timer = 0;
            engine.music(7, 0);
        }
    }
}

// 0x1ba580, State_Splash: on its pool's surface, or the water level's; it goes when its animation ends.
template <class Engine>
inline void state_splash(WaterEntity& self, const WaterStatic& w, Engine& engine) {
    if (self.link==0) self.y = w.level;
    else if (self.link!=1) self.y = engine.pool_surface(self.link);
    engine.process_animation(self);
    if (engine.frame_id(self)==static_cast<std::int32_t>(engine.frame_count(self))-1) engine.reset(self);
}

// 0x1b8d50, the player's state running on the water: the air control steers it, a jump leaves; it stays on the
// surface while it is on it and fast enough, slowing down without input, else it goes back to the ground state
// (0x1eba50 instead with animation 15).
template <class Engine>
inline void state_run_on_water(RunPlayer& p, const WaterStatic& w, Engine& engine) {
    engine.air_control(p);
    if (p.jump_press!=0) {
        engine.jump_start(p);
        if (p.jumping!=0) return;
    }
    const std::int16_t bottom = engine.hitbox_bottom(p);
    std::int32_t d = add32(sub32(px(bottom), w.level), p.y);
    if (d<0) d = sub32(sub32(w.level, p.y), px(bottom));
    const std::int32_t speed = p.vx<0 ? sub32(0, p.vx) : p.vx;
    if (static_cast<std::int32_t>(static_cast<std::uint32_t>(d)&0xffff0000u)>0||speed<0x70000) {
        state_set(p.state, p.animation==15 ? kPlayerState1eba50 : kPlayerStateGround, 0);
        return;
    }
    p.y = sub32(w.level, px(bottom));
    if (p.input_left!=0||p.input_right!=0) return;
    if (p.vx>0) {
        const std::int32_t v = p.vx-0xc00;
        p.vx = v<=0 ? 0 : v;
    } else if (p.vx<0) {
        const std::int32_t v = p.vx+0xc00;
        p.vx = v>=0 ? 0 : v;
    }
}

// 0x1b7ad0, Create. @p data is the CreateEntity data (0 for a scene's entity, whose type is set).
template <class Engine>
inline void create(WaterEntity& self, std::uint64_t data, std::int32_t in_editor, WaterStatic& w,
                   const WaterContext& c, Engine& engine) {
    self.visible = 1;
    if (in_editor==1) return;
    if (data!=0) self.type = static_cast<std::uint8_t>(data);
    switch (self.type) {
    case kWaterLevel:
        if (c.game_mode==3&&engine.check_folder("CPZ")) {
            engine.reset(self);
            return;
        }
        self.active = 2;
        self.draw_group = static_cast<std::uint8_t>(c.zone_group_262-1);
        if (self.surface_waves!=0) {
            if (c.stage_kind!=4) {
                self.ink = 3;
                self.alpha = engine.check_folder("AIZ") ? 0x60 : 0xe0;
            } else {
                self.ink = 2;
                self.alpha = 0xa0;
            }
            engine.set_animation(kEntityAnimator, w.ani_frames, 0, true, 0);
        }
        state_set(self.state, kStateWater, 0);
        state_set(self.draw, kDrawWater, 0);
        self.size_x = static_cast<std::int16_t>(self.size_x>>16);
        w.base_level = self.y;
        w.target_level = self.y;
        return;
    case kPool:
        self.active = 4;
        self.draw_fx = 1;
        switch (self.priority) {
        case 0: self.draw_group = static_cast<std::uint8_t>(c.zone_group_25e-1); break;
        case 1: self.draw_group = c.zone_group_260; break;
        case 2: self.draw_group = c.zone_group_261; break;
        case 3: self.draw_group = static_cast<std::uint8_t>(c.zone_group_262-1); break;
        default: break;
        }
        self.range_x = self.size_x>>1;
        self.range_y = self.size_y>>1;
        self.hitbox_r = static_cast<std::int16_t>(self.size_x>>17);
        self.hitbox_l = static_cast<std::int16_t>(-self.hitbox_r);
        self.hitbox_b = static_cast<std::int16_t>(self.size_y>>17);
        self.hitbox_t = static_cast<std::int16_t>(-self.hitbox_b);
        if (self.surface_waves!=0) {
            engine.set_animation(kEntityAnimator, w.ani_frames, 0, true, 0);
            self.ink = 2;
            self.alpha = 0xb8;
        }
        state_set(self.state, kStatePool, 0);
        state_set(self.draw, kDrawPool, 0);
        return;
    case kBubbler:
    case kBubbler4:
        self.draw_group = c.zone_group_260;
        if (c.field_4c34dc!=0) self.ink = 3;
        self.alpha = 0x100;
        self.active = 4;
        self.range_x = self.range_y = 0x100000;
        engine.set_animation(kEntityAnimator, w.ani_frames, 2, true, 0);
        state_set(self.state, kStateBubbler, 0);
        state_set(self.draw, kDrawSprite, 0);
        return;
    case kHeightTrigger:
        self.active = self.button_tag>0 ? 2 : 4;
        self.visible = 0;
        self.range_x = self.size_x>>1;
        self.range_y = self.size_y>>1;
        state_set(self.state, kStateHeightTrigger, 0);
        engine.height_trigger(self);
        return;
    case kType5:
        self.draw_group = c.zone_group_25e;
        self.active = 4;
        self.range_x = self.range_y = 0x100000;
        state_set(self.state, kStateType5, 0);
        state_set(self.draw, 0, 0);
        return;
    case kSplash:
        self.active = 2;
        self.draw_group = static_cast<std::uint8_t>(c.zone_group_262-2);
        engine.set_animation(kEntityAnimator, w.ani_frames, 1, true, 0);
        state_set(self.state, kStateSplash, 0);
        state_set(self.draw, kDrawSprite, 0);
        return;
    case kBubble:
        self.active = 2;
        self.draw_group = c.zone_group_261;
        if (c.field_4c34dc!=0) self.ink = 3;
        self.alpha = 0x100;
        self.range_x = self.range_y = 0x800000;
        self.draw_fx = 4;
        self.scale_x = self.scale_y = 0x200;
        engine.set_animation(kEntityAnimator, w.ani_frames, 5, true, 0);
        state_set(self.state, kStateBubble, 0);
        self.field_44 = 1;
        state_set(self.draw, kDrawSprite, 0);
        return;
    case kCountdown:
        self.active = 2;
        self.draw_group = c.zone_group_261;
        if (c.field_4c34dc!=0) self.ink = 3;
        self.alpha = 0x100;
        self.range_x = self.range_y = 0x800000;
        if (c.field_4c34dc!=0) self.draw_fx = 4;
        self.scale_x = self.scale_y = 0x200;
        engine.set_animation(kEntityAnimator, w.ani_frames, 7, true, 0);
        state_set(self.state, kStateCountdown, 0);
        state_set(self.draw, kDrawCountdown, 0);
        return;
    default:
        return;
    }
}

// 0x1b9050, StageLoad.
template <class Engine>
inline void stage_load(WaterStatic& w, const WaterContext& c, Engine& engine) {
    w.active = 1;
    const bool s3k = static_cast<std::uint32_t>(c.stage_kind-4)<=2;
    w.ani_frames = engine.load_sprite(s3k ? "3K_Global/Water.bin" : "Global/Water.bin");
    w.level = kSurfaceUnreachable;
    w.base_level = w.level;
    w.target_level = w.level;
    w.no_splash = 0;
    w.palette_flash = 0;
    const std::int16_t bubble[4] = {-2, -2, 2, 2}, player[4] = {-1, -1, 1, 1};
    for (int k = 0; k<4; ++k) {
        w.hitbox_bubble[k] = bubble[k];
        w.hitbox_player[k] = player[k];
    }
    w.sfx_splash = engine.get_sfx("Stage/Splash.wav");
    w.sfx_breathe = engine.get_sfx("Stage/Breathe.wav");
    w.sfx_warning = engine.get_sfx("Stage/Warning.wav");
    w.sfx_drown = engine.get_sfx("Stage/Drown.wav");
    w.sfx_drown_alert = engine.get_sfx("Stage/DrownAlert.wav");
    w.sfx_skim = engine.get_sfx("3K_HCZ/Skim.wav");
    if (engine.check_folder("3K_HCZ1")||engine.check_folder("3K_HCZ2")) {
        w.wake_frames = engine.load_sprite("3K_HCZ/Wake.bin");
    } else if (engine.check_folder("HCZ")==1) {
        w.wake_frames = engine.load_sprite("HCZ/Wake.bin");
        w.big_bubble_frames = engine.load_sprite("HCZ/BigBubble.bin");
        w.sfx_level_l = engine.get_sfx("HCZ/WaterLevel_L.wav");
        w.sfx_level_r = engine.get_sfx("HCZ/WaterLevel_R.wav");
        w.sfx_dna_grab = engine.get_sfx("CPZ/DNAGrab.wav");
        w.sfx_dna_burst = engine.get_sfx("CPZ/DNABurst.wav");
    } else {
        return;
    }
    engine.set_animation(kWakeAnimator, w.wake_frames, 0, true, 0);
}

}  // namespace s3k_water
