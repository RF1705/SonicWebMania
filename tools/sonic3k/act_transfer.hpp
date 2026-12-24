// Sonic 3 & Knuckles (Sonic Origins): an act's players and their companions carried into the next act.
//
// Portable core reconstructed from the behaviour of SonicOrigins.exe:
//   0x1ffd80  the store: the act's active Players, Shields, InvincibleStars, SignPosts, ItemBoxes, Capsules, Animals,
//             SuperFlickies, SuperSparkles and ImageTrails (in that order, up to 288) are moved by -offset, their
//             slots kept in the scene's globals (+0x20) and the entities copied (CopyEntity, API +0x78) into them
//             (+0x4a0, 0x8a0 bytes each); the first Player also keeps the screen's bounds and its camera's
//             position, moved too; player 1's lives, score and shield (+0xd4, +0xd8, +0xe8) are kept
//   0x1fd780  the restore: each kept entity back in its slot (below 28) or in a new one, by its class, moved by
//             +offset; then the camera and the bounds, the Player static's lives, score and shield, and every
//             player standing (State_Ground 0x1ea160)
//   0x276ab0  Angel Island Act 2 taking the players over from Act 1 (S3K_AIZSetup's StaticUpdate 0x276e50 calls it
//             when the scene's +0x4c3418 is 1 and +0x4c3410 2): the restore, the burnt jungle's layers and
//             palette, the time and the checkpoint stats, the players' layers and shields again, players
//             looking up keep looking up, and the S3K_AIZFire that burns the jungle
// The scene's globals are at 0x144000210.
#pragma once

#include <cstdint>

#include "player_state_air.hpp"

