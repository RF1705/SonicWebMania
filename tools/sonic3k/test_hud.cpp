#include "hud.hpp"
#include <cassert>
#include <cstring>
#include <string>
#include <vector>
using namespace s3k_hud;
struct Draw {
    int which;
    std::int32_t frame, x, y;
    bool rel;
    std::uint8_t ink;
};
struct Engine {
    HudPlayer players[4];
    std::vector<Draw> draws;
    std::vector<std::string> frames, sfx;
    std::vector<int> anims, states;
    std::int32_t type = 0, dev = 0, emeralds = 0x7f, can = -1, screens = 1;
    int processed = 0;
    std::string viewable;
    void set_animation(HudEntity& e, int which, std::uint16_t, std::uint16_t anim, bool, std::int32_t frame) {
        anims.push_back(which*256+anim);
        e.anim[which] = static_cast<std::int16_t>(anim);
        e.frame[which] = frame;
        e.frame_count[which] = 6;
    }
    void process_animation(HudEntity&, int) {++processed;}
    void draw_sprite(HudEntity& e, int which, std::int32_t x, std::int32_t y, bool rel) {
        draws.push_back({which, e.frame[which], x, y, rel, e.ink});
    }
    std::int16_t frame_width(HudEntity&, int, std::int32_t) {return 8;}
    std::int16_t frame_height(HudEntity&, int, std::int32_t) {return 0;}
    HudPlayer& player(std::uint16_t s) {return players[s];}
    template <class F> void for_each_player(std::uint16_t, F f) {for (auto& p : players) f(p);}
    std::int32_t camera_screen(std::uint64_t) {return 0;}
    std::int32_t can_super() {return can;}
    std::int32_t screen_count() {return screens;}
    void run_state(HudEntity&, int i) {states.push_back(i);}
    std::int32_t save_emeralds() {return emeralds;}
    std::int32_t input_type() {return type;}
    std::int32_t device(std::uint8_t) {return dev;}
    std::int32_t key_map(std::uint8_t c, int off) {return c*1000+off;}
    std::uint8_t button_frame(std::int32_t key) {return static_cast<std::uint8_t>(key%256);}
    std::uint16_t load_frames(const char* p) {frames.push_back(p);return static_cast<std::uint16_t>(frames.size());}
    std::uint16_t get_sfx(const char* p) {sfx.push_back(p);return 7;}
    void add_viewable(const char* name, HudEntity&) {viewable = name;}
};
// The frames of kNumbers drawn at the given y, left to right.
static std::string digits(const Engine& g, std::int32_t y, int which = kNumbers) {
    std::vector<std::pair<std::int32_t, char>> d;
    for (const Draw& r : g.draws) if (r.which==which&&r.y==y) d.push_back({r.x, static_cast<char>('0'+r.frame)});
    std::string out;
    for (auto it = d.rbegin(); it!=d.rend(); ++it) out += it->second;
    return out;
}
int main() {
    HudStatic s;
    static_init(s);
    assert(s.frames==0xffff&&s.button_frames==0xffff&&s.sfx_click==0xffff&&s.sfx_starpost==0xffff&&s.class_id==0);
    HudScene c;
    c.ring_style = 4;
    c.zone_draw_group = 12;
    c.hud_visible = 1;
    c.lives_visible = 1;
    c.time_enabled = 1;
    c.life_icons = 1;
    c.screens[0] = {0, 0, 424, 240};
    {   // StageLoad: S3K's HUD; SuperButtons.bin is loaded but its id not kept; the prompt off.
        Engine g;
        s.show_prompt = 1;
        stage_load(s, c, g);
        assert(g.frames.size()==2&&g.frames[0]=="3K_Global/HUD.bin"&&g.frames[1]=="3K_Global/SuperButtons.bin");
        assert(s.frames==1&&s.button_frames==0xffff&&s.sfx_click==7&&s.show_prompt==0);
        assert(g.sfx[0]=="Stage/Click.wav"&&g.sfx[1]=="Global/StarPost.wav");
        HudScene o = c;
        o.ring_style = 2;
        stage_load(s, o, g);
        assert(g.frames[2]=="S2_Global/HUD.bin");
        o.ring_style = -1;
        stage_load(s, o, g);
        assert(g.frames[4]=="Global/HUD.bin");
    }
    Engine g;
    HudEntity e;
    {   // Create: the corner positions, the S3K lives numbers, the keyboard buttons.
        create(e, s, c, g);
        assert(e.active==2&&e.visible==1&&e.draw_group==12);
        assert(e.score_x==0x100000&&e.score_y==0x90000&&e.time_y==0x190000&&e.rings_y==0x290000);
        assert(e.lives_y==(232<<16)&&e.super_offset==-0x200000&&e.screen_lives[3][1]==e.lives_y);
        assert(e.anim[kLivesNumbers]==0xe&&e.anim[kMarker]==8&&e.anim[kHyperNumbers]==9);
        assert(e.anim[kButton]==0&&e.frame[kButton]==3&&e.frame[kButton2]==4&&g.viewable=="Show HUD");
        HudEntity o;
        HudScene ed = c;
        ed.in_editor = true;
        create(o, s, ed, g);
        assert(o.active==0);
    }
    {   // The buttons with a pad: player 1's controller's keys, controller 1 for an unassigned device.
        Engine p;
        p.type = 9;
        p.players[0].controller = 2;
        update_buttons(e, s, p);
        assert(e.anim[kButton]==1&&e.frame[kButton]==((2000+0x68)%256)&&e.frame[kButton2]==((2000+0x80)%256));
        p.dev = -2;
        update_buttons(e, s, p);
        assert(e.frame[kButton]==((1000+0x68)%256));
        p.type = 13;
        update_buttons(e, s, p);
        assert(e.anim[kButton]==13&&e.frame[kButton]==3);
    }
    {   // Draw: score 1230, time 1:05, no rings (blinking), three lives with Sonic's icon.
        HudPlayer& p = g.players[0];
        p.score = 1230;
        p.rings = 0;
        p.lives = 3;
        p.character = 1;
        e.lives[0] = 3;
        c.minutes = 1;
        c.seconds = 5;
        c.timer = 8;
        g.draws.clear();
        draw(e, s, c, g);
        assert(digits(g, e.score_y+0xb0000)=="1230");
        assert(digits(g, e.time_y)=="105");
        assert(digits(g, e.rings_y)=="0"&&e.ring_flash==1&&e.time_flash==0);
        assert(e.frame[kIcon]==0&&e.life_frames[0]==0);
        const Draw& lives = g.draws.back();
        assert(lives.which==kLivesNumbers&&lives.frame==3&&lives.y==e.lives_y&&lives.x==e.lives_x+0x290000);
        // The prompt is out of sight: no buttons.
        for (const Draw& r : g.draws) assert(r.which!=kButtonsBack);
    }
    {   // Ten minutes: 9:59; the ninth minute blinks the time.
        c.minutes = 10;
        g.draws.clear();
        draw(e, s, c, g);
        assert(digits(g, e.time_y)=="959");
        c.minutes = 9;
        draw(e, s, c, g);
        assert(e.time_flash==1);
        c.minutes = 1;
    }
    {   // LateUpdate: with 50 rings and all emeralds the prompt slides in to 24 px, then out again.
        g.players[0].rings = 50;
        g.players[0].field_2c4 = 1;
        for (int i = 0; i<10; ++i) late_update(e, s, c, g);
        assert(e.super_offset==0x180000);
        g.draws.clear();
        draw(e, s, c, g);
        bool back = false, button = false;
        for (const Draw& r : g.draws) {
            if (r.which==kButtonsBack) back = r.x==((424-24)<<16)&&r.y==0x140000;
            if (r.which==kButton) button = r.ink==0;
        }
        assert(back&&button&&e.ink==0);
        g.can = 0;   // the Player can't turn super: the button is drawn blended
        g.draws.clear();
        draw(e, s, c, g);
        for (const Draw& r : g.draws) if (r.which==kButton) assert(r.ink==1);
        g.emeralds = 0x3f;
        for (int i = 0; i<20; ++i) late_update(e, s, c, g);
        assert(e.super_offset==-0x200000);
        g.can = -1;
    }
    {   // Competition: each screen's state; Update only animates the prompt's button while it is animation 0xb.
        HudScene cm = c;
        cm.game_mode = 3;
        g.screens = 2;
        e.screen_states[1] = 1;
        late_update(e, s, cm, g);
        assert(g.states.size()==1&&g.states[0]==1&&e.screen_index==2);
        e.hide_time = 1;
        update(e, g);
        assert(e.hide_time==0&&g.processed==0);
        e.anim[kButtonAnim] = 0xb;
        update(e, g);
        assert(g.processed==1);
    }
    {   // The hyper ring: the hyper numbers and their ring sign (frame 10, ":" here); the hidden HUD draws nothing.
        g.players[0].hyper_ring = 1;
        g.players[0].rings = 12;
        g.draws.clear();
        draw(e, s, c, g);
        assert(digits(g, e.rings_y, kHyperNumbers)==":12");
        g.players[0].hyper_ring = 0;
        c.hud_visible = 0;
        g.draws.clear();
        draw(e, s, c, g);
        assert(g.draws.empty());
    }
    {   // DrawNumbers: a count of digits pads with zeros; a value of zero is one digit.
        g.draws.clear();
        std::int32_t x = 0x500000;
        draw_numbers(e, kNumbers, x, 1, 7, 3, g);
        assert(digits(g, 1)=="007"&&x==0x500000-3*0x80000);
        x = 0;
        draw_numbers(e, kNumbers, x, 2, 0, 0, g);
        assert(digits(g, 2)=="0");
    }
    return 0;
}
