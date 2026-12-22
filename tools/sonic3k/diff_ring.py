#!/usr/bin/env python3
"""Differential check of ring.hpp against the Ring object in SonicOrigins.exe.

Runs Create (0x1ee0d0), the states Normal, Linear, Circular, Track, Path, Attracted and Sparkle, the collection
(0x1ef020), Player_GiveRings (0x1e2e20), and the lost rings: State_Lost (0x1efcc0), State_LostFX (0x1efea0),
State_Combi (0x1ef9b0), the bounce (0x1f01d0), Ring_LoseRings (0x1eea60) and Ring_LoseHyperRings (0x1ee8c0), in the
Unicorn emulator, with the engine API stubbed (the active entity loop by class and BreakForeachLoop, GetEntity,
ResetEntity zeroing the entity, CreateEntity with or without data, Sin1024, Cos1024, Sin512, Sin256 and Cos256 from
random tables, Rand from a random sequence, SetSpriteAnimation and ProcessAnimation on the animator's frame,
animation and frame count, the circle check, PlaySfx and the channel's pan, the stats call; the Bridge touch, the
Spikes box and the tile collision as fixed functions of their arguments that also move the ring) and the player
touch 0x1dff50, the Platform side 0x1eee50 and the 1-up jingle 0x1d50a0 hooked, on random rings, players,
Platforms, Bridges and Spikes, against the core. Compared: every ring and player field the core models, the
created rings and sparkles, the sounds with their pan, the jingles, the resets, the static's pan flag. The
executable is read locally and never committed.

    python3 diff_ring.py /path/to/SonicOrigins.exe [iterations]

RING_ENTRIES=a,b,... limits the entries (0 create, 1 create lost, 2 normal, 3 linear, 4 circular, 5 track,
6 path, 7 attracted, 8 sparkle, 9 collect, 10 give rings, 11 lost, 12 lost effect, 13 combi, 14 lose rings,
15 lose hyper rings, 16 bounce).
"""
import ctypes
import os
import random
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64, UC_PROT_ALL, Uc
from unicorn.x86_const import (UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX,
                               UC_X86_REG_RIP, UC_X86_REG_RSP, UC_X86_REG_XMM2)

ROOT = Path(__file__).resolve().parent
BASE = 0x140000000
API_PTR, SCENEINFO_PTR, SCENE_PTR = 0x142e70150, 0x142e70188, 0x144000210
RING_STATIC, PLAYER_STATIC, ZONE = 0x143db59b8, 0x143db5958, 0x143db5ce0
PLATFORM_STATIC, BRIDGE_STATIC, SPIKES_STATIC = 0x143db4ee8, 0x143db4968, 0x143db5b78
API, STUBS, DATA, ENTS, NEW, SLOTS, STACK, RET = (0x310000000, 0x320000000, 0x330000000, 0x340000000, 0x350000000,
                                                  0x360000000, 0x7ff00000, 0x370000000)
SCENE, SCREENS, SCREEN_PTR = 0x380000000, 0x390000000, 0x142e70190
RING_CLASS, PLAYER_CLASS, PLATFORM_CLASS, BRIDGE_CLASS, SPIKES_CLASS = 11, 7, 20, 21, 22
TOUCH, JINGLE, PLATFORM_SIDE = BASE + 0x1dff50, BASE + 0x1d50a0, BASE + 0x1eee50
ENTRY = {0: 0x1ee0d0, 1: 0x1ee0d0, 2: 0x1effb0, 3: 0x1efc00, 4: 0x1ef8e0, 5: 0x1f0120, 6: 0x1efff0, 7: 0x1ef7d0,
         8: 0x1f0090, 9: 0x1ef020, 10: 0x1e2e20, 11: 0x1efcc0, 12: 0x1efea0, 13: 0x1ef9b0, 14: 0x1eea60,
         15: 0x1ee8c0, 16: 0x1f01d0, 17: 0x1eff20}
FN = {0x18: 'active', 0x28: 'break', 0x38: 'get', 0x60: 'reset', 0x70: 'create', 0x108: 'sin', 0x110: 'cos',
      0x130: 'sin512', 0x158: 'sin256', 0x160: 'cos256', 0x180: 'rand', 0x388: 'anim', 0x3c8: 'process',
      0x410: 'touch', 0x418: 'circle', 0x420: 'box', 0x430: 'tile', 0x4d0: 'sfx', 0x4e8: 'channel', 0x608: 'stats'}
ENTITY_SIZE = 0xe8

# (offset, struct format) of the ring fields, in the core's order.
RING = [(0x8, 'i'), (0xc, 'i'), (0x18, 'i'), (0x1c, 'i'), (0x20, 'i'), (0x24, 'i'), (0x28, 'i'), (0x2c, 'i'),
        (0x3c, 'H'), (0x3e, 'H'), (0x54, 'B'), (0x56, 'B'), (0x57, 'B'), (0x5b, 'B'), (0x5c, 'B'), (0x5d, 'B'),
        (0x60, 'Q'), (0x68, 'i'), (0x6c, 'B'), (0x70, 'Q'), (0x78, 'i'), (0x7c, 'B'),
        (0x80, 'i'), (0x84, 'i'), (0x88, 'i'), (0x8c, 'i'), (0x90, 'i'), (0x98, 'Q'), (0xa0, 'i'), (0xa4, 'i'),
        (0xa8, 'i'), (0xac, 'i'), (0xb0, 'i'), (0xb4, 'i'), (0xc0, 'i'), (0xc4, 'h'), (0xc8, 'h'), (0xce, 'h'),
        (0xd8, 'i'), (0xdc, 'i'), (0xe0, 'i'),
        (0x10, 'i'), (0x14, 'i'), (0x44, 'i'), (0x59, 'B'), (0x94, 'i')]
PLAYER = [(0x8, 'i'), (0xc, 'i'), (0x59, 'B'), (0xd0, 'i'), (0xd4, 'i'), (0xdc, 'i'), (0xe8, 'b'), (0xe9, 'B'),
          (0x20c, 'i')]
CTX = ['ring_frame', 'zone_timer', 'zone_25e', 'zone_25f', 'ring_style', 'mission_mode', 'mission_flags',
       'gift_flag', 'game_mode', 'scene_seconds', 'scene_minutes', 'pan_left', 'hitbox_bottom', 'gravity',
       'collision_layers', 'auto_scroll', 'competition', 'screen_x', 'screen_y', 'clip_x2', 'clip_y2']
