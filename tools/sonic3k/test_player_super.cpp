#include "player_super.hpp"
#include <cassert>
#include <iostream>
#include <vector>
using namespace s3k_player_super;

namespace {
struct Entry { int bank, index, colour; };
struct Eng {
    std::vector<SuperPlayer*> players;
    std::vector<Entry> palette;
    int shields = 0, physics = 0, music_resets = 0, anims = 0;
    float fade = 0;
    template <class F> void for_each_player(std::uint16_t, F f) { for (SuperPlayer* p : players) f(*p); }
    void set_palette(int bank, std::uint8_t index, std::int32_t colour) { palette.push_back({bank, index, colour}); }
    void set_animation(std::uint16_t, int, SuperPlayer&, bool, int) { ++anims; }
    void restore_shield(SuperPlayer&) { ++shields; }
    void update_physics(SuperPlayer&) { ++physics; }
    void reset_music_slots() { ++music_resets; }
    void music_fade(float s) { fade = s; }
};

SuperPlayer super_sonic() {
    SuperPlayer p;
    p.character_id = 1;
    p.super_state = 2;
    p.rings = 2;
    p.ring_timer = 60;
    return p;
}
}  // namespace

int main() {
    {   // a super Sonic loses a ring every 60 frames and turns back without rings
        SuperContext c;
        c.settings_3c = 1;
        c.music_258 = -1;
        Eng e;
        SuperPlayer p = super_sonic();
        e.players = {&p};
        for (int i = 0; i<59; ++i) handle_super_form(p, c, e);
        assert(p.rings==2 && p.invincibility==60 && p.super_state==2);
        handle_super_form(p, c, e);
        assert(p.rings==1 && p.ring_timer==60);
        for (int i = 0; i<60; ++i) handle_super_form(p, c, e);
        assert(p.rings==0 && p.super_state==4 && p.invincibility==0 && e.physics==1);
        assert(p.ability.callback==ABILITY_SONIC && e.anims==1 && e.music_resets==1 && e.fade==MUSIC_FADE_SPEED);
    }
    {   // the music stays while another player is still super; the shield comes back
        SuperContext c;
        c.settings_3c = 1;
        c.music_258 = -1;
        Eng e;
        SuperPlayer p = super_sonic(), other = super_sonic();
        p.rings = 1;
        p.ring_timer = 1;
        p.shield = 2;
        p.character_id = 4;
        e.players = {&p, &other};
        handle_super_form(p, c, e);
        assert(p.super_state==4 && e.music_resets==0 && e.shields==1 && e.anims==0 && p.ability.callback==ABILITY_KNUCKLES);
    }
    {   // with settings +0x3c off the super form ends at once
        SuperContext c;
        Eng e;
        SuperPlayer p = super_sonic();
        handle_super_form(p, c, e);
        assert(p.super_state==4 && p.rings==2);
    }
    {   // Sonic's palette cycles 0x12..0x1b while super, then fades back to 0 and normal
        SuperContext c;
        Eng e;
        SuperPlayer p;
        p.character_id = 1;
        p.super_state = 2;
        for (int i = 0; i<12; ++i) palette_sonic(p, c, e, false);   // 0, 3, ... every 2 frames
        assert(p.palette_pos==0x12);
        for (int i = 0; i<7*4; ++i) palette_sonic(p, c, e, false);
        assert(p.palette_pos==0x12);   // wrapped from 0x1e
        p.super_state = 4;
        for (int i = 0; i<6*4; ++i) palette_sonic(p, c, e, false);
        assert(p.palette_pos==0 && p.super_state==0);
    }
    {   // applying writes three colours to each bank
        std::int32_t colours[2][64];
        for (int i = 0; i<64; ++i) { colours[0][i] = i; colours[1][i] = 100+i; }
        SuperContext c;
        c.palettes.knuckles[0] = colours[0];
        c.palettes.knuckles[1] = colours[1];
        c.palettes.knuckles_index[0] = 10; c.palettes.knuckles_index[1] = 11; c.palettes.knuckles_index[2] = 12;
        c.second_bank = true;
        Eng e;
        SuperPlayer p;
        p.palette_pos = 6;
        palette_knuckles(p, c, e, true);
        assert(e.palette.size()==6 && e.palette[0].index==10 && e.palette[0].colour==6 && e.palette[2].colour==8);
        assert(e.palette[3].bank==1 && e.palette[3].colour==106);
    }
    {   // Amy's cycle restarts at 5 with a pause; Tails' with the extra object at 0 with a pause
        SuperContext c;
        Eng e;
        SuperPlayer p;
        p.super_state = 2;
        p.palette_pos = 0x32;
        p.palette_timer = 6;
        palette_amy(p, c, e, false);
        assert(p.palette_pos==5 && p.palette_timer==-5);
        c.tails_extra = true;
        p.palette_pos = 0x15;
        p.palette_timer = 7;
        palette_tails(p, c, e, false);
        assert(p.palette_pos==0 && p.palette_timer==-16);
    }
    std::cout << "player super tests passed\n";
}
