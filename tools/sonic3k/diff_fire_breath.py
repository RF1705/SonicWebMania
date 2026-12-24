#!/usr/bin/env python3
"""Differential test of fire_breath.hpp against the original FireBreath (Angel Island's flame craft).

Runs the StaticLoad 0x26edb0, StageLoad 0x2703b0, Create 0x26f750, Draw 0x26f820, StaticUpdate 0x271270, Update
0x26ed10, the hits 0x270030, the craft's twelve states, the four hatch states, the seven states of its bombs, flashes
and flames, the hover 0x3a8a20 and the Debris speed 0x1c61e0 of your local SonicOrigins.exe in the Unicorn emulator;
the explosions' spawner 0x1cb8d0, the flames' spawner 0x2702b0, the state slot setter and runner run as they are. The
engine API (the entity loops, GetEntity, GetEntitySlot, ResetEntity, CreateEntity, CheckOnScreen, AddDrawListRef,
SetPaletteEntry, DrawSprite, LoadSpriteAnimation, SetSpriteAnimation, ProcessAnimation, ObjectTileCollision, the
sounds, SetScene) and the callees (the touches 0x1dffe0 and 0x1dff50, the boss hit 0x1dad10, the hurts 0x1dd960 and
0x1de910, the score 0x1e2fb0, the music 0x1d4ec0, the class list 0x1fd460, the bounds' release 0x1c0210 and the act's
end 0x1f4e60) are stubbed and logged. Random crafts, pieces, players, markers, statics, the screen and the scene are
compared with the core: every byte of the entities, the statics and the scene's fields, and every call.

    python3 diff_fire_breath.py /path/to/SonicOrigins.exe [iterations]
"""
import ctypes
import random
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64, UC_PROT_ALL, Uc
from unicorn.x86_const import (UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX,
                               UC_X86_REG_RIP, UC_X86_REG_RSP, UC_X86_REG_XMM1)

ROOT = Path(__file__).resolve().parent
BASE = 0x140000000
CODE = (0x140001000, 0x140400000)
DATA_PAGES = (0x140a4c000, 0x140a55000, 0x140aae000, 0x140ab1000, 0x140ab9000, 0x140ace000, 0x140ad9000,
              0x140b0c000, 0x140b0f000, 0x140b60000, 0x140b94000, 0x140c3a000, 0x140c3d000, 0x140c3e000, 0x14285a000)
NAMES = ['static_load', 'stage_load', 'create', 'draw', 'static_update', 'update', 'check_hits',
         'state_init', 'state_decend', 'state_firing', 'state_retreat', 'state_wait_to_launch', 'state_wait_to_fire',
         'state_wait_to_ascend', 'state_ascend', 'state_wait_to_move', 'state_move', 'state_wait_to_decend',
         'state_exploding', 'hatch_delay', 'hatch_opening', 'hatch_open', 'hatch_closing',
         'bomb_fly_up', 'bomb_wait', 'bomb_fall_down', 'bomb_explosion_wait', 'bomb_explosion', 'bomb_flash',
         'fire_main', 'hover', 'debris_speed', 'debris_table']
ENTRIES = [0x26edb0, 0x2703b0, 0x26f750, 0x26f820, 0x271270, 0x26ed10, 0x270030,
           0x270b90, 0x2705a0, 0x270a80, 0x270b00, 0x271120, 0x270fc0, 0x270ee0, 0x270530, 0x271210, 0x270e30,
           0x270f60, 0x2706b0, 0x26fc90, 0x26ffc0, 0x26fd10, 0x26fc20,
           0x26f460, 0x26f6e0, 0x26f0c0, 0x26f070, 0x26ef60, 0x26f3b0, 0x26fab0, 0x3a8a20, 0x1c61e0,
           0x1c5770]
PIECE0 = NAMES.index('bomb_fly_up')
HOVER, SPEED, TABLE = NAMES.index('hover'), NAMES.index('debris_speed'), NAMES.index('debris_table')
STRIDE, NSLOT = 0x200, 32
TEST, PARENT = 3, 4         # slots: 0..2 players, 3 the entity under test, 4 a craft (a piece's parent)
CRAFTS, DEBRIS, MARKERS, NEW0 = (5, 6), (7, 8, 9, 10, 11, 12), (13, 14, 15), 16
ENTS, API, STUBS, SETTINGS, SCREENS, SCENE, STATICS, DONE = (0x300000000, 0x310000000, 0x320000000, 0x321000000,
                                                            0x330000000, 0x340000000, 0x350000000, 0x360000000)
STACK = 0x7ff00000
STATIC_SIZE = 0x1000
API_STUBS = {0x18: 'active', 0x20: 'all', 0x38: 'get', 0x40: 'slot', 0x60: 'reset', 0x70: 'create',
             0x80: 'onscreen', 0x90: 'drawlist', 0x278: 'palette', 0x2e8: 'draw', 0x378: 'loadanim', 0x388: 'anim',
             0x3c8: 'process', 0x430: 'tiles', 0x4c8: 'getsfx', 0x4d0: 'play', 0xa8: 'scene'}
CALLS = {0x1dffe0: 'badnik_touch', 0x1dff50: 'touch', 0x1dad10: 'boss_hit', 0x1dd960: 'fire_hurt',
         0x1de910: 'check_hit', 0x1e2fb0: 'score', 0x1d4ec0: 'music', 0x1fd460: 'classes', 0x1c0210: 'release',
         0x1f4e60: 'signpost'}
CB0 = STUBS + 0x800          # fake state callbacks (Update)
NCB = 6
# name: (class id, static pointer)
CLASSES = {'FireBreath': (30, 0x143db7888), 'Zone': (31, 0x143db5ce0), 'Player': (32, 0x143db5958),
           'Debris': (33, 0x143db5470), 'Explosion': (34, 0x143db55d0), 'BoundsMarker': (35, 0x143db5368),
           'ActClear': (36, 0x143db52b0), 'S3K_AIZSetup': (37, 0x143db7990)}
CT = {'i': 'std::int32_t', 'H': 'std::uint16_t', 'B': 'std::uint8_t', 'h': 'std::int16_t', 'Q': 'std::uint64_t'}
FBF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('vel_x', 'i', 0x18), ('vel_y', 'i', 0x1c), ('range_x', 'i', 0x20),
       ('range_y', 'i', 0x24), ('active', 'B', 0x54), ('direction', 'B', 0x56), ('draw_group', 'B', 0x57),
       ('field_5b', 'B', 0x5b), ('visible', 'B', 0x5d), ('on_screen', 'B', 0x5e), ('state', 'T', 0x60),
       ('timer', 'i', 0x90), ('defeated', 'i', 0x94), ('left', 'i', 0x98), ('top', 'i', 0x9c), ('right', 'i', 0xa0),
       ('target_y', 'i', 0xa4), ('speed', 'i', 0xa8), ('health', 'B', 0xac), ('hit_timer', 'i', 0xb0),
       ('bob_down', 'B', 0xc4), ('bob_max', 'i', 0xc8), ('bob_accel', 'i', 0xcc), ('bobs', 'B', 0xd1),
       ('mode', 'i', 0xd4), ('hatch', 'B', 0x138)]