NR, NP, NC = len(RING), len(PLAYER), len(CTX)
STATE_SLOTS = (16, 19)   # the state and draw callbacks, absolute in the original
TARGET = 31              # the speed: Path's target slot


def s32(v):
    return ((v & 0xffffffff) ^ 0x80000000) - 0x80000000


# The fixed stand-ins for the Bridge touch, the Spikes box and the tile collision, mirrored in WRAP.
def tile_fn(seed, layers, mode, plane, xo, yo, x, y):
    h = (layers * 3 + mode * 5 + plane * 7 + (xo >> 16) * 11 + (yo >> 16) * 13 + (x >> 16) + (y >> 16) * 17
         + seed) & 0xffffffff
    hit = ((h * 2654435761) & 0xffffffff) >> 31
    if hit:
        x = s32(x + ((mode + 1) << 12))
        y = s32(y - (yo >> 4))
    return hit, x, y


def bridge_fn(seed, top, bottom, left, right, ry, by):
    h = (top * 3 + bottom * 5 + left + right * 7 + (ry >> 16) + (by >> 16) * 11 + seed) & 0xffffffff
    return ((h * 2654435761) & 0xffffffff) >> 31


def load(mu, exe):
    data = Path(exe).read_bytes()
    pe = struct.unpack_from('<I', data, 0x3c)[0]
    count, opt = struct.unpack_from('<H', data, pe + 6)[0], struct.unpack_from('<H', data, pe + 20)[0]
    for i in range(count):
        o = pe + 24 + opt + 40 * i
        vsize, va, rsize, raw = struct.unpack_from('<IIII', data, o + 8)
        mu.mem_map(BASE + va, (max(vsize, rsize) + 0xfff) & ~0xfff, UC_PROT_ALL)
        mu.mem_write(BASE + va, data[raw:raw + min(rsize, vsize)])


