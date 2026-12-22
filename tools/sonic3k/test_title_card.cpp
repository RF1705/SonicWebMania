#include "title_card.hpp"
#include <cassert>
#include <cstring>
#include <string>
#include <vector>
using namespace s3k_title_card;
// A whole title card at the start of an act, with its fade, on a 424x240 screen.
struct Engine {
    FadeEntity fade_entity;
    TcPlayer players[2];
    TcCamera cameras[2];
    std::vector<std::string> strings, frames, editables;
    std::vector<int> engine_states, anims, texts, stats;
    std::vector<std::int32_t> fills;
    int resets = 0, fade_resets = 0, rects = 0, sprites = 0, loads = 0, created = 0;
    bool menu = false;
    void reset_self(TitleCardEntity& e) {++resets; e = TitleCardEntity{};}
    void reset_fade(FadeEntity& e) {++fade_resets; e = FadeEntity{};}
    void set_animation(TitleCardEntity& e, int which, std::uint16_t, std::uint16_t anim, bool, std::int32_t frame) {
        anims.push_back(which*0x10000+anim*0x100+frame);
        if (which==kBanner) e.banner_frame = frame;
    }
    TcString init_string(const char* text, std::uint32_t size) {
        strings.push_back(text);
        TcString s;
        s.chars = strings.size();
        s.length = static_cast<std::uint16_t>(std::strlen(text));
        s.size = static_cast<std::uint16_t>(size);
        return s;
    }
    void set_sprite_string(std::uint16_t, int, const TcString&) {}
    std::int32_t string_width(std::uint16_t, int, const TcString& s, int, int length, int) {
        assert(length==s.length);
        return length*12;
    }
    std::uint16_t load_frames(const char* p) {frames.push_back(p); return 9;}
    void editable(int type, const char* name, std::uint8_t, int off) {editables.push_back(std::string(name)+":"+std::to_string(type)+":"+std::to_string(off));}
    void draw_rect(std::int32_t, std::int32_t, std::int32_t, std::int32_t, std::uint32_t color, int, int, bool) {assert(color==0xe00000); ++rects;}
    void draw_sprite(TitleCardEntity&, int, std::int32_t, std::int32_t, bool rel) {assert(rel); ++sprites;}
    void draw_text(TitleCardEntity&, int, std::int32_t, std::int32_t, int string, int, int, int, int, bool) {texts.push_back(string);}
    void fill_screen(std::int32_t, std::int32_t r, std::int32_t, std::int32_t) {fills.push_back(r);}
    bool check_scene_folder(const char*) {return menu;}
    void load_scene() {++loads;}
    void stat(int id) {stats.push_back(id);}
    std::uint64_t create_fade(std::uint16_t cls, std::int32_t, std::int32_t) {
        ++created;
        fade_entity = FadeEntity{};
        fade_entity.class_id = cls;
        return 0x1000;
    }
    FadeEntity& fade(std::uint64_t p) {assert(p==0x1000); return fade_entity;}
    void set_engine_state(int s) {engine_states.push_back(s);}
    std::uint64_t camera_in_slot(int slot) {return slot==60 ? 0x2000 : 0;}
    TcCamera& camera(std::uint64_t p) {return cameras[p==0x2000 ? 0 : 1];}
    std::uint64_t player_pointer(const TcPlayer& p) {return 0x3000+static_cast<std::uint64_t>(&p-players);}
    template <class F> void for_each_player(std::uint16_t, F f) {for (auto& p : players) f(p);}
    std::uint16_t layer_width(std::uint16_t) {return 0x300;}
    void run_state(std::uint64_t) {assert(false);}
};
int main() {
    Engine g;
    TitleCardStatic s;
    static_init(s);
    assert(s.frames==0xffff&&s.class_id==0);
    stage_load(s, g);
    assert(g.frames.size()==1&&g.frames[0]=="3K_Global/TitleCard.bin");
    assert(g.strings.size()==2&&g.strings[0]=="ZONE"&&g.strings[1]=="ZOO"&&s.zone.length==4&&s.zoo.length==3);
    s.class_id = 40;
    serialize(s, g);
    assert(g.editables.size()==3&&g.editables[0]=="strName:8:112"&&g.editables[2]=="noBanner:7:328");

    TcScene c;
    c.screen_width = 424, c.screen_height = 240, c.zone_draw_group = 7, c.ring_style = 4, c.fade_class = 12;
    TitleCardEntity e;
    e.act_id = 1;
    create(e, s, c, g);
    assert(g.strings.size()==3&&g.strings[2]=="UNTITLED"&&e.name.size==0x100&&e.name_width==8*12);
    assert(e.active==1&&e.visible==1&&e.draw_group==8&&e.state.callback==kStateInit&&e.wait_timer==0x5a);
    assert(e.banner.x==(52<<16)+0x600000&&e.banner.target==(8<<16)+0xb00000&&e.banner.delay==1);
    assert(e.name_part.target==(52<<16)+0x1200000&&e.zone.target==e.name_part.target&&e.act.target==(52<<16)+0xe80000);
    assert(e.name_part.speed==e.act.speed&&e.name_part.speed==0x153333);
    assert(e.name_part.delay==3&&e.zone.delay==5&&e.act.delay==7);
    assert(e.name_part.x>e.name_part.target&&e.zone.x>e.zone.target&&e.act.x>e.act.target&&e.banner.y<e.banner.target);
    assert(c.time_enabled==0);

    // Frame by frame, the fade (black, then clearing) updated after the card.
    int frame = 0, moved_in = -1, waited = -1, out = -1, gone = -1;
    while (e.state.callback!=0&&frame<400) {
        ++frame;
        const std::uint64_t before = e.state.callback;
        update(e, s, c, g);
        if (g.created==1&&g.fade_entity.class_id!=0) fade_update(g.fade_entity, g);
        if (e.state.callback!=0) draw(e, s, g);
        if (before==kStateMoveIn&&e.state.callback==kStateWait) moved_in = frame;
        if (before==kStateWait&&e.state.callback==kStateWaitFade) waited = frame;
        if (before==kStateWaitFade&&e.state.callback==kStateMoveOut) out = frame;
        if (e.state.callback==0) gone = frame;
    }
    // As in the game: Init, 29 frames moving in, 91 waiting, 17 for the fade, then leaving.
    assert(g.created==1&&moved_in==30&&waited==121&&out==138&&gone>out&&gone<out+40);
    assert(g.engine_states.size()==2&&g.engine_states[0]==2&&g.engine_states[1]==1);
    assert(g.stats.size()==1&&g.stats[0]==0x3ee);
    assert(g.fade_resets==1&&g.resets==1&&c.time_enabled==1);
    assert(g.anims.size()==3&&g.anims[0]==kBanner*0x10000&&g.anims[1]==kFont*0x10000+0x100&&g.anims[2]==kAct*0x10000+0x200+1);
    // The red bar and the banner each frame, the act drawn, "ZONE" after the name.
    assert(g.rects>100&&g.texts.size()%2==0&&g.texts[0]==0&&g.texts[1]==1);
    // The fade: black (0x200), clearing by 0x20 a frame.
    assert(g.fills.empty());

    // Without the card mode: the fade is the scene's, the card gone at once.
    {
        Engine h;
        TcScene d = c;
        d.card_mode = 2, d.time_enabled = 0;
        TitleCardEntity f;
        create(f, s, d, h);
        assert(h.resets==1&&d.time_enabled==0);
        d.card_mode = 0, d.mode_3510 = 4;
        TitleCardEntity f2;
        create(f2, s, d, h);
        assert(h.resets==2&&d.time_enabled==1);
    }
    // The fade on its own: drawn by the timer less its offsets, out to black, waiting, back in.
    {
        Engine h;
        FadeEntity f;
        f.timer = 0x40;
        f.over_hud = 1;
        TcScene d;
        d.has_zone = true, d.zone_draw_group = 9;
        fade_create(f, 0x123456, d, h);
        assert(f.visible==1&&f.active==2&&f.draw_group==9&&f.color==0x123456&&f.state.callback==kFadeOut);
        assert(f.speed_in==0x20&&f.speed_out==0x20&&f.offset_g==0x80&&f.offset_b==0x100);
        fade_draw(f, h);
        assert(h.fills.size()==1&&h.fills[0]==0x40);
        f.wait = 2;
        for (int i = 0; i<15; ++i) fade_update(f, h);
        assert(f.timer==0x200&&f.state.callback==kFadeWait);
        fade_update(f, h);
        fade_update(f, h);
        assert(f.state.callback==kFadeIn);
        for (int i = 0; i<16; ++i) fade_update(f, h);
        assert(f.timer==0&&h.fade_resets==0);
        fade_update(f, h);
        assert(h.fade_resets==1);
        h.menu = true;
        FadeEntity m;
        fade_create(m, 0, d, h);
        assert(m.draw_group==14);
        FadeEntity k;
        k.color = 0x010203;
        k.speed_in = 2;
        state_set(k.state, kFadeInBlack);
        fade_update(k, h);
        assert(k.color==0x000203);
        fade_update(k, h);
        assert(k.color==0x000003);
        fade_update(k, h);
        fade_update(k, h);
        assert(k.color==0&&k.state.callback==kFadeInBlack);
        fade_update(k, h);
        assert(k.state.callback==0);
    }
    return 0;
}