namespace s3k_act_transfer {

using s3k_player::StateSlot;
using s3k_player::state_set;

constexpr int kMaxStored = 288;                            // 0x13680 / 0x114
constexpr int kFixedSlots = 0x1c;                           // slots below are kept, the rest made anew
constexpr int kCameraSlot = 0x3c;
constexpr std::uint64_t kStateGround = 0x1ea160;            // Player State_Ground
constexpr std::uint64_t kStateFlickyStored = 0x317f70;      // a SuperFlicky's state while carried over
constexpr std::uint64_t kStateCameraFollow = 0x1c2280;      // Camera's state after the restore (not mode 1)
constexpr std::uint64_t kStateFireWait = 0x2b0fa0;          // S3K_AIZFire State_Wait

/** The classes the store walks, in its order. */
enum Kind { kPlayer, kShield, kInvincibleStars, kSignPost, kItemBox, kCapsule, kAnimals, kSuperFlicky,
            kSuperSparkle, kImageTrail, kKinds };

/** The scene's globals the store and the restore share (0x144000210). */
struct TransferGlobals {
    std::int32_t stored = 0;          // +0x18
    std::int32_t count = 0;           // +0x1c
    std::int32_t slots[kMaxStored]{}; // +0x20
    std::int32_t mode = 0;            // +0x4c3410 (2: the act's end, the whole players kept)
    std::int32_t offset_x = 0;        // +0x4c347c
    std::int32_t offset_y = 0;        // +0x4c3480
    std::int32_t zone_14c = 0;        // +0x4c34a4: the Zone static's timer
    std::int32_t bound_l = 0;         // +0x4c341c (pixels)
    std::int32_t bound_r = 0;         // +0x4c342c
    std::int32_t bound_t = 0;         // +0x4c343c
    std::int32_t bound_b = 0;         // +0x4c344c
    std::int32_t camera_x = 0;        // +0x4c345c
    std::int32_t camera_y = 0;        // +0x4c3460
    std::int32_t lives = 0;           // +0xc3334
    std::int32_t score = 0;           // +0xc332c
    std::int32_t shield = 0;          // +0xc32dc
};

/** An entity the store moves; the special ones' fields are used only for their class. */
struct StoreEntity {
    std::int32_t x = 0, y = 0;        // +0x8, +0xc
    std::int32_t field_38 = 0;        // +0x38 (a SuperFlicky: the SuperFlicky static's +0x4)
    std::uint8_t active = 0;          // +0x54
    std::uint64_t state = 0;          // +0x60 (the state slot's callback)
    std::uint64_t state_rest = 0;     // +0x68 (its timer, its last byte the priority)
    std::uint64_t saved_state = 0;    // +0x70 (a SuperFlicky's state slot kept)
    std::uint64_t saved_rest = 0;     // +0x78
};

/** An ImageTrail: its position and its seven past positions (+0x74..+0xab). */
struct TrailEntity {
    std::int32_t x = 0, y = 0;        // +0x8, +0xc
    std::int32_t x0 = 0, y0 = 0;      // +0x74, +0x78
    std::int32_t x1 = 0, y1 = 0;      // +0x7c, +0x80
    std::int32_t x2 = 0, y2 = 0;      // +0x84, +0x88
    std::int32_t x3 = 0, y3 = 0;      // +0x8c, +0x90
    std::int32_t x4 = 0, y4 = 0;      // +0x94, +0x98
    std::int32_t x5 = 0, y5 = 0;      // +0x9c, +0xa0
    std::int32_t x6 = 0, y6 = 0;      // +0xa4, +0xa8
};

/** Player 1's part the store keeps. */
struct LeadPlayer {
    std::int32_t lives = 0;           // +0xd4
    std::int32_t score = 0;           // +0xd8
    std::int8_t shield = 0;           // +0xe8
    std::int32_t stat_390 = 0, stat_394 = 0, stat_398 = 0;   // +0x390, +0x394, +0x398
    std::uint8_t stat_39c = 0, stat_39d = 0, stat_39e = 0, stat_39f = 0, stat_3a0 = 0, stat_3a1 = 0;   // +0x39c..+0x3a1
};

struct StoreScreen { std::int32_t x = 0, y = 0, w = 0, h = 0; };   // screen 0 (+0x96000..+0x9600c)
struct Position { std::int32_t x = 0, y = 0; };                    // a camera (+0x8, +0xc)

// 0x1ffd80. Engine: for_each_active(Kind, F) with F(StoreEntity&) for every kind but kImageTrail (F(TrailEntity&))
// returning false to leave the loop (API +0x18, no loop for a missing class); std::uint16_t slot_of(e) (+0x40);
// copy_out(index, e) (CopyEntity, +0x78, to the globals' +0x4a0 + index * 0x8a0); Position* camera_of(e) (+0x130,
// null without one); LeadPlayer& lead() (GetEntity(0)); std::int16_t flicky_4() (the SuperFlicky static's +0x4,
// 0 without the class: then +0x38 is left as it is) with has_flicky().
template <class Engine>
inline void store(TransferGlobals& g, std::int32_t ox, std::int32_t oy, std::int32_t zone_14c,
                  const StoreScreen& screen, Engine& eng) {
    g.offset_x = ox;
    g.offset_y = oy;
    g.zone_14c = zone_14c;
    int n = 0;
    bool first = true;
    const std::int32_t px = static_cast<std::int16_t>(static_cast<std::uint32_t>(ox)>>16);
    const std::int32_t py = static_cast<std::int16_t>(static_cast<std::uint32_t>(oy)>>16);
    auto sub = [](std::int32_t a, std::int32_t b) {
        return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)-static_cast<std::uint32_t>(b));
    };
    auto add = [](std::int32_t a, std::int32_t b) {
        return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)+static_cast<std::uint32_t>(b));
    };
    auto keep = [&](auto& e) {
        g.slots[n] = eng.slot_of(e);
        eng.copy_out(n, e);
        ++n;
    };
    eng.for_each_active(kPlayer, [&](StoreEntity& e) {
        if (n>=kMaxStored) return false;
        e.x = sub(e.x, ox);
        e.y = sub(e.y, oy);
        keep(e);
        if (first) {
            g.bound_l = sub(screen.x, px);
            g.bound_r = sub(add(screen.x, screen.w), px);
            g.bound_t = sub(screen.y, py);
            g.bound_b = sub(add(screen.y, screen.h), py);
            if (Position* cam = eng.camera_of(e)) {
                g.camera_x = sub(cam->x, ox);
                g.camera_y = sub(cam->y, oy);
            }
        }
        first = false;
        return true;
    });
    for (Kind k : {kShield, kInvincibleStars, kSignPost, kItemBox, kCapsule, kAnimals}) {
        eng.for_each_active(k, [&](StoreEntity& e) {
            if (n>=kMaxStored) return false;
            e.x = sub(e.x, ox);
            e.y = sub(e.y, oy);
            keep(e);
            return true;
        });
    }
    eng.for_each_active(kSuperFlicky, [&](StoreEntity& e) {
        if (n>=kMaxStored) return false;
        e.x = sub(e.x, ox);
        e.y = sub(e.y, oy);
        e.saved_state = e.state;
        e.saved_rest = e.state_rest;
        StateSlot slot{e.state, static_cast<std::int32_t>(e.state_rest), static_cast<std::uint8_t>(e.state_rest>>56)};
        if (state_set(slot, kStateFlickyStored)) {
            e.state = slot.callback;
            e.state_rest &= ~std::uint64_t{0xffffffff};   // the timer cleared; the priority was 0
        }
        if (eng.has_flicky()) e.field_38 = eng.flicky_4();
        keep(e);
        e.active = 0;
        return true;
    });
    eng.for_each_active(kSuperSparkle, [&](StoreEntity& e) {
        if (n>=kMaxStored) return false;
        e.x = sub(e.x, ox);
        e.y = sub(e.y, oy);
        keep(e);
        return true;
    });
    eng.for_each_active(kImageTrail, [&](TrailEntity& e) {
        if (n>=kMaxStored) return false;
        // The trail's own position is moved twice.
        e.x = sub(sub(e.x, ox), ox);
        e.y = sub(sub(e.y, oy), oy);
        std::int32_t* xs[] = {&e.x6, &e.x5, &e.x4, &e.x3, &e.x2, &e.x1, &e.x0};
        std::int32_t* ys[] = {&e.y6, &e.y5, &e.y4, &e.y3, &e.y2, &e.y1, &e.y0};
        for (int k = 0; k<7; ++k) {
            *xs[k] = sub(*xs[k], ox);
            *ys[k] = sub(*ys[k], oy);
        }
        keep(e);
        return true;
    });
    const LeadPlayer& lead = eng.lead();
    g.lives = lead.lives;
    g.score = lead.score;
    g.shield = lead.shield;
    g.count = n;
    g.stored = 1;
}

