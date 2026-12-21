#pragma once
// Sonic 3 & Knuckles (Origins) BoundsMarker object, reconstructed from the behaviour of SonicOrigins.exe:
// Create 0x1c0530, Update 0x1c15a0, LateUpdate (the thunk 0x1bf5f0: the state slot, only while it holds
// State_Restore), the states State_Init 0x1c0d90, State_Apply 0x1c0d00 and State_Restore 0x1c0dd0 (their
// debug names), the bounds a marker sets for one player 0x1bf630, the exit check 0x1bfe20 and the functions
// other objects call: ApplyAllBounds 0x1bfb40, Restore 0x1bfc20, ReleaseLock 0x1c0210, OpenLock 0x1c03a0 and
// the nearest marker 0x1c0a20. The StageLoad 0x1c0cd0 lies in the executable's protected code and is not
// reconstructed; the Draw 0x1c06d0 (debug lines) and the editor functions are not either.
//
// A marker narrows the Zone static's camera bounds and the players' bounds for each player that passes it
// (per entity slot): its type sets the bottom (Any Y, Above Y) or the top (Below Y, Below Y Any) bound to the
// marker's height, lockLeft and lockRight close the sides. When it leaves every player's screen it restores
// the bounds it found (at once, or step by step in State_Restore), deactivates or destroys itself, or keeps
// them, as onExit says.
//
// Engine requirements (template parameter):
//   template <class F> void for_each_player(F f);           // API +0x20 over the Player class, f(BoundsPlayer&)
//   template <class F> void for_each_marker(bool active, F f);  // API +0x18 (active) or +0x20, f(BoundsMarker&)
//   std::uint16_t slot_of(BoundsPlayer&);                    // API +0x40
//   BoundsPlayer* player_at(std::uint16_t slot);             // API +0x38
//   void check_on_screen(BoundsMarker&);                     // API +0x88 (&position, &updateRange), result unused
//   void destroy(BoundsMarker&);                             // API +0x60 (self, 0, 0)
//   void run_state(BoundsMarker&, std::uint64_t callback);   // a state of the slot +0x60
//   std::int32_t layer_width(std::uint16_t layer);           // API +0x3d8: the layer's width in tiles
#include <cstdint>
#include "camera.hpp"

namespace s3k_bounds {

using s3k_camera::CameraScreen;
using s3k_player::StateSlot;
using s3k_player::state_set;

constexpr std::uint64_t kStateInit = 0x1c0d90;     // State_Init
constexpr std::uint64_t kStateApply = 0x1c0d00;    // State_Apply
constexpr std::uint64_t kStateRestore = 0x1c0dd0;  // State_Restore
constexpr std::uint64_t kPlayerFlyIn = 0x1e89e0;   // the player state the markers leave alone

// The player states 0x1df450 refuses (a player that cannot act), as player_input.hpp lists them.
constexpr std::uint64_t kCannotAct[] = {0x1e7bf0, 0x1e7ac0, 0x1e7f80, 0x1ea790, 0x1e89e0, 0x1eb890, 0x1ec280};

enum Type : std::uint8_t { kAnyY = 0, kAboveY = 1, kBelowY = 2, kBelowYAny = 3 };
enum Align : std::uint8_t { kAlignPlayer = 0, kAlignCameraLeft = 1, kAlignCameraRight = 2 };
enum Lock : std::int32_t { kNoLock = 0, kLockAtBoundary = 1, kLockWithCamera = 2, kLockAtScreenSize = 3 };
enum OnExit : std::uint8_t { kRestore = 0, kDeactivate = 1, kDestroy = 2, kKeep = 3 };

inline std::int32_t add32(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)+static_cast<std::uint32_t>(b));
}
inline std::int32_t sub32(std::int32_t a, std::int32_t b) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)-static_cast<std::uint32_t>(b));
}
inline std::int32_t shl32(std::int32_t a, int n) {return static_cast<std::int32_t>(static_cast<std::uint32_t>(a)<<n);}
// The integer part of a 16.16 value (its high word, signed).
inline std::int32_t hi(std::int32_t v) {return static_cast<std::int16_t>(static_cast<std::uint32_t>(v)>>16);}
inline std::int32_t abs_diff(std::int32_t a, std::int32_t b) {
    const std::int32_t d = sub32(a, b);
    return d<0 ? sub32(b, a) : d;
}
// Half a size, rounded toward zero (the original's signed division by 2).
inline std::int32_t half(std::int32_t v) {return v/2;}

