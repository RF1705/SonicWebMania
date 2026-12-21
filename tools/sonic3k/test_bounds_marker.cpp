#include "bounds_marker.hpp"
#include <cassert>
#include <iostream>
#include <vector>
using namespace s3k_bounds;

namespace {
constexpr std::uint16_t kPlayerClass = 7;
constexpr std::uint64_t kStateGround = 0x1ea160;

struct Eng {
    std::vector<BoundsPlayer>* players = nullptr;
    std::vector<BoundsMarker>* markers = nullptr;
    BoundsZone* z = nullptr;
    const CameraScreen* screens = nullptr;
    std::vector<const BoundsMarker*> destroyed;
    std::int32_t width = 0;
    template <class F> void for_each_player(F f) {for (auto& p : *players) f(p);}
    template <class F> void for_each_marker(bool, F f) {for (auto& m : *markers) f(m);}
    std::uint16_t slot_of(BoundsPlayer& p) {return static_cast<std::uint16_t>(&p - players->data());}
    BoundsPlayer* player_at(std::uint16_t slot) {return &(*players)[slot];}
    void check_on_screen(BoundsMarker&) {}
    void destroy(BoundsMarker& m) {destroyed.push_back(&m);}
    std::int32_t layer_width(std::uint16_t) {return width;}
    void run_state(BoundsMarker& m, std::uint64_t cb) {
        if (cb==kStateInit) state_init(m);
        else if (cb==kStateApply) state_apply(m, *z, screens, kPlayerClass, *this);
        else if (cb==kStateRestore) state_restore(m, *z, screens, *this);
    }
};

constexpr std::int32_t px(std::int32_t v) {return v*0x10000;}

CameraScreen screen_at(std::int32_t x, std::int32_t y) {
    CameraScreen s;
    s.x = x; s.y = y; s.w = 424; s.h = 240; s.cx = 212; s.cy = 120;
    return s;
}

BoundsZone whole_stage() {
    BoundsZone z;
    for (int i = 0; i<4; ++i) {
        z.camera_l[i] = 0; z.camera_r[i] = 16000; z.camera_t[i] = 0; z.camera_b[i] = 2048;
        z.player_l[i] = 0; z.player_r[i] = px(16000); z.player_t[i] = 0; z.player_b[i] = px(2048);
        z.death[i] = px(2048);
        z.active_l[i] = z.active_r[i] = 1;
    }
    return z;
}

BoundsPlayer player_at_px(std::int32_t x, std::int32_t y, BoundsCamera* cam) {
    BoundsPlayer p;
    p.x = px(x); p.y = px(y);
    p.class_id = kPlayerClass;
    p.state = kStateGround;
    p.camera = cam;
    return p;
}

/** A marker as the scene gives it, then created. */
BoundsMarker marker(std::int32_t x, std::int32_t y, std::uint8_t type, std::int32_t width, const BoundsZone& z,
                    const CameraScreen* screens, Eng& e) {
    BoundsMarker m;
    m.x = px(x); m.y = px(y);
    m.type = type;
    m.width = width;
    create(m, z, screens, false, 0, e);
    return m;
}
}  // namespace

