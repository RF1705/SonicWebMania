// Sonic 3 & Knuckles (Sonic Origins): the Platform object: a platform that stands, falls, swings, moves along a
// line or a circle, and carries the players that stand on it.
//
// Portable core reconstructed from the behaviour of SonicOrigins.exe (entity 0x148 bytes, static 0x143db4ee8 of 0x80
// bytes: class +0, frames +4, the players' stood positions +8 (four x, y pairs), the sounds +0x28..+0x3a (the pulley's
// +0x34), a pointer +0x48, the chain's first link's distance in 16 px +0x70, the type 12 offsets +0x74, +0x78).
// Origins' Platform grew from Mania's (25 types instead of 16, 22 collision modes instead of 16):
//   0x1aebe0  Update (through 0x1117c0): with the Zone's +0x88c 1 the push masks (+0xc5, +0xc6) cleared; the position
//             the drawn position's whole pixels; with tension (+0x90 1) the stood angle (+0xc0) 4 up to 0x40 while
//             stood (+0xb8 1), else 4 down to 0; the offset (+0xb0, +0xb4) minus the position; the state slot (+0x60).
//             Still there (class +0x3e): not stood, the offset plus the new drawn position's whole pixels, the
//             collision slot (+0x70, when set) unless the state is 0x1ab6d0 or 0x1ac9c0; the position the centre
//             (+0xa0); the children (+0xf0) in the slots after it: an ItemBox not scaled (+0x14) is held (+0x128) at
//             its place relative to the centre around the drawn position with the platform's update range; any
//             other moves by the offset, a Spikes also keeping it (+0x78, +0x7c), a Platform its centre too. Then the
//             animation: with frames of a duration (+0xe4), the collision 0x1a8050 counts the frame down every
//             duration x speed (+0xe0) frames of the Zone's timer (+0x14c) unless it moves forward (the velocity's
//             x for the state 0x1ae750, else the amplitude's x, the other way round with the scene's +0x4c34a8 2),
//             when it animates, as every other collision does; without amplitude y (+0x8a) nothing
//   0x1a4d70  Create (through 0x1a4cc0): active in bounds (4), the amplitude (+0x84, +0x88) shifted down by 10,
//             visible, the Zone's group +0x25e plus one (in game the animation's frame id character '1' to '4'
//             picks +0x25e, +0x25f, +0x25e - 1 or +0x260 + 1), the centre and drawn position at its position,
//             animation 0 at the frame +0x94; then the type (+0x80): the update range and the state (below); the
//             frame past the animation's frame count (+0xe6) goes on to the next animations; in game the hitbox
//             (+0xc8) from the animation (hitbox 1 for a collision but 0 and 4; (-32, -16, 32, -8) without frames
//             or hitbox; the platform collision 8 px deep), the collision slot by +0x95, the children (+0xf0) no
//             tile collision and the update range y at least their distance (the class at 0x143db4e90 measured
//             from its height +0x8c) plus 128 px, the static's +0x48 cleared, active 2 with a ScreenWrap (0x1b1110)
//   0x1ab8b0  State_Fixed: at its centre, the stood angle's Sin256 << 10 down; no velocity
//   0x1acb50  State_Linear: at the centre plus the amplitude times Sin1024(Zone timer x speed (+0x8c) + the rotation
//             (+0x30)), the stood angle's Sin256 << 10 down; the velocity (+0x18, +0x1c) the move
//   0x1a7760  Collision_Platform: the animation's hitbox 0; every player whose +0xe8 is below 5 falling onto it
//             (Player_CheckCollisionPlatform 0x1dfab0), its velocity y less a rise of the platform (a fall upside
//             down, the scene's +0x4c34ac), stands on it (0x1a5f80); else its velocity y stays
//   0x1a5f80  stood: stood 1; a player on the ground (+0x50) newly on it, no sidekick (+0x20c), starts a falling
//             platform's (0x1ab630) timer (+0xbc): 30, 1 for Mighty (+0x1a8 0x10) hammer-dropping (0x1e7c10); it
//             is marked (+0xc4); the first platform under the player this frame keeps its position (the static's
//             stood positions), the others put it there; then moved by the offset's whole pixels (0x2d61d0)
//   0x1a60a0  Draw: the chain (a circling platform with tension, the swings 0x1aded0 and 0x1aad40, type 12, type 23
//             but in 0x1ab950): links from the centre every 1024 << 6 along the angle (+0x28; a circling one Zone
//             timer x speed + 4 x angle), flipped in turn unless +0xf4, rotated half the angle, frame +1, the anchor
//             at the centre frame +2; then the platform at its drawn position (without frames a rectangle 64 x 32
//             of 0x8080a0); then the draw hook 0x1b1230
//   0x1aeb30  StaticUpdate: paused (the scene's +0x42 3) the pulley's sound (+0x34) stopped; else the stood
//             positions cleared
// Not reconstructed: the other states and collisions (their addresses are set, their slots run nothing here: the
// engine's run_state decides), type 23 (ICZ's chain of platforms it makes in the following slots; here a fixed
// platform), StageLoad 0x1aa700 (the zone folder's Platform.bin, the sounds, ICZ's and other zones' settings; the
// engine glue loads the sprites and sounds), Serialize 0x1aa580 (type, amplitude, speed, hasTension, frameID,
// collision, tileOrigin, childCount, angle, chainDir), the editor, the debug names the states store (0x142e8c1d0).
#pragma once