/** The camera of a player (+0x130). */
struct BoundsCamera {
    std::int32_t screen = 0;           // +0x78
    std::int32_t bound_l = 0, bound_r = 0, bound_t = 0, bound_b = 0;   // +0xf4..+0x100 (pixels)
};

/** The player fields the markers read. */
struct BoundsPlayer {
    std::int32_t x = 0, y = 0;         // +0x8, +0xc
    std::uint16_t class_id = 0;        // +0x3e
    std::uint64_t state = 0;           // +0xf0
    BoundsCamera* camera = nullptr;    // +0x130
    std::uint16_t screen = 0;          // +0x196 (the player's screen)
    std::int32_t sidekick = 0;         // +0x20c
    std::uint8_t field_2fc = 0;        // +0x2fc
};

/** The Zone static's bounds (0x143db5ce0), per player slot: the cameras' (pixels), the players' (16.16),
 *  the death bound and whether each player bound is in force. */
struct BoundsZone {
    std::int32_t camera_l[4] = {}, camera_r[4] = {}, camera_t[4] = {}, camera_b[4] = {};   // +0x150..+0x18c
    std::int32_t player_l[4] = {}, player_r[4] = {}, player_t[4] = {}, player_b[4] = {};   // +0x190..+0x1cc
    std::int32_t death[4] = {};                                                            // +0x1d0
    std::int32_t active_l[4] = {}, active_r[4] = {}, active_t[4] = {}, active_b[4] = {};   // +0x1e0..+0x21c
    std::uint16_t fg_layer = 0;        // +0x244 (the layer OpenLock measures)
    std::uint8_t draw_group = 0;       // +0x262
};

struct BoundsMarker {
    std::int32_t x = 0, y = 0;         // +0x8, +0xc
    std::int32_t range_x = 0, range_y = 0;  // +0x20, +0x24 (update range)
    std::uint8_t active = 0;           // +0x54
    std::uint8_t draw_group = 0;       // +0x57
    std::uint8_t visible = 0;          // +0x5d
    StateSlot state;                   // +0x60
    std::uint8_t type = 0;             // +0x90
    std::uint8_t align_from = 0;       // +0x91
    std::int32_t width = 0;            // +0x94 (pixels in the scene; half the width, 16.16, once created)
    std::int32_t offset = 0;           // +0x98 (pixels)
    std::int32_t restore_spd_x = 0, restore_spd_y = 0;   // +0x9c, +0xa0 (16.16)
    std::int32_t lock_left = 0;        // +0xa4
    std::int32_t lock_right = 0;       // +0xa8
    std::int32_t vs_disable = 0;       // +0xac
    std::int32_t deactivated = 0;      // +0xb0
    // What the marker found, per player, to restore: the Zone's death bound, camera bounds and active flags.
    std::int32_t saved_death[4] = {};      // +0xb4
    std::int32_t saved_camera_t[4] = {};   // +0xc4
    std::int32_t saved_camera_b[4] = {};   // +0xd4
    std::int32_t saved_camera_l[4] = {};   // +0xe4
    std::int32_t saved_camera_r[4] = {};   // +0xf4
    std::int32_t saved_active_t[4] = {};   // +0x104
    std::int32_t saved_active_b[4] = {};   // +0x114
    std::int32_t saved_active_l[4] = {};   // +0x124
    std::int32_t saved_active_r[4] = {};   // +0x134
    std::int32_t restored[4] = {};         // +0x144 (State_Restore: this player's bounds are back)
    std::int32_t locked_l[4] = {};         // +0x154 (the left lock is set for this player)
    std::int32_t locked_r[4] = {};         // +0x164
    std::int32_t has_saved = 0;            // +0x174
    std::int32_t applied[4] = {};          // +0x178 (the marker's bounds are in force for this player)
    std::int32_t destroy_restored = 0;     // +0x188 (destroyed once State_Restore is done)
    std::uint8_t on_exit = 0;              // +0x18c
    std::int32_t restore_accel_x = 0, restore_accel_y = 0;   // +0x190, +0x194 (pixels once created)
    std::int32_t was_applied = 0;          // +0x198
    std::int32_t scene_width = 0;          // +0x19c (the width as the scene gives it, or half of it in 16.16)
    std::int32_t parameter = 0;            // +0x1a0
};