int main() {
    CameraScreen screens[4] = {screen_at(5000, 900), screen_at(0, 0), screen_at(0, 0), screen_at(0, 0)};
    // Create: half the width in 16.16 as the update range, active in bounds, State_Init; a width of 0 or less
    // counts in screens.
    {
        BoundsZone z = whole_stage();
        z.draw_group = 3;
        std::vector<BoundsPlayer> players;
        std::vector<BoundsMarker> markers;
        Eng e; e.players = &players; e.markers = &markers; e.z = &z; e.screens = screens;
        BoundsMarker m = marker(5376, 1152, kAboveY, 1024, z, screens, e);
        assert(m.width==px(512) && m.range_x==px(512) && m.scene_width==px(512));
        assert(m.active==5 && m.draw_group==3 && m.state.callback==kStateInit);
        BoundsMarker wide = marker(0, 0, kAnyY, -1, z, screens, e);
        assert(wide.width==px(212));   // one screen wide
        BoundsMarker locked;
        locked.lock_left = kLockAtBoundary;
        locked.width = 100;
        create(locked, z, screens, false, 0, e);
        assert(locked.active==4 && locked.range_y==3*0x100000);   // 1.5 times 16px with no offset
        BoundsMarker vs;
        vs.vs_disable = 1;
        create(vs, z, screens, false, 3, e);
        assert(e.destroyed.size()==1 && e.destroyed[0]==&vs);
    }
    // Above the marker: the bottom camera bound, the player's and the death bound become its height; below
    // it (with the offset) nothing changes.
    {
        BoundsZone z = whole_stage();
        BoundsCamera cam;
        std::vector<BoundsPlayer> players = {player_at_px(5264, 1051, &cam)};
        std::vector<BoundsMarker> markers;
        Eng e; e.players = &players; e.markers = &markers; e.z = &z; e.screens = screens;
        BoundsMarker m = marker(5376, 1152, kAboveY, 1024, z, screens, e);
        update(m, z, screens, false, 1, e);   // saves the Zone, State_Init
        assert(m.has_saved==1 && m.saved_camera_b[0]==2048 && m.state.callback==kStateApply);
        update(m, z, screens, false, 1, e);   // State_Apply
        assert(z.camera_b[0]==1152 && z.player_b[0]==px(1152) && z.death[0]==px(1152));
        assert(m.applied[0]==1 && m.was_applied==1);
        assert(cam.bound_b==0);   // the camera's own bounds follow the Zone's (Camera)
        BoundsZone z2 = whole_stage();
        players[0].y = px(1200);
        m.applied[0] = 0;
        e.z = &z2;
        update(m, z2, screens, false, 1, e);
        assert(z2.camera_b[0]==2048 && m.applied[0]==0);
        // Outside the width: not applied.
        players[0].y = px(1000);
        players[0].x = px(5376+512);
        update(m, z2, screens, false, 1, e);
        assert(z2.camera_b[0]==2048 && m.applied[0]==0);
        players[0].x = px(5376+511);
        update(m, z2, screens, false, 1, e);
        assert(z2.camera_b[0]==1152 && m.applied[0]==1);
    }
    // Below the marker: the top bounds. A sidekick or a player that cannot act is left alone.
    {
        BoundsZone z = whole_stage();
        BoundsCamera cam;
        std::vector<BoundsPlayer> players = {player_at_px(2400, 1000, &cam)};
        std::vector<BoundsMarker> markers;
        Eng e; e.players = &players; e.markers = &markers; e.z = &z; e.screens = screens;
        BoundsMarker m = marker(2432, 912, kBelowY, 4864, z, screens, e);
        players[0].sidekick = 1;
        state_apply(m, z, screens, kPlayerClass, e);
        assert(z.camera_t[0]==0);
        players[0].sidekick = 0;
        players[0].state = kCannotAct[0];
        state_apply(m, z, screens, kPlayerClass, e);
        assert(z.camera_t[0]==0);
        players[0].state = kStateGround;
        state_apply(m, z, screens, kPlayerClass, e);
        assert(z.camera_t[0]==912 && z.player_t[0]==px(912));
    }
    // A left lock at the boundary: the left bounds at the marker's left edge, the camera's at once.
    {
        BoundsZone z = whole_stage();
        BoundsCamera cam;
        std::vector<BoundsPlayer> players = {player_at_px(5300, 1000, &cam)};
        std::vector<BoundsMarker> markers;
        Eng e; e.players = &players; e.markers = &markers; e.z = &z; e.screens = screens;
        BoundsMarker m;
        m.x = px(5376); m.y = px(1152); m.type = kAboveY; m.width = 1024; m.lock_left = kLockAtBoundary;
        create(m, z, screens, false, 0, e);
        state_init(m);
        assert(m.active==2);
        state_apply(m, z, screens, kPlayerClass, e);
        assert(z.camera_l[0]==4864 && z.player_l[0]==px(4864) && cam.bound_l==4864 && m.locked_l[0]==1);
        // ReleaseLock puts the left side back; OpenLock opens the right to the layer's end.
        release_lock(m, 0, z, e);
        assert(z.camera_l[0]==0 && m.locked_l[0]==0 && m.lock_left==0);
        e.width = 1000;
        open_lock(m, 1, z, e);
        assert(z.camera_r[0]==16000 && z.active_r[0]==1);
    }
    // Leaving: off the screen plus the update range, the marker is active in bounds again and puts back
    // what it found (onExit Restore), then starts over.
    {
        BoundsZone z = whole_stage();
        BoundsCamera cam;
        std::vector<BoundsPlayer> players = {player_at_px(5300, 1000, &cam)};
        std::vector<BoundsMarker> markers;
        Eng e; e.players = &players; e.markers = &markers; e.z = &z; e.screens = screens;
        BoundsMarker m;
        m.x = px(5376); m.y = px(1152); m.type = kAboveY; m.width = 200; m.lock_left = kLockAtBoundary;
        create(m, z, screens, false, 0, e);
        update(m, z, screens, false, 1, e);   // State_Init: active normally
        update(m, z, screens, false, 1, e);   // State_Apply
        assert(z.camera_b[0]==1152 && m.active==2);
        CameraScreen far[4] = {screen_at(9000, 900), screens[1], screens[2], screens[3]};
        check_exit(m, z, far, 1, e);
        assert(m.active==4 && z.camera_b[0]==2048 && z.camera_l[0]==0 && m.applied[0]==0);
        assert(m.has_saved==0 && m.state.callback==kStateInit);
        // Near the screen: nothing happens.
        m.active = 2;
        z.camera_b[0] = 1152;
        check_exit(m, z, screens, 1, e);
        assert(m.active==2 && z.camera_b[0]==1152);
    }
    // State_Restore: the bounds move back at the restore speed, faster by the acceleration, until they
    // reach what the marker found; then it deactivates (destroyed with +0x188).
    {
        BoundsZone z = whole_stage();
        BoundsCamera cam;
        std::vector<BoundsPlayer> players = {player_at_px(5300, 1000, &cam)};
        std::vector<BoundsMarker> markers;
        Eng e; e.players = &players; e.markers = &markers; e.z = &z; e.screens = screens;
        CameraScreen high[4] = {screen_at(5000, 0), screens[1], screens[2], screens[3]};
        BoundsMarker m = marker(5376, 1152, kAboveY, 1024, z, high, e);
        update(m, z, high, false, 1, e);
        update(m, z, high, false, 1, e);
        assert(z.camera_b[0]==1152);
        m.restore_spd_y = px(100);
        m.restore_accel_y = px(50);
        m.destroy_restored = 1;
        restore(m, true, z, e);
        assert(m.state.callback==kStateRestore);
        update(m, z, high, false, 1, e);   // State_Restore runs in the late update only
        assert(z.camera_b[0]==1152);
        late_update(m, e);
        assert(z.camera_b[0]==1252 && cam.bound_b==1252 && m.restore_spd_y==px(150));
        int steps = 1;
        while (m.deactivated==0&&steps<100) {late_update(m, e);++steps;}
        assert(z.camera_b[0]==2048 && m.deactivated==1 && m.state.callback==0);
        assert(e.destroyed.size()==1 && e.destroyed[0]==&m);
        update(m, z, high, false, 1, e);   // deactivated: nothing more
        assert(m.visible==0);
    }
    // The nearest marker that is not deactivated, by its horizontal distance.
    {
        BoundsZone z = whole_stage();
        std::vector<BoundsPlayer> players;
        std::vector<BoundsMarker> markers(3);
        markers[0].x = px(100); markers[1].x = px(300); markers[2].x = px(180);
        markers[2].deactivated = 1;
        Eng e; e.players = &players; e.markers = &markers; e.z = &z; e.screens = screens;
        assert(nearest(px(190), e)==&markers[0]);
        assert(nearest(px(250), e)==&markers[1]);
    }
    std::cout << "bounds_marker: all checks passed\n";
    return 0;
}