#include <cstdint>

#include "player_state_air.hpp"

namespace s3k_platform {

using s3k_player::StateSlot;
using s3k_player::state_set;
using s3k_player::state_run;

// The states Create sets, by type.
constexpr std::uint64_t kStateFixed = 0x1ab8b0, kStateFall = 0x1ab630, kStateLinear = 0x1acb50,
                        kStateCircular = 0x1aac50, kStateSwing = 0x1aded0, kStateSwingReact = 0x1adfe0,
                        kStateType5 = 0x1aced0, kStateType11 = 0x1acd00, kStateType6 = 0x1ad630,
                        kStateType7Chain = 0x1ae370, kStateType7 = 0x1ae590, kStateType8 = 0x1ad800,
                        kStateType9 = 0x1aca70, kStateType10 = 0x1ab220, kStateType14 = 0x1aad40,
                        kStateType15 = 0x1aac00, kStateType16 = 0x1ab100, kStateType17 = 0x1aaae0,
                        kStateType18 = 0x1ae250, kStateType19 = 0x1ab910, kStateType20 = 0x1ae750,
                        kStateType21 = 0x1aaf50, kStateType24 = 0x1adc50, kStateType23 = 0x1ab950,
                        kStateFalling2 = 0x1ab6d0, kStateHold = 0x1ac9c0;
// The collision slot's states, by collision.
constexpr std::uint64_t kCollisionPlatform = 0x1a7760, kCollisionSolid = 0x1a78a0, kCollisionNone = 0x098b20,
                        kCollisionAnimated = 0x1a8050;
constexpr std::uint64_t kCollisions[22] = {
    0x1a7760, 0x1a78a0, 0x1aa210, 0x1a7670, 0x098b20, 0x1a9150, 0x1a8eb0, 0x1a9420, 0x1a8680, 0x1a9850, 0x1a9850,
    0x1a9850, 0x1a9850, 0x1a9850, 0x1a7de0, 0x1a9660, 0x1a8960, 0x1a8c40, 0x1a8050, 0x1a8050, 0x1a7b20, 0x1a9c30};
constexpr std::uint64_t kHammerDrop = 0x1e7c10;   // Player_State_MightyHammerDrop

struct Hitbox {
    std::int16_t left = 0, top = 0, right = 0, bottom = 0;
};

struct PlatformEntity {
    std::int32_t x = 0, y = 0;                             // +0x8, +0xc
    std::int32_t vel_x = 0, vel_y = 0;                     // +0x18, +0x1c
    std::int32_t update_range_x = 0, update_range_y = 0;   // +0x20, +0x24
    std::int32_t angle = 0;                                // +0x28
    std::int32_t rotation = 0;                             // +0x30
    std::int32_t ground_vel = 0;                           // +0x34
    std::int32_t field_38 = 0;                             // +0x38
    std::uint16_t class_id = 0;                            // +0x3e
    std::uint8_t active = 0;                               // +0x54
    std::uint8_t direction = 0;                            // +0x56
    std::uint8_t draw_group = 0;                           // +0x57
    std::uint8_t draw_fx = 0;                              // +0x5b
    std::uint8_t visible = 0;                              // +0x5d
    StateSlot state;                                       // +0x60
    StateSlot collide;                                     // +0x70
    std::int32_t type = 0;                                 // +0x80
    std::int32_t amplitude_x = 0, amplitude_y = 0;         // +0x84, +0x88
    std::int32_t speed = 0;                                // +0x8c
    std::int32_t has_tension = 0;                          // +0x90
    std::uint8_t frame_id = 0;                             // +0x94
    std::uint8_t collision = 0;                            // +0x95
    std::int32_t tile_origin_x = 0, tile_origin_y = 0;     // +0x98, +0x9c
    std::int32_t center_x = 0, center_y = 0;               // +0xa0, +0xa4
    std::int32_t draw_x = 0, draw_y = 0;                   // +0xa8, +0xac
    std::int32_t offset_x = 0, offset_y = 0;               // +0xb0, +0xb4
    std::int32_t stood = 0;                                // +0xb8
    std::int32_t timer = 0;                                // +0xbc
    std::int32_t stood_angle = 0;                          // +0xc0
    std::uint8_t stood_players = 0;                        // +0xc4
    std::uint8_t push_l = 0, push_r = 0;                   // +0xc5, +0xc6
    Hitbox hitbox;                                         // +0xc8
    std::int32_t anim_frame = 0;                           // +0xd8 (the animator +0xd0's frame)
    std::int16_t anim_speed = 0;                           // +0xe0
    std::uint16_t anim_duration = 0;                       // +0xe4
    std::uint16_t anim_count = 0;                          // +0xe6
    std::uint8_t anim_loop = 0;                            // +0xe8
    std::int32_t child_count = 0;                          // +0xf0
    std::uint8_t chain_dir = 0;                            // +0xf4
};

/** The fields of the entity in a child's slot that the platform reads and writes. */
struct ChildEntity {
    std::int32_t x = 0, y = 0;                             // +0x8, +0xc
    std::int32_t scale_x = 0, scale_y = 0;                 // +0x10, +0x14
    std::int32_t update_range_x = 0, update_range_y = 0;   // +0x20, +0x24
    std::uint16_t class_id = 0;                            // +0x3e
    std::int32_t tile_collisions = 0;                      // +0x48
    std::int32_t field_78 = 0, field_7c = 0;               // +0x78, +0x7c (a Spikes' move)
    std::int32_t field_8c = 0;                             // +0x8c (the class at 0x143db4e90: its height)
    std::int32_t center_x = 0, center_y = 0;               // +0xa0, +0xa4 (a Platform's centre)
};

/** The fields of a player the platform reads and writes. */
struct PlatformPlayer {
    std::int32_t x = 0, y = 0;                             // +0x8, +0xc
    std::int32_t vel_y = 0;                                // +0x1c
    std::int32_t on_ground = 0;                            // +0x50
    std::int8_t field_e8 = 0;                              // +0xe8
    std::uint64_t state = 0;                               // +0xf0 (the state slot's callback)
    std::int32_t character = 0;                            // +0x1a8
    std::int32_t sidekick = 0;                             // +0x20c
};

struct PlatformStatic {
    std::uint16_t class_id = 0;                            // +0
    std::uint16_t frames = 0;                              // +4
    std::int32_t stood_x[4] = {}, stood_y[4] = {};         // +8 + 8 i, +0xc + 8 i
    std::uint16_t sfx_pulley = 0;                          // +0x34
    std::uint64_t field_48 = 0;                            // +0x48
    std::uint8_t chain_start = 0;                          // +0x70
    std::int32_t offset_x = 0, offset_y = 0;               // +0x74, +0x78
};

struct PlatformContext {
    std::uint8_t zone_25e = 0, zone_25f = 0, zone_260 = 0; // the Zone static's draw groups
    std::int32_t zone_timer = 0;                           // Zone +0x14c
    std::int32_t zone_88c = 0;                             // Zone +0x88c
    std::int32_t scene_4c34a8 = 0;                         // the scene's +0x4c34a8
    std::uint8_t floor_mode = 0;                           // the scene's +0x4c34ac (2: upside down)
    std::int32_t in_editor = 0;                            // SceneInfo +0x2c
    std::uint16_t entity_slot = 0;                         // SceneInfo +0x26
    std::uint8_t scene_state = 0;                          // SceneInfo +0x42 (3: paused)
    std::uint16_t item_box_class = 0;                      // ItemBox static +0
    std::uint16_t spikes_class = 0;                        // Spikes static +0
    bool has_tall = false;                                 // the static at 0x143db4e90 exists
    std::uint16_t tall_class = 0;                          // and its class
};

namespace detail {
inline std::int32_t add(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)+static_cast<std::uint32_t>(b));
}
inline std::int32_t sub(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)-static_cast<std::uint32_t>(b));
}
inline std::int32_t mul(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)*static_cast<std::uint32_t>(b));
}
inline std::int32_t shl(std::int32_t a, int n) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a) << n);
}
inline std::int32_t neg(std::int32_t a) { return sub(0, a); }
inline std::int32_t abs32(std::int32_t a) { return a<0 ? neg(a) : a; }
inline std::int32_t whole(std::int32_t a) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a) & 0xffff0000u);
}
/** |a| << n plus 128 px: the update ranges Create gives. */
inline std::int32_t range(std::int32_t a, int n) { return add(shl(abs32(a), n), 0x800000); }
}  // namespace detail

