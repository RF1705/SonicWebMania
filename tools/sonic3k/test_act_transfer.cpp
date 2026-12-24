// Synthetic checks of act_transfer.hpp: Angel Island Act 1 stores its players, their shield and an item box 12032 px
// to the left (the first player also the screen's bounds and its camera), with player 1's lives, score and shield;
// the burning jungle takes them over: the players whole, the shield's body, the item box made again, the camera on
// the kept bounds, the Player static's stats, everyone standing; then the burnt jungle's layers and palette, the
// time and the checkpoint's stats, and the fire in State_Wait.
#include "act_transfer.hpp"

#include <cassert>
#include <deque>
#include <iostream>
#include <map>
#include <string>
#include <vector>

using namespace s3k_act_transfer;

namespace {
enum : std::uint16_t { kPlayerClass = 1, kShieldClass = 2, kItemBoxClass = 3, kCameraClass = 4 };

/** An entity of the act, with every field the routines read or write. */
struct Ent {
    int slot = 0;
    std::uint16_t cls = 0;
    std::int32_t x = 0, y = 0;
    std::uint8_t draw_group = 0, active = 1;
    std::int32_t type = 0, lives = 0, score = 0;
    std::int8_t shield = 0;
    std::uint16_t anim = 0, anim_speed = 0;
    Ent* camera = nullptr;
};

struct Engine {
    std::deque<Ent> act;                   // the scene's entities (a deque: made ones leave the others in place)
    std::vector<Ent> keptb;                // the kept copies
    std::deque<StoreEntity> se;
    std::deque<RestoreEntity> re;
    std::deque<RestorePlayer> rp;
    std::deque<RestoreCamera> rc;
    std::deque<TakeoverLayers> tl;
    std::deque<TakeoverPlayer> tp;
    std::map<const void*, Ent*> link;
    LeadPlayer leadp;
    Position cam;
    std::vector<std::string> calls;
    std::uint8_t groups[8] = {};
    StateSlot fire_state;
    std::uint8_t fire_active = 0;
    std::uint8_t card_84 = 1;