// 0x1df450: whether a player can act (a player, alive and in none of the states above).
inline bool can_act(const BoundsPlayer& p, std::uint16_t player_class) {
    if (p.class_id!=player_class||p.field_2fc!=0) return false;
    for (std::uint64_t s : kCannotAct)
        if (p.state==s) return false;
    return true;
}

// The Zone's bounds of player i back to what the marker found.
inline void restore_player(BoundsMarker& m, BoundsZone& z, int i) {
    z.camera_t[i] = m.saved_camera_t[i];
    z.camera_b[i] = m.saved_camera_b[i];
    z.camera_l[i] = m.saved_camera_l[i];
    z.camera_r[i] = m.saved_camera_r[i];
    z.active_t[i] = m.saved_active_t[i];
    z.active_b[i] = m.saved_active_b[i];
    z.active_l[i] = m.saved_active_l[i];
    z.active_r[i] = m.saved_active_r[i];
    z.death[i] = m.saved_death[i];
}

inline void sync_camera(BoundsCamera* cam, const BoundsZone& z, int i) {
    cam->bound_l = z.camera_l[i];
    cam->bound_r = z.camera_r[i];
    cam->bound_t = z.camera_t[i];
    cam->bound_b = z.camera_b[i];
}

// 0x1bf630: the marker's bounds for one player (by its entity slot), the camera's own bounds too with
// set_camera. Only for a player that can act, with a camera, not a sidekick and not flying in.
template <class Engine>
inline void apply(BoundsMarker& m, BoundsPlayer& p, bool set_camera, BoundsZone& z, const CameraScreen* screens,
                  std::uint16_t player_class, Engine& e) {
    BoundsCamera* cam = p.camera;
    const int i = e.slot_of(p);
    if (!can_act(p, player_class)||cam==nullptr||p.sidekick!=0||p.state==kPlayerFlyIn) return;
    if (i>=4) return;   // the original's arrays hold four players
    bool in = m.applied[i]!=0;
    const std::int32_t mx = hi(m.x);
    const std::int32_t w = static_cast<std::int16_t>(static_cast<std::uint32_t>(m.width)>>16);
    switch (m.align_from) {
    case kAlignCameraLeft: {
        const std::int32_t sx = screens[cam->screen].x;
        if (sx>=mx-w && sx<mx+w) in = true;
        break;
    }
    case kAlignCameraRight: {
        const std::int32_t sx = add32(screens[cam->screen].x, screens[cam->screen].w);
        if (sx<=mx+w && sx>mx-w) in = true;
        break;
    }
    default:
        in = abs_diff(m.x, p.x)<m.width;
        break;
    }
    if (!in) goto camera;
    switch (m.type) {
    case kAnyY:
        z.camera_b[i] = hi(m.y);
        z.player_b[i] = m.y;
        z.death[i] = m.y;
        break;
    case kAboveY:
        if (p.y>=sub32(m.y, shl32(m.offset, 16))) {in = false;goto flag;}
        z.camera_b[i] = m.y>>16;
        z.player_b[i] = m.y;
        z.death[i] = m.y;
        break;
    case kBelowY:
        if (p.y<=add32(shl32(m.offset, 16), m.y)) {in = false;goto flag;}
        z.player_t[i] = m.y;
        z.camera_t[i] = m.y>>16;
        break;
    case kBelowYAny:
        z.player_t[i] = m.y;
        z.camera_t[i] = m.y>>16;
        break;
    default:
        break;
    }
    switch (m.lock_left) {
    case kLockAtBoundary:
        if (m.locked_l[i]==0) {
            const std::int32_t l = sub32(m.x, m.width);
            z.player_l[i] = l;
            z.camera_l[i] = l>>16;
            cam->bound_l = l>>16;
            m.locked_l[i] = 1;
            z.active_l[i] = 1;
        }
        break;
    case kLockWithCamera: {
        const std::int32_t sx = screens[cam->screen].x;
        if (sx>=z.camera_l[i]) {
            z.camera_l[i] = sx;
            z.player_l[i] = shl32(z.camera_l[i], 16);
            m.locked_l[i] = 1;
            z.active_l[i] = 1;
        }
        break;
    }
    case kLockAtScreenSize:
        if (m.locked_l[i]==0) {
            z.camera_l[i] = sub32(mx, half(screens[cam->screen].w));
            z.active_l[i] = 1;
            m.locked_l[i] = 1;
        }
        break;
    default:
        break;
    }
    switch (m.lock_right) {
    case kLockAtBoundary:
        if (m.locked_r[i]==0) {
            const std::int32_t r = add32(m.x, m.width);
            z.player_r[i] = r;
            z.camera_r[i] = r>>16;
            m.locked_r[i] = 1;
            z.active_r[i] = 1;
        }
        break;
    case kLockWithCamera: {
        const std::int32_t sx = add32(screens[cam->screen].w, screens[cam->screen].x);
        if (sx<=z.camera_r[i]) {
            z.camera_r[i] = sx;
            z.player_r[i] = shl32(z.camera_r[i], 16);
            m.locked_r[i] = 1;
            z.active_r[i] = 1;
        }
        break;
    }
    case kLockAtScreenSize:
        if (m.locked_r[i]==0) {
            z.camera_r[i] = add32(half(screens[cam->screen].w), mx);
            z.active_r[i] = 1;
            m.locked_r[i] = 1;
        }
        break;
    default:
        break;
    }
flag:
    m.applied[i] = in ? 1 : 0;
    if (in) m.was_applied = 1;
camera:
    if (set_camera&&p.camera!=nullptr) sync_camera(p.camera, z, i);
}