/** The swings' set-up (types 4, 12 and 14): the angle from the timer, the drawn position on the chain. */
template <class Engine>
inline void swing_setup(PlatformEntity& e, const PlatformStatic& s, Engine& eng) {
    using namespace detail;
    e.update_range_x = range(e.amplitude_y, 14);
    e.update_range_y = range(e.amplitude_y, 14);
    eng.set_animation(e, s.frames, 1, true, 0);
    e.amplitude_y = shl(e.amplitude_y, 4);
    const std::int32_t base = shl(e.angle, 2);
    e.ground_vel = base;
    e.angle = add(add(base, 0x100), mul(eng.sin1024(mul(e.timer, e.speed)), e.amplitude_x) >> 14);
    e.draw_x = add(mul(eng.cos1024(e.angle), e.amplitude_y), e.center_x);
    e.draw_y = add(mul(eng.sin1024(e.angle), e.amplitude_y), e.center_y);
}

// 0x1a4d70
template <class Engine>
inline void create(PlatformEntity& e, PlatformStatic& s, const PlatformContext& c, Engine& eng) {
    using namespace detail;
    e.active = 4;
    e.amplitude_x >>= 10;
    e.amplitude_y >>= 10;
    e.visible = 1;
    e.draw_group = static_cast<std::uint8_t>(c.zone_25e+1);
    e.center_x = e.x;
    e.center_y = e.y;
    e.draw_x = e.x;
    e.draw_y = e.y;
    const std::uint8_t frame = e.frame_id;
    eng.set_animation(e, s.frames, 0, true, 0);
    e.anim_frame = e.frame_id;
    if (c.in_editor==0) {
        switch (eng.frame_char(e)) {
            case '1': e.draw_group = c.zone_25e; break;
            case '2': e.draw_group = c.zone_25f; break;
            case '3': e.draw_group = static_cast<std::uint8_t>(c.zone_25e-1); break;
            case '4': e.draw_group = static_cast<std::uint8_t>(c.zone_260+1); break;
            default: break;
        }
    }
    std::uint64_t state = kStateFixed;
    bool fixed_range = false;
    switch (e.type) {
        case 1:
            e.update_range_x = 0x800000;
            e.update_range_y = range(e.amplitude_y, 10);
            e.amplitude_x = 0x3800;
            state = kStateFall;
            break;
        case 2:
            e.update_range_x = range(e.amplitude_x, 10);
            e.update_range_y = range(e.amplitude_y, 10);
            e.rotation = e.angle;
            e.angle = 0;
            state = kStateLinear;
            break;
        case 3:
            e.update_range_x = range(e.amplitude_x, 10);
            e.update_range_y = range(e.amplitude_y, 10);
            state = kStateCircular;
            break;
        case 12:
            e.draw_group = static_cast<std::uint8_t>(e.draw_group+static_cast<std::uint8_t>(e.tile_origin_y >> 16));
            e.timer = 0;
            [[fallthrough]];
        case 4:
            swing_setup(e, s, eng);
            if (e.type==4) {
                state = kStateSwing;
            } else if (e.ground_vel<0) {
                e.draw_x = add(e.draw_x, add(s.offset_x, 0x200000));
                e.draw_y = add(e.draw_y, s.offset_y);
                state = kStateSwingReact;
            } else {
                e.draw_x = add(e.draw_x, sub(static_cast<std::int32_t>(0xffe00000u), s.offset_x));
                e.draw_y = sub(e.draw_y, s.offset_y);
                state = kStateSwingReact;
            }
            break;
        case 14:
            swing_setup(e, s, eng);
            state = kStateType14;
            break;
        case 5:
        case 11:
            e.update_range_x = 0x800000;
            e.update_range_y = 0x800000;
            e.active = 4;
            state = e.type==5 ? kStateType5 : kStateType11;
            break;
        case 6:
            e.update_range_x = 0x800000;
            e.update_range_y = 0x800000;
            if (c.in_editor==0) {
                e.speed = shl(e.speed, 11);
                e.x = add(e.x, 0x8000);
            }
            state = kStateType6;
            break;
        case 13:
            if (e.direction==0) {
                e.draw_x = sub(e.center_x, shl(e.amplitude_x, 9));
                e.draw_y = sub(e.center_y, shl(e.amplitude_y, 9));
            } else {
                e.draw_x = add(e.center_x, shl(e.amplitude_x, 9));
                e.draw_y = add(shl(e.amplitude_y, 9), e.center_y);
            }
            [[fallthrough]];
        case 7:
            e.update_range_x = range(e.amplitude_x, 9);
            e.update_range_y = range(e.amplitude_y, 9);
            if (e.speed<0) e.direction = 1;
            if (e.type==7) {
                if (e.chain_dir!=0) e.field_38 = 0x3e7;
                state = kStateType7Chain;
            } else {
                state = kStateType7;
            }
            break;
        case 8:
        case 9:
        case 10:
            e.amplitude_x = shl(e.amplitude_x, 10);
            e.update_range_x = add(abs32(e.amplitude_x), 0x800000);
            e.update_range_y = add(abs32(e.amplitude_x), 0x800000);
            if (e.type==10) {
                if (e.speed<0) {
                    e.direction = 1;
                    e.speed = neg(e.speed);
                }
                state = kStateType10;
            } else {
                if (e.speed<0) e.direction = 1;
                state = e.type==8 ? kStateType8 : kStateType9;
            }
            break;
        case 15: state = kStateType15; fixed_range = true; break;
        case 16:
            e.update_range_x = 0x800000;
            e.update_range_y = range(e.amplitude_y, 10);
            if (e.speed==0) e.speed = 1;
            e.amplitude_y = shl(e.amplitude_y, 10);
            e.vel_y = shl(e.speed, 16);
            state = kStateType16;
            break;
        case 17: state = kStateType17; fixed_range = true; break;
        case 18:
            e.update_range_x = range(e.amplitude_x, 9);
            e.update_range_y = range(e.amplitude_y, 9);
            e.active = 5;
            state = kStateType18;
            break;
        case 19: state = kStateType19; fixed_range = true; break;
        case 20:
            e.update_range_x = 0x2000000;
            e.update_range_y = 0x2000000;
            e.timer = 8;
            state = kStateType20;
            break;
        case 21:
        case 22:
            e.update_range_x = 0x800000;
            e.update_range_y = range(e.amplitude_y, 9);
            e.active = 5;
            state = kStateType21;
            break;
        case 24: state = kStateType24; fixed_range = true; break;
        case 25: state = 0; break;
        default:   // 0 and the types out of range; type 23 (not reconstructed) too
            fixed_range = true;
            break;
    }
    if (fixed_range) {
        e.update_range_x = 0x800000;
        e.update_range_y = 0x800000;
    }
    state_set(e.state, state, 0);

    std::uint32_t f = frame;
    std::uint16_t anim = 0;
    while (e.anim_count!=0 && f>=e.anim_count) {
        f -= e.anim_count;
        ++anim;
        eng.set_animation(e, s.frames, anim, true, 0);
    }
    e.frame_id = static_cast<std::uint8_t>(f);
    e.anim_frame = static_cast<std::uint8_t>(f);
    if (c.in_editor==1) return;

    if (e.collision!=4) {
        Hitbox h;
        if (s.frames!=0xffff && eng.get_hitbox(e, e.collision!=0 ? 1 : 0, h)) {
            e.hitbox = h;
        } else {
            e.hitbox = Hitbox{-32, -16, 32, -8};
        }
    }
    std::uint64_t collide = e.collision<22 ? kCollisions[e.collision] : kCollisionSolid;
    if (e.collision==0) e.hitbox.bottom = static_cast<std::int16_t>(e.hitbox.top+8);
    if (e.collision==18||e.collision==19) e.anim_loop = static_cast<std::uint8_t>(e.anim_frame);
    state_set(e.collide, collide, 0);

    for (std::int32_t i = 0; i<e.child_count; ++i) {
        const std::uint16_t slot = static_cast<std::uint16_t>(eng.slot_of(e)+i+1);
        ChildEntity& ch = eng.child(slot);
        ch.tile_collisions = 0;
        std::int32_t d;
        if (c.has_tall&&ch.class_id==c.tall_class) {
            d = sub(sub(e.y, shl(ch.field_8c, 16)), ch.y);
            if (d<0) d = add(sub(shl(ch.field_8c, 16), e.y), ch.y);
        } else {
            d = sub(e.y, ch.y);
            if (d<0) d = sub(ch.y, e.y);
        }
        d = add(d, 0x800000);
        if (e.update_range_y<d) e.update_range_y = d;
        eng.child_done(ch);
    }
    s.field_48 = 0;
    if (eng.screen_wrap()) e.active = 2;
}

