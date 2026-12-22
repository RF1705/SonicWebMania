#include "music.hpp"
#include <cassert>
#include <cstring>
#include <iostream>
#include <string>
#include <vector>
using namespace s3k_music;
struct Engine {
    MusicEntity ents[128];
    std::uint16_t cls = 7;
    std::string calls;
    std::vector<std::string> played;
    std::vector<std::uint32_t> starts;
    std::vector<float> volumes;
    MusicPlayer p;
    bool stars = false;
    std::uint32_t pos = 0;
    int channels = 0;
    MusicEntity& entity(std::uint16_t slot) {return ents[slot];}
    void reset(MusicEntity& e, std::uint16_t c) {e = MusicEntity{};e.class_id = c;}
    void reset_slot(std::uint16_t slot) {ents[slot] = MusicEntity{};}
    MusicPlayer player() {return p;}
    bool stars_active(std::uint16_t c) {assert(c==3);return stars;}
    void stop_channel(std::int32_t) {calls += 'S';}
    std::int32_t play_stream(const char* name, std::uint32_t start, std::uint32_t) {
        calls += 'P';played.push_back(name);starts.push_back(start);return ++channels;
    }
    void set_channel(std::int32_t, float v, float, float) {volumes.push_back(v);}
    std::uint32_t channel_pos(std::int32_t) {return pos;}
    void get_cstring(char* d, const MusicEntity&) {std::strcpy(d, "3K/AngelIsland1.ogg");}
    void take_override(MusicEntity&) {calls += 'O';}
    std::uint16_t load_frames(const char*) {return 5;}
};
int main() {
    Engine g;MusicStatic s;static_init(s);s.class_id = g.cls;
    MusicScene c;c.stars_class = 3;
    assert(s.frames==0xffff);
    {   // StageLoad: the Knuckles tracks for S3K, Sonic 3's for Sonic 3 alone; the 1up or the medallion.
        stage_load(s, c, g);
        assert(std::strcmp(s.track_names[1], "3K/InvincibilityK.ogg")==0&&s.track_loops[1]==0x774b);
        assert(std::strcmp(s.track_names[11], "3K/1Up3.ogg")==0&&s.next_track==-1&&s.restart_track==-1&&s.frames==5);
        MusicStatic t = s;MusicScene c3 = c;c3.game_mode = 5;c3.medallions = 1;stage_load(t, c3, g);
        assert(std::strcmp(t.track_names[5], "3K/Knuckles3.ogg")==0&&std::strcmp(t.track_names[11], "3K/Medallion.ogg")==0);
        MusicScene cr = c;cr.suppress_auto = 1;cr.restart_music = 9;stage_load(t, cr, g);
        assert(t.active_track==9&&cr.restart_music==0);
    }
    MusicEntity& scene = g.ents[100];
    {   // Create: the scene's track as track 0, played on load; Update starts it.
        scene.class_id = g.cls;scene.track_file_length = 19;scene.track_loop = 1;scene.play_on_load = 1;
        create(s, c, scene, g);
        assert(std::strcmp(s.track_names[0], "3K/AngelIsland1.ogg")==0&&s.track_loops[0]==1&&scene.state==kStatePlayOnLoad);
        update(s, c, scene, g);
        assert(g.calls=="SP"&&g.played.back()=="3K/AngelIsland1.ogg"&&s.active_track==0&&scene.class_id==0);
        MusicEntity none;none.class_id = g.cls;none.track_file_length = 3;create(s, c, none, g);assert(none.class_id==0);
        MusicEntity test;test.class_id = g.cls;test.track_file_length = 3;test.track_id = kTrackSoundTest;
        create(s, c, test, g);assert(test.class_id==g.cls);
    }
    {   // The invincibility: a stack entry with the power ups' priority, its track from the start.
        g.calls.clear();g.pos = 1234;
        play_jingle(s, c, kTrackInvincible, g);
        MusicEntity& inv = g.ents[40];
        assert(inv.class_id==g.cls&&inv.state==kStateJingle&&inv.priority==kPriorityPowerUp&&inv.restart_track==1);
        assert(s.active_track==1&&s.next_track==0&&s.start_pos==1234&&inv.volume==1.0f&&g.calls=="SP");
        // A track asked for meanwhile is queued.
        play_track(s, c, kTrackBoss, true, g);assert(s.next_track==kTrackBoss&&s.active_track==1);
        // The 1up over it: higher, a timer; it plays (the new entry takes the playing track's position, as in Mania).
        play_jingle(s, c, kTrack1Up, g);
        MusicEntity& up = g.ents[41];
        assert(up.priority==kPriority1Up&&up.timer==224&&up.start_pos==1234&&up.volume==1.0f&&s.active_track==11);
        for (int i = 0; i<224; ++i) update(s, c, up, g);
        // The 1up done: the invincibility again, from its own position (0).
        assert(up.class_id==0&&s.active_track==1&&g.starts.back()==0);
        // The invincibility fades out: the queued boss track starts over.
        jingle_fade_out(s, kTrackInvincible, 1, g);assert(inv.state==kStateJingleFade&&inv.fade_speed==0.05f);
        inv.volume = 1.0f;
        for (int i = 0; i<40&&inv.class_id!=0; ++i) update(s, c, inv, g);
        assert(inv.class_id==0&&s.active_track==kTrackBoss&&s.next_track==-1);
    }
    {   // TransitionTrack: the music slot fades the track out, then the next starts; the restart track kept.
        transition_track(s, kTrackKnuckles, 0.5f, g);
        MusicEntity& m = g.ents[kSlotMusic];
        assert(m.state==kStatePlayOnFade&&m.volume==1.0f&&s.next_track==kTrackKnuckles&&s.restart_track==kTrackKnuckles);
        update(s, c, m, g);update(s, c, m, g);update(s, c, m, g);update(s, c, m, g);
        assert(s.active_track==kTrackKnuckles&&s.prev_track==kTrackBoss&&m.class_id==0&&s.next_track==-1);
        // FadeOut stops it, not while drowning.
        fade_out(s, 0.5f, g);
        for (int i = 0; i<4; ++i) update(s, c, m, g);
        assert(m.class_id==0&&g.calls.back()=='S');
        s.active_track = kTrackDrowning;fade_out(s, 0.5f, g);assert(m.class_id==0);
    }
    {   // After a power up: the invincibility again while the stars are out, else the zone's track.
        s.active_track = 0;g.p.invincibility = 100;g.stars = true;restore_now(s, c, g);
        assert(s.active_track==1&&s.next_track==0&&s.restart_track==-1);
        g.stars = false;restore_now(s, c, g);assert(s.next_track==0);
        clear_stack(g);restore_now(s, c, g);assert(s.active_track==0&&s.prev_track==1);
        g.p.super_state = 2;restore_now(s, c, g);assert(s.active_track==kTrackSuper);
        g.p.super_state = 0;s.restart_track = kTrackBoss;s.next_track = 3;restore_fade(s, c, 0.1f, g);
        assert(s.next_track==kTrackBoss&&g.ents[kSlotMusic].fade_speed==0.1f);
        assert(stack_track(s, g)==0);
    }
    {   // SetMusicTrack, restarting the playing track at its position.
        s.active_track = 2;g.pos = 100;set_track_restart(s, 2, "x.ogg", 5, 0.5f, g);
        assert(std::strcmp(s.track_names[2], "x.ogg")==0&&g.starts.back()==50&&g.played.back()=="x.ogg");
        set_track(s, 0x13, "abc", 9);assert(std::strcmp(s.track_names[3], "abc")==0&&s.track_loops[3]==9);
    }
    std::cout << "music ok\n";
}