for _k in range(3):
    _b = 0xd8 + 0x20 * _k
    FBF += [(f'h{_k}_x', 'i', _b), (f'h{_k}_y', 'i', _b + 4), (f'h{_k}_frame', 'B', _b + 8),
            (f'h{_k}_timer', 'i', _b + 0xc), (f'h{_k}_state', 'T', _b + 0x10)]
PIECEF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('vel_x', 'i', 0x18), ('vel_y', 'i', 0x1c), ('mode', 'i', 0x28),
          ('owner', 'i', 0x38), ('field_44', 'i', 0x44), ('direction', 'B', 0x56), ('draw_group', 'B', 0x57),
          ('visible', 'B', 0x5d), ('state', 'T', 0x60), ('frame', 'i', 0x78), ('frame_count', 'H', 0x86),
          ('gravity', 'i', 0xf4), ('blink', 'i', 0xf8), ('field_fc', 'i', 0xfc), ('delay', 'i', 0x10c),
          ('kind', 'B', 0x114), ('off_x', 'i', 0x118), ('off_y', 'i', 0x11c), ('parent', 'Q', 0x128)]
SPAWNF = [('field_44', 'i', 0x44), ('draw_group', 'B', 0x57), ('spawn_type', 'B', 0x85), ('parent', 'Q', 0x88),
          ('range_x', 'h', 0x92), ('range_y', 'h', 0x96), ('interval', 'h', 0xa8), ('frames', 'h', 0xaa)]
MARKF = [('parameter', 'i', 0x1a0)]
PLAYF = [('x', 'i', 0x8)]
# m: 0..5 screen, 6 zone draw group, 7 zone layers, 8 camera l, 9 camera r, 10 zone timer, 11 players, 12 mode,
#    13 draw group, 14 in editor, 15 aiz setup, 16 home low, 17 folder index, 18 hover max, 19 hover accel, 20 index,
#    21 n players, 22 n crafts, 23 n debris, 24 n markers
NM = 25


def _io(fields):
    load, store = [], []
    for name, f, off in fields:
        if f == 'T':
            load.append(f'{{ std::uint64_t a; std::memcpy(&a, b + {off}, 8); s.{name}.callback = a ? a - 0x{BASE:x}ull : 0;'
                        f' std::memcpy(&s.{name}.timer, b + {off + 8}, 4); s.{name}.priority = b[{off + 15}]; }}')
            store.append(f'{{ std::uint64_t a = s.{name}.callback ? s.{name}.callback + 0x{BASE:x}ull : 0;'
                         f' std::memcpy(b + {off}, &a, 8); std::memcpy(b + {off + 8}, &s.{name}.timer, 4);'
                         f' b[{off + 15}] = s.{name}.priority; }}')
        else:
            load.append(f'std::memcpy(&s.{name}, b + {off}, sizeof({CT[f]}));')
            store.append(f'std::memcpy(b + {off}, &s.{name}, sizeof({CT[f]}));')
    return ' '.join(load), ' '.join(store)