    Ent* find(int slot) {
        for (auto& e : act) if (e.slot==slot) return &e;
        act.push_back(Ent{});
        act.back().slot = slot;
        return &act.back();
    }
    // the store
    template <class F> void for_each_active(Kind k, F f) {
        const std::uint16_t cls = k==kPlayer ? kPlayerClass : k==kShield ? kShieldClass : k==kItemBox ? kItemBoxClass : 0;
        for (auto& e : act) {
            if (e.cls!=cls||cls==0) continue;
            se.emplace_back();
            StoreEntity& s = se.back();
            s.x = e.x;
            s.y = e.y;
            link[&s] = &e;
            if constexpr (std::is_invocable_v<F, TrailEntity&>) {
                TrailEntity t;
                if (!f(t)) break;
            } else {
                const bool go = f(s);
                e.x = s.x;
                e.y = s.y;
                if (!go) break;
            }
        }
    }
    std::uint16_t slot_of(TrailEntity&) { return 0; }
    void copy_out(int, TrailEntity&) {}
    std::uint16_t slot_of(StoreEntity& s) { return static_cast<std::uint16_t>(link[&s]->slot); }
    void copy_out(int n, StoreEntity& s) {
        Ent* e = link[&s];
        e->x = s.x;
        e->y = s.y;
        if (int(keptb.size())<=n) keptb.resize(n+1);
        keptb[n] = *e;
    }
    Position* camera_of(StoreEntity& s) {
        Ent* e = link[&s];
        if (!e->camera) return nullptr;
        cam.x = e->camera->x;
        cam.y = e->camera->y;
        return &cam;
    }
    LeadPlayer& lead() {
        leadp.lives = act[0].lives;
        leadp.score = act[0].score;
        leadp.shield = act[0].shield;
        leadp.stat_390 = 11;
        leadp.stat_3a1 = 5;
        return leadp;
    }
    bool has_flicky() { return false; }
    std::int16_t flicky_4() { return 0; }
    // the restore
    RestoreEntity& view(Ent* e) {
        re.emplace_back();
        RestoreEntity& r = re.back();
        r.x = e->x; r.y = e->y; r.class_id = e->cls; r.draw_group = e->draw_group; r.type = e->type;
        r.shield = static_cast<std::uint8_t>(e->shield); r.anim = e->anim; r.anim_speed = e->anim_speed; r.ani_frames = 77;
        link[&r] = e;
        return r;
    }
    void put(RestoreEntity& r) {
        Ent* e = link[&r];
        e->x = r.x; e->y = r.y; e->draw_group = r.draw_group; e->anim_speed = r.anim_speed;
    }
    RestoreEntity& entity(std::uint16_t slot) { return view(find(slot)); }
    RestoreEntity& create() { return view(find(100+int(act.size()))); }
    RestoreEntity& kept(int k) { return view(&keptb[k]); }
    void copy_player(RestoreEntity& e, RestoreEntity& s) {
        Ent* d = link[&e];
        const int slot = d->slot;
        *d = *link[&s];
        d->slot = slot;
        RestoreEntity& r = e;
        r.class_id = d->cls; r.draw_group = d->draw_group; r.shield = static_cast<std::uint8_t>(d->shield);
        calls.push_back("player");
    }
    void copy_header(RestoreEntity& e, RestoreEntity& s) {
        Ent* d = link[&e];
        d->cls = link[&s]->cls;
        e.class_id = d->cls;
        calls.push_back("header");
    }
    void copy_shield_body(RestoreEntity&, RestoreEntity&) { calls.push_back("shieldbody"); }
    void copy_entity(RestoreEntity& e, RestoreEntity& s) {
        Ent* d = link[&e];
        const int slot = d->slot;
        *d = *link[&s];
        d->slot = slot;
        e.class_id = d->cls; e.type = d->type; e.draw_group = d->draw_group;
        calls.push_back("entity");
    }
    void set_animation(RestoreEntity& e, std::uint16_t frames, std::uint16_t anim, bool force, std::int32_t) {
        assert(frames==77&&!force);
        e.anim_speed = 0;   // SetSpriteAnimation resets the speed
        calls.push_back("anim" + std::to_string(anim));
    }
    void set_shield_animation(RestoreEntity&, std::uint16_t, std::uint16_t, bool, std::int32_t) { calls.push_back("shieldanim"); }
    void shield_restore(RestoreEntity&) { calls.push_back("shield"); }
    void signpost_create(RestoreEntity&, std::uint8_t) { calls.push_back("signpost"); }
    void itembox_create(RestoreEntity& e, std::int32_t type) { put(e); calls.push_back("itembox" + std::to_string(type)); }
    void capsule_create(RestoreEntity&, std::int32_t*) { calls.push_back("capsule"); }
    void capsule_1c5200(RestoreEntity&) {}
    void clear_kept(int bytes) { calls.push_back("clear" + std::to_string(bytes)); }
    RestorePlayer& player(int) { rp.emplace_back(); return rp.back(); }
    RestoreCamera& camera(int slot) { assert(slot==kCameraSlot); rc.emplace_back(); return rc.back(); }
    void camera_hook(RestoreCamera&) { calls.push_back("camhook"); }
    template <class F> void for_each_player(F f) {
        for (auto& e : act) if (e.cls==kPlayerClass) { rp.emplace_back(); f(rp.back()); }
    }
    // the takeover
    void tile_layer_group(int layer, int g) { groups[layer] = static_cast<std::uint8_t>(g); }
    void copy_palette(int a, int b, int, int, int n) { calls.push_back("palette" + std::to_string(a) + ":" + std::to_string(b) + ":" + std::to_string(n)); }
    void setup_animation(std::uint16_t, std::uint16_t anim, bool, std::int32_t) { calls.push_back("tiles" + std::to_string(anim)); }
    void draw_ani_tiles(int tile) { assert(tile==0x2ec); }
    LeadPlayer* lead_entity() { return &lead(); }
    template <class F> void for_each_player_layers(F f) { for (auto& e : act) if (e.cls==kPlayerClass) { tl.emplace_back(); f(tl.back()); } }
    void shield_restore_layers(TakeoverLayers& p) { assert(p.collision_layers==0x70); calls.push_back("shield"); }
    template <class F> void for_each_title_card(F f) { f(card_84); }
    template <class F> void for_each_looking_player(F f) {
        for (auto& e : act) if (e.cls==kPlayerClass) {
            tp.emplace_back();
            tp.back().anim = e.anim;
            tp.back().anim_frame_count = 4;
            f(tp.back());
        }
    }
    void player_animation(TakeoverPlayer&, std::uint16_t, std::uint16_t anim, bool force, std::int32_t frame) {
        assert(anim==3&&force&&frame==3);
        calls.push_back("look");
    }
    struct Fire { StateSlot* state; std::uint8_t* active; };
    Fire create_fire(std::int32_t x, std::int32_t y) {
        assert(x==0&&y==0x2b00000);
        return {&fire_state, &fire_active};
    }
};

Ent ent(int slot, std::uint16_t cls, std::int32_t x, std::int32_t y) {
    Ent e;
    e.slot = slot; e.cls = cls; e.x = x; e.y = y;
    return e;
}

int count(const std::vector<std::string>& v, const std::string& s) {
    int n = 0;
    for (auto& x : v) n += x==s;
    return n;
}
}  // namespace