// 0x1ab8b0
template <class Engine>
inline void state_fixed(PlatformEntity& e, Engine& eng) {
    e.draw_x = e.center_x;
    e.draw_y = e.center_y;
    e.draw_y = detail::add(e.draw_y, detail::shl(eng.sin256(e.stood_angle), 10));
    e.vel_x = 0;
    e.vel_y = 0;
}

// 0x1acb50
template <class Engine>
inline void state_linear(PlatformEntity& e, const PlatformContext& c, Engine& eng) {
    using namespace detail;
    const std::int32_t old_x = e.draw_x, old_y = e.draw_y;
    e.draw_x = add(mul(eng.sin1024(add(mul(c.zone_timer, e.speed), e.rotation)), e.amplitude_x), e.center_x);
    e.draw_y = add(mul(eng.sin1024(add(mul(c.zone_timer, e.speed), e.rotation)), e.amplitude_y), e.center_y);
    e.draw_y = add(e.draw_y, shl(eng.sin256(e.stood_angle), 10));
    e.vel_x = sub(e.draw_x, old_x);
    e.vel_y = sub(e.draw_y, old_y);
}

// 0x1a5f80
template <class Engine, class Player>
inline void handle_stood(PlatformEntity& e, Player& p, std::uint32_t slot, std::uint8_t old, PlatformStatic& s,
                         Engine& eng) {
    PlatformPlayer& q = eng.fields(p);
    e.stood = 1;
    if (q.on_ground==0) return;
    if (!(old >> (slot & 31) & 1) && q.sidekick==0 && e.state.callback==kStateFall && e.timer==0)
        e.timer = q.character==0x10 && q.state==kHammerDrop ? 1 : 30;
    e.stood_players = static_cast<std::uint8_t>(e.stood_players | (1u << (slot & 31)));
    if (s.stood_x[slot]!=0) {
        q.x = s.stood_x[slot];
        q.y = s.stood_y[slot];
    } else {
        s.stood_x[slot] = q.x;
        s.stood_y[slot] = q.y;
    }
    eng.move_player(p, detail::whole(e.offset_x), detail::whole(e.offset_y));
}