def _wrapper():
    parts = []
    for st, fl in (('FireBreath', FBF), ('Piece', PIECEF), ('Spawner', SPAWNF), ('Marker', MARKF), ('Player', PLAYF)):
        lo, so = _io(fl)
        parts.append(f'static void ld({st}& s, const unsigned char* b) {{ {lo} }}\n'
                     f'static void sto(const {st}& s, unsigned char* b) {{ {so} }}')
    ids = {k: v[0] for k, v in CLASSES.items()}
    return r'''
#include <cstring>
#include <map>
#include <string>
#include <vector>
#include "fire_breath.hpp"
using namespace s3k_fire_breath;
struct Log { int n; long long e[512][5]; };
static Log* lg;
static void add(long long a, long long b, long long c = 0, long long d = 0, long long e = 0) {
    if (lg->n < 512) { long long* x = lg->e[lg->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; x[4]=e; }
    ++lg->n;
}
static std::uint32_t crc(const char* s) {
    std::uint32_t c = 0xffffffffu;
    for (; *s; ++s) { c ^= (unsigned char)*s; for (int k = 0; k < 8; ++k) c = (c >> 1) ^ (0xedb88320u & (0u - (c & 1))); }
    return ~c;
}
%(parts)s
enum { STRIDE = %(stride)d, NEW0 = %(new0)d };
static const unsigned long long ENTS = 0x%(ents)xull, STUBS = 0x%(stubs)xull, BASEA = 0x%(base)xull;
struct Eng {
    unsigned char* ents; const int* m; const int* answers; int na, ai = 0, next = NEW0; const char* folder;
    std::map<int, FireBreath> fb; std::map<int, Piece> pc; std::map<int, Spawner> sp; std::map<int, Marker> mk;
    std::map<int, Player> pl; std::map<const void*, int> slot_of;
    std::vector<int> players, crafts, debris, markers;
    template <class T> T& obj(std::map<int, T>& mp, int slot) {
        auto it = mp.find(slot);
        if (it != mp.end()) return it->second;
        T& o = mp[slot]; ld(o, ents + slot * STRIDE); slot_of[&o] = slot; return o;
    }
    void flush() {
        for (auto& k : fb) sto(k.second, ents + k.first * STRIDE);
        for (auto& k : pc) sto(k.second, ents + k.first * STRIDE);
        for (auto& k : sp) sto(k.second, ents + k.first * STRIDE);
        for (auto& k : mk) sto(k.second, ents + k.first * STRIDE);
        for (auto& k : pl) sto(k.second, ents + k.first * STRIDE);
    }
    int who(const void* o) { return slot_of.at(o); }
    bool answer() { return answers[ai++ %% na] != 0; }
    template <class T> void set_animation(T& o, std::uint16_t frames, std::uint16_t anim, bool force, std::int32_t frame) {
        add(20, frames, anim * 2 + force, frame); add(21, who(&o), 0x70);
    }
    void draw_body(FireBreath& e) { add(22, who(&e), -1, e.x, e.y); }
    void local_animation(std::uint16_t frames, std::uint16_t anim) { add(20, frames, anim * 2 + 1, 0); add(21, -1, 0); }
    void draw_local(std::int32_t frame, std::int32_t x, std::int32_t y) { add(22, -1, frame, x, y); }
    std::uint16_t zone_sprite(const char* name) {
        std::string p = std::string(folder) + "/" + name + ".bin";
        std::uint32_t c = crc(p.c_str()); add(67, c, 2); return (std::uint16_t)(c ^ 0x5a5a);
    }
    std::uint16_t sfx(const char* name) { std::uint32_t c = crc(name); add(66, c); return (std::uint16_t)c; }
    void badnik_class(std::uint16_t cls, int a, int b, int c) { add(57, cls, a, b, c); }
    template <class F> void each(int cls, int kind, const std::vector<int>& v, F f) { add(10, cls, kind); for (int s : v) f(s); }
    template <class F> void for_each_fire_breath(F f) { each(%(FireBreath)d, 0x20, crafts, [&](int s) { f(obj(fb, s)); }); }
    template <class F> void for_each_active_fire_breath(F f) { each(%(FireBreath)d, 0x18, crafts, [&](int s) { f(obj(fb, s)); }); }
    template <class F> void for_each_active_player(F f) { each(%(Player)d, 0x18, players, [&](int s) { f(obj(pl, s)); }); }
    template <class F> void for_each_player(F f) { each(%(Player)d, 0x20, players, [&](int s) { f(obj(pl, s)); }); }
    template <class F> void for_each_debris(F f) { each(%(Debris)d, 0x20, debris, [&](int s) { f(obj(pc, s)); }); }
    template <class F> void for_each_marker(F f) { each(%(BoundsMarker)d, 0x18, markers, [&](int s) { f(obj(mk, s)); }); }
    template <class T> std::uint16_t entity_slot(T& o) { add(12, who(&o)); return (std::uint16_t)who(&o); }
    void add_draw_list(std::uint8_t g, std::uint16_t slot) { add(64, g, slot); }
    Spawner& create_explosion(int type, std::int32_t x, std::int32_t y) { add(14, %(Explosion)d, type, x, y); return obj(sp, next++); }
    Piece& create_debris(int data, std::int32_t x, std::int32_t y) { add(14, %(Debris)d, data, x, y); return obj(pc, next++); }
    void palette(int bank, int idx, std::uint32_t colour) { add(63, bank, idx, colour); }
    bool badnik_touch(Player& p, FireBreath& e, Hitbox h) { add(50, who(&p), who(&e), h.left * 65536 + h.top, h.right * 65536 + h.bottom); return answer(); }
    template <class T> bool touch(Player& p, T& e, Hitbox h) { add(51, who(&p), who(&e), h.left * 65536 + h.top, h.right * 65536 + h.bottom); return answer(); }
    bool boss_hit(Player& p, FireBreath& e) { add(52, who(&p), who(&e)); return answer(); }
    void check_hit(Player& p, Piece& e) { add(53, who(&p), who(&e)); }
    template <class T> void fire_hurt(Player& p, T& e) { add(54, who(&p), who(&e)); }
    Player& leader() { add(11, 0); return obj(pl, 0); }
    void give_score(Player& p, int score) { add(55, who(&p), score); }
    void play_sfx(std::uint16_t id) { add(65, id, 0, 0xff); }
    void music(int track, float speed) { std::uint32_t u; std::memcpy(&u, &speed, 4); add(56, track, u); }
    template <class T> void reset(T& o) { add(13, who(&o), 0, 0); }
    bool on_screen(FireBreath& e) { add(60, who(&e), e.range_x, e.range_y); return answer(); }
    template <class T> std::uint64_t raw(T& o) { return ENTS + (unsigned long long)who(&o) * STRIDE; }
    FireBreath* parent(Piece& p) {
        if (p.parent < ENTS || p.parent >= ENTS + 32ull * STRIDE) return nullptr;
        return &obj(fb, (int)((p.parent - ENTS) / STRIDE));
    }
    void release_lock(Marker& mk_, int side) { add(58, who(&mk_), side); }
    void signpost_drop(std::int32_t x) { add(59, x); }
    void set_scene(const char* cat, const char* name) { add(61, crc(cat), crc(name)); }
    void run_state(FireBreath& e, std::uint64_t cb) { add(40, (long long)(cb + BASEA - STUBS), e.hatch); }
    void run_hatch(FireBreath& e, std::uint64_t cb) { add(40, (long long)(cb + BASEA - STUBS), e.hatch); }
    void process_animation(Piece& p) { add(23, who(&p)); }
    bool tile_collision(Piece& p, int layers, int mode, int plane, std::int32_t xo, std::int32_t yo, bool set) {
        add(62, who(&p), (long long)layers * 0x1000000 + mode * 0x10000 + plane * 0x100 + set, xo, yo); return answer();
    }
};
static void ld_static(FireBreathStatic& s, const unsigned char* b) {
    std::memcpy(&s.class_id, b, 2); s.loaded = b[2];
    std::memcpy(&s.ani_frames, b + 4, 2); std::memcpy(&s.sfx_boss_hit, b + 6, 2); std::memcpy(&s.sfx_shot, b + 8, 2);
    std::memcpy(&s.sfx_small_flame, b + 0xa, 2); std::memcpy(&s.sfx_drop, b + 0xc, 2); std::memcpy(&s.sfx_explosion, b + 0xe, 2);
    s.bomb = b[0x10]; s.bombs = b[0x11];
    std::memcpy(s.column_l, b + 0x12, 12); std::memcpy(s.column_r, b + 0x1e, 12); std::memcpy(s.kinds, b + 0x2a, 12);
    std::memcpy(s.x_l, b + 0x38, 20); std::memcpy(s.x_r, b + 0x4c, 20); std::memcpy(s.burst, b + 0x60, 56);
    std::memcpy(s.delays, b + 0x98, 7);
    std::memcpy(&s.field_b4, b + 0xb4, 4); std::memcpy(&s.field_c0, b + 0xc0, 4); std::memcpy(&s.field_d4, b + 0xd4, 4);
}
static void sto_static(const FireBreathStatic& s, unsigned char* b) {
    std::memcpy(b, &s.class_id, 2); b[2] = s.loaded;
    std::memcpy(b + 4, &s.ani_frames, 2); std::memcpy(b + 6, &s.sfx_boss_hit, 2); std::memcpy(b + 8, &s.sfx_shot, 2);
    std::memcpy(b + 0xa, &s.sfx_small_flame, 2); std::memcpy(b + 0xc, &s.sfx_drop, 2); std::memcpy(b + 0xe, &s.sfx_explosion, 2);
    b[0x10] = s.bomb; b[0x11] = s.bombs;
    std::memcpy(b + 0x12, s.column_l, 12); std::memcpy(b + 0x1e, s.column_r, 12); std::memcpy(b + 0x2a, s.kinds, 12);
    std::memcpy(b + 0x38, s.x_l, 20); std::memcpy(b + 0x4c, s.x_r, 20); std::memcpy(b + 0x60, s.burst, 56);
    std::memcpy(b + 0x98, s.delays, 7);
    std::memcpy(b + 0xb4, &s.field_b4, 4); std::memcpy(b + 0xc0, &s.field_c0, 4); std::memcpy(b + 0xd4, &s.field_d4, 4);
}
// sc: 0 zone +0x18, 1 time enabled, 2 list pos, 3 flag 3505, 4 flag b2cb0, 5 act clear; zone_slot: 16 bytes
extern "C" int run(int which, unsigned char* ents, unsigned char* st, int* sc, unsigned char* zone_slot, const int* m,
                   const int* speeds, const int* answers, int na, const char* folder, Log* log) {
    lg = log;
    Eng eng; eng.ents = ents; eng.m = m; eng.answers = answers; eng.na = na; eng.folder = folder;
    for (int k = 0; k < m[21]; ++k) eng.players.push_back(k);
    if (which >= 7 && which < %(piece0)d) eng.crafts.push_back(%(test)d);
    eng.crafts.push_back(%(parent)d);
    for (int k = 0; k < m[22]; ++k) eng.crafts.push_back(%(craft0)d + k);
    if (which >= %(piece0)d && which < %(hover)d) eng.debris.push_back(%(test)d);
    for (int k = 0; k < m[23]; ++k) eng.debris.push_back(%(debris0)d + k);
    for (int k = 0; k < m[24]; ++k) eng.markers.push_back(%(marker0)d + k);
    FireBreathStatic s; ld_static(s, st);
    StateSlot zs; { std::uint64_t a; std::memcpy(&a, zone_slot, 8); zs.callback = a ? a - BASEA : 0;
                    std::memcpy(&zs.timer, zone_slot + 8, 4); zs.priority = zone_slot[15]; }
    std::uint8_t f3505 = (std::uint8_t)sc[3];
    std::uint16_t list_pos = (std::uint16_t)sc[2];
    Context c; c.st = &s;
    c.screen.x = m[0]; c.screen.y = m[1]; c.screen.width = m[2]; c.screen.height = m[3]; c.screen.center_x = m[4];
    c.screen.center_y = m[5];
    c.zone_draw_group = (std::uint8_t)m[6]; c.zone_layers = (std::uint8_t)m[7]; c.camera_l = m[8]; c.camera_r = m[9];
    c.zone_timer = m[10]; c.zone_18 = &sc[0]; c.zone_state = &zs; c.players = (std::uint8_t)m[11]; c.mode_34f8 = m[12];
    c.flag_3505 = &f3505; c.flag_b2cb0 = &sc[4]; c.time_enabled = &sc[1]; c.list_pos = &list_pos; c.draw_group = m[13];
    c.in_editor = m[14]; c.act_clear = &sc[5]; c.has_aiz_setup = m[15] != 0;
    c.debris_speeds = reinterpret_cast<const std::int32_t(*)[2]>(speeds); c.home_low = (std::uint16_t)m[16];
    int ret = 0;
    if (which == 0) static_load(s);
    else if (which == 1) stage_load(s, eng);
    else if (which == 4) static_update(eng);
    else if (which >= %(piece0)d && which < %(hover)d) {
        Piece& p = eng.obj(eng.pc, %(test)d);
        static const unsigned long long ST[] = {0x26f460, 0x26f6e0, 0x26f0c0, 0x26f070, 0x26ef60, 0x26f3b0, 0x26fab0};
        run_piece(p, ST[which - %(piece0)d], c, eng);
    } else if (which == %(hover)d) {
        FireBreath& e = eng.obj(eng.fb, %(test)d);
        ret = hover(e.vel_y, e.bob_down, m[18], m[19]);
    } else if (which == %(speed)d) {
        debris_speed(eng.obj(eng.pc, %(test)d), (std::uint8_t)m[20], c.debris_speeds);
    } else if (which == %(speed)d + 1) {
        std::memcpy(const_cast<int*>(speeds), kDebrisSpeeds, sizeof(kDebrisSpeeds));
    } else {
        FireBreath& e = eng.obj(eng.fb, %(test)d);
        static const unsigned long long ST[] = {0x270b90, 0x2705a0, 0x270a80, 0x270b00, 0x271120, 0x270fc0, 0x270ee0,
                                                0x270530, 0x271210, 0x270e30, 0x270f60, 0x2706b0};
        static const unsigned long long HT[] = {0x26fc90, 0x26ffc0, 0x26fd10, 0x26fc20};
        if (which == 2) create(e, c, eng);
        else if (which == 3) draw(e, c, eng);
        else if (which == 5) update(e, eng);
        else if (which == 6) check_hits(e, c, eng);
        else if (which < 19) run(e, ST[which - 7], c, eng);
        else run_hatch(e, HT[which - 19], c, eng);
    }
    eng.flush();
    if (which == 0) std::memset(st, 0, 0xf0);
    sto_static(s, st);
    { std::uint64_t a = zs.callback ? zs.callback + BASEA : 0; std::memcpy(zone_slot, &a, 8);
      std::memcpy(zone_slot + 8, &zs.timer, 4); zone_slot[15] = zs.priority; }
    sc[2] = list_pos; sc[3] = f3505;
    return ret;
}
''' % dict(parts='\n'.join(parts), stride=STRIDE, new0=NEW0, ents=ENTS, stubs=STUBS, base=BASE, piece0=PIECE0,
           hover=HOVER, speed=SPEED, test=TEST, parent=PARENT, craft0=CRAFTS[0], debris0=DEBRIS[0],
           marker0=MARKERS[0], **ids)