/** An entity the restore makes again: the fields read from the kept copy and written to the new one. */
struct RestoreEntity {
    std::int32_t x = 0, y = 0;        // +0x8, +0xc
    std::uint16_t class_id = 0;       // +0x3e
    std::uint8_t draw_group = 0;      // +0x57
    std::int32_t type = 0;            // +0x70 (a SignPost's and an ItemBox's; a SignPost reads its low byte)
    std::int32_t shield_frame = 0;    // +0x90 (a Shield's animator +0x88)
    std::uint16_t shield_anim = 0;    // +0x94
    std::uint8_t shield = 0;          // +0xe8 (a Player's)
    StateSlot capsule_state;          // +0x110 (a Capsule's)
    std::int32_t capsule_12c = 0;     // +0x12c
    std::int32_t anim_frame = 0;      // +0x140 (a Player's animator +0x138)
    std::uint16_t anim = 0;           // +0x144
    std::uint16_t anim_speed = 0;     // +0x148
    std::int32_t capsule_158 = 0;     // +0x158
    std::uint16_t ani_frames = 0;     // +0x190 (a Player's sprites)
};

struct RestoreCamera {
    std::int32_t x = 0, y = 0;        // +0x8, +0xc
    StateSlot state;                  // +0x60
    std::uint64_t target = 0;         // +0x70 (a pointer)
    std::int32_t bound_l = 0;         // +0xf4 (pixels)
    std::int32_t bound_r = 0;         // +0xf8
    std::int32_t bound_t = 0;         // +0xfc
    std::int32_t bound_b = 0;         // +0x100
};