// 0x1bfb40: ApplyAllBounds: every marker's bounds for the player (a player that can act, or the debug
// mode's object), unless a sidekick or flying in.
template <class Engine>
inline void apply_all(BoundsPlayer& p, bool set_camera, BoundsZone& z, const CameraScreen* screens,
                      std::uint16_t player_class, std::uint16_t debug_class, Engine& e) {
    e.slot_of(p);
    if (!can_act(p, player_class)&&p.class_id!=debug_class) return;
    if (p.sidekick!=0||p.state==kPlayerFlyIn) return;
    e.for_each_marker(false, [&](BoundsMarker& m) {apply(m, p, set_camera, z, screens, player_class, e);});
}

// 0x1bfc20: Restore: step by step (State_Restore), or at once for every player.
template <class Engine>
inline void restore(BoundsMarker& m, bool smooth, BoundsZone& z, Engine& e) {
    if (smooth) {state_set(m.state, kStateRestore);return;}
    int i = 0;
    e.for_each_player([&](BoundsPlayer&) {
        if (i<4) restore_player(m, z, i);
        ++i;
    });
}

// 0x1c0210: ReleaseLock: the left (0) or right (1) side goes back to what the marker found, for every player.
template <class Engine>
inline void release_lock(BoundsMarker& m, std::uint8_t side, BoundsZone& z, Engine& e) {
    if (side>1) return;
    int i = 0;
    e.for_each_player([&](BoundsPlayer&) {
        if (i<4) {
            if (side==0) {
                m.locked_l[i] = 0;
                m.lock_left = 0;
                z.active_l[i] = m.saved_active_l[i];
                z.camera_l[i] = m.saved_camera_l[i];
            } else {
                m.locked_r[i] = 0;
                m.lock_right = 0;
                z.active_r[i] = m.saved_active_r[i];
                z.camera_r[i] = m.saved_camera_r[i];
            }
        }
        ++i;
    });
}

// 0x1c03a0: OpenLock: the left (0) side opens to the stage's start, the right (1) to the end of the Zone's
// layer, for every player, both still in force.
template <class Engine>
inline void open_lock(BoundsMarker& m, std::uint8_t side, BoundsZone& z, Engine& e) {
    if (side>1) return;
    int i = 0;
    e.for_each_player([&](BoundsPlayer&) {
        if (i<4) {
            if (side==1) {
                m.locked_r[i] = 0;
                m.lock_right = 0;
                z.active_r[i] = 1;
                z.camera_r[i] = static_cast<std::int32_t>(static_cast<std::uint32_t>(
                                    static_cast<std::uint16_t>(e.layer_width(z.fg_layer)))<<4);
            } else {
                m.locked_l[i] = 0;
                m.lock_left = 0;
                z.active_l[i] = 1;
                z.camera_l[i] = 0;
            }
        }
        ++i;
    });
}