class Log(ctypes.Structure):
    _fields_ = [('n', ctypes.c_int), ('e', (ctypes.c_longlong * 5) * 512)]


def build_lib(tmp, src_dir=ROOT, extra=()):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(_wrapper())
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-Wno-unused-function',
                    '-Wno-unused-parameter', '-shared', '-fPIC', *extra, f'-I{src_dir}', str(src), '-o', str(lib)],
                   check=True)
    dll = ctypes.CDLL(str(lib))
    bp, ip = ctypes.POINTER(ctypes.c_ubyte), ctypes.POINTER(ctypes.c_int)
    dll.run.argtypes = [ctypes.c_int, bp, bp, ip, bp, ip, ip, ip, ctypes.c_int, ctypes.c_char_p, ctypes.POINTER(Log)]
    dll.run.restype = ctypes.c_int
    return dll


def s32(x):
    x &= 0xffffffff
    return x - (1 << 32) if x >> 31 else x


def s16(x):
    x &= 0xffff
    return x - (1 << 16) if x >> 15 else x


class Emu:
    def __init__(self, exe):
        data = Path(exe).read_bytes()
        mu = self.mu = Uc(UC_ARCH_X86, UC_MODE_64)
        pe = struct.unpack_from('<I', data, 0x3c)[0]
        count, opt = struct.unpack_from('<H', data, pe + 6)[0], struct.unpack_from('<H', data, pe + 20)[0]
        sections = [struct.unpack_from('<IIII', data, pe + 24 + opt + 40 * k + 8) for k in range(count)]
        lo, hi = CODE
        vsize, sva, rsize, raw = next(s for s in sections if s[1] <= lo - BASE < s[1] + s[0])
        mu.mem_map(lo, hi - lo, UC_PROT_ALL)
        mu.mem_write(lo, data[raw + lo - BASE - sva:raw + hi - BASE - sva])
        self.read = {}
        for va in DATA_PAGES:
            mu.mem_map(va, 0x1000, UC_PROT_ALL)
            for s in sections:
                if s[1] <= va - BASE < s[1] + s[0]:
                    off = s[3] + va - BASE - s[1]
                    mu.mem_write(va, data[off:off + 0x1000])
        for va in (0x142e70000, 0x142e8c000, 0x143db4000, 0x143db5000, 0x143db7000, 0x144000000):
            mu.mem_map(va, 0x1000, UC_PROT_ALL)
        for va, size in ((ENTS, NSLOT * STRIDE), (API, 0x1000), (STUBS, 0x1000), (SETTINGS, 0x1000),
                         (SCREENS, 0x97000), (SCENE, 0x4c4000), (STATICS, STATIC_SIZE * len(CLASSES)), (DONE, 0x1000),
                         (STACK - 0x10000, 0x20000)):
            mu.mem_map(va, (size + 0xfff) & ~0xfff, UC_PROT_ALL)
        for va, ptr in ((0x142e70150, API), (0x142e70188, SETTINGS), (0x142e70190, SCREENS), (0x144000210, SCENE)):
            mu.mem_write(va, struct.pack('<Q', ptr))
        for off in API_STUBS:
            mu.mem_write(API + off, struct.pack('<Q', STUBS + off))
        mu.mem_write(STUBS, b'\xc3' * 0x1000)
        mu.mem_write(DONE, b'\xc3')
        mu.hook_add(UC_HOOK_CODE, self.on_api, begin=STUBS, end=STUBS + 0xfff)
        for rva in CALLS:
            mu.hook_add(UC_HOOK_CODE, self.on_call, begin=BASE + rva, end=BASE + rva)
        mu.hook_add(UC_HOOK_CODE, self.on_memset, begin=0x140a4c040, end=0x140a4c040)
        mu.hook_add(UC_HOOK_CODE, self.on_strcpy, begin=0x140a55ef8, end=0x140a55ef8)
        mu.hook_add(UC_HOOK_CODE, self.on_strcat, begin=0x140a55f58, end=0x140a55f58)

    def static(self, name):
        return STATICS + STATIC_SIZE * list(CLASSES).index(name)

    def cstr(self, va):
        out = b''
        while True:
            c = bytes(self.mu.mem_read(va + len(out), 1))
            if c == b'\0':
                return out.decode('latin-1')
            out += c

    def ret(self):
        mu = self.mu
        rsp = mu.reg_read(UC_X86_REG_RSP)
        mu.reg_write(UC_X86_REG_RIP, struct.unpack('<Q', bytes(mu.mem_read(rsp, 8)))[0])
        mu.reg_write(UC_X86_REG_RSP, rsp + 8)

    def on_memset(self, mu, address, size, user):
        rcx, rdx, r8 = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX), mu.reg_read(UC_X86_REG_R8)
        mu.mem_write(rcx, bytes([rdx & 0xff]) * r8)
        self.ret()

    def on_strcpy(self, mu, address, size, user):
        rcx, r8 = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_R8)
        mu.mem_write(rcx, self.cstr(r8).encode('latin-1') + b'\0')
        mu.reg_write(UC_X86_REG_RAX, 0)
        self.ret()

    def on_strcat(self, mu, address, size, user):
        rcx, r8 = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_R8)
        mu.mem_write(rcx, (self.cstr(rcx) + self.cstr(r8)).encode('latin-1') + b'\0')
        mu.reg_write(UC_X86_REG_RAX, 0)
        self.ret()

    def slot(self, addr):
        return (addr - ENTS) // STRIDE

    def answer(self):
        a = self.answers[self.ai % len(self.answers)]
        self.ai += 1
        return a

    def hitbox(self, ptr):
        l, t, r, b = struct.unpack('<4h', bytes(self.mu.mem_read(ptr, 8)))
        return l * 65536 + t, r * 65536 + b

    def on_call(self, mu, address, size, user):
        kind = CALLS[address - BASE]
        rcx, rdx, r8, r9 = (mu.reg_read(r) for r in (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9))
        ret = 0
        if kind in ('badnik_touch', 'touch'):
            self.log.append((50 if kind == 'badnik_touch' else 51, self.slot(rcx), self.slot(rdx), *self.hitbox(r8)))
            ret = self.answer()
        elif kind == 'boss_hit':
            self.log.append((52, self.slot(rcx), self.slot(rdx), 0, 0))
            ret = self.answer()
        elif kind == 'check_hit':
            self.log.append((53, self.slot(rcx), self.slot(rdx), 0, 0))
        elif kind == 'fire_hurt':
            self.log.append((54, self.slot(rcx), self.slot(rdx), 0, 0))
        elif kind == 'score':
            self.log.append((55, self.slot(rcx), s32(rdx), 0, 0))
        elif kind == 'music':
            self.log.append((56, s32(rcx), mu.reg_read(UC_X86_REG_XMM1) & 0xffffffff, 0, 0))
        elif kind == 'classes':
            self.log.append((57, rcx & 0xffff, rdx & 0xff, r8 & 0xff, r9 & 0xff))
        elif kind == 'release':
            self.log.append((58, self.slot(rcx), rdx & 0xff, 0, 0))
        elif kind == 'signpost':
            self.log.append((59, s32(rcx), 0, 0, 0))
        mu.reg_write(UC_X86_REG_RAX, ret)
        self.ret()

    def on_api(self, mu, address, size, user):
        rcx, rdx, r8, r9 = (mu.reg_read(r) for r in (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9))
        rsp = mu.reg_read(UC_X86_REG_RSP)
        arg = lambda k: struct.unpack('<q', bytes(mu.mem_read(rsp + 0x28 + 8 * k, 8)))[0]
        if address >= CB0:
            ent = mu.reg_read(UC_X86_REG_RCX)
            self.log.append((40, address - STUBS, bytes(mu.mem_read(ent + 0x138, 1))[0], 0, 0))
            self.ret()
            return
        kind = API_STUBS.get(address - STUBS)
        ids = {k: v[0] for k, v in CLASSES.items()}
        ret = 0
        if kind in ('active', 'all'):
            cls = rcx & 0xffff
            items = {ids['Player']: self.players, ids['FireBreath']: self.crafts, ids['Debris']: self.debris,
                     ids['BoundsMarker']: self.markers}.get(cls, [])
            items = [ENTS + STRIDE * k for k in items]
            cur = struct.unpack('<Q', bytes(mu.mem_read(rdx, 8)))[0]
            if cur == 0:
                self.log.append((10, cls, 0x18 if kind == 'active' else 0x20, 0, 0))
                nxt = 0
            else:
                nxt = items.index(cur) + 1
            if nxt < len(items):
                mu.mem_write(rdx, struct.pack('<Q', items[nxt]))
                ret = 1
        elif kind == 'get':
            self.log.append((11, rcx & 0xffff, 0, 0, 0))
            ret = ENTS + STRIDE * (rcx & 0xffff)
        elif kind == 'slot':
            self.log.append((12, self.slot(rcx), 0, 0, 0))
            ret = self.slot(rcx)
        elif kind == 'reset':
            self.log.append((13, self.slot(rcx), s32(rdx), r8 & 0xffffffffffffffff, 0))
        elif kind == 'create':
            self.log.append((14, rcx & 0xffff, rdx, s32(r8), s32(r9)))
            ret = ENTS + STRIDE * self.next
            self.next += 1
        elif kind == 'onscreen':
            rx, ry = struct.unpack('<2i', bytes(mu.mem_read(rdx, 8)))
            assert rdx == rcx + 0x20
            self.log.append((60, self.slot(rcx), rx, ry, 0))
            ret = self.answer()
        elif kind == 'drawlist':
            self.log.append((64, rcx & 0xff, rdx & 0xffff, 0, 0))
        elif kind == 'palette':
            self.log.append((63, rcx & 0xff, rdx & 0xff, r8 & 0xffffffff, 0))
        elif kind == 'draw':
            x, y = struct.unpack('<2i', bytes(mu.mem_read(rdx, 8)))
            assert r8 & 0xff == 0
            if ENTS <= rcx < ENTS + NSLOT * STRIDE:
                assert (rcx - ENTS) % STRIDE == 0x70 and rdx == rcx - 0x68
                self.log.append((22, self.slot(rcx), -1, x, y))
            else:
                self.log.append((22, -1, struct.unpack('<i', bytes(mu.mem_read(rcx + 8, 4)))[0], x, y))
        elif kind == 'loadanim':
            self.log.append((67, zlib.crc32(self.cstr(rcx).encode('latin-1')), rdx & 0xff, 0, 0))
            ret = (zlib.crc32(self.cstr(rcx).encode('latin-1')) ^ 0x5a5a) & 0xffff
        elif kind == 'anim':
            frame = struct.unpack('<i', bytes(mu.mem_read(rsp + 0x28, 4)))[0]
            self.log.append((20, rcx & 0xffff, (rdx & 0xffff) * 2 + (r9 & 0xff), frame, 0))
            if ENTS <= r8 < ENTS + NSLOT * STRIDE:
                self.log.append((21, self.slot(r8), (r8 - ENTS) % STRIDE, 0, 0))
            else:
                mu.mem_write(r8 + 8, struct.pack('<i', frame))
                self.log.append((21, -1, 0, 0, 0))
        elif kind == 'process':
            assert (rcx - ENTS) % STRIDE == 0x70
            self.log.append((23, self.slot(rcx), 0, 0, 0))
        elif kind == 'tiles':
            xo, yo, setp = arg(0) & 0xffffffff, arg(1) & 0xffffffff, arg(2) & 0xff
            self.log.append((62, self.slot(rcx), (rdx & 0xff) * 0x1000000 + (r8 & 0xff) * 0x10000 + (r9 & 0xff) * 0x100
                             + setp, s32(xo), s32(yo)))
            ret = self.answer()
        elif kind == 'getsfx':
            c = zlib.crc32(self.cstr(rcx).encode('latin-1'))
            self.log.append((66, c, 0, 0, 0))
            ret = c & 0xffff
        elif kind == 'play':
            self.log.append((65, rcx & 0xffff, rdx & 0xffffffff, r8 & 0xff, 0))
        elif kind == 'scene':
            self.log.append((61, zlib.crc32(self.cstr(rcx).encode()), zlib.crc32(self.cstr(rdx).encode()), 0, 0))
        mu.reg_write(UC_X86_REG_RAX, ret & 0xffffffffffffffff)

    def run(self, which, inp):
        mu = self.mu
        self.log, self.next, self.ai = [], NEW0, 0
        self.answers = inp['answers']
        m = inp['m']
        self.players = list(range(m[21]))
        self.crafts = ([TEST] if 7 <= which < PIECE0 else []) + [PARENT] + [CRAFTS[0] + k for k in range(m[22])]
        self.debris = ([TEST] if PIECE0 <= which < HOVER else []) + [DEBRIS[0] + k for k in range(m[23])]
        self.markers = [MARKERS[0] + k for k in range(m[24])]
        ids = {k: v[0] for k, v in CLASSES.items()}
        mu.mem_write(ENTS, bytes(inp['ents']))
        for name, (cid, ptr) in CLASSES.items():
            mu.mem_write(self.static(name), bytes(STATIC_SIZE))
            mu.mem_write(self.static(name), struct.pack('<H', cid))
            mu.mem_write(ptr, struct.pack('<Q', 0 if (name == 'S3K_AIZSetup' and not m[15]) else self.static(name)))
        mu.mem_write(self.static('FireBreath'), bytes(inp['st']))
        z = self.static('Zone')
        mu.mem_write(z + 8, bytes(inp['zone_slot']))
        mu.mem_write(z + 0x18, struct.pack('<i', inp['sc'][0]))
        mu.mem_write(z + 0x14c, struct.pack('<iii', m[10], 0, 0))
        mu.mem_write(z + 0x150, struct.pack('<i', m[8]))
        mu.mem_write(z + 0x160, struct.pack('<i', m[9]))
        mu.mem_write(z + 0x240, bytes([m[7] & 0xff]))
        mu.mem_write(z + 0x25e, bytes([m[6] & 0xff]))
        mu.mem_write(z + 0x894, struct.pack('<H', m[17]))
        mu.mem_write(self.static('Debris') + 0x238, struct.pack('<76i', *inp['speeds']))
        mu.mem_write(self.static('ActClear') + 0x10, struct.pack('<i', inp['sc'][5]))
        mu.mem_write(SCENE + 4, bytes([m[11] & 0xff]))
        mu.mem_write(SCENE + 0x4c34f8, struct.pack('<i', m[12]))
        mu.mem_write(SCENE + 0x4c3505, bytes([inp['sc'][3] & 0xff]))
        mu.mem_write(SCENE + 0xb2cb0, struct.pack('<i', inp['sc'][4]))
        mu.mem_write(SETTINGS, struct.pack('<Q', ENTS + STRIDE * TEST))
        mu.mem_write(SETTINGS + 0x1c, struct.pack('<i', m[13]))
        mu.mem_write(SETTINGS + 0x24, struct.pack('<H', inp['sc'][2] & 0xffff))
        mu.mem_write(SETTINGS + 0x2c, struct.pack('<i', m[14]))
        mu.mem_write(SETTINGS + 0x3c, struct.pack('<i', inp['sc'][1]))
        mu.mem_write(SCREENS + 0x96000, struct.pack('<6i', *m[0:6]))
        rsp = STACK - 0x100
        mu.mem_write(rsp, struct.pack('<Q', DONE))
        mu.mem_write(rsp + 8, struct.pack('<I', 0xabcd0000 | (m[16] & 0xffff)))
        mu.reg_write(UC_X86_REG_RSP, rsp)
        ent = ENTS + STRIDE * TEST
        if which == 0:
            mu.reg_write(UC_X86_REG_RCX, self.static('FireBreath'))
        elif which == TABLE:
            mu.reg_write(UC_X86_REG_RCX, self.static('Debris'))
        elif which == HOVER:
            mu.reg_write(UC_X86_REG_RCX, ent + 0x1c)
            mu.reg_write(UC_X86_REG_RDX, ent + 0xc4)
            mu.reg_write(UC_X86_REG_R8, m[18] & 0xffffffff)
            mu.reg_write(UC_X86_REG_R9, m[19] & 0xffffffff)
        elif which == SPEED:
            mu.reg_write(UC_X86_REG_RCX, ent)
            mu.reg_write(UC_X86_REG_RDX, 0xab00 | (m[20] & 0xff))
        else:
            mu.reg_write(UC_X86_REG_RCX, ent)
        mu.emu_start(BASE + ENTRIES[which], DONE, count=500000)
        sc = list(inp['sc'])
        sc[0] = struct.unpack('<i', bytes(mu.mem_read(z + 0x18, 4)))[0]
        sc[1] = struct.unpack('<i', bytes(mu.mem_read(SETTINGS + 0x3c, 4)))[0]
        sc[2] = struct.unpack('<H', bytes(mu.mem_read(SETTINGS + 0x24, 2)))[0]
        sc[3] = bytes(mu.mem_read(SCENE + 0x4c3505, 1))[0]
        sc[4] = struct.unpack('<i', bytes(mu.mem_read(SCENE + 0xb2cb0, 4)))[0]
        sc[5] = struct.unpack('<i', bytes(mu.mem_read(self.static('ActClear') + 0x10, 4)))[0]
        if which == TABLE:
            return dict(table=list(struct.unpack('<76i', bytes(mu.mem_read(self.static('Debris') + 0x238, 76 * 4)))))
        return dict(ents=bytes(mu.mem_read(ENTS, NSLOT * STRIDE)), st=bytes(mu.mem_read(self.static('FireBreath'), 0xf0)),
                    zone_slot=bytes(mu.mem_read(z + 8, 16)), sc=sc, ret=mu.reg_read(UC_X86_REG_RAX) & 0xff,
                    log=self.log)