// 0x1a7760
template <class Engine>
inline void collision_platform(PlatformEntity& e, PlatformStatic& s, const PlatformContext& c, Engine& eng) {
    const std::uint8_t old = e.stood_players;
    e.stood_players = 0;
    const Hitbox* h = eng.animation_hitbox(e, 0);
    eng.for_each_player([&](auto& p) {
        PlatformPlayer& q = eng.fields(p);
        if (q.field_e8>=5) return;
        const std::uint32_t slot = eng.player_slot(p);
        const std::int32_t vy = q.vel_y;
        if (c.floor_mode==0 ? e.offset_y<0 : e.offset_y>0) q.vel_y = detail::sub(vy, e.offset_y);
        if (eng.check_platform(p, e, h)==1)
            handle_stood(e, p, slot, old, s, eng);
        else
            eng.fields(p).vel_y = vy;
    });
}

// 0x1aebe0
template <class Engine>
inline void update(PlatformEntity& e, PlatformStatic& s, const PlatformContext& c, Engine& eng) {
    using namespace detail;
    if (c.zone_88c==1) {
        e.push_l = 0;
        e.push_r = 0;
    }
    e.x = whole(e.draw_x);
    e.y = whole(e.draw_y);
    if (e.has_tension==1) {
        if (e.stood==1) {
            if (e.stood_angle<0x40) e.stood_angle += 4;
        } else if (e.stood_angle>0) {
            e.stood_angle -= 4;
        }
    }
    e.offset_x = neg(e.x);
    e.offset_y = neg(e.y);
    state_run(e.state, e, eng);
    if (e.class_id==0) return;
    e.stood = 0;
    e.offset_x = add(e.offset_x, whole(e.draw_x));
    e.offset_y = add(e.offset_y, whole(e.draw_y));
    if (e.state.callback!=kStateFalling2&&e.state.callback!=kStateHold&&e.collide.callback!=0)
        state_run(e.collide, e, eng);
    e.x = e.center_x;
    e.y = e.center_y;
    std::uint16_t slot = c.entity_slot;
    for (std::int32_t i = 0; i<e.child_count; ++i) {
        ++slot;
        ChildEntity& ch = eng.child(slot);
        if (ch.class_id==c.item_box_class) {
            if (ch.scale_y==0) {
                eng.hold_item_box(ch, e);
                ch.scale_x = sub(ch.x, e.center_x);
                ch.scale_y = sub(ch.y, e.center_y);
                ch.x = add(ch.scale_x, e.draw_x);
                ch.y = add(e.draw_y, ch.scale_y);
                ch.update_range_x = e.update_range_x;
                ch.update_range_y = e.update_range_y;
            }
        } else {
            ch.x = add(ch.x, e.offset_x);
            ch.y = add(ch.y, e.offset_y);
            if (ch.class_id==c.spikes_class) {
                ch.field_78 = e.offset_x;
                ch.field_7c = e.offset_y;
            } else if (ch.class_id==s.class_id) {
                ch.center_x = add(ch.center_x, e.offset_x);
                ch.center_y = add(ch.center_y, e.offset_y);
            }
        }
        eng.child_done(ch);
    }
    const std::uint16_t duration = e.anim_duration;
    if (duration==0) return;
    if (e.collide.callback==kCollisionAnimated) {
        bool forward;
        if (e.state.callback==kStateType20) {
            forward = e.vel_x>0;
        } else {
            forward = e.amplitude_x>0;
            if (c.scene_4c34a8==2) forward = e.amplitude_x<=0;
        }
        if ((e.amplitude_y >> 16)==0) return;
        if (!forward) {
            const std::int32_t step = mul(c.zone_timer % static_cast<std::int32_t>(duration),
                                          static_cast<std::uint16_t>(e.anim_speed));
            if (step==0) {
                e.anim_frame = sub(e.anim_frame, 1);
                if (e.anim_frame<0) e.anim_frame = static_cast<std::int32_t>(e.anim_count)-1;
            }
            return;
        }
    }
    eng.process_animation(e);
}