WRAP = r'''
#include "ring.hpp"
#include <vector>
using namespace s3k_ring;
typedef long long i64;
static void get_ring(RingEntity& r, const i64* v) {
    int k = 0;
    r.x = v[k++]; r.y = v[k++]; r.vel_x = v[k++]; r.vel_y = v[k++]; r.update_range_x = v[k++];
    r.update_range_y = v[k++]; r.angle = v[k++]; r.alpha = v[k++]; r.group = v[k++]; r.class_id = v[k++];
    r.active = v[k++]; r.direction = v[k++]; r.draw_group = v[k++]; r.draw_fx = v[k++]; r.ink_effect = v[k++];
    r.visible = v[k++]; r.state.callback = v[k++]; r.state.timer = v[k++]; r.state.priority = v[k++];
    r.draw.callback = v[k++]; r.draw.timer = v[k++]; r.draw.priority = v[k++];
    r.type = v[k++]; r.plane_filter = v[k++]; r.ring_amount = v[k++]; r.timer = v[k++]; r.max_frame = v[k++];
    r.stored_player = v[k++]; r.move_type = v[k++]; r.amplitude_x = v[k++]; r.amplitude_y = v[k++];
    r.speed = v[k++]; r.draw_x = v[k++]; r.draw_y = v[k++]; r.frame_id = v[k++]; r.animation_id = v[k++];
    r.anim_speed = v[k++]; r.frame_count = v[k++]; r.reborn_timer = v[k++]; r.origin_x = v[k++];
    r.origin_y = v[k++];
    r.scale_x = v[k++]; r.scale_y = v[k++]; r.is_permanent = v[k++]; r.collision_plane = v[k++];
    r.sparkle_cycle = v[k++];
}
static void put_ring(const RingEntity& r, i64* v) {
    i64 o[] = {r.x, r.y, r.vel_x, r.vel_y, r.update_range_x, r.update_range_y, r.angle, r.alpha, r.group,
               r.class_id, r.active, r.direction, r.draw_group, r.draw_fx, r.ink_effect, r.visible,
               (i64)r.state.callback, r.state.timer, r.state.priority, (i64)r.draw.callback, r.draw.timer,
               r.draw.priority, r.type, r.plane_filter, r.ring_amount, r.timer, r.max_frame, (i64)r.stored_player,
               r.move_type, r.amplitude_x, r.amplitude_y, r.speed, r.draw_x, r.draw_y, r.frame_id,
               r.animation_id, r.anim_speed, r.frame_count, r.reborn_timer, r.origin_x, r.origin_y,
               r.scale_x, r.scale_y, r.is_permanent, r.collision_plane, r.sparkle_cycle};
    for (unsigned i = 0; i < sizeof(o) / sizeof(o[0]); ++i) v[i] = o[i];
}
static i64 s32(i64 v) { return (std::int32_t)(std::uint32_t)(v & 0xffffffff); }
struct World {
    int nplat; const int* plat_sides; int nplat_sides;
    int nbridge; const int* bridges;   // y, center, depth, start, end
    int nspike; const int* spike_sides; int nspike_sides;
    int seed;
    const int* sin256_t; const int* cos256_t; const int* sin512_t;
};
struct Eng {
    RingPlayer* players; int np; const int* order; int slot0; const i64* addr;
    const int* sin_t; const int* cos_t; const int* rnd; int nrnd; int rpos = 0;
    const int* touches; const int* circles; const int* frame_counts;
    int tx, ty; unsigned short ring_class;
    std::vector<RingEntity> created; i64* log; int nlog = 0;
    RingEntity* self; const World* w;
    int kplat = 0, kspike = 0;
    std::vector<RingBridge> bridges;
    void put(i64 a, i64 b) { log[nlog++] = a; log[nlog++] = b; }
    template <class F> void for_each_player(F f) {
        for (int i = 0; i < np; ++i) if (f(players[order[i]])) break;
    }
    int idx(const RingPlayer& p) const { return int(&p - players); }
    int touch(const RingPlayer& p, const RingEntity&) { return touches[idx(p)]; }
    bool circle(const RingEntity&, const RingPlayer& p) { return circles[idx(p)] != 0; }
    RingPlayer& player1() { return players[slot0]; }
    std::uint64_t player_id(const RingPlayer& p) { return addr[idx(p)]; }
    RingPlayer& player_of(std::uint64_t a) { for (int i = 0; i < np; ++i) if ((std::uint64_t)addr[i] == a) return players[i]; return players[0]; }
    void entity_position(std::uint16_t slot, int& x, int& y) {
        if (slot == 0) { x = players[slot0].x; y = players[slot0].y; } else { x = tx; y = ty; }
    }
    int rand(int lo, int hi) { int v = rnd[rpos++ % nrnd]; return hi > lo ? (int)s32((i64)lo + v % ((i64)hi - lo)) : lo; }
    int sin1024(int a) { return sin_t[a & 0x3ff]; }
    int cos1024(int a) { return cos_t[a & 0x3ff]; }
    int sin256(int a) { return w->sin256_t[a & 0xff]; }
    int cos256(int a) { return w->cos256_t[a & 0xff]; }
    int sin512(int a) { return w->sin512_t[a & 0x1ff]; }
    RingEntity& create_ring(int x, int y) {
        created.emplace_back(); RingEntity& r = created.back(); r.x = x; r.y = y; r.class_id = ring_class;
        put(1, x); put(2, y);
        return r;
    }
    RingEntity& create_lost_ring(int x, int y) {
        created.emplace_back(); RingEntity& r = created.back(); r.x = x; r.y = y; r.class_id = ring_class;
        put(6, x); put(7, y);
        return r;
    }
    void set_animation(RingEntity& r, std::uint16_t anim, int frame) {
        r.animation_id = (short)anim; r.frame_id = frame; r.frame_count = (short)frame_counts[anim & 7];
    }
    void process_animation(RingEntity& r) { r.frame_id = (int)s32((i64)r.frame_id + 1); }
    void reset(RingEntity& r) { put(3, &r == self ? 0 : 1); r = RingEntity(); }
    void ring_sound(float pan) { put(4, pan < 0 ? -1 : 1); }
    void jingle_extra_life() { put(5, 11); }
    template <class F> void for_each_platform(F f) { for (int i = 0; i < w->nplat; ++i) f(i); }
    int platform_side(RingEntity& r, int) {
        int side = w->plat_sides[kplat++ % w->nplat_sides];
        if (side == 2 || side == 3) r.vel_x = (int)s32((i64)r.vel_x - 0x1234);
        return side;
    }
    template <class F> void for_each_bridge(F f) { for (RingBridge& b : bridges) f(b); }
    int bridge_touch(const RingBridge& b, const Hitbox& h, const RingEntity& r) {
        std::uint32_t k = (std::uint32_t)(h.top * 3 + h.bottom * 5 + h.left + h.right * 7 + (r.y >> 16) + (b.y >> 16) * 11 + w->seed);
        return (int)(((std::uint64_t)k * 2654435761u & 0xffffffffu) >> 31);
    }
    template <class F> void for_each_spike(F f) { for (int i = 0; i < w->nspike; ++i) f(i); }
    int spike_box(int, RingEntity& r) {
        int side = w->spike_sides[kspike++ % w->nspike_sides];
        if (side) { r.y = (int)s32((i64)r.y + side * 0x111); r.vel_y >>= 1; }
        return side;
    }
    int tile_collision(RingEntity& r, std::uint8_t layers, std::uint8_t mode, std::uint8_t plane, int xo, int yo) {
        std::uint32_t h = (std::uint32_t)(layers * 3 + mode * 5 + plane * 7 + (xo >> 16) * 11 + (yo >> 16) * 13 +
                                          (r.x >> 16) + (r.y >> 16) * 17 + w->seed);
        int hit = (int)(((std::uint64_t)h * 2654435761u & 0xffffffffu) >> 31);
        if (hit) {
            r.x = (int)s32((i64)r.x + ((mode + 1) << 12));
            r.y = (int)s32((i64)r.y - (yo >> 4));
        }
        return hit;
    }
};
extern "C" int run(int which, i64* ring, i64* pl, int np, const int* order, int slot0, const i64* addr,
                   int* ctx, const int* sin_t, const int* cos_t, const int* rnd, int nrnd, const int* touches,
                   const int* circles, const int* fc, int tx, int ty, int amount, int player_arg,
                   i64* log, i64* created_out, const World* w, const int* args) {
    RingEntity self; get_ring(self, ring);
    std::vector<RingPlayer> ps(np);
    for (int i = 0; i < np; ++i) {
        const i64* q = pl + i * 9; RingPlayer& p = ps[i];
        p.x = q[0]; p.y = q[1]; p.collision_plane = q[2]; p.rings = q[3]; p.lives = q[4]; p.ring_extra_life = q[5];
        p.shield = (signed char)q[6]; p.e9 = q[7]; p.sidekick = q[8];
    }
    RingContext c;
    c.ring_frame = ctx[0]; c.zone_timer = ctx[1]; c.zone_25e = ctx[2]; c.zone_25f = ctx[3]; c.ring_style = ctx[4];
    c.mission_mode = ctx[5]; c.mission_flags = ctx[6]; c.gift_flag = ctx[7]; c.game_mode = ctx[8];
    c.scene_seconds = ctx[9]; c.scene_minutes = ctx[10]; c.pan_left = ctx[11]; c.hitbox_bottom = ctx[12];
    c.gravity = ctx[13]; c.collision_layers = ctx[14]; c.auto_scroll = ctx[15]; c.competition = ctx[16];
    c.screen_x = ctx[17]; c.screen_y = ctx[18]; c.clip_x2 = ctx[19]; c.clip_y2 = ctx[20];
    Eng e{ps.data(), np, order, slot0, addr, sin_t, cos_t, rnd, nrnd, 0, touches, circles, fc, tx, ty,
          (unsigned short)self.class_id, {}, log, 0, &self, w, 0, 0, {}};
    for (int i = 0; i < w->nbridge; ++i) {
        RingBridge b; const int* q = w->bridges + 5 * i;
        b.y = q[0]; b.center = q[1]; b.depth = q[2]; b.start = q[3]; b.end = q[4];
        e.bridges.push_back(b);
    }
    e.created.reserve(64);
    switch (which) {
    case 0: create(self, false, c, e); break;
    case 1: create(self, true, c, e); break;
    case 2: state_normal(self, c, e); break;
    case 3: state_linear(self, c, e); break;
    case 4: state_circular(self, c, e); break;
    case 5: state_track(self, c, e); break;
    case 6: state_path(self, c, e); break;
    case 7: state_attracted(self, c, e); break;
    case 8: state_sparkle(self, e); break;
    case 9: collect(self, c, e); break;
    case 10: give_rings(&ps[player_arg], amount, true, c, e); break;
    case 11: state_lost(self, c, e); break;
    case 12: state_lost_fx(self, e); break;
    case 13: state_combi(self, c, e); break;
    case 14: lose_rings(args[0], args[1], args[2], (std::uint8_t)args[3], (std::uint8_t)args[4], c, e); break;
    case 15: lose_hyper_rings(args[0], args[1], args[2], (std::uint8_t)args[3], e); break;
    case 16: bounce(self, args[0], args[1], c, e); break;
    case 17: state_mission_wait(self, c, e); break;
    }
    put_ring(self, ring);
    for (int i = 0; i < np; ++i) {
        const RingPlayer& p = ps[i]; i64* q = pl + i * 9;
        q[0] = p.x; q[1] = p.y; q[2] = p.collision_plane; q[3] = p.rings; q[4] = p.lives; q[5] = p.ring_extra_life;
        q[6] = p.shield; q[7] = p.e9; q[8] = p.sidekick;
    }
    ctx[11] = c.pan_left;
    for (unsigned i = 0; i < e.created.size(); ++i) put_ring(e.created[i], created_out + i * NRING);
    return e.nlog * 1000 + (int)e.created.size();
}
'''