struct RestorePlayer {
    std::int32_t on_ground = 0;       // +0x50
    StateSlot state;                  // +0xf0
    std::uint64_t camera = 0;         // +0x130 (a pointer)
    std::int32_t field_1e0 = 0;       // +0x1e0
};

/** The Zone static's part (0x143db5ce0), screen 0's. */
struct RestoreZone {
    std::int32_t camera_l = 0;        // +0x150 (pixels)
    std::int32_t camera_r = 0;        // +0x160
    std::int32_t camera_t = 0;        // +0x170
    std::int32_t camera_b = 0;        // +0x180
    std::int32_t player_l = 0;        // +0x190 (16.16)
    std::int32_t player_r = 0;        // +0x1a0
    std::int32_t player_t = 0;        // +0x1b0
    std::int32_t player_b = 0;        // +0x1c0
    std::int32_t death = 0;           // +0x1d0
    std::int32_t right_on = 0;        // +0x1f0
    std::int32_t field_224 = 0;       // +0x224
    std::uint8_t group_25e = 0;       // +0x25e
    std::uint8_t group_260 = 0;       // +0x260
};

struct RestoreContext {
    std::uint16_t player_class = 0, shield_class = 0, signpost_class = 0, itembox_class = 0, capsule_class = 0;
    std::uint16_t shield_frames = 0;  // Shield static +0x4
    RestoreZone* zone = nullptr;
    std::int32_t* camera_max_x = nullptr;   // Camera static +0x4
    std::int32_t* camera_max_y = nullptr;   // +0x8
    std::int32_t* lives = nullptr;    // Player static +0x1230
    std::int32_t* score = nullptr;    // +0x1234
    std::int32_t* shield = nullptr;   // +0x122c
};