// 0x1a60a0
template <class Engine>
inline void draw(PlatformEntity& e, const PlatformStatic& s, const PlatformContext& c, Engine& eng) {
    using namespace detail;
    std::int32_t ang = e.angle;
    bool chain;
    if (e.state.callback==kStateCircular&&e.has_tension==1) {
        ang = add(mul(c.zone_timer, e.speed), shl(e.angle, 2));
        chain = true;
    } else if (e.type==0x17&&e.state.callback!=kStateType23) {
        chain = true;
    } else {
        chain = e.state.callback==kStateSwing||e.state.callback==kStateType14||e.type==12;
    }
    if (chain) {
        const std::uint8_t fx = e.draw_fx;
        e.draw_fx = static_cast<std::uint8_t>(fx | 3);
        std::int32_t n = (e.amplitude_y >> 10)-1;
        std::int32_t dist = static_cast<std::int32_t>(s.chain_start) << 4;
        e.direction = 0;
        e.anim_frame = e.frame_id+1;
        while (n>0) {
            const std::int32_t px = add(mul(eng.cos1024(ang), dist), e.center_x);
            const std::int32_t py = add(mul(eng.sin1024(ang), dist), e.center_y);
            eng.draw_sprite(e, px, py);
            dist = add(dist, 0x400);
            e.rotation = ang >> 1;
            --n;
            if (e.chain_dir==0) e.direction ^= 1;
        }
        e.draw_fx = fx;
        e.anim_frame = e.frame_id+2;
        eng.draw_sprite(e, e.center_x, e.center_y);
        e.anim_frame = e.frame_id;
    }
    if (s.frames==0xffff)
        eng.draw_rect(sub(e.draw_x, 0x200000), sub(e.draw_y, 0x100000), 0x400000, 0x200000, 0x8080a0, 0xff, 0, 0);
    else
        eng.draw_sprite(e, e.draw_x, e.draw_y);
    eng.draw_hook();
}

// 0x1aeb30
template <class Engine>
inline void static_update(PlatformStatic& s, const PlatformContext& c, Engine& eng) {
    if (c.scene_state==3) {
        if (s.sfx_pulley!=0&&eng.sfx_playing(s.sfx_pulley)) eng.stop_sfx(s.sfx_pulley);
        return;
    }
    for (int i = 0; i<4; ++i) {
        s.stood_x[i] = 0;
        s.stood_y[i] = 0;
    }
}

}  // namespace s3k_platform
