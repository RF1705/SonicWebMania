#!/usr/bin/env python3
"""Differential test of act_transfer.hpp against the original store, restore and Angel Island Act 2 takeover.

Runs the store 0x1ffd80, the restore 0x1fd780 and the takeover 0x276ab0 of your local SonicOrigins.exe in the
Unicorn emulator; the player copy 0x1708e0, the header copy 0x1fc970 and the slot setter run as they are. The
engine API they use (the entity loops, GetEntity, GetEntitySlot, CreateEntity, CopyEntity, SetSpriteAnimation,
GetTileLayer, CopyPalette, DrawDynamicAniTiles) and the callees (the shield restore 0x1e3040, the SignPost,
ItemBox and Capsule set-ups 0x1f4600, 0x1d1d40, 0x1c2d10, 0x1c5200 and the memset 0xa4c040) are stubbed and
logged. Random entities of the ten classes (up to past the 288 the store keeps), the scene's globals, the Zone,
Camera, Player, StarPost and S3K_AIZSetup statics and the screen are compared with the core: all the entities'
memory, the kept copies, the statics, the globals and every call with its arguments.

    python3 diff_act_transfer.py /path/to/SonicOrigins.exe [iterations]
"""
import ctypes
import random
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64, UC_PROT_ALL, Uc
from unicorn.x86_const import (UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX,
                               UC_X86_REG_RIP, UC_X86_REG_RSP)

ROOT = Path(__file__).resolve().parent
BASE = 0x140000000
CODE = (0x140001000, 0x140400000)
ENTRIES = [0x1ffd80, 0x1fd780, 0x276ab0]
NAMES = ['store', 'restore', 'aiz2_takeover']
STRIDE = 0x8a0
FIXED = 0x48                       # slots 0..0x47 (the camera at 0x3c)
POOL_N = FIXED + 0x150             # then the made ones
POOL, API, STUBS, SETTINGS, SCREENS, SCENE, STATICS, LAYERS, DONE = (
    0x300000000, 0x310000000, 0x320000000, 0x321000000, 0x330000000, 0x340000000, 0x350000000, 0x358000000,
    0x360000000)
STACK = 0x7ff00000
KEPT = 0x4a0
KEPT_SIZE = 288 * STRIDE
API_STUBS = {0x18: 'active', 0x20: 'all', 0x38: 'get', 0x40: 'slot', 0x70: 'create', 0x78: 'copy', 0x388: 'anim',
             0x3d8: 'layer', 0x290: 'palette', 0x318: 'anitiles'}
CALLS = {0x1e3040: 'shield', 0x1f4600: 'signpost', 0x1d1d40: 'itembox', 0x1c2d10: 'capsule', 0x1c5200: 'capsule2',
         0xa4c040: 'memset'}
# class: (id, static pointer); the static's +0 is the class id
CLASSES = {'Player': (7, 0x143db5958), 'Shield': (8, 0x143db5a70), 'InvincibleStars': (9, 0x143db5738),
           'SignPost': (10, 0x143db5ac8), 'ItemBox': (11, 0x143db57e8), 'Capsule': (12, 0x143db5418),
           'Animals': (13, 0x143db5308), 'SuperFlicky': (14, 0x143fba590), 'SuperSparkle': (15, 0x143fba5e8),
           'ImageTrail': (16, 0x143db56e0), 'TitleCard': (17, 0x143db5c88), 'S3K_AIZFire': (18, 0x143db8a10),
           'Zone': (19, 0x143db5ce0), 'Camera': (20, 0x143db53c0), 'StarPost': (21, 0x143db5c28),
           'FXAniTiles': (22, 0x143db47a8), 'S3K_AIZSetup': (23, 0x143db7990)}
KINDS = ['Player', 'Shield', 'InvincibleStars', 'SignPost', 'ItemBox', 'Capsule', 'Animals', 'SuperFlicky',
         'SuperSparkle', 'ImageTrail']
STATIC_SIZE = 0x2000
GLOB = [('stored', 0x18), ('count', 0x1c), ('mode', 0x4c3410), ('offset_x', 0x4c347c), ('offset_y', 0x4c3480),
        ('zone_14c', 0x4c34a4), ('bound_l', 0x4c341c), ('bound_r', 0x4c342c), ('bound_t', 0x4c343c),
        ('bound_b', 0x4c344c), ('camera_x', 0x4c345c), ('camera_y', 0x4c3460), ('lives', 0xc3334),
        ('score', 0xc332c), ('shield', 0xc32dc)]
TIME = [0xc3320, 0xc3324, 0xc3328]

# Struct fields: (name, fmt, offset); S a callback (relocated), Q raw, T a state slot.
STOREF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('field_38', 'i', 0x38), ('active', 'B', 0x54), ('state', 'S', 0x60),
          ('state_rest', 'Q', 0x68), ('saved_state', 'S', 0x70), ('saved_rest', 'Q', 0x78)]
TRAILF = [('x', 'i', 0x8), ('y', 'i', 0xc)] + [(f'{c}{k}', 'i', 0x74 + 8 * k + (4 if c == 'y' else 0))
                                               for k in range(7) for c in 'xy']
LEADF = [('lives', 'i', 0xd4), ('score', 'i', 0xd8), ('shield', 'b', 0xe8), ('stat_390', 'i', 0x390),
         ('stat_394', 'i', 0x394), ('stat_398', 'i', 0x398)] + [(f'stat_{o:x}', 'B', o) for o in range(0x39c, 0x3a2)]