// 0x1fd780. Engine: RestoreEntity& entity(slot) (GetEntity, +0x38); RestoreEntity& create() (CreateEntity of no
// class at 0, 0, +0x70); RestoreEntity& kept(index); copy_player(e, kept) (0x1708e0: the whole player but the
// header's padding); copy_header(e, kept) (0x1fc970: +0..+0x5e); copy_shield_body(e, kept) (+0x60..+0x84,
// +0x88..+0xc7); copy_entity(e, kept) (CopyEntity, +0x78); set_animation(e, frames, anim, force, frame) on a
// Player's animator +0x138; set_shield_animation(e, frames, anim, force, frame) on a Shield's +0x88;
// shield_restore(e) (0x1e3040); signpost_create(e, type) (0x1f4600); itembox_create(e, type) (0x1d1d40);
// capsule_create(e, int*) (0x1c2d10) and capsule_1c5200(e); clear_kept(bytes) (the memset of +0x4a0);
// RestorePlayer& player(slot), RestoreCamera& camera(slot); camera_hook(cam) (0x98b20, nothing);
// for_each_player(F) with F(RestorePlayer&) (API +0x20). Every engine call that changes an entity reloads it.
template <class Engine>
inline void restore(TransferGlobals& g, const RestoreContext& c, std::int32_t ox, std::int32_t oy,
                    std::int32_t mode_224, Engine& eng) {
    auto add = [](std::int32_t a, std::int32_t b) {
        return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)+static_cast<std::uint32_t>(b));
    };
    for (int k = 0; k<g.count; ++k) {
        const int slot = g.slots[k];
        RestoreEntity& e = slot<kFixedSlots ? eng.entity(static_cast<std::uint16_t>(slot)) : eng.create();
        RestoreEntity& s = eng.kept(k);
        const std::uint16_t cls = s.class_id;
        if (cls==c.player_class) {
            if (g.mode!=2) {
                e.shield = s.shield;
                eng.shield_restore(e);
            } else {
                eng.copy_player(e, s);
                eng.set_animation(e, s.ani_frames, s.anim, false, s.anim_frame);
                e.anim_speed = s.anim_speed;
                eng.shield_restore(e);
            }
        } else if (cls==c.shield_class) {
            if (g.mode==2) {
                eng.copy_header(e, s);
                eng.copy_shield_body(e, s);
                // The original compares the animation just copied with the kept one: always the same here.
            } else {
                eng.set_shield_animation(e, c.shield_frames, s.shield_anim, true, s.shield_frame);
            }
        } else {
            eng.copy_entity(e, s);
        }
        e.x = add(s.x, ox);
        e.y = add(s.y, oy);
        const std::uint8_t group = e.draw_group;
        if (e.class_id==c.signpost_class) {
            eng.signpost_create(e, static_cast<std::uint8_t>(e.type));
            e.draw_group = static_cast<std::uint8_t>(c.zone->group_260-1);
        }
        if (e.class_id==c.itembox_class) {
            eng.itembox_create(e, e.type);
            e.draw_group = group;
        }
        if (e.class_id==c.capsule_class) {
            std::int32_t zero = 0;
            eng.capsule_create(e, &zero);
            state_set(e.capsule_state, 0);
            e.capsule_12c = 0x80000;
            state_set(e.capsule_state, 0);
            e.capsule_158 = 1;
            e.draw_group = c.zone->group_25e;
            eng.capsule_1c5200(e);
        }
    }
    eng.clear_kept(g.count*0x114);   // a count of qwords taken as bytes: an eighth of the copies
    RestoreZone& z = *c.zone;
    z.field_224 = mode_224;
    if (mode_224==1) {
        RestorePlayer& lead = eng.player(0);
        RestoreCamera& cam = eng.camera(kCameraSlot);
        const std::int32_t px = static_cast<std::int16_t>(static_cast<std::uint32_t>(ox)>>16);
        const std::int32_t py = static_cast<std::int16_t>(static_cast<std::uint32_t>(oy)>>16);
        cam.bound_l = add(g.bound_l, px);
        cam.bound_r = add(g.bound_r, px);
        cam.bound_t = add(g.bound_t, py);
        cam.bound_b = add(g.bound_b, py);
        cam.x = add(g.camera_x, ox);
        cam.y = add(g.camera_y, oy);
        if (g.mode==1) {
            lead.camera = 0;
            state_set(cam.state, 0);
            cam.target = 0;
            z.player_l = static_cast<std::int32_t>(static_cast<std::uint32_t>(cam.bound_l)<<16);
            z.camera_r = cam.bound_r;
            z.player_r = static_cast<std::int32_t>(static_cast<std::uint32_t>(cam.bound_r)<<16);
            z.right_on = 1;
            *c.camera_max_x = 0x80000;
            *c.camera_max_y = 0x40000;
        } else {
            z.camera_l = cam.bound_l;
            z.player_l = static_cast<std::int32_t>(static_cast<std::uint32_t>(cam.bound_l)<<16);
            z.camera_r = cam.bound_r;
            z.player_r = static_cast<std::int32_t>(static_cast<std::uint32_t>(cam.bound_r)<<16);
            z.camera_t = cam.bound_t;
            z.player_t = static_cast<std::int32_t>(static_cast<std::uint32_t>(cam.bound_t)<<16);
            z.camera_b = cam.bound_b;
            z.player_b = static_cast<std::int32_t>(static_cast<std::uint32_t>(cam.bound_b)<<16);
            z.death = z.player_b;
            state_set(cam.state, kStateCameraFollow);
            eng.camera_hook(cam);
        }
    }
    *c.lives = g.lives;
    *c.score = g.score;
    *c.shield = g.shield;
    g.count = 0;
    eng.for_each_player([&](RestorePlayer& p) {
        p.on_ground = 1;
        p.field_1e0 = 1;
        state_set(p.state, kStateGround);
    });
}

/** A player whose collision layers and shield the takeover sets again. */
struct TakeoverLayers {
    std::uint8_t collision_layers = 0;   // +0x58
    std::int32_t field_cc = 0;        // +0xcc
};

/** A player the takeover looks at: one looking up (animation 3) keeps its last frame. */
struct TakeoverPlayer {
    std::uint16_t anim_frame_count = 0;  // +0x14e (the animator's frame count)
    std::uint16_t anim = 0;           // +0x144
    std::uint16_t ani_frames = 0;     // +0x190
};