def scenario(r, which, folders):
    ents = bytearray(r.getrandbits(8) for _ in range(NSLOT * STRIDE))
    for k in range(NSLOT):   # the state slots' priorities: mostly none
        for off in (0x6f, 0xf7, 0x117, 0x137):
            if r.random() < 0.85:
                ents[k * STRIDE + off] = 0
    e = TEST * STRIDE
    pk = lambda fmt, off, v, base=e: struct.pack_into(fmt, ents, base + off, v)
    ch = r.choice
    pk('<i', 0x90, ch([0, 1, 2, 0x10, 0x27, 0x28, 0x3b, 0x3c, 0x4f, 0x50, 0x59, 0x5a, 0x77, 0x78, 0xb3, 0xb4, 0xb5,
                       -1, r.randint(-2**31, 2**31 - 1)]))
    pk('<i', 0x94, ch([0, 0, 1, r.randint(-2**31, 2**31 - 1)]))
    ents[e + 0xac] = ch([0, 1, 1, 2, 6, 0xff])
    pk('<i', 0xb0, ch([0, 0, 0, 1, 2, 3, 0x20, -1, r.randint(-2**31, 2**31 - 1)]))
    ents[e + 0x56] = ch([0, 0, 1, 1, 2, 3])
    ents[e + 0x5e] = ch([0, 1, 1])
    ents[e + 0xc4] = ch([0, 1, 2])
    amax, acc = ch([0xc000, 0x10000, r.randint(0, 0x100000)]), ch([0x1000, 0x800, r.randint(-0x8000, 0x8000)])
    pk('<i', 0xc8, amax)
    pk('<i', 0xcc, acc)
    pk('<i', 0x1c, ch([amax, -amax, amax - acc, acc - amax, amax - acc + 1, acc - amax - 1, 0,
                       r.randint(-0x20000, 0x20000), r.randint(-2**31, 2**31 - 1)]))
    ents[e + 0xd1] = ch([0, 1, 1, 2, 5, 0xff])
    pk('<i', 0xd4, ch([0, 0, 1, 1, 2]))
    ents[e + 0x138] = ch([0, 1, 2])
    ents[e + 0x57] = r.randint(0, 0xff)
    for k in range(3):
        b = 0xd8 + 0x20 * k
        pk('<i', b + 0xc, ch([0, 1, 2, 6, 0x18, 0x19, 0x1a, 0x31, 0x32, 0x33, -1, -3, r.randint(-2**31, 2**31 - 1)]))
    y = r.randint(-0x8000000, 0x8000000)
    pk('<i', 0xc, y)
    pk('<i', 0xa4, ch([y, y + 0x10000, y - 0x10000, y + 0x10001, y + 0xffff, r.randint(-2**31, 2**31 - 1)]))
    pk('<i', 0x9c, ch([y, y - 0x10000, y - 0xffff, y - 0x10001, r.randint(-2**31, 2**31 - 1)]))
    x, vx = r.randint(-0x8000000, 0x8000000), ch([0, 1, -1, 0x10000, -0x10000, r.randint(-0x40000, 0x40000)])
    pk('<i', 0x8, x)
    pk('<i', 0x18, vx)
    pk('<i', 0xa0, ch([x + vx, x + vx + 1, x + vx - 1, r.randint(-2**31, 2**31 - 1)]))
    pk('<i', 0x98, ch([x + vx, x + vx + 1, x + vx - 1, r.randint(-2**31, 2**31 - 1)]))
    # a piece
    pk('<i', 0x10c, ch([0, 1, 2, -1, 0x20, r.randint(-2**31, 2**31 - 1)]))
    if which >= PIECE0:
        ents[e + 0x114] = ch([0, 1, 2]) if which in (PIECE0 + 5,) else ch([0, 0, 1, 2, 3])
        pk('<i', 0x28, ch([0, 0, 1, 2]))
        pk('<i', 0x78, ch([0, 1, 2, 5, r.randint(-5, 0x10)]))
        pk('<H', 0x86, ch([0, 1, 2, 3, 6]))
        pk('<Q', 0x128, ENTS + PARENT * STRIDE if (which != PIECE0 + 6 or r.random() < 0.8) else 0)
    # the parent craft
    pk('<i', 0xd4, ch([0, 0, 1, 1, 2]), PARENT * STRIDE)
    ents[PARENT * STRIDE + 0x56] = ch([0, 1, 2])
    # debris and markers
    for k in DEBRIS:
        pk('<i', 0x38, ch([TEST, TEST, PARENT, r.randint(0, 0xffff)]), k * STRIDE)
    for k in MARKERS:
        pk('<i', 0x1a0, ch([1, 1, 0, 2]), k * STRIDE)
    st = bytearray(r.getrandbits(8) for _ in range(0xf0))
    st[0:2] = struct.pack('<H', CLASSES['FireBreath'][0])
    st[0x10] = r.randint(0, 11)
    st[0x11] = ch([0, 1, 5, 10, 11, 11, 12, 13, r.randint(0, 0xff)])
    for k in range(12):
        st[0x12 + k] = r.randint(0, 4)
        st[0x1e + k] = r.randint(0, 4)
        st[0x2a + k] = ch([0, 1, 1, 2])
    zone_slot = bytearray(r.getrandbits(8) for _ in range(16))
    if r.random() < 0.85:
        zone_slot[15] = 0
    sx, sy = r.randint(-0x4000, 0x4000), r.randint(-0x4000, 0x4000)
    m = [sx, sy, ch([320, 424, r.randint(-0x400, 0x400)]), ch([224, 240, r.randint(-0x400, 0x400)]),
         ch([160, 212, r.randint(-0x400, 0x400)]), ch([112, 120, r.randint(-0x400, 0x400)]), r.randint(0, 0xff),
         r.randint(0, 0xff), r.randint(-0x8000, 0x8000), r.randint(-0x8000, 0x8000), r.randint(-2**31, 2**31 - 1),
         ch([1, 2, 3, 4, 4]), ch([0, 0, 1, 5]), 0, ch([0, 0, 1]), ch([0, 1]), r.randint(0, 0xffff),
         r.randint(0, len(folders) - 1), r.randint(-0x20000, 0x20000), r.randint(-0x4000, 0x4000), r.randint(0, 0xff),
         r.randint(0, 3), r.randint(0, 2), r.randint(0, 6), r.randint(0, 3)]
    m[13] = ch([ents[e + 0x57], (ents[e + 0x57] - 1) & 0xff, r.randint(0, 0xff)])
    if which >= PIECE0:   # a piece's y around the screen's limits
        py = ch([sy - 0x20, sy - 0x1f, sy - 0x21, m[3] + 0x20 + sy, m[3] + 0x1f + sy, m[5] + sy, m[5] + sy - 1,
                 r.randint(-0x8000, 0x7fff)])
        dy = {PIECE0: -4, PIECE0 + 2: 4}.get(which, 0)
        pk('<i', 0xc, s32(((py - dy) << 16) | r.randint(0, 0xffff)))
    if which == 7:   # player 1 right of the craft
        pk('<i', 0x8, s32(x + ch([1, 0, -1, 0x100000])), 0)
    sc = [r.randint(-2**31, 2**31 - 1), r.randint(-2**31, 2**31 - 1), r.randint(0, 0xffff), r.randint(0, 0xff),
          r.randint(-2**31, 2**31 - 1), r.randint(-2**31, 2**31 - 1)]
    speeds = [r.randint(-0x40000, 0x40000) for _ in range(76)]
    answers = [r.choice([0, 1]) for _ in range(r.choice([1, 3, 7, 16]))]
    if which == 5:   # Update: fake callbacks, some none
        for off in (0x60, 0xe8, 0x108, 0x128):
            pk('<Q', off, ch([0, CB0 + 0x10 * r.randint(0, NCB - 1), CB0 + 0x10 * r.randint(0, NCB - 1)]))
            pk('<i', off + 8, ch([0, 0, 1, 2, -1]))
    return dict(ents=ents, st=st, zone_slot=zone_slot, m=m, sc=sc, speeds=speeds, answers=answers)