RESTF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('class_id', 'H', 0x3e), ('draw_group', 'B', 0x57), ('type', 'i', 0x70),
         ('shield_frame', 'i', 0x90), ('shield_anim', 'H', 0x94), ('shield', 'B', 0xe8), ('capsule_state', 'T', 0x110),
         ('capsule_12c', 'i', 0x12c), ('anim_frame', 'i', 0x140), ('anim', 'H', 0x144), ('anim_speed', 'H', 0x148),
         ('capsule_158', 'i', 0x158), ('ani_frames', 'H', 0x190)]
CAMF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('state', 'T', 0x60), ('target', 'Q', 0x70), ('bound_l', 'i', 0xf4),
        ('bound_r', 'i', 0xf8), ('bound_t', 'i', 0xfc), ('bound_b', 'i', 0x100)]
RPLAYF = [('on_ground', 'i', 0x50), ('state', 'T', 0xf0), ('camera', 'Q', 0x130), ('field_1e0', 'i', 0x1e0)]
ZONEF = [('camera_l', 'i', 0x150), ('camera_r', 'i', 0x160), ('camera_t', 'i', 0x170), ('camera_b', 'i', 0x180),
         ('player_l', 'i', 0x190), ('player_r', 'i', 0x1a0), ('player_t', 'i', 0x1b0), ('player_b', 'i', 0x1c0),
         ('death', 'i', 0x1d0), ('right_on', 'i', 0x1f0), ('field_224', 'i', 0x224), ('group_25e', 'B', 0x25e),
         ('group_260', 'B', 0x260)]
TSHF = [('collision_layers', 'B', 0x58), ('field_cc', 'i', 0xcc)]
TPLF = [('anim_frame_count', 'H', 0x14e), ('anim', 'H', 0x144), ('ani_frames', 'H', 0x190)]
FIREF = [('state', 'T', 0x60), ('active', 'B', 0x54)]
CT = {'i': 'std::int32_t', 'H': 'std::uint16_t', 'B': 'std::uint8_t', 'b': 'std::int8_t', 'Q': 'std::uint64_t',
      'S': 'std::uint64_t'}


def _io(var, fields):
    load, store = [], []
    for name, f, off in fields:
        if f == 'S':
            load.append(f'{{ std::uint64_t a; std::memcpy(&a, b + {off}, 8); {var}.{name} = a ? a - 0x{BASE:x}ull : 0; }}')
            store.append(f'{{ std::uint64_t a = {var}.{name} ? {var}.{name} + 0x{BASE:x}ull : 0; std::memcpy(b + {off}, &a, 8); }}')
        elif f == 'T':
            load.append(f'{{ std::uint64_t a; std::memcpy(&a, b + {off}, 8); {var}.{name}.callback = a ? a - 0x{BASE:x}ull : 0;'
                        f' std::memcpy(&{var}.{name}.timer, b + {off + 8}, 4); {var}.{name}.priority = b[{off + 15}]; }}')
            store.append(f'{{ std::uint64_t a = {var}.{name}.callback ? {var}.{name}.callback + 0x{BASE:x}ull : 0;'
                         f' std::memcpy(b + {off}, &a, 8); std::memcpy(b + {off + 8}, &{var}.{name}.timer, 4);'
                         f' b[{off + 15}] = {var}.{name}.priority; }}')
        else:
            load.append(f'std::memcpy(&{var}.{name}, b + {off}, sizeof({CT[f]}));')
            store.append(f'std::memcpy(b + {off}, &{var}.{name}, sizeof({CT[f]}));')
    return ' '.join(load), ' '.join(store)