// 0x1c0a20: the active, not deactivated marker nearest to the entity horizontally (the first of equals).
template <class Engine>
inline BoundsMarker* nearest(std::int32_t x, Engine& e) {
    BoundsMarker* best = nullptr;
    std::int32_t dist = 0x7fffffff;
    e.for_each_marker(true, [&](BoundsMarker& m) {
        if (m.deactivated!=0) return;
        const std::int32_t d = abs_diff(m.x, x);
        if (d<dist) {dist = d;best = &m;}
    });
    return best;
}

// 0x1c0530: Create. Outside the editor; with vsDisable in competition (scene +0 equal to 3) the marker is
// destroyed. Active in x bounds (in bounds with a lock); the width becomes half of it in 16.16 (a width of 0 or
// less counts in screens: -width screens wide) and is the horizontal update range; with a lock the vertical
// range is 1.5 times the offset (24px for none). The state is State_Init.
template <class Engine>
inline void create(BoundsMarker& m, const BoundsZone& z, const CameraScreen* screens, bool in_editor,
                   std::int32_t game_mode, Engine& e) {
    if (in_editor) return;
    if (m.vs_disable!=0&&game_mode==3) {e.destroy(m);return;}
    m.active = 5;
    if (m.lock_left!=0||m.lock_right!=0) m.active = 4;
    m.draw_group = z.draw_group;
    std::int32_t w = m.width;
    if (w>0) {
        w = shl32(w, 15);
        m.scene_width = w;
    } else {
        m.scene_width = w;
        w = shl32(sub32(0, static_cast<std::int32_t>(static_cast<std::uint32_t>(w)*static_cast<std::uint32_t>(screens[0].w))), 15);
    }
    m.width = w;
    m.range_x = w;
    if (m.lock_left!=0||m.lock_right!=0) {
        std::int32_t r = shl32(m.offset, 15);
        if (r<=0) r = 0x100000;
        m.range_y = static_cast<std::int32_t>(static_cast<std::uint32_t>(r)*3u);
    }
    for (int i = 0; i<4; ++i) {m.locked_l[i] = 0;m.locked_r[i] = 0;}
    m.has_saved = 0;
    m.destroy_restored = 0;
    state_set(m.state, kStateInit);
    m.restore_accel_x = hi(m.restore_accel_x);
    m.restore_accel_y = hi(m.restore_accel_y);
    e.for_each_player([](BoundsPlayer&) {});   // the original walks the players and does nothing with them
}

// 0x1c0d90: State_Init: with a lock, active normally; then State_Apply.
inline void state_init(BoundsMarker& m) {
    if (m.lock_left!=0||m.lock_right!=0) m.active = 2;
    state_set(m.state, kStateApply);
}

// 0x1c0d00: State_Apply: the marker's bounds for every player, the cameras' left as they are.
template <class Engine>
inline void state_apply(BoundsMarker& m, BoundsZone& z, const CameraScreen* screens, std::uint16_t player_class, Engine& e) {
    e.for_each_player([&](BoundsPlayer& p) {apply(m, p, false, z, screens, player_class, e);});
}

// One side of State_Restore: the camera bound moves back by the restore speed, and is done once it reaches
// what the marker found, or (with a camera) once it lies beyond the screen by half a screen.
inline bool restore_left(BoundsMarker& m, BoundsZone& z, int i, bool has_cam, const CameraScreen& s) {
    std::int32_t& l = z.camera_l[i];
    if (l<=m.saved_camera_l[i]) return false;
    l = sub32(l, hi(m.restore_spd_x));
    if (l<=m.saved_camera_l[i]||(has_cam&&l<=sub32(s.x, half(s.w)))) {
        l = m.saved_camera_l[i];
        m.locked_l[i] = 0;
    }
    return true;
}
inline bool restore_right(BoundsMarker& m, BoundsZone& z, int i, bool has_cam, const CameraScreen& s) {
    std::int32_t& r = z.camera_r[i];
    if (r>=m.saved_camera_r[i]) return false;
    r = add32(r, hi(m.restore_spd_x));
    if (r>=m.saved_camera_r[i]||(has_cam&&r>=add32(add32(half(s.w), s.w), s.x))) {
        r = m.saved_camera_r[i];
        m.locked_r[i] = 0;
    }
    return true;
}