def compare(dll, emu, which, inp, folders):
    o = emu.run(which, inp)
    if which == TABLE:
        mine = (ctypes.c_int * 76)(*inp['speeds'])
        dll.run(which, (ctypes.c_ubyte * len(inp['ents'])).from_buffer_copy(bytes(inp['ents'])),
                (ctypes.c_ubyte * 0xf0).from_buffer_copy(bytes(inp['st'])), (ctypes.c_int * 6)(*inp['sc']),
                (ctypes.c_ubyte * 16).from_buffer_copy(bytes(inp['zone_slot'])), (ctypes.c_int * NM)(*inp['m']), mine,
                (ctypes.c_int * len(inp['answers']))(*inp['answers']), len(inp['answers']),
                folders[inp['m'][17]].encode('latin-1'), ctypes.byref(Log()))
        return [] if list(mine) == o['table'] else [f'table {o["table"]} vs {list(mine)}']
    B = lambda b: (ctypes.c_ubyte * len(b)).from_buffer_copy(bytes(b))
    I = lambda v: (ctypes.c_int * len(v))(*v)
    ents, st, zs = B(inp['ents']), B(inp['st']), B(inp['zone_slot'])
    sc = I(inp['sc'])
    log = Log()
    ret = dll.run(which, ents, st, sc, zs, I(inp['m']), I(inp['speeds']), I(inp['answers']), len(inp['answers']),
                  folders[inp['m'][17]].encode('latin-1'), ctypes.byref(log))
    diffs = []

    def cmp(name, a, b):
        if a != b:
            at = next((i for i in range(min(len(a), len(b))) if a[i] != b[i]), 0)
            diffs.append(f'{name} +{at:#x}: {a[at:at + 8].hex()} vs {b[at:at + 8].hex()}')

    cmp('ents', o['ents'], bytes(ents))
    cmp('static', o['st'], bytes(st))
    cmp('zone slot', o['zone_slot'], bytes(zs))
    if o['sc'] != list(sc):
        diffs.append(f'scene {o["sc"]} vs {list(sc)}')
    if which == HOVER and o['ret'] != (ret & 0xff):
        diffs.append(f'ret {o["ret"]} vs {ret}')
    mine = [tuple(log.e[k]) for k in range(min(log.n, 512))]
    a = [tuple(x) for x in o['log']]
    if a[:512] != mine or len(a) != log.n:
        at = next((i for i in range(min(len(a), len(mine))) if a[i] != mine[i]), min(len(a), len(mine)))
        diffs.append(f'log at {at}: {a[at:at + 3]} vs {mine[at:at + 3]} ({len(a)} vs {log.n})')
    return diffs