def _wrapper():
    parts = []
    for st, fl in (('StoreEntity', STOREF), ('TrailEntity', TRAILF), ('LeadPlayer', LEADF), ('RestoreEntity', RESTF),
                   ('RestoreCamera', CAMF), ('RestorePlayer', RPLAYF), ('RestoreZone', ZONEF),
                   ('TakeoverLayers', TSHF), ('TakeoverPlayer', TPLF)):
        lo, so = _io('s', fl)
        parts.append(f'static void ld(  {st}& s, const unsigned char* b) {{ {lo} }}\n'
                     f'static void sto(const {st}& s, unsigned char* b) {{ {so} }}')
    lo, so = _io('s', FIREF)
    parts.append(f'struct FireView {{ StateSlot state; std::uint8_t active = 0; }};\n'
                 f'static void ld(FireView& s, const unsigned char* b) {{ {lo} }}\n'
                 f'static void sto(const FireView& s, unsigned char* b) {{ {so} }}')
    ids = {k: v[0] for k, v in CLASSES.items()}
    return r'''
#include <cstring>
#include <deque>
#include <functional>
#include <vector>
#include "act_transfer.hpp"
using namespace s3k_act_transfer;
struct Log { int n; long long e[512][4]; };
static Log* lg;
static void add(long long a, long long b, long long c, long long d) {
    if (lg->n < 512) { long long* x = lg->e[lg->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; }
    ++lg->n;
}
%(parts)s
enum { STRIDE = %(stride)d, FIXED = %(fixed)d, POOLN = %(pooln)d };
struct View { std::function<void()> flush, reload; };
struct Eng {
    unsigned char* pool; unsigned char* keptb; const int* kind_class; int next_free; int flicky_present; int flicky_value;
    unsigned char* layers;
    std::deque<StoreEntity> se; std::deque<TrailEntity> te; std::deque<RestoreEntity> re; std::deque<RestoreCamera> rc;
    std::deque<RestorePlayer> rp; std::deque<TakeoverLayers> ts; std::deque<TakeoverPlayer> tp; std::deque<FireView> fv;
    std::deque<LeadPlayer> lp;
    std::vector<View> views;
    std::vector<std::pair<const void*, unsigned char*>> where;
    unsigned char* raw(const void* s) { for (auto& w : where) if (w.first == s) return w.second; return nullptr; }
    int slot_raw(const unsigned char* b) { return int((b - pool) / STRIDE); }
    template <class T> T& view(std::deque<T>& d, unsigned char* b) {
        d.emplace_back(); T& s = d.back(); ld(s, b);
        where.push_back({&s, b});
        views.push_back({[&s, b] { sto(s, b); }, [&s, b] { ld(s, b); }});
        return s;
    }
    void flush() { for (auto& v : views) v.flush(); }
    void reload() { for (auto& v : views) v.reload(); }
    void drop() { flush(); views.clear(); where.clear(); }
    std::vector<int> members(int cls) {
        std::vector<int> out;
        for (int k = 0; k < next_free; ++k) { std::uint16_t c; std::memcpy(&c, pool + k * STRIDE + 0x3e, 2); if (c == cls) out.push_back(k); }
        return out;
    }
    // store
    template <class F> void for_each_active(Kind k, F f) {
        int cls = kind_class[k]; flush();
        add(10, cls, 0x18, 0);
        for (int s : members(cls)) {
            bool go;
            if constexpr (std::is_invocable_v<F, TrailEntity&>) { TrailEntity& e = view(te, pool + s * STRIDE); go = f(e); }
            else { StoreEntity& e = view(se, pool + s * STRIDE); go = f(e); }
            drop();
            if (!go) break;
        }
    }
    template <class E> std::uint16_t slot_of(E& e) { add(11, slot_raw(raw(&e)), 0, 0); return (std::uint16_t)slot_raw(raw(&e)); }
    template <class E> void copy_out(int n, E& e) {
        flush(); unsigned char* b = raw(&e);
        add(15, n, slot_raw(b), 0);
        std::memcpy(keptb + n * STRIDE, b, STRIDE);
    }
    Position cam_pos; bool cam_ok = false;
    Position* camera_of(StoreEntity& e) {
        std::uint64_t p; std::memcpy(&p, raw(&e) + 0x130, 8);
        if (!p) return nullptr;
        unsigned char* c = pool + (p - %(pool)dull);
        std::memcpy(&cam_pos.x, c + 8, 4); std::memcpy(&cam_pos.y, c + 12, 4);
        return &cam_pos;
    }
    LeadPlayer& lead() { add(12, 0, 0, 0); return view(lp, pool); }
    bool has_flicky() { return flicky_present != 0; }
    std::int16_t flicky_4() { return (std::int16_t)flicky_value; }
    // restore
    RestoreEntity& entity(std::uint16_t slot) { add(12, slot, 0, 0); return view(re, pool + slot * STRIDE); }
    RestoreEntity& create() { add(13, 0, 0, 0); return view(re, pool + (next_free++) * STRIDE); }
    RestoreEntity& kept(int k) { return view(re, keptb + k * STRIDE); }
    void copy_player(RestoreEntity& e, RestoreEntity& s) {
        flush(); unsigned char *d = raw(&e), *b = raw(&s);
        static const int gaps[][2] = {{0x5f, 0x60}, {0xea, 0xf0}, {0x209, 0x20c}, {0x27c, 0x280}, {0x2a1, 0x2a4}, {0x2fd, 0x300}, {0x374, 0x378}};
        int at = 0;
        for (auto& g : gaps) { std::memcpy(d + at, b + at, g[0] - at); at = g[1]; }
        std::memcpy(d + at, b + at, 0x3ba - at);
        reload();
    }
    void copy_header(RestoreEntity& e, RestoreEntity& s) { flush(); std::memcpy(raw(&e), raw(&s), 0x5f); reload(); }
    void copy_shield_body(RestoreEntity& e, RestoreEntity& s) {
        flush(); std::memcpy(raw(&e) + 0x60, raw(&s) + 0x60, 0x25); std::memcpy(raw(&e) + 0x88, raw(&s) + 0x88, 0x40); reload();
    }
    void copy_entity(RestoreEntity& e, RestoreEntity& s) {
        flush(); add(15, slot_raw(raw(&e)), int((raw(&s) - keptb) / STRIDE), 1);
        std::memcpy(raw(&e), raw(&s), STRIDE); reload();
    }
    void set_animation(RestoreEntity& e, std::uint16_t f, std::uint16_t a, bool force, std::int32_t fr) { add(20, f, a * 2 + force, fr); add(21, slot_raw(raw(&e)), 0x138, 0); }
    void set_shield_animation(RestoreEntity& e, std::uint16_t f, std::uint16_t a, bool force, std::int32_t fr) { add(20, f, a * 2 + force, fr); add(21, slot_raw(raw(&e)), 0x88, 0); }
    void shield_restore(RestoreEntity& e) { flush(); add(30, slot_raw(raw(&e)), 0, 0); }
    void signpost_create(RestoreEntity& e, std::uint8_t t) { flush(); add(31, slot_raw(raw(&e)), t, 0); }
    void itembox_create(RestoreEntity& e, std::int32_t t) { flush(); add(32, slot_raw(raw(&e)), t, 0); }
    void capsule_create(RestoreEntity& e, std::int32_t* p) { flush(); add(33, slot_raw(raw(&e)), *p, 0); }
    void capsule_1c5200(RestoreEntity& e) { flush(); add(34, slot_raw(raw(&e)), 0, 0); }
    void clear_kept(int bytes) { flush(); add(35, bytes, 0, 0); std::memset(keptb, 0, bytes); reload(); }
    RestorePlayer& player(int slot) { add(12, slot, 0, 0); return view(rp, pool + slot * STRIDE); }
    RestoreCamera& camera(int slot) { add(12, slot, 0, 0); return view(rc, pool + slot * STRIDE); }
    void camera_hook(RestoreCamera&) {}
    template <class F> void for_each_player(F f) {
        drop(); add(10, %(Player)d, 0x20, 0);
        for (int s : members(%(Player)d)) { f(view(rp, pool + s * STRIDE)); drop(); }
    }
    // takeover
    void tile_layer_group(int layer, int g) { add(40, layer, 0, 0); layers[layer * 16 + 1] = (unsigned char)g; }
    void copy_palette(int a, int b, int c, int d, int e) { add(41, a * 256 + b, c * 256 + d, e); }
    void setup_animation(std::uint16_t f, std::uint16_t a, bool force, std::int32_t fr) { add(20, f, a * 2 + force, fr); add(21, -2, 8, 0); }
    void draw_ani_tiles(int t) { add(42, t, 0, 0); }
    LeadPlayer* lead_entity() { add(12, 0, 0, 0); return &view(lp, pool); }
    template <class F> void for_each_player_layers(F f) {
        drop(); add(10, %(Player)d, 0x20, 0);
        for (int s : members(%(Player)d)) { f(view(ts, pool + s * STRIDE)); drop(); }
    }
    void shield_restore_layers(TakeoverLayers& s) { flush(); add(30, slot_raw(raw(&s)), 0, 0); }
    template <class F> void for_each_title_card(F f) {
        drop(); add(10, %(TitleCard)d, 0x20, 0);
        for (int s : members(%(TitleCard)d)) f(pool[s * STRIDE + 0x84]);
    }
    template <class F> void for_each_looking_player(F f) {
        drop(); add(10, %(Player)d, 0x20, 0);
        for (int s : members(%(Player)d)) { f(view(tp, pool + s * STRIDE)); drop(); }
    }
    void player_animation(TakeoverPlayer& p, std::uint16_t f, std::uint16_t a, bool force, std::int32_t fr) { add(20, f, a * 2 + force, fr); add(21, slot_raw(raw(&p)), 0x138, 0); }
    struct Fire { StateSlot* state; std::uint8_t* active; };
    Fire create_fire(std::int32_t x, std::int32_t y) {
        add(13, %(S3K_AIZFire)d, x, y);
        FireView& f = view(fv, pool + (next_free++) * STRIDE);
        return {&f.state, &f.active};
    }
};
static void load_g(TransferGlobals& g, const int* gi, const int* slots) {
    int k = 0;
    g.stored = gi[k++]; g.count = gi[k++]; g.mode = gi[k++]; g.offset_x = gi[k++]; g.offset_y = gi[k++]; g.zone_14c = gi[k++];
    g.bound_l = gi[k++]; g.bound_r = gi[k++]; g.bound_t = gi[k++]; g.bound_b = gi[k++]; g.camera_x = gi[k++]; g.camera_y = gi[k++];
    g.lives = gi[k++]; g.score = gi[k++]; g.shield = gi[k++];
    for (int s = 0; s < kMaxStored; ++s) g.slots[s] = slots[s];
}
static void store_g(const TransferGlobals& g, int* gi, int* slots) {
    int k = 0;
    gi[k++] = g.stored; gi[k++] = g.count; gi[k++] = g.mode; gi[k++] = g.offset_x; gi[k++] = g.offset_y; gi[k++] = g.zone_14c;
    gi[k++] = g.bound_l; gi[k++] = g.bound_r; gi[k++] = g.bound_t; gi[k++] = g.bound_b; gi[k++] = g.camera_x; gi[k++] = g.camera_y;
    gi[k++] = g.lives; gi[k++] = g.score; gi[k++] = g.shield;
    for (int s = 0; s < kMaxStored; ++s) slots[s] = g.slots[s];
}
// m: 0 ox, 1 oy, 2 mode_224, 3 next_free, 4 flicky present, 5 flicky +4, 6 screen x, 7 y, 8 w, 9 h,
// 10 shield frames, 11 time m, 12 s, 13 c
extern "C" void run(int which, unsigned char* pool, unsigned char* kept, int* gi, int* slots, const int* kind_class, int* m,
                    unsigned char* zone, int* camstat, int* pstat, unsigned char* starpost, unsigned char* scene_time,
                    int* setup_c9c, unsigned char* layers, Log* log) {
    lg = log;
    TransferGlobals g; load_g(g, gi, slots);
    Eng eng; eng.pool = pool; eng.keptb = kept; eng.kind_class = kind_class; eng.next_free = m[3];
    eng.flicky_present = m[4]; eng.flicky_value = m[5]; eng.layers = layers;
    RestoreZone z; ld(z, zone);
    RestoreContext c;
    c.player_class = %(Player)d; c.shield_class = %(Shield)d; c.signpost_class = %(SignPost)d; c.itembox_class = %(ItemBox)d;
    c.capsule_class = %(Capsule)d; c.shield_frames = (std::uint16_t)m[10]; c.zone = &z;
    c.camera_max_x = &camstat[0]; c.camera_max_y = &camstat[1];
    c.lives = &pstat[1]; c.score = &pstat[2]; c.shield = &pstat[0];
    if (which == 0) {
        StoreScreen s; s.x = m[6]; s.y = m[7]; s.w = m[8]; s.h = m[9];
        std::int32_t z14c; std::memcpy(&z14c, zone + 0x14c, 4);
        store(g, m[0], m[1], z14c, s, eng);
    } else if (which == 1) {
        restore(g, c, m[0], m[1], m[2], eng);
    } else {
        TakeoverState t;
        t.time[0] = (std::uint8_t)m[11]; t.time[1] = (std::uint8_t)m[12]; t.time[2] = (std::uint8_t)m[13];
        t.starpost_time = starpost + 0x3c; t.scene_minutes = scene_time + 2; t.scene_seconds = scene_time + 1;
        t.scene_centi = scene_time; t.starpost_stats = (std::int32_t*)(starpost + 0x4c); t.setup_c9c = setup_c9c;
        t.zone_240 = zone[0x240]; t.fx_ani_frames = (std::uint16_t)m[5];
        aiz2_takeover(g, c, t, eng);
    }
    eng.drop();
    store_g(g, gi, slots);
    sto(z, zone);
}
''' % dict(parts='\n'.join(parts), stride=STRIDE, fixed=FIXED, pooln=POOL_N, pool=POOL, **ids)


