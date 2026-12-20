#include "camera.hpp"
#include <cassert>
#include <iostream>
#include <vector>
using namespace s3k_camera;

namespace {
struct Eng {
    CameraScreen* screens = nullptr;
    CameraZone* zone = nullptr;
    CameraStatic* st = nullptr;
    std::vector<std::uint64_t> ran;
    std::vector<std::int32_t> added, resets;
    std::int32_t count = 1;
    void run_state(CameraEntity& c, std::uint64_t cb) {
        ran.push_back(cb);
        if (cb == kStateFollowXY) state_follow_xy(c, screens[c.screen], *zone, *st);
    }
    void add_camera(CameraEntity&, std::int32_t x, std::int32_t y) { added.push_back(x); added.push_back(y); }
    std::int32_t screen_count() { return count; }
    void reset_entity_slot(std::uint16_t slot, std::uint16_t cls, std::int32_t data) {
        resets.push_back(slot); resets.push_back(cls); resets.push_back(data);
    }
};

constexpr std::int32_t px(std::int32_t v) { return v * 0x10000; }

CameraScreen screen() {
    CameraScreen s;
    s.w = 424; s.h = 240; s.cx = 212; s.cy = 120;
    return s;
}

CameraZone zone() {
    CameraZone z;
    z.camera_l[0] = 0; z.camera_r[0] = 10000; z.camera_t[0] = 0; z.camera_b[0] = 2000;
    return z;
}

CameraEntity camera_at(std::int32_t x, std::int32_t y) {
    CameraEntity c;
    c.x = c.last_x = px(x); c.y = c.last_y = px(y);
    c.offset_x = 0x80000; c.center_offset_y = 0x68;
    c.bound_l = 0; c.bound_r = 10000; c.bound_t = 0; c.bound_b = 2000;
    c.bound_speed_h = c.bound_speed_h_reset = 3; c.bound_speed_v = c.bound_speed_v_reset = 2; c.bound_b_step = 2;
    return c;
}

CameraStatic speeds() {
    CameraStatic st;
    st.max_x = st.default_x = 0x100000; st.max_y = st.default_y = 0x180000;
    return st;
}
}  // namespace

int main() {
    // The screen: the camera's pixel less the screen half, the target 104px from the top; inside the bounds.
    {
        CameraScreen s = screen();
        CameraEntity c = camera_at(500, 300);
        update_screen(c, s);
        assert(s.x == 288 && s.y == 196 && c.center_x == 500 && c.center_y == 316);
        c = camera_at(100, 50);
        update_screen(c, s);
        assert(s.x == 0 && s.y == 0);
        // Moving left the right bound gives way to a screen's width from the left one.
        c = camera_at(100, 300);
        c.last_x = px(101);
        c.bound_r = 200;
        update_screen(c, s);
        assert(c.bound_r == 424 && s.x == 0);
    }
    // Following: nothing within the 8px dead zone, at most the speed limit beyond it.
    {
        CameraScreen s = screen();
        CameraZone z = zone();
        CameraStatic st = speeds();
        CameraEntity c = camera_at(500, 300);
        CameraTarget t; t.x = px(506); t.y = px(300);
        c.target = &t;
        state_follow_x(c, s, z, st);
        assert(c.x == px(500));
        t.x = px(520);
        state_follow_x(c, s, z, st);
        assert(c.x == px(512) && t.x == px(520));
        t.x = px(600);
        state_follow_x(c, s, z, st);
        assert(c.x == px(528));
        // The player's bounds follow the camera's.
        assert(z.player_l[0] == 0 && z.player_r[0] == px(10000));
    }
    // FollowXY: the fraction of a pixel is dropped on a move; a fast target far ahead raises the limit.
    {
        CameraScreen s = screen();
        CameraZone z = zone();
        CameraStatic st = speeds();
        CameraEntity c = camera_at(500, 300);
        c.x += 0x8000;
        CameraTarget t; t.x = px(600); t.y = px(300);
        c.target = &t;
        state_follow_xy(c, s, z, st);
        assert(c.x == px(516));
        c = camera_at(500, 300);
        c.target = &t;
        t.x = px(800); t.vx = px(24);
        state_follow_xy(c, s, z, st);
        assert(c.x > px(516) && c.x <= px(524));
    }
    // The shake flips every update and loses a pixel each period.
    {
        CameraEntity c = camera_at(500, 300);
        shake(c, 2, 0, 1, 0);
        std::vector<std::int32_t> seen;
        for (int i = 0; i < 6; ++i) {
            shake_axis(c.shake_x, c.shake_timer_x, c.shake_period_x);
            seen.push_back(c.shake_x);
        }
        assert((seen == std::vector<std::int32_t>{2, -1, 1, 0, 0, 0}));
    }
    // LateUpdate: the state runs, the movement is kept, the vertical offset eases back by an eighth.
    {
        CameraScreen s = screen();
        CameraZone z = zone();
        CameraStatic st = speeds();
        Eng e; e.screens = &s; e.zone = &z; e.st = &st;
        CameraEntity c = camera_at(500, 300);
        CameraTarget t; t.x = px(530); t.y = px(300);
        c.target = &t;
        c.offset_y = 0x200000;
        state_set(c.state, kStateFollowXY);
        late_update(c, s, e);
        assert(e.ran.size() == 1 && c.vx == px(16) && c.offset_y == 0x1c0000);
        c.offset_y_hold = 1;
        late_update(c, s, e);
        assert(c.offset_y == 0x1c0000);
    }
    // Create: the screen's camera point, the zone's bounds, State_FollowXY for a player.
    {
        CameraScreen screens[4] = { screen(), screen(), screen(), screen() };
        CameraZone z = zone();
        CameraStatic st = speeds();
        Eng e;
        CameraEntity c;
        CameraTarget t; t.x = px(64); t.y = px(32); t.class_id = 7;
        c.target = &t;
        create(c, 1, screens, z, st, false, 0, true, 7, e);
        assert(c.screen == 1 && c.active == 2 && c.offset_x == 0x80000 && c.center_offset_y == 0x68);
        assert((e.added == std::vector<std::int32_t>{px(212), px(120)}));
        assert(c.state.callback == kStateFollowXY && c.x == px(64));
        create(c, 0, screens, z, st, false, 0, true, 7, e);   // the engine's second call: no new camera point
        assert(c.screen == 1 && e.added.size() == 2);
        CameraEntity other; other.target = &t;
        create(other, 0, screens, z, st, false, 0, true, 8, e);
        assert(other.state.callback == kStateCenter);
        CameraEntity free_cam;
        create(free_cam, 0, screens, z, st, false, 0, true, 7, e);
        assert(free_cam.state.callback == kStateMapView);
    }
    // StageLoad and StaticUpdate: a camera per screen, the speed limits and their recovery.
    {
        CameraStatic st; st.class_id = 5;
        Eng e; e.count = 2;
        stage_load(st, 0, e);
        assert((e.resets == std::vector<std::int32_t>{60, 5, 0, 61, 5, 1}));
        assert(st.max_x == 0x100000 && st.default_x == 0x100000 && st.max_y == 0x180000);
        stage_load(st, 0x20, e);
        assert(st.max_x == 0x180000);
        st.max_x = 0x80000; st.max_y = 0x40000;
        static_update(st, 0);
        assert(st.max_x == 0x84000 && st.max_y == 0x48000);
    }
    std::cout << "camera: all tests passed\n";
    return 0;
}