class World(ctypes.Structure):
    _fields_ = [('nplat', ctypes.c_int), ('plat_sides', ctypes.POINTER(ctypes.c_int)), ('nplat_sides', ctypes.c_int),
                ('nbridge', ctypes.c_int), ('bridges', ctypes.POINTER(ctypes.c_int)),
                ('nspike', ctypes.c_int), ('spike_sides', ctypes.POINTER(ctypes.c_int)), ('nspike_sides', ctypes.c_int),
                ('seed', ctypes.c_int), ('sin256_t', ctypes.POINTER(ctypes.c_int)),
                ('cos256_t', ctypes.POINTER(ctypes.c_int)), ('sin512_t', ctypes.POINTER(ctypes.c_int))]


def build_lib(tmp):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(WRAP.replace('NRING', str(NR)))
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-Wno-narrowing', '-shared', '-fPIC',
                    f'-I{ROOT}', str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    I64, I32 = ctypes.POINTER(ctypes.c_longlong), ctypes.POINTER(ctypes.c_int)
    dll.run.argtypes = [ctypes.c_int, I64, I64, ctypes.c_int, I32, ctypes.c_int, I64, I32, I32, I32, I32,
                        ctypes.c_int, I32, I32, I32, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, I64,
                        I64, ctypes.POINTER(World), I32]
    return dll


def wr(mu, addr, fields, values):
    for (off, f), v in zip(fields, values):
        mu.mem_write(addr + off, struct.pack('<' + f, v))


def rd(mu, addr, fields):
    return [struct.unpack('<' + f, mu.mem_read(addr + off, struct.calcsize(f)))[0] for off, f in fields]


def rva(vals):
    for k in STATE_SLOTS:
        if vals[k]:
            vals[k] -= BASE
    return vals