class Log(ctypes.Structure):
    _fields_ = [('n', ctypes.c_int), ('e', (ctypes.c_longlong * 4) * 512)]


def build_lib(tmp, src_dir=ROOT, extra=()):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(_wrapper())
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-Wno-unused-function', '-shared',
                    '-fPIC', *extra, f'-I{src_dir}', str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    bp, ip = ctypes.POINTER(ctypes.c_ubyte), ctypes.POINTER(ctypes.c_int)
    dll.run.argtypes = [ctypes.c_int, bp, bp, ip, ip, ip, ip, bp, ip, ip, bp, bp, ip, bp, ctypes.POINTER(Log)]
    dll.run.restype = None
    return dll


def s32(x):
    x &= 0xffffffff
    return x - (1 << 32) if x >> 31 else x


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
        mu.mem_map(0x140a4c000, 0x1000, UC_PROT_ALL)
        mu.mem_write(0x140a4c040, b'\xc3')
        for va in (0x142e70000, 0x143db4000, 0x143db5000, 0x143db7000, 0x143db8000, 0x143fba000, 0x144000000):
            mu.mem_map(va, 0x1000, UC_PROT_ALL)
        for va, size in ((POOL, POOL_N * STRIDE), (API, 0x1000), (STUBS, 0x1000), (SETTINGS, 0x1000),
                         (SCREENS, 0x97000), (SCENE, 0x4c4000), (STATICS, STATIC_SIZE * len(CLASSES)),
                         (LAYERS, 0x1000), (DONE, 0x1000), (STACK - 0x10000, 0x20000)):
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

    def static(self, name):
        return STATICS + STATIC_SIZE * list(CLASSES).index(name)

    def slot(self, addr):
        return (addr - POOL) // STRIDE

    def members(self, cls):
        out = []
        for k in range(self.next_free):
            if struct.unpack('<H', bytes(self.mu.mem_read(POOL + k * STRIDE + 0x3e, 2)))[0] == cls:
                out.append(POOL + k * STRIDE)
        return out

    def on_call(self, mu, address, size, user):
        kind = CALLS[address - BASE]
        rcx, rdx, r8 = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX), mu.reg_read(UC_X86_REG_R8)
        if kind == 'shield':
            self.log.append((30, self.slot(rcx), 0, 0))
        elif kind == 'signpost':
            self.log.append((31, self.slot(rcx), rdx & 0xff, 0))
        elif kind == 'itembox':
            self.log.append((32, self.slot(rcx), s32(rdx), 0))
        elif kind == 'capsule':
            self.log.append((33, self.slot(rcx), struct.unpack('<i', bytes(mu.mem_read(rdx, 4)))[0], 0))
        elif kind == 'capsule2':
            self.log.append((34, self.slot(rcx), 0, 0))
        elif kind == 'memset':
            assert rcx == SCENE + KEPT and rdx & 0xff == 0
            self.log.append((35, r8, 0, 0))
            mu.mem_write(rcx, bytes(r8))
        rsp = mu.reg_read(UC_X86_REG_RSP)
        ret = struct.unpack('<Q', bytes(mu.mem_read(rsp, 8)))[0]
        mu.reg_write(UC_X86_REG_RSP, rsp + 8)
        mu.reg_write(UC_X86_REG_RIP, ret)

    def on_api(self, mu, address, size, user):
        kind = API_STUBS.get(address - STUBS)
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        r8, r9 = mu.reg_read(UC_X86_REG_R8), mu.reg_read(UC_X86_REG_R9)
        rsp = mu.reg_read(UC_X86_REG_RSP)
        ret = 0
        if kind in ('active', 'all'):
            cls = rcx & 0xffff
            cur = struct.unpack('<Q', bytes(mu.mem_read(rdx, 8)))[0]
            if cur == 0:
                self.log.append((10, cls, 0x18 if kind == 'active' else 0x20, 0))
                self.loops[rdx] = self.members(cls)
                nxt = 0
            else:
                nxt = self.loops[rdx].index(cur) + 1
            items = self.loops[rdx]
            if nxt < len(items):
                mu.mem_write(rdx, struct.pack('<Q', items[nxt]))
                ret = 1
        elif kind == 'get':
            self.log.append((12, rcx & 0xffff, 0, 0))
            ret = POOL + (rcx & 0xffff) * STRIDE
        elif kind == 'slot':
            self.log.append((11, self.slot(rcx), 0, 0))
            ret = self.slot(rcx)
        elif kind == 'create':
            cls = rcx & 0xffff
            self.log.append((13, cls, s32(r8), s32(r9)) if cls else (13, 0, 0, 0))
            assert rdx == 0 and (cls or (r8 == 0 and r9 & 0xffffffff == 0))
            ret = POOL + self.next_free * STRIDE
            self.next_free += 1
        elif kind == 'copy':
            assert r8 & 0xffffffff == 0
            if SCENE + KEPT <= rcx < SCENE + KEPT + KEPT_SIZE:
                self.log.append((15, (rcx - SCENE - KEPT) // STRIDE, self.slot(rdx), 0))
            else:
                self.log.append((15, self.slot(rcx), (rdx - SCENE - KEPT) // STRIDE, 1))
            mu.mem_write(rcx, bytes(mu.mem_read(rdx, STRIDE)))
        elif kind == 'anim':
            frame = struct.unpack('<i', bytes(mu.mem_read(rsp + 0x28, 4)))[0]
            self.log.append((20, rcx & 0xffff, (rdx & 0xffff) * 2 + (r9 & 0xff), frame))
            if r8 == self.static('S3K_AIZSetup') + 8:
                self.log.append((21, -2, 8, 0))
            else:
                self.log.append((21, self.slot(r8), (r8 - POOL) % STRIDE, 0))
        elif kind == 'layer':
            self.log.append((40, rcx & 0xffff, 0, 0))
            ret = LAYERS + (rcx & 0xffff) * 16
        elif kind == 'palette':
            count = struct.unpack('<B', bytes(mu.mem_read(rsp + 0x28, 1)))[0]
            self.log.append((41, (rcx & 0xff) * 256 + (rdx & 0xff), (r8 & 0xff) * 256 + (r9 & 0xff), count))
        elif kind == 'anitiles':
            assert rcx == self.static('S3K_AIZSetup') + 8
            self.log.append((42, rdx & 0xffff, 0, 0))
        mu.reg_write(UC_X86_REG_RAX, ret & 0xffffffffffffffff)

    def run(self, which, inp):
        mu = self.mu
        self.log, self.loops, self.next_free = [], {}, inp['m'][3]
        mu.mem_write(POOL, bytes(inp['pool']))
        mu.mem_write(SCENE + KEPT, bytes(inp['kept']))
        for (name, off), v in zip(GLOB, inp['gi']):
            mu.mem_write(SCENE + off, struct.pack('<i', v))
        mu.mem_write(SCENE + 0x20, struct.pack(f'<{288}i', *inp['slots']))
        for off, v in zip(TIME, inp['m'][11:14]):
            mu.mem_write(SCENE + off, struct.pack('<i', v))
        for k, name in enumerate(CLASSES):
            mu.mem_write(self.static(name), bytes(STATIC_SIZE))
            mu.mem_write(self.static(name), struct.pack('<H', CLASSES[name][0]))
            ptr = 0 if (name == 'SuperFlicky' and not inp['m'][4]) else self.static(name)
            mu.mem_write(CLASSES[name][1], struct.pack('<Q', ptr))
        mu.mem_write(self.static('SuperFlicky') + 4, struct.pack('<H', inp['m'][5] & 0xffff))
        mu.mem_write(self.static('FXAniTiles') + 4, struct.pack('<H', inp['m'][5] & 0xffff))
        mu.mem_write(self.static('Shield') + 4, struct.pack('<H', inp['m'][10] & 0xffff))
        mu.mem_write(self.static('Zone'), bytes(inp['zone']))
        mu.mem_write(self.static('Zone'), struct.pack('<H', CLASSES['Zone'][0]))
        mu.mem_write(self.static('Camera') + 4, struct.pack('<2i', *inp['camstat']))
        mu.mem_write(self.static('Player') + 0x122c, struct.pack('<3i', *inp['pstat']))
        mu.mem_write(self.static('StarPost'), bytes(inp['starpost']))
        mu.mem_write(self.static('StarPost'), struct.pack('<H', CLASSES['StarPost'][0]))
        mu.mem_write(self.static('S3K_AIZSetup') + 0xc9c, struct.pack('<i', inp['setup']))
        mu.mem_write(SETTINGS + 0x44, bytes(inp['scene_time']))
        mu.mem_write(SCREENS + 0x96000, struct.pack('<4i', *inp['m'][6:10]))
        mu.mem_write(LAYERS, bytes(inp['layers']))
        rsp = STACK - 0x100
        mu.mem_write(rsp, struct.pack('<Q', DONE))
        mu.reg_write(UC_X86_REG_RSP, rsp)
        packed = (inp['m'][0] & 0xffffffff) | ((inp['m'][1] & 0xffffffff) << 32)
        mu.reg_write(UC_X86_REG_RCX, packed)
        mu.reg_write(UC_X86_REG_RDX, inp['m'][2] & 0xffffffff)
        mu.reg_write(UC_X86_REG_R8, 0)
        mu.reg_write(UC_X86_REG_R9, 0)
        mu.emu_start(BASE + ENTRIES[which], DONE, count=4000000)
        zone = bytearray(mu.mem_read(self.static('Zone'), 0x300))
        zone[0:2] = inp['zone'][0:2]
        starpost = bytearray(mu.mem_read(self.static('StarPost'), 0x80))
        starpost[0:2] = inp['starpost'][0:2]
        return dict(
            pool=bytes(mu.mem_read(POOL, POOL_N * STRIDE)), kept=bytes(mu.mem_read(SCENE + KEPT, KEPT_SIZE)),
            gi=[struct.unpack('<i', bytes(mu.mem_read(SCENE + off, 4)))[0] for _, off in GLOB],
            slots=list(struct.unpack('<288i', bytes(mu.mem_read(SCENE + 0x20, 288 * 4)))),
            zone=bytes(zone), camstat=list(struct.unpack('<2i', bytes(mu.mem_read(self.static('Camera') + 4, 8)))),
            pstat=list(struct.unpack('<3i', bytes(mu.mem_read(self.static('Player') + 0x122c, 12)))),
            starpost=bytes(starpost), scene_time=bytes(mu.mem_read(SETTINGS + 0x44, 3)),
            setup=struct.unpack('<i', bytes(mu.mem_read(self.static('S3K_AIZSetup') + 0xc9c, 4)))[0],
            layers=bytes(mu.mem_read(LAYERS, 0x100)), log=self.log)


def scenario(r, which):
    """Random entities of the ten classes and the state the three routines read."""
    ids = {k: v[0] for k, v in CLASSES.items()}
    pool = bytearray(r.getrandbits(8) for _ in range(POOL_N * STRIDE))
    big = r.random() < 0.03 and which == 0
    nfixed = FIXED
    extra = r.randint(0, 0x140) if big else r.randint(0, 12)
    next_free = nfixed + extra
    weights = ['Player'] * 4 + ['Shield'] * 3 + ['InvincibleStars', 'SignPost', 'ItemBox', 'ItemBox', 'Capsule',
                                                 'Animals', 'SuperFlicky', 'SuperSparkle', 'ImageTrail', 'TitleCard',
                                                 'S3K_AIZFire'] + ['none'] * 8
    if big:
        weights = ['Animals'] * 10 + weights
    for k in range(next_free):
        b = POOL + k * STRIDE
        name = r.choice(weights)
        cls = ids[name] if name != 'none' else r.choice([0, 0, 1, 99])
        if k == 0x3c:
            cls = ids['Camera']
        struct.pack_into('<H', pool, k * STRIDE + 0x3e, cls)
        cam = POOL + 0x3c * STRIDE
        struct.pack_into('<Q', pool, k * STRIDE + 0x130, r.choice([cam, cam, 0]) if cls == ids['Player'] else
                         struct.unpack_from('<Q', pool, k * STRIDE + 0x130)[0])
        if cls == ids['Player'] or r.random() < 0.3:
            struct.pack_into('<H', pool, k * STRIDE + 0x144, r.choice([3, 3, 0, 5, r.randint(0, 0xffff)]))
        for off in (0x60, 0x110, 0xf0):
            if r.random() < 0.6:
                struct.pack_into('<Q', pool, k * STRIDE + off, r.choice([0, BASE + 0x1ea160, BASE + 0x2b0fa0]))
                pool[k * STRIDE + off + 15] = r.choice([0, 0, 0, 1, 0xff])
    kept = bytearray(KEPT_SIZE)
    count = 0
    slots = [r.randint(-5, 0x50) for _ in range(288)]
    if which != 0:
        count = r.choice([0, 1, 2, 3, 5, 8])
        for k in range(count):
            kept[k * STRIDE:(k + 1) * STRIDE] = bytes(r.getrandbits(8) for _ in range(STRIDE))
            name = r.choice(KINDS + ['Player', 'Shield', 'Player'])
            struct.pack_into('<H', kept, k * STRIDE + 0x3e, ids[name])
            slots[k] = r.choice([k, r.randint(0, 0x1b), r.randint(0x1c, 0x40), 0x1b, 0x1c])
            if r.random() < 0.5:
                struct.pack_into('<Q', kept, k * STRIDE + 0x110, r.choice([0, BASE + 0x1c2280]))
                kept[k * STRIDE + 0x11f] = r.choice([0, 0, 1, 0xff])
    else:
        count = r.randint(-3, 300)
    gi = [r.randint(-2**31, 2**31 - 1) for _ in GLOB]
    gi[1] = count
    gi[2] = r.choice([1, 2, 2, 0, 3]) if which != 2 else r.choice([2, 2, 1])
    ox = r.choice([0x2f000000, 0, r.randint(-2**31, 2**31 - 1), -0x2f000000])
    oy = r.choice([0x800000, 0, r.randint(-2**31, 2**31 - 1)])
    m = [s32(ox), s32(oy), r.choice([1, 1, 0, 2]), next_free, r.choice([1, 1, 0]), r.randint(-0x8000, 0xffff),
         r.randint(-0x8000, 0x8000), r.randint(-0x8000, 0x8000), r.randint(0, 0x1000), r.randint(0, 0x1000),
         r.randint(0, 0xffff), r.randint(-2**31, 2**31 - 1), r.randint(-2**31, 2**31 - 1), r.randint(-2**31, 2**31 - 1)]
    zone = bytes(r.getrandbits(8) for _ in range(0x300))
    return dict(pool=pool, kept=kept, gi=gi, slots=slots, m=m, zone=zone,
                camstat=[r.randint(-2**31, 2**31 - 1) for _ in range(2)],
                pstat=[r.randint(-2**31, 2**31 - 1) for _ in range(3)],
                starpost=bytes(r.getrandbits(8) for _ in range(0x80)),
                scene_time=bytes(r.getrandbits(8) for _ in range(3)), setup=r.randint(-5, 5),
                layers=bytes(r.getrandbits(8) for _ in range(0x100)))


def compare(dll, emu, which, inp):
    o = emu.run(which, inp)
    ids = {k: v[0] for k, v in CLASSES.items()}
    kind_class = (ctypes.c_int * len(KINDS))(*[ids[k] if (k != 'SuperFlicky' or inp['m'][4]) else 0 for k in KINDS])
    pool = (ctypes.c_ubyte * len(inp['pool'])).from_buffer_copy(bytes(inp['pool']))
    kept = (ctypes.c_ubyte * KEPT_SIZE).from_buffer_copy(bytes(inp['kept']))
    gi = (ctypes.c_int * len(GLOB))(*inp['gi'])
    slots = (ctypes.c_int * 288)(*inp['slots'])
    m = (ctypes.c_int * 14)(*inp['m'])
    zone = (ctypes.c_ubyte * 0x300).from_buffer_copy(inp['zone'])
    camstat = (ctypes.c_int * 2)(*inp['camstat'])
    pstat = (ctypes.c_int * 3)(*inp['pstat'])
    starpost = (ctypes.c_ubyte * 0x80).from_buffer_copy(inp['starpost'])
    scene_time = (ctypes.c_ubyte * 3).from_buffer_copy(inp['scene_time'])
    setup = ctypes.c_int(inp['setup'])
    layers = (ctypes.c_ubyte * 0x100).from_buffer_copy(inp['layers'])
    log = Log()
    dll.run(which, pool, kept, gi, slots, kind_class, m, zone, camstat, pstat, starpost, scene_time,
            ctypes.byref(setup), layers, ctypes.byref(log))
    diffs = []
    mine_pool = bytes(pool)
    if o['pool'] != mine_pool:
        for k in range(POOL_N):
            a, b = o['pool'][k * STRIDE:(k + 1) * STRIDE], mine_pool[k * STRIDE:(k + 1) * STRIDE]
            if a != b:
                at = next(i for i in range(STRIDE) if a[i] != b[i])
                diffs.append(f'pool slot {k:#x} +{at:#x}: {a[at:at + 8].hex()} vs {b[at:at + 8].hex()}')
                break
    if o['kept'] != bytes(kept):
        at = next(i for i in range(KEPT_SIZE) if o['kept'][i] != bytes(kept)[i])
        diffs.append(f'kept +{at:#x}')
    if o['gi'] != list(gi):
        diffs.append(f'globals {[(n, a, b) for (n, _), a, b in zip(GLOB, o["gi"], list(gi)) if a != b]}')
    if o['slots'] != list(slots):
        diffs.append('slots')
    if o['zone'][2:] != bytes(zone)[2:]:
        at = next(i for i in range(2, 0x300) if o['zone'][i] != bytes(zone)[i])
        diffs.append(f'zone +{at:#x}')
    for name, mine in (('camstat', list(camstat)), ('pstat', list(pstat)), ('starpost', bytes(starpost)[2:]),
                       ('scene_time', bytes(scene_time)), ('setup', setup.value), ('layers', bytes(layers))):
        theirs = o[name][2:] if name == 'starpost' else o[name]
        if theirs != mine:
            diffs.append(f'{name}: {theirs!r:.80} vs {mine!r:.80}')
    mine_log = [tuple(log.e[k]) for k in range(min(log.n, 512))]
    if [tuple(x) for x in o['log']][:512] != mine_log or len(o['log']) != log.n:
        a = [tuple(x) for x in o['log']]
        at = next((i for i in range(min(len(a), len(mine_log))) if a[i] != mine_log[i]), min(len(a), len(mine_log)))
        diffs.append(f'log at {at}: {a[at:at + 3]} vs {mine_log[at:at + 3]} ({len(a)} vs {log.n})')
    return diffs


def main(exe, iterations=20000, src_dir=ROOT, quiet=False, seed=1, extra=()):
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp, src_dir, extra)
        emu = Emu(exe)
        r = random.Random(seed)
        bad = 0
        for which, name in enumerate(NAMES):
            bad_here = 0
            for it in range(iterations):
                diffs = compare(dll, emu, which, scenario(r, which))
                if diffs:
                    bad_here += 1
                    if not quiet and bad_here <= 3:
                        print(name, it, diffs[:4])
            if not quiet:
                print(f'{name}: {iterations - bad_here}/{iterations} identical')
            bad += bad_here
        return bad


if __name__ == '__main__':
    sys.exit(1 if main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000) else 0)
