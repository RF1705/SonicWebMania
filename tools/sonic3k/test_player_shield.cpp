#include "player_shield.hpp"
#include <cassert>
#include <iostream>
#include <string>
using namespace s3k_player;
struct Engine {
    std::string calls;
    std::int32_t frame = 0, steps = 1;
    const Hitbox* hb = nullptr;
    ShieldSpark sparks[4];
    int spawned = 0, palette_sets = 0;
    std::uint32_t last_color = 0;
    void set_animation(ShieldAnimator& a, std::uint16_t, std::uint16_t an, bool, std::int32_t f) {calls += 'A';a.animation = an;a.frame_id = f;}
    void set_spark_animation(ShieldSpark&, std::uint16_t, std::uint16_t, bool, std::int32_t) {calls += 'a';}
    void process_animation(ShieldAnimator& a) {calls += 'p';a.frame_id += steps;}
    std::int32_t frame_id(ShieldAnimator&) {return frame;}
    void draw_sprite(ShieldObject& s, ShieldAnimator&) {calls += s.ink==3 ? 'D' : 'd';}
    void draw_hook() {calls += 'h';}
    const Hitbox* hitbox(ShieldParent&) {return hb;}
    void reset_entity(ShieldObject&) {calls += 'R';}
    ShieldSpark& spawn_spark(std::uint16_t, std::int32_t, std::int32_t) {calls += 'S';return sparks[spawned++&3];}
    std::uint32_t get_palette_entry(std::uint8_t, std::uint8_t) {calls += 'g';return 0xffffff;}
    void set_palette_entry(std::uint8_t, std::uint8_t, std::uint32_t c) {++palette_sets;last_color = c;}
};
int main() {
    ShieldScene sc;
    sc.player_class = 7;sc.ani_frames = 3;sc.debris_class = 9;sc.zone_261 = 5;
    ShieldParent player;
    player.class_id = 7;player.draw_group = 4;player.visible = 1;
    {   // Create picks the animation from the player's shield; a non-player parent leaves the type.
        for (int t = 1; t <= 9; ++t) {
            player.shield = static_cast<std::int8_t>(t);
            ShieldObject s;Engine e;shield_create(s,&player,sc,e);
            assert(s.type==t&&s.parent==&player&&s.active==2&&s.visible==1&&s.draw_fx==1);
            assert(s.state.callback==kShieldDefault);
            const int k = (t-1)%5+1;
            const int anim[] = {0, 0, 6, 1, 3, 0};
            if (k==5) assert(e.calls.empty());
            else assert(e.calls=="A"&&s.anim.animation==anim[k]);
            if (k==1) assert(s.alpha==0x80&&s.ink==0);
            if (k==2) assert(s.alpha==0x100);
        }
        sc.scene_4c34dc = 1;player.shield = 2;
        ShieldObject s;Engine e;shield_create(s,&player,sc,e);assert(e.calls=="AA"&&s.anim2.animation==5);
        player.shield = 1;s = ShieldObject();e = Engine();shield_create(s,&player,sc,e);assert(s.ink==3);
        sc.scene_4c34dc = 0;
        ShieldParent other = player;other.class_id = 8;
        s = ShieldObject();s.type = 3;e = Engine();shield_create(s,&other,sc,e);assert(s.type==3&&s.anim.animation==1);
    }
    {   // Update: frame bit 2 puts the shield in front of the player; hidden for the first update.
        ShieldObject s;s.parent = &player;state_set(s.state, kShieldDefault);
        Engine e;e.frame = 6;shield_update(s,sc,e);
        assert(e.calls=="pp"&&s.frame_flags==6&&s.direction==2&&s.draw_group==4&&s.visible==0&&s.shown==1);
        e = Engine();e.frame = 3;shield_update(s,sc,e);assert(s.draw_group==3&&s.visible==1);
        s.field_38 = 1;e = Engine();shield_update(s,sc,e);assert(s.visible==0);
    }
    {   // Fire dash: back to the fire animation after 25 updates.
        ShieldObject s;state_set(s.state, kShieldFireDashState);s.direction = 1;
        for (int i = 0; i < 24; ++i) {Engine e;e.frame = 2;shield_update(s,sc,e);assert(e.calls=="p");}
        assert(s.direction==1);
        Engine e;shield_update(s,sc,e);assert(e.calls=="pA"&&s.timer==0&&s.anim.animation==1&&s.state.callback==kShieldDefault);
    }
    {   // Bubble drop, two layers: anim2 ends -> bounce layer, then back to the bubble.
        sc.scene_4c34dc = 1;
        ShieldObject s;state_set(s.state, kShieldBubbleDropState);s.anim2.frame_count = 4;s.anim2.frame_id = 2;
        Engine e;shield_update(s,sc,e);
        assert(e.calls=="ppAA"&&s.anim2.animation==10&&s.state.callback==kShieldBubbleBounceState);
        s.anim2.frame_count = 3;s.anim2.frame_id = 1;e = Engine();shield_update(s,sc,e);
        assert(e.calls=="ppAA"&&s.anim.animation==6&&s.anim2.animation==5&&s.state.callback==kShieldDefault);
        // One layer: anim ends -> bubble.
        sc.scene_4c34dc = 0;
        s = ShieldObject();state_set(s.state, kShieldBubbleDropState);s.anim.frame_count = 2;
        e = Engine();shield_update(s,sc,e);assert(e.calls=="pA"&&s.state.callback==kShieldDefault);
    }
    {   // Insta shield: invincible until its last frame, then destroyed.
        ShieldObject s;s.parent = &player;state_set(s.state, kShieldInstaState);s.anim.frame_count = 3;
        Engine e;shield_update(s,sc,e);assert(e.calls=="p"&&player.invincibility==1);
        e = Engine();shield_update(s,sc,e);assert(e.calls=="pR");
        player.invincibility = 0;
    }
    {   // Lightning: four sparks at 2px diagonals from the player.
        ShieldObject s;s.parent = &player;player.x = 0x100000;player.y = 0x200000;
        s.draw_fx = 4;s.scale_x = 0x180;state_set(s.state, kShieldLightningSparks);
        Engine e;shield_update(s,sc,e);
        assert(e.calls=="pSaSaSaSa"&&s.x==0x100000&&s.state.callback==kShieldDefault);
        assert(e.sparks[0].vx==-0x20000&&e.sparks[0].vy==-0x20000&&e.sparks[3].vx==0x20000&&e.sparks[3].vy==0x20000);
        assert(e.sparks[2].lifetime==0x16&&e.sparks[2].draw_group==5&&e.sparks[1].draw_fx==4&&e.sparks[1].scale_x==0x180);
    }
    {   // Lightning flash: three white updates, then the water palette comes back.
        WaterPalette w;w.flashing = 1;for (int i = 0; i < 256; ++i) w.colors[i] = static_cast<std::uint32_t>(i);
        sc.water = &w;
        ShieldObject s;state_set(s.state, kShieldLightningFlash);
        for (int i = 0; i < 3; ++i) {Engine e;shield_update(s,sc,e);assert(e.calls=="g"&&e.palette_sets==256&&e.last_color==0xffffff);}
        Engine e;shield_update(s,sc,e);assert(e.calls=="R"&&e.palette_sets==256&&e.last_color==255&&w.flashing==0);
        sc.water = nullptr;
    }
    {   // Draw: on the player's hitbox centre, mirrored with him; nothing while super.
        player.x = 0x100000;player.y = 0x200000;player.scale_x = player.scale_y = 0x200;player.draw_fx = 4;
        const Hitbox hb{-8, -16, 8, 16};
        ShieldObject s;s.parent = &player;s.type = 2;s.direction = 1;
        Engine e;e.hb = &hb;shield_draw(s,sc,e);
        assert(e.calls=="dh"&&s.x==0x100000&&s.y==0x200000&&s.draw_fx==4&&s.scale_x==0x200);
        const Hitbox off{0, 0, 4, 8};
        player.direction = 1;e = Engine();e.hb = &off;shield_draw(s,sc,e);
        assert(s.x==0x100000-0x20000&&s.y==0x200000+0x40000);
        player.field_1e8 = 1;sc.floor_mode = 2;sc.scene_4c34dc = 1;e = Engine();shield_draw(s,sc,e);
        assert(e.calls=="Ddh"&&s.ink==1&&s.scale_x==0x100&&s.direction==1);
        player.super_state = 2;e = Engine();shield_draw(s,sc,e);assert(e.calls.empty());
        player.super_state = 0;s.type = 5;e = Engine();shield_draw(s,sc,e);assert(e.calls.empty());
    }
    {   // The restore (0x1e3040): a new shield keeps the old animation when the type stays; none destroys it.
        struct RP { std::int8_t shield = 0; std::int32_t invincibility = 0, super_state = 0, sidekick = 0; std::uint16_t slot = 0; };
        struct RE {
            RP* players; RestoreShield* ents; std::string calls;
            RP* leader() { calls += 'L'; return &players[0]; }
            std::uint16_t slot_of(RP& p) { return p.slot; }
            RestoreShield& entity_at(std::uint16_t s) { return ents[s]; }
            void reset_shield(RestoreShield& s, std::uint16_t cls, RP* d) {
                calls += d ? 'R' : 'X'; s.class_id = cls; s.state = 0; s.type = d ? d->shield : 0; s.frame_id = 0; s.animation = 1;
            }
            void set_shield_animation(RestoreShield& s, std::uint16_t, std::uint16_t a, bool, std::int32_t f) {
                calls += 'A'; s.animation = a; s.frame_id = f;
            }
        };
        RP ps[2];ps[0].slot = 0;ps[1].slot = 1;ps[1].sidekick = 1;ps[0].shield = 3;
        RestoreShield es[4];es[2].class_id = 9;es[2].type = 3;es[2].animation = 2;es[2].frame_id = 7;
        RE e{ps, es, {}};
        shield_restore(ps[1], 2, 9, 0x40, e);   // the sidekick's restore is the leader's
        assert(e.calls=="LRA"&&es[2].animation==2&&es[2].frame_id==7&&es[2].type==3);
        ps[0].shield = 4;e.calls.clear();shield_restore(ps[0], 2, 9, 0x40, e);
        assert(e.calls=="R"&&es[2].animation==1&&es[2].frame_id==0);
        ps[0].invincibility = 5;e.calls.clear();shield_restore(ps[0], 2, 9, 0x40, e);assert(e.calls.empty());
        ps[0].invincibility = 0;ps[0].shield = 0;
        es[2].state = kShieldInstaState;e.calls.clear();shield_restore(ps[0], 2, 9, 0x40, e);assert(e.calls.empty());
        es[2].state = kShieldDefault;shield_restore(ps[0], 2, 9, 0x40, e);assert(e.calls=="X"&&es[2].class_id==0);
    }
    std::cout << "player_shield ok\n";
}