class Original:
    def __init__(self, exe):
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_64)
        load(mu, exe)
        for va, size in ((API, 0x1000), (STUBS, 0x1000), (DATA, 0x10000), (ENTS, 0x10000), (NEW, 0x10000),
                         (SLOTS, 0x110000), (RET, 0x1000), (SCENE, 0x4c4000), (SCREENS, 0x97000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        mu.mem_map(STACK - 0x10000, 0x20000, UC_PROT_ALL)
        mu.mem_write(API_PTR, struct.pack('<Q', API))
        mu.mem_write(SCENE_PTR, struct.pack('<Q', SCENE))
        mu.mem_write(SCREEN_PTR, struct.pack('<Q', SCREENS))
        for off in FN:
            mu.mem_write(API + off, struct.pack('<Q', STUBS + off))
            mu.mem_write(STUBS + off, b'\xc3')
        mu.mem_write(RET, b'\xf4')
        mu.hook_add(UC_HOOK_CODE, self.stub, begin=STUBS, end=STUBS + 0xfff)
        for a in (TOUCH, JINGLE, PLATFORM_SIDE):
            mu.hook_add(UC_HOOK_CODE, self.hooked, begin=a, end=a)

    def ret(self, value=None):
        mu = self.mu
        rsp = mu.reg_read(UC_X86_REG_RSP)
        mu.reg_write(UC_X86_REG_RIP, struct.unpack('<Q', mu.mem_read(rsp, 8))[0])
        mu.reg_write(UC_X86_REG_RSP, rsp + 8)
        if value is not None:
            mu.reg_write(UC_X86_REG_RAX, value & 0xffffffffffffffff)

    def i32(self, addr):
        return struct.unpack('<i', self.mu.mem_read(addr, 4))[0]

    def put32(self, addr, v):
        self.mu.mem_write(addr, struct.pack('<I', v & 0xffffffff))

    def arg(self, n):
        return struct.unpack('<q', self.mu.mem_read(self.mu.reg_read(UC_X86_REG_RSP) + 8 * n, 8))[0]

    def hooked(self, mu, address, size, user):
        if address == TOUCH:
            p = mu.reg_read(UC_X86_REG_RCX)
            self.ret(self.touches[self.paddr.index(p)])
        elif address == PLATFORM_SIDE:
            ring = mu.reg_read(UC_X86_REG_RCX)
            side = self.plat_sides[self.kplat % len(self.plat_sides)]
            self.kplat += 1
            if side in (2, 3):
                self.put32(ring + 0x18, self.i32(ring + 0x18) - 0x1234)
            self.ret(side)
        else:
            self.log += [5, mu.reg_read(UC_X86_REG_RCX) & 0xffffffff]
            self.ret()

    def stub(self, mu, address, size, user):
        name = FN[address - STUBS]
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        r8, r9 = mu.reg_read(UC_X86_REG_R8), mu.reg_read(UC_X86_REG_R9)
        if name == 'active':
            cur = struct.unpack('<Q', mu.mem_read(rdx, 8))[0]
            cls = rcx & 0xffff
            if cls == PLAYER_CLASS:
                lst = [] if self.broken else [self.paddr[i] for i in self.order]
            else:
                lst = self.lists.get(cls, [])
            nxt = lst[0] if cur == 0 and lst else (lst[lst.index(cur) + 1] if cur in lst and lst.index(cur) + 1 < len(lst) else 0)
            mu.mem_write(rdx, struct.pack('<Q', nxt))
            mu.reg_write(UC_X86_REG_RAX, 1 if nxt else 0)
        elif name == 'break':
            self.broken = True
        elif name == 'get':
            slot = rcx & 0xffff
            mu.reg_write(UC_X86_REG_RAX, self.paddr[self.slot0] if slot == 0 else SLOTS + slot * 0x10)
        elif name == 'reset':
            self.log += [3, 0 if rcx == self.me else 1]
            mu.mem_write(rcx, bytes(ENTITY_SIZE))
        elif name == 'create':
            e = NEW + 0x100 * self.ncreated
            self.ncreated += 1
            mu.mem_write(e, bytes(0x100))
            x, y = s32(r8), s32(r9)
            mu.mem_write(e + 8, struct.pack('<ii', x, y))
            mu.mem_write(e + 0x3e, struct.pack('<H', rcx & 0xffff))
            self.log += [6, x, 7, y] if rdx else [1, x, 2, y]
            mu.reg_write(UC_X86_REG_RAX, e)
        elif name in ('sin', 'cos'):
            mu.reg_write(UC_X86_REG_RAX, (self.sin_t if name == 'sin' else self.cos_t)[rcx & 0x3ff] & 0xffffffff)
        elif name == 'sin256':
            mu.reg_write(UC_X86_REG_RAX, self.sin256_t[rcx & 0xff] & 0xffffffff)
        elif name == 'cos256':
            mu.reg_write(UC_X86_REG_RAX, self.cos256_t[rcx & 0xff] & 0xffffffff)
        elif name == 'sin512':
            mu.reg_write(UC_X86_REG_RAX, self.sin512_t[rcx & 0x1ff] & 0xffffffff)
        elif name == 'rand':
            lo, hi = s32(rcx), s32(rdx)
            v = self.rnd[self.rpos % len(self.rnd)]
            self.rpos += 1
            mu.reg_write(UC_X86_REG_RAX, (lo + v % (hi - lo) if hi > lo else lo) & 0xffffffff)
        elif name == 'anim':
            frame = struct.unpack('<i', mu.mem_read(mu.reg_read(UC_X86_REG_RSP) + 0x28, 4))[0]
            mu.mem_write(r8 + 8, struct.pack('<i', frame))
            mu.mem_write(r8 + 0xc, struct.pack('<H', rdx & 0xffff))
            mu.mem_write(r8 + 0x16, struct.pack('<h', self.fc[rdx & 7]))
        elif name == 'process':
            f = struct.unpack('<i', mu.mem_read(rcx + 8, 4))[0]
            mu.mem_write(rcx + 8, struct.pack('<I', (f + 1) & 0xffffffff))
        elif name == 'circle':
            mu.reg_write(UC_X86_REG_RAX, self.circles[self.paddr.index(r8)])
        elif name == 'touch':   # the Bridge touch: (bridge, hitbox, ring, ring hitbox)
            h = struct.unpack('<hhhh', mu.mem_read(rdx, 8))
            res = bridge_fn(self.seed, h[1], h[3], h[0], h[2], self.i32(r8 + 0xc), self.i32(rcx + 0xc))
            mu.reg_write(UC_X86_REG_RAX, res)
        elif name == 'box':     # the Spikes box: (spikes, hitbox, ring, ring hitbox, setValues)
            assert self.arg(5) & 0xffffffff == 1 and rdx == rcx + 0x84
            side = self.spike_sides[self.kspike % len(self.spike_sides)]
            self.kspike += 1
            if side:
                self.put32(r8 + 0xc, self.i32(r8 + 0xc) + side * 0x111)
                self.put32(r8 + 0x1c, self.i32(r8 + 0x1c) >> 1)
            mu.reg_write(UC_X86_REG_RAX, side)
        elif name == 'tile':    # ObjectTileCollision(ring, layers, mode, plane, xo, yo, setPos)
            assert self.arg(7) & 0xffffffff == 1
            hit, x, y = tile_fn(self.seed, rdx & 0xffff, r8 & 0xff, r9 & 0xff, s32(self.arg(5)), s32(self.arg(6)),
                                self.i32(rcx + 8), self.i32(rcx + 0xc))
            self.put32(rcx + 8, x)
            self.put32(rcx + 0xc, y)
            mu.reg_write(UC_X86_REG_RAX, hit)
        elif name == 'sfx':
            mu.reg_write(UC_X86_REG_RAX, 5)
        elif name == 'channel':
            pan = struct.unpack('<f', mu.reg_read(UC_X86_REG_XMM2).to_bytes(16, 'little')[:4])[0]
            self.log += [4, -1 if pan < 0 else 1]
        self.ret()

    def run(self, sc, which, amount, player_arg, args):
        mu = self.mu
        (ring, players, order, slot0, ctx, sin_t, cos_t, rnd, touches, circles, fc, tx, ty, world) = sc
        self.order, self.slot0, self.sin_t, self.cos_t, self.rnd = order, slot0, sin_t, cos_t, rnd
        self.touches, self.circles, self.fc = touches, circles, fc
        self.sin256_t, self.cos256_t, self.sin512_t = world['sin256'], world['cos256'], world['sin512']
        self.plat_sides, self.spike_sides, self.seed = world['plat_sides'], world['spike_sides'], world['seed']
        self.rpos, self.log, self.broken, self.ncreated, self.kplat, self.kspike = 0, [], False, 0, 0, 0
        for va, size in ((DATA, 0x10000), (ENTS, 0x10000)):
            mu.mem_write(va, bytes(size))
        self.me = me = ENTS
        self.paddr = [ENTS + 0x1000 * (i + 1) for i in range(len(players))]
        ring = list(ring)
        for k in STATE_SLOTS:
            if ring[k]:
                ring[k] += BASE
        wr(mu, me, RING, ring)
        for a, p in zip(self.paddr, players):
            wr(mu, a, PLAYER, p)
            mu.mem_write(a + 0x304, bytes(4))
        mu.mem_write(SLOTS + (ring[TARGET] & 0xffff) * 0x10 + 8, struct.pack('<ii', tx, ty))
        # the other classes: Platforms, Bridges, Spikes
        self.lists = {}
        plats = [ENTS + 0x6000 + 0x400 * i for i in range(world['nplat'])]
        bridges = [ENTS + 0x8000 + 0x400 * i for i in range(len(world['bridges']))]
        spikes = [ENTS + 0xa000 + 0x400 * i for i in range(world['nspike'])]
        for a, b in zip(bridges, world['bridges']):
            by, center, depth, start, end = b
            mu.mem_write(a + 0xc, struct.pack('<i', by))
            mu.mem_write(a + 0x70, struct.pack('<i', center))
            mu.mem_write(a + 0x78, struct.pack('<i', depth))
            mu.mem_write(a + 0x88, struct.pack('<ii', start, end))
        statics = ((PLATFORM_STATIC, PLATFORM_CLASS, plats, world['has_platform']),
                   (BRIDGE_STATIC, BRIDGE_CLASS, bridges, world['has_bridge']),
                   (SPIKES_STATIC, SPIKES_CLASS, spikes, True))
        for i, (st, cls, lst, present) in enumerate(statics):
            if present:
                mu.mem_write(DATA + 0x400 + 0x10 * i, struct.pack('<H', cls))
                mu.mem_write(st, struct.pack('<Q', DATA + 0x400 + 0x10 * i))
                self.lists[cls] = lst
            else:
                mu.mem_write(st, struct.pack('<Q', 0))
        rs = DATA + 0x100
        mu.mem_write(rs, struct.pack('<H', RING_CLASS))
        mu.mem_write(rs + 4, struct.pack('<hhhh', -8, -8, 8, ctx[12]))
        mu.mem_write(rs + 0xc, struct.pack('<i', ctx[11]))
        mu.mem_write(rs + 0x10, struct.pack('<HH', 0x1234, 0x55))
        mu.mem_write(RING_STATIC, struct.pack('<Q', rs))
        mu.mem_write(DATA + 0x200, struct.pack('<H', PLAYER_CLASS))
        mu.mem_write(PLAYER_STATIC, struct.pack('<Q', DATA + 0x200))
        z = DATA + 0x1000
        mu.mem_write(z + 0x148, struct.pack('<ii', ctx[0], ctx[1]))
        mu.mem_write(z + 0x220, struct.pack('<i', ctx[15]))
        mu.mem_write(z + 0x240, bytes([ctx[14]]))
        mu.mem_write(z + 0x25e, bytes([ctx[2], ctx[3]]))
        mu.mem_write(ZONE, struct.pack('<Q', z))
        mu.mem_write(SCENE, struct.pack('<i', ctx[8]))
        for off, v in ((0x4c3404, ctx[4]), (0x4c3510, ctx[5]), (0x4c3538, ctx[6]), (0x4c3528, ctx[7]),
                       (0x4c34dc, ctx[16])):
            mu.mem_write(SCENE + off, struct.pack('<i', v))
        mu.mem_write(SCENE + 0x4c34ac, bytes([ctx[13]]))
        mu.mem_write(SCREENS + 0x96000, struct.pack('<ii', ctx[17], ctx[18]))
        mu.mem_write(SCREENS + 0x96024, struct.pack('<ii', ctx[19], ctx[20]))
        si = DATA + 0x2000
        mu.mem_write(si + 0x45, bytes([ctx[9], ctx[10]]))
        mu.mem_write(SCENEINFO_PTR, struct.pack('<Q', si))
        mu.mem_write(STACK, struct.pack('<Q', RET))
        mu.reg_write(UC_X86_REG_RSP, STACK)
        pos = DATA + 0x3000
        if which == 10:
            mu.reg_write(UC_X86_REG_RCX, self.paddr[player_arg])
            mu.reg_write(UC_X86_REG_RDX, amount & 0xffffffff)
            mu.reg_write(UC_X86_REG_R8, 1)
        elif which in (14, 15):
            mu.mem_write(pos, struct.pack('<ii', args[0], args[1]))
            mu.reg_write(UC_X86_REG_RCX, pos)
            mu.reg_write(UC_X86_REG_RDX, args[2] & 0xffffffff)
            mu.reg_write(UC_X86_REG_R8, args[3])
            mu.reg_write(UC_X86_REG_R9, args[4])
        elif which == 16:
            mu.reg_write(UC_X86_REG_RCX, me)
            mu.reg_write(UC_X86_REG_RDX, args[0] & 0xffffffff)
            mu.reg_write(UC_X86_REG_R8, args[1] & 0xffffffff)
        else:
            mu.reg_write(UC_X86_REG_RCX, me)
            mu.reg_write(UC_X86_REG_RDX, 1 if which == 1 else 0)
        mu.emu_start(BASE + ENTRY[which], RET, count=2000000)
        assert mu.reg_read(UC_X86_REG_RIP) == RET, hex(mu.reg_read(UC_X86_REG_RIP))
        out_ring = rva(rd(mu, me, RING))
        out_players = [rd(mu, a, PLAYER) for a in self.paddr]
        pan = struct.unpack('<i', mu.mem_read(rs + 0xc, 4))[0]
        created = [rva(rd(mu, NEW + 0x100 * i, RING)) for i in range(self.ncreated)]
        return out_ring, out_players, pan, self.log, created


def rnd32(r):
    return r.choice([r.randint(-0x80000000, 0x7fffffff), r.randint(-0x1000000, 0x1000000), 0])


def scenario(r, which):
    n = r.randint(1, 4)
    players = []
    for _ in range(n):
        players.append([r.randint(-0x2000000, 0x2000000), r.randint(-0x2000000, 0x2000000), r.randint(0, 1),
                        r.choice([0, 1, 50, 99, 100, 299, 998, r.randint(-5, 1100)]),
                        r.choice([0, 3, 98, 99, r.randint(0, 120)]),
                        r.choice([100, 200, 300, 1000, r.randint(-10, 1100), 0]),
                        r.choice([0, 4, 9, -1, -6, r.randint(-128, 127)]), r.randint(0, 255),
                        r.choice([0, 0, 1, 2])])
    order = list(range(n))
    r.shuffle(order)
    slot0 = r.randrange(n)
    attract_addr = ENTS + 0x1000 * (r.randrange(n) + 1)
    lost = which in (11, 12, 13, 16)
    ring = [rnd32(r), rnd32(r), r.choice([0, r.randint(-0x80000, 0x80000), rnd32(r)]),
            r.choice([0, r.randint(-0x80000, 0x80000), rnd32(r)]), rnd32(r), rnd32(r),
            r.choice([0, r.randint(0, 255), rnd32(r)]), r.randint(0, 0x200), r.randint(0, 0xffff), RING_CLASS,
            r.randint(0, 255), r.randint(0, 1), r.choice([1, r.randint(0, 255)]), r.randint(0, 255), r.randint(0, 255),
            r.randint(0, 255),
            r.choice([0, 0x1ef7d0, 0x1effb0]), r.randint(0, 5), 0, r.choice([0, 0x1ee350]), 0, 0,
            r.choice([0, 1, 1, 2, r.randint(-3, 5)]), r.choice([0, 1, 2, 3, r.randint(-3, 6)]),
            r.choice([0, 5, 100, 250, r.randint(-300, 1000)]), r.choice([0, 1, 3, r.randint(-3, 20)]),
            r.randint(-2, 20), attract_addr, r.choice([0, 4, 5, 6, 7, r.randint(-2, 9)]), rnd32(r), rnd32(r),
            r.choice([0, 1, 2, 4, r.randint(-8, 8), rnd32(r)]),
            r.choice([0, rnd32(r)]), rnd32(r), r.randint(-2, 20), r.randint(0, 7), r.randint(-0x100, 0x100),
            r.randint(0, 30), rnd32(r), rnd32(r), rnd32(r),
            r.choice([0x100, 0x180, r.randint(0, 0x400), rnd32(r)]), r.choice([0x100, 0x180, r.randint(0, 0x400), rnd32(r)]),
            r.randint(0, 1), r.randint(0, 1), r.randint(-3, 3)]
    if lost:
        ring[8] = 0
        ring[22] = r.choice([0, 0, 1, 2])                 # type
        ring[28] = r.choice([0, 0, 0, 1, 5])              # moveType
        ring[25] = r.choice([0, 1, 7, 8, 62, 63, 64, 0x47, 0x48, 0xef, 0xf0, 0xf1, 254, 255, 256, r.randint(0, 300)])
        ring[32] = r.choice([0, 0, rnd32(r)])             # drawPos x
        ring[36] = r.choice([0x40, 0x41, 0x50, 0x80, 0x81, 0x88, 0x180, 0x200, r.randint(-0x8000, 0x7fff)])
        ring[2] = r.choice([0, r.randint(-0x40000, 0x40000)])
        ring[3] = r.choice([0, 1, -1, 0x7fff, 0x8000, -0x1800, 0x1800, -0x1200, 0x6800, 0x67ff,
                            r.randint(-0x40000, 0x40000)])
        if r.random() < 0.5:
            ring[6] = r.choice([0, 0x10, 0xf, r.randint(-0x300, 0x300)])
    ctx = [r.randint(0, 15), r.choice([r.randint(0, 0x7fff), 0x200, 0x1ff]), r.randint(0, 254), r.randint(0, 255),
           r.choice([3, 4, 4, r.randint(0, 6)]), r.choice([0, 4, 4]), r.randint(0, 3), r.choice([0, 0, 1]),
           r.choice([0, 1, 2, 3, r.randint(-1, 5)]), r.randint(0, 59), r.randint(0, 9), r.randint(0, 1),
           r.choice([8, 8, r.randint(-16, 16)]), r.choice([0, 0, 2, 1, 3]), r.randint(0, 255),
           r.choice([0, 0, r.randint(-0x40000, 0x40000), -3, 3]), r.choice([0, 0, 1, r.randint(-2, 2)]),
           0, 0, r.choice([424, 320, r.randint(-10, 1000)]), r.choice([240, 224, r.randint(-10, 600)])]
    # the first screen around the ring's pixel: at, just inside or just outside an edge
    px, py = s32(ring[0]) >> 16, s32(ring[1]) >> 16
    ctx[17] = r.choice([px - r.randint(0, 500), px + 8, px + 9, px - 8 - ctx[19], px - 9 - ctx[19], r.randint(-0x8000, 0x8000)])
    ctx[18] = r.choice([py - r.randint(0, 300), py + ctx[12], py + ctx[12] + 1, py - 8 - ctx[20], py - 9 - ctx[20],
                        r.randint(-0x8000, 0x8000)])
    if which == 17:
        ring[16] = 0x1eff20
        now = ctx[10] * 60 + ctx[9]
        ring[38] = r.choice([now, now - 19, now - 20, now - 21, now + 1, r.randint(-5, 700), rnd32(r)])
    sin_t = [r.randint(-1024, 1024) for _ in range(1024)]
    cos_t = [r.randint(-1024, 1024) for _ in range(1024)]
    rnd = [r.randint(0, 0x7fffffff) for _ in range(64)]
    touches = [r.choice([0, 0, 1, 1, 2]) for _ in range(n)]
    circles = [r.choice([0, 1]) for _ in range(n)]
    fc = [r.randint(0, 30) for _ in range(8)]
    tx, ty = rnd32(r), rnd32(r)
    if r.random() < 0.3:
        ring[TARGET] = r.choice([0, 0x10000])   # Path's target: player 1
    if which in (2, 3, 4, 5, 6, 7, 9, 11, 13) and r.random() < 0.5:
        # a player on the ring: the touch decides
        for p in players:
            p[0], p[1] = ring[0], ring[1]
    # The other classes the lost rings bounce off.
    bridges = []
    for _ in range(r.choice([0, 0, 1, 2, 3])):
        start = s32(ring[0] - r.choice([r.randint(1, 0x400000), 0, -1, r.randint(-0x100000, 0x100000)]))
        center = r.choice([r.randint(1, 0x400000), 0x10000, 0x40000, 1])
        end = s32(start + center + r.choice([r.randint(1, 0x400000), 0x10000, 1]))
        edge = r.random()
        if edge < 0.15:     # the ring at the middle (before it moves: for State_Lost by its speed)
            center = s32(ring[0] + (ring[2] if which == 11 else 0) - start) or 1
            end = s32(start + center + r.randint(1, 0x400000))
        elif edge < 0.3:    # at the end
            end = s32(ring[0] + (ring[2] if which == 11 else 0) + r.choice([0, 0, 1, -1]))
        if end - center - start == 0:
            end += 1
        bridges.append([s32(ring[1] + r.randint(-0x200000, 0x200000)), center,
                        r.choice([r.randint(0, 0x100000), 0x80000, r.randint(-0x100000, 0x100000)]), start, end])
    world = {'nplat': r.choice([0, 0, 1, 2]), 'plat_sides': [r.choice([0, 0, 1, 2, 3, 4, 18, 31, 33]) for _ in range(8)],
             'bridges': bridges, 'nspike': r.choice([0, 0, 1, 2]),
             'spike_sides': [r.choice([0, 0, 1, 2, 3, 4]) for _ in range(8)], 'seed': r.randint(0, 0xffff),
             'has_platform': r.random() < 0.8, 'has_bridge': r.random() < 0.8,
             'sin256': [r.randint(-256, 256) for _ in range(256)], 'cos256': [r.randint(-256, 256) for _ in range(256)],
             'sin512': [r.randint(-512, 512) for _ in range(512)]}
    if not world['has_platform']:
        world['nplat'] = 0
    if not world['has_bridge']:
        world['bridges'] = []
    return ring, players, order, slot0, ctx, sin_t, cos_t, rnd, touches, circles, fc, tx, ty, world


def norm(vals, fields):
    out = []
    for v, (_, f) in zip(vals, fields):
        size = struct.calcsize(f)
        v &= (1 << (8 * size)) - 1
        if f.islower() and v >= 1 << (8 * size - 1):
            v -= 1 << (8 * size)
        out.append(v)
    return out


def main(exe, iterations=5000):
    r = random.Random(11)
    entries = [int(x) for x in os.environ.get('RING_ENTRIES', '').split(',') if x] or \
        [0, 1, 2, 2, 3, 4, 5, 6, 7, 7, 8, 9, 9, 9, 10, 10, 11, 11, 11, 12, 13, 13, 13, 14, 14, 15, 15, 16, 16, 16, 17, 17]
    bad = 0
    I64, I32 = ctypes.c_longlong, ctypes.c_int
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        emu = Original(exe)
        for it in range(iterations):
            which = r.choice(entries)
            sc = scenario(r, which)
            ring, players, order, slot0, ctx, sin_t, cos_t, rnd, touches, circles, fc, tx, ty, world = sc
            amount = r.choice([1, 5, 10, -3, 100, r.randint(-1000, 1000)])
            parg = r.randrange(len(players))
            if which == 14:
                args = [rnd32(r), rnd32(r), r.choice([0, 1, 5, 15, 16, 17, 31, 32, 33, 47, 48, 49, 100, -1, -20,
                                                      r.randint(-50, 300)]), r.randint(0, 255), r.randint(0, 255)]
            elif which == 15:
                args = [rnd32(r), rnd32(r), r.choice([0, 1, 3, 4, 7, 8, 31, 32, 33, 35, 100, 999, -1, -4, -40,
                                                      r.randint(-100, 1000)]), r.randint(0, 255), 0]
            elif which == 16:
                args = [r.choice([0x80000, r.randint(0, 0x1000000), rnd32(r)]),
                        r.choice([0x80000, r.randint(0, 0x1000000), rnd32(r)]), 0, 0, 0]
            else:
                args = [0, 0, 0, 0, 0]
            o_ring, o_pl, o_pan, o_log, o_cr = emu.run(sc, which, amount, parg, args)
            c_ring = (I64 * NR)(*ring)
            flat = [v for p in players for v in p]
            c_pl = (I64 * len(flat))(*flat)
            c_ctx = (I32 * NC)(*ctx)
            addr = [ENTS + 0x1000 * (i + 1) for i in range(len(players))]
            c_log = (I64 * 2048)()
            c_cr = (I64 * (NR * 64))()
            keep = []

            def arr(vals):
                a = (I32 * max(1, len(vals)))(*vals)
                keep.append(a)
                return a
            w = World(world['nplat'], arr(world['plat_sides']), len(world['plat_sides']), len(world['bridges']),
                      arr([v for b in world['bridges'] for v in b]), world['nspike'], arr(world['spike_sides']),
                      len(world['spike_sides']), world['seed'], arr(world['sin256']), arr(world['cos256']),
                      arr(world['sin512']))
            res = dll.run(which, c_ring, c_pl, len(players), arr(order), slot0, (I64 * len(addr))(*addr), c_ctx,
                          arr(sin_t), arr(cos_t), arr(rnd), len(rnd), arr(touches), arr(circles), arr(fc), tx, ty,
                          amount, parg, c_log, c_cr, ctypes.byref(w), arr(args))
            nlog, ncr = res // 1000, res % 1000
            core_ring = norm(list(c_ring), RING)
            core_pl = [norm(list(c_pl[i * 9:(i + 1) * 9]), PLAYER) for i in range(len(players))]
            core_log = list(c_log[:nlog])
            core_cr = [norm(list(c_cr[i * NR:(i + 1) * NR]), RING) for i in range(ncr)]
            mism = []
            if o_ring != core_ring:
                mism.append(('ring', [(hex(RING[i][0]), a, b) for i, (a, b) in enumerate(zip(o_ring, core_ring)) if a != b]))
            if o_pl != core_pl:
                mism.append(('players', o_pl, core_pl))
            if o_pan != c_ctx[11]:
                mism.append(('pan', o_pan, c_ctx[11]))
            if o_log != core_log:
                mism.append(('log', o_log, core_log))
            if o_cr != core_cr:
                mism.append(('created', [[(hex(RING[k][0]), a, b) for k, (a, b) in enumerate(zip(x, y)) if a != b]
                                         for x, y in zip(o_cr, core_cr)], len(o_cr), len(core_cr)))
            if mism:
                bad += 1
                if bad <= 6:
                    print(f'iteration {it} entry {which}:', str(mism)[:1500])
    print(f'{iterations - bad}/{iterations} identical')
    return bad


if __name__ == '__main__':
    sys.exit(1 if main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 5000) else 0)