// 0x1c0dd0: State_Restore: for each player the marker is in force for (not sidekicks; counted in that order),
// the active flags come back at once and the camera bounds move back step by step at the restore speed,
// which grows by the restore acceleration for each such player. When every such player with a camera is
// done, the marker restores everything it found for all players, deactivates (and is destroyed with +0x188).
template <class Engine>
inline void state_restore(BoundsMarker& m, BoundsZone& z, const CameraScreen* screens, Engine& e) {
    int i = 0;
    std::int32_t with_camera = 0, done = 0;
    e.for_each_player([&](BoundsPlayer& p) {
        if (i>=4||m.applied[i]==0||p.sidekick!=0) return;
        BoundsCamera* cam = p.camera;
        const std::int32_t counted = cam!=nullptr ? with_camera+1 : with_camera;
        const bool has = cam!=nullptr;
        CameraScreen s;
        if (has) s = screens[cam->screen];
        z.active_t[i] = m.saved_active_t[i];
        z.active_b[i] = m.saved_active_b[i];
        z.active_l[i] = m.saved_active_l[i];
        z.active_r[i] = m.saved_active_r[i];
        if (m.locked_l[i]!=0) restore_left(m, z, i, has, s);
        if (m.locked_r[i]!=0) restore_right(m, z, i, has, s);
        const std::int32_t spd = hi(m.restore_spd_y);
        bool vertical = true;   // the type moved a vertical bound (then the camera follows the Zone)
        bool reached = false;
        switch (m.type) {
        case kAnyY: {
            if (m.restored[i]!=0) {vertical = false;break;}
            std::int32_t& b = z.camera_b[i];
            if (b<m.saved_camera_b[i]) {
                b = add32(spd, b);
                reached = b>=m.saved_camera_b[i]||(has&&b>=add32(add32(half(s.h), s.h), s.y));
            } else {
                b = sub32(b, spd);
                reached = b<=m.saved_camera_b[i]||(has&&b<=add32(add32(half(s.h), s.h), s.y));
            }
            if (reached) b = m.saved_camera_b[i];
            break;
        }
        case kAboveY: {
            if (m.restored[i]!=0) {vertical = false;break;}
            std::int32_t& b = z.camera_b[i];
            b = add32(b, spd);
            reached = b>=m.saved_camera_b[i]||(has&&b>=add32(add32(half(s.h), s.h), s.y));
            if (reached) b = m.saved_camera_b[i];
            break;
        }
        case kBelowY: {
            if (m.restored[i]!=0) {vertical = false;break;}
            std::int32_t& t = z.camera_t[i];
            t = sub32(t, spd);
            reached = t<=m.saved_camera_t[i]||(has&&t<=sub32(s.y, half(s.h)));
            if (reached) t = m.saved_camera_t[i];
            break;
        }
        case kBelowYAny: {
            if (m.restored[i]!=0) {vertical = false;break;}
            std::int32_t& t = z.camera_t[i];
            if (t<m.saved_camera_t[i]) {
                t = add32(spd, t);
                reached = t>=m.saved_camera_t[i]||(has&&t>=sub32(s.y, half(s.h)));
            } else {
                t = sub32(t, spd);
                reached = t<=m.saved_camera_t[i]||(has&&t<=sub32(s.y, half(s.h)));
            }
            if (reached) t = m.saved_camera_t[i];
            break;
        }
        default:
            vertical = false;
            break;
        }
        if (vertical) {
            if (reached&&m.locked_l[i]==0&&m.locked_r[i]==0) m.restored[i] = 1;
            if (cam!=nullptr) sync_camera(cam, z, i);
        }
        if (m.restored[i]!=0) {
            ++done;
            m.applied[i] = 0;
        }
        m.restore_spd_x = add32(m.restore_spd_x, m.restore_accel_x);
        m.restore_spd_y = add32(m.restore_spd_y, m.restore_accel_y);
        ++i;
        with_camera = counted;
    });
    if (done<with_camera) return;
    int j = 0;
    e.for_each_player([&](BoundsPlayer&) {
        if (j<4) restore_player(m, z, j);
        ++j;
    });
    m.deactivated = 1;
    state_set(m.state, 0);
    if (m.destroy_restored!=0) e.destroy(m);
}