def folder_names(exe):
    data = Path(exe).read_bytes()
    pe = struct.unpack_from('<I', data, 0x3c)[0]
    count, opt = struct.unpack_from('<H', data, pe + 6)[0], struct.unpack_from('<H', data, pe + 20)[0]
    sections = [struct.unpack_from('<IIII', data, pe + 24 + opt + 40 * k + 8) for k in range(count)]
    va = 0x140c3a8f0 - BASE
    s = next(s for s in sections if s[1] <= va < s[1] + s[0])
    off = s[3] + va - s[1]
    names = []
    for k in range(8):
        raw = data[off + 0x6c * k:off + 0x6c * k + 0x40]
        names.append(raw.split(b'\0')[0].decode('latin-1'))
    return names


def main(exe, iterations=20000, src_dir=ROOT, quiet=False, seed=1, extra=(), only=None):
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp, src_dir, extra)
        emu = Emu(exe)
        folders = folder_names(exe)
        r = random.Random(seed)
        bad = 0
        for which, name in enumerate(NAMES):
            if only is not None and name not in only:
                continue
            bad_here = 0
            n = iterations if which not in (0, 1, TABLE) else max(1, iterations // 100)
            for it in range(n):
                diffs = compare(dll, emu, which, scenario(r, which, folders), folders)
                if diffs:
                    bad_here += 1
                    if not quiet and bad_here <= 3:
                        print(name, it, diffs[:4])
            if not quiet:
                print(f'{name}: {n - bad_here}/{n} identical')
            bad += bad_here
        return bad


if __name__ == '__main__':
    sys.exit(1 if main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000,
                       only=sys.argv[3].split(',') if len(sys.argv) > 3 else None) else 0)