/** The checkpoint and the time the takeover writes. */
struct TakeoverState {
    std::uint8_t time[3]{};           // the scene's +0xc3320, +0xc3324, +0xc3328 (low bytes): minutes, seconds, centi
    std::uint8_t* starpost_time = nullptr;   // StarPost static +0x3c..+0x3e
    std::uint8_t* scene_minutes = nullptr;   // SceneInfo +0x46
    std::uint8_t* scene_seconds = nullptr;   // +0x45
    std::uint8_t* scene_centi = nullptr;     // +0x44
    std::int32_t* starpost_stats = nullptr;  // StarPost static +0x4c..+0x6c (nine)
    std::int32_t* setup_c9c = nullptr;       // S3K_AIZSetup static +0xc9c
    std::uint8_t zone_240 = 0;               // Zone static +0x240: the foreground's collision layers
    std::uint16_t fx_ani_frames = 0;         // FXAniTiles static +0x4
};

// 0x276ab0. Engine as restore's, and: tile_layer_group(layer, group) (GetTileLayer, +0x3d8, its +0x1);
// copy_palette(src bank, src index, dst bank, dst index, count) (+0x290); setup_animation(frames, anim, force,
// frame) on the S3K_AIZSetup static's animator +0x8 (+0x388); draw_ani_tiles(tile) (+0x318 with that animator);
// LeadPlayer* lead_entity() (GetEntity(0), null if none); for_each_player_layers(F) with F(TakeoverLayers&) (API
// +0x20 over Players) and shield_restore_layers(p) (0x1e3040); for_each_title_card(F) with F(std::uint8_t& field_84);
// for_each_looking_player(F) with F(TakeoverPlayer&) (API +0x20 over Players) and player_animation(p, frames,
// anim, force, frame) (+0x388 on +0x138); create_fire(x, y) (CreateEntity of S3K_AIZFire, +0x70) returning its
// state slot and active.
template <class Engine>
inline void aiz2_takeover(TransferGlobals& g, const RestoreContext& c, TakeoverState& t, Engine& eng) {
    restore(g, c, 0, 0, 1, eng);
    eng.tile_layer_group(2, 1);
    eng.tile_layer_group(4, 0);
    eng.copy_palette(2, 0x80, 0, 0x80, 0x40);
    eng.setup_animation(t.fx_ani_frames, 8, false, 0);
    eng.draw_ani_tiles(0x2ec);
    *t.setup_c9c = 1;
    t.starpost_time[0] = t.time[0];
    *t.scene_minutes = t.time[0];
    t.starpost_time[1] = t.time[1];
    *t.scene_seconds = t.time[1];
    t.starpost_time[2] = t.time[2];
    *t.scene_centi = t.time[2];
    if (const LeadPlayer* p = eng.lead_entity()) {
        t.starpost_stats[0] = p->stat_390;
        t.starpost_stats[1] = p->stat_394;
        t.starpost_stats[2] = p->stat_398;
        t.starpost_stats[3] = p->stat_39c;
        t.starpost_stats[4] = p->stat_39d;
        t.starpost_stats[5] = p->stat_39e;
        t.starpost_stats[6] = p->stat_39f;
        t.starpost_stats[7] = p->stat_3a0;
        t.starpost_stats[8] = p->stat_3a1;
    }
    eng.for_each_player_layers([&](TakeoverLayers& p) {
        p.collision_layers = t.zone_240;
        p.field_cc = 0;
        eng.shield_restore_layers(p);
    });
    eng.for_each_title_card([&](std::uint8_t& field_84) { field_84 = 0; });
    eng.for_each_looking_player([&](TakeoverPlayer& p) {
        if (p.anim!=3) return;
        eng.player_animation(p, p.ani_frames, 3, true, static_cast<std::int32_t>(p.anim_frame_count)-1);
    });
    auto fire = eng.create_fire(0, 0x2b00000);
    state_set(*fire.state, kStateFireWait);
    *fire.active = 2;
}

}  // namespace s3k_act_transfer