// 0x1bfe20: the exit check of an active-normally marker: when no player (by slot, not a sidekick, not flying
// in) has it within its screen plus the update range, it becomes active in bounds and, unless onExit keeps
// or destroys, puts back the bounds it found for each player it is in force for; then by onExit it starts
// over (State_Init; with Keep the bounds stay as they are), restores step by step (State_Restore) or is
// destroyed.
template <class Engine>
inline void check_exit(BoundsMarker& m, BoundsZone& z, const CameraScreen* screens, std::int32_t player_count, Engine& e) {
    if (m.active!=2) return;
    e.check_on_screen(m);
    for (std::int32_t k = 0; k<player_count; ++k) {
        BoundsPlayer* p = e.player_at(static_cast<std::uint16_t>(k));
        if (p->sidekick!=0||p->state==kPlayerFlyIn) continue;
        const CameraScreen& s = screens[p->screen];
        std::int32_t dx = sub32(sub32(m.x, shl32(s.x, 16)), shl32(s.cx, 16));
        if (dx<0) dx = sub32(shl32(add32(s.x, s.cx), 16), m.x);
        std::int32_t dy = sub32(sub32(m.y, shl32(s.y, 16)), shl32(s.cy, 16));
        if (dy<0) dy = sub32(shl32(add32(s.y, s.cy), 16), m.y);
        if (dx<=add32(shl32(s.cx, 16), m.range_x)&&dy<=add32(shl32(s.cy, 16), m.range_y)) return;
    }
    m.active = 4;
    bool sidekick_held = false;
    if (static_cast<std::uint8_t>(m.on_exit-2)>1&&m.has_saved!=0) {
        int i = 0;
        std::int32_t count = 0;
        e.for_each_player([&](BoundsPlayer& p) {
            if (i<4&&m.applied[i]!=0) {
                restore_player(m, z, i);
                m.applied[i] = 0;
                // As the original: a sidekick holds the marker if player 0's flag is set, which it never is
                // here (cleared on the first pass), so the return below never happens.
                if (p.sidekick!=0&&m.applied[0]!=0) sidekick_held = true;
                ++count;
                m.locked_l[i] = 0;
                m.locked_r[i] = 0;
            }
            ++i;
        });
        if (count==player_count) m.has_saved = 0;
        if (sidekick_held) return;
    }
    switch (m.on_exit) {
    case kRestore:
    case kKeep: state_set(m.state, kStateInit);break;   // Keep starts over too, with the bounds left as they are
    case kDeactivate: state_set(m.state, kStateRestore);break;
    case kDestroy: e.destroy(m);break;
    default: break;
    }
}

// 0x1c15a0: Update: visible in debug mode; unless deactivated: the first time, what the Zone holds for each
// player is saved; the state runs (not State_Restore, which runs in the late update), then the exit check.
template <class Engine>
inline void update(BoundsMarker& m, BoundsZone& z, const CameraScreen* screens, bool debug_mode,
                   std::int32_t player_count, Engine& e) {
    m.visible = debug_mode ? 1 : 0;
    if (m.deactivated!=0) return;
    if (m.has_saved==0) {
        int i = 0;
        e.for_each_player([&](BoundsPlayer&) {
            if (i<4) {
                m.saved_camera_t[i] = z.camera_t[i];
                m.saved_camera_b[i] = z.camera_b[i];
                m.saved_camera_l[i] = z.camera_l[i];
                m.saved_camera_r[i] = z.camera_r[i];
                m.saved_active_t[i] = z.active_t[i];
                m.saved_active_b[i] = z.active_b[i];
                m.saved_active_l[i] = z.active_l[i];
                m.saved_active_r[i] = z.active_r[i];
                m.saved_death[i] = z.death[i];
            }
            ++i;
        });
        m.has_saved = 1;
    }
    if (m.state.callback!=kStateRestore) {
        if (m.state.timer!=0) --m.state.timer;
        if (m.state.callback!=0) e.run_state(m, m.state.callback);
    }
    check_exit(m, z, screens, player_count, e);
}

// The late update (the thunk 0x1bf5f0): the state slot runs only while it holds State_Restore.
template <class Engine>
inline void late_update(BoundsMarker& m, Engine& e) {
    if (m.state.callback!=kStateRestore) return;
    if (m.state.timer!=0) --m.state.timer;
    e.run_state(m, m.state.callback);
}

}  // namespace s3k_bounds