int main() {
    TransferGlobals g;
    Engine act1;
    Ent camera = ent(kCameraSlot, kCameraClass, 12100<<16, 700<<16);
    act1.act.push_back(ent(0, kPlayerClass, 12260<<16, 889<<16));
    act1.act[0].lives = 4; act1.act[0].score = 1200; act1.act[0].shield = 2; act1.act[0].anim = 3; act1.act[0].anim_speed = 9;
    act1.act[0].camera = &camera;
    act1.act.push_back(ent(1, kPlayerClass, 12200<<16, 889<<16));
    act1.act.push_back(ent(2, kShieldClass, 12260<<16, 889<<16));
    act1.act.push_back(ent(300, kItemBoxClass, 12400<<16, 880<<16));
    act1.act[3].type = 5; act1.act[3].draw_group = 3;
    const std::int32_t ox = 12032<<16, oy = 128<<16;
    StoreScreen screen{12050, 650, 424, 240};
    store(g, ox, oy, 77, screen, act1);
    assert(g.stored==1&&g.count==4&&g.slots[0]==0&&g.slots[1]==1&&g.slots[2]==2&&g.slots[3]==300);
    assert(g.offset_x==ox&&g.offset_y==oy&&g.zone_14c==77);
    assert(g.bound_l==12050-12032&&g.bound_r==12050+424-12032&&g.bound_t==650-128&&g.bound_b==650+240-128);
    assert(g.camera_x==(12100-12032)<<16&&g.camera_y==(700-128)<<16);
    assert(g.lives==4&&g.score==1200&&g.shield==2);
    assert(act1.keptb[0].x==228<<16&&act1.keptb[0].y==761<<16&&act1.keptb[3].x==368<<16);

    // the burning jungle: its own players at its start, the kept ones take their place
    g.mode = 2;
    Engine act2;
    act2.keptb = act1.keptb;
    act2.act.push_back(ent(0, kPlayerClass, 4464<<16, 900<<16));
    act2.act.push_back(ent(1, kPlayerClass, 4440<<16, 900<<16));
    act2.act.push_back(ent(2, kShieldClass, 4464<<16, 900<<16));
    RestoreZone zone;
    zone.group_260 = 4;
    std::int32_t cam_x = 0, cam_y = 0, lives = 0, score = 0, shield = 0;
    RestoreContext c;
    c.player_class = kPlayerClass; c.shield_class = kShieldClass; c.signpost_class = 0xffff; c.itembox_class = kItemBoxClass;
    c.capsule_class = 0xffff; c.zone = &zone; c.camera_max_x = &cam_x; c.camera_max_y = &cam_y;
    c.lives = &lives; c.score = &score; c.shield = &shield;
    std::uint8_t time[3] = {}, minutes = 0, seconds = 0, centi = 0;
    std::int32_t stats[9] = {}, c9c = 0;
    TakeoverState t;
    t.time[0] = 1; t.time[1] = 42; t.time[2] = 30;
    t.starpost_time = time; t.scene_minutes = &minutes; t.scene_seconds = &seconds; t.scene_centi = &centi;
    t.starpost_stats = stats; t.setup_c9c = &c9c; t.zone_240 = 0x70; t.fx_ani_frames = 3;
    aiz2_takeover(g, c, t, act2);
    // the players whole, at their kept place (the offset is 0 here: they were moved when stored)
    assert(act2.act[0].x==228<<16&&act2.act[0].y==761<<16&&act2.act[0].lives==4&&act2.act[0].anim_speed==9);
    for (auto& r : act2.re)
        if (act2.link[&r]==&act2.act[0]&&r.class_id==kPlayerClass) assert(r.anim_speed==9);
    assert(act2.act[1].x==168<<16&&count(act2.calls, "player")==2&&count(act2.calls, "anim3")==1);
    assert(count(act2.calls, "header")==1&&count(act2.calls, "shieldbody")==1&&count(act2.calls, "itembox5")==1);
    assert(act2.act.back().cls==kItemBoxClass&&act2.act.back().x==368<<16&&act2.act.back().draw_group==3);
    assert(g.count==0&&lives==4&&score==1200&&shield==2&&count(act2.calls, "clear" + std::to_string(4*0x114))==1);
    // the camera on the kept bounds, the zone's bounds with it
    const RestoreCamera& cam = act2.rc.back();
    assert(cam.bound_l==18&&cam.bound_r==442&&cam.x==(12100-12032)<<16&&cam.state.callback==kStateCameraFollow);
    assert(zone.camera_l==18&&zone.player_r==442<<16&&zone.death==zone.player_b&&zone.field_224==1);
    for (std::size_t k = act2.rp.size()-2; k<act2.rp.size(); ++k)
        assert(act2.rp[k].on_ground==1&&act2.rp[k].field_1e0==1&&act2.rp[k].state.callback==kStateGround);
    // the burnt jungle, the time, the stats, the fire
    assert(act2.groups[2]==1&&act2.groups[4]==0&&count(act2.calls, "palette2:128:64")==1&&count(act2.calls, "tiles8")==1&&c9c==1);
    assert(time[0]==1&&time[1]==42&&time[2]==30&&minutes==1&&seconds==42&&centi==30&&stats[0]==11&&stats[8]==5);
    assert(act2.card_84==0&&count(act2.calls, "look")==1&&act2.fire_state.callback==kStateFireWait&&act2.fire_active==2);
    {   // at most 288 are kept: the 289th and on stay where they are
        TransferGlobals full;
        Engine many;
        for (int k = 0; k<300; ++k) many.act.push_back(ent(100+k, kItemBoxClass, (12100+k)<<16, 880<<16));
        many.act.insert(many.act.begin(), ent(0, kPlayerClass, 12260<<16, 889<<16));
        store(full, ox, oy, 0, screen, many);
        assert(full.count==kMaxStored&&full.slots[kMaxStored-1]==100+kMaxStored-2);
        assert(many.act[kMaxStored-1].x==(12100+kMaxStored-2-12032)<<16&&many.act[kMaxStored].x==(12100+kMaxStored-1)<<16);
    }
    std::cout << "act transfer: ok\n";
    return 0;
}
