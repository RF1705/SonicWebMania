#!/usr/bin/env python3
"""Differential check of animals.hpp and score_bonus.hpp against the Animals and ScoreBonus objects of SonicOrigins.exe.

Runs Animals' Create 0x1bde60, Update 0x1bdab0 (with all its states and the ground check 0x1beed0), Draw 0x1bdbb0,
StageLoad 0x1be470, Serialize 0x1be410 and the static's initialiser 0x1bdc10, and ScoreBonus' Create 0x1f2d10,
Update 0x1f2c50 and StageLoad 0x1f2df0 in the Unicorn emulator: player 1 in slot 0, the animal in slot 1,
Platforms in 2..4, Bridges in 5..7, carriers in 8 and 9; statics, the Zone's and the scene's values. Stubs for the
engine calls (the iterator +0x18, SetEditableVar +0x30, GetEntity +0x38, ResetEntity +0x60, CheckOnScreen +0x80,
Sin512 +0x130, RandSeeded +0x188, DrawSprite +0x2e8, LoadSpriteAnimation +0x378, SetSpriteAnimation +0x388,
GetHitbox +0x3b0, ProcessAnimation +0x3c8, GetTileLayer +0x3d8, the touch +0x410, the platform box +0x428 and
ObjectTileCollision +0x430); the collisions are fixed functions of their arguments (mirrored in the wrapper) that
may move the animal. Every field of the animal, the Platforms, both statics and the order and arguments of all
calls are compared with the cores. The executable is read locally and never committed.

    python3 diff_animals.py /path/to/SonicOrigins.exe [iterations]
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

from diff_item_box import load

ROOT = Path(__file__).resolve().parent
BASE = 0x140000000
API_PTR, SCENEINFO_PTR, SCENE_PTR = 0x142e70150, 0x142e70188, 0x144000210
ANIMALS_PTR, SB_PTR, ZONE_PTR, PLATFORM_PTR, BRIDGE_PTR = 0x143db5308, 0x143db5a18, 0x143db5ce0, 0x143db4ee8, 0x143db4968
API, STUBS, DATA, ENTS, STACK, RET, SCENE = 0x310000000, 0x320000000, 0x330000000, 0x340000000, 0x7ff00000, 0x370000000, 0x380000000
SINFO, ASTATIC, SBSTATIC, ZSTATIC, PSTATIC, BSTATIC, LAYER = (DATA + 0x1000 * i for i in range(7))
STRIDE, NSLOT, SELF = 0x400, 10, 1
PLATS, BRIDGES = (2, 3, 4), (5, 6, 7)
PLATFORM_CLASS, BRIDGE_CLASS = 40, 41
ENTRY = {'create': 0x1bde60, 'update': 0x1bdab0, 'draw': 0x1bdbb0, 'load': 0x1be470, 'serialize': 0x1be410,
         'init': 0x1bdc10, 'sb_create': 0x1f2d10, 'sb_update': 0x1f2c50, 'sb_load': 0x1f2df0}
MODES = list(ENTRY)
FN = {0x18: 'active', 0x30: 'editable', 0x38: 'get', 0x60: 'reset', 0x80: 'onscreen', 0x130: 'sin512',
      0x188: 'rand', 0x2e8: 'draw', 0x378: 'frames', 0x388: 'anim', 0x3b0: 'hitbox', 0x3c8: 'process',
      0x3d8: 'layer', 0x410: 'touch', 0x428: 'box', 0x430: 'tile'}
STATES = [0, 0x1be5e0, 0x1be4d0, 0x1be770, 0x1bea20, 0x1beb40, 0x1bed50, 0x1be840]
NPAR = 16   # 0 tile (0 hash, 1 hit, 2 miss), 1 touch, 2 box, 3 seed, 4 on screen, 5 has zone flags..., 6 rand pos

AF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('vel_x', 'i', 0x18), ('vel_y', 'i', 0x1c), ('update_range_x', 'i', 0x20),
      ('update_range_y', 'i', 0x24), ('angle', 'i', 0x28), ('parent', 'i', 0x38), ('tile_collisions', 'i', 0x48),
      ('active', 'B', 0x54), ('direction', 'B', 0x56), ('draw_group', 'B', 0x57), ('collision_layers', 'B', 0x58),
      ('draw_fx', 'B', 0x5b), ('visible', 'B', 0x5d), ('state.callback', 'Q', 0x60), ('state.timer', 'i', 0x68),
      ('state.priority', 'B', 0x6f), ('timer', 'i', 0x70), ('type', 'i', 0x74), ('behaviour', 'i', 0x78),
      ('frame_id', 'i', 0x88), ('hitbox.left', 'h', 0xa0), ('hitbox.top', 'h', 0xa2), ('hitbox.right', 'h', 0xa4),
      ('hitbox.bottom', 'h', 0xa6), ('offset_x', 'i', 0xa8), ('offset_y', 'i', 0xac)]
PF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('state', 'Q', 0x60), ('collision', 'B', 0x95), ('tile_x', 'i', 0x98),
      ('tile_y', 'i', 0x9c), ('center_x', 'i', 0xa0), ('center_y', 'i', 0xa4), ('draw_x', 'i', 0xa8),
      ('draw_y', 'i', 0xac), ('offset_x', 'i', 0xb0), ('offset_y', 'i', 0xb4), ('hitbox.left', 'h', 0xc8),
      ('hitbox.top', 'h', 0xca), ('hitbox.right', 'h', 0xcc), ('hitbox.bottom', 'h', 0xce)]
BF = [('y', 'i', 0xc), ('center', 'i', 0x70), ('depth', 'i', 0x78), ('start', 'i', 0x88), ('end', 'i', 0x8c)]
SF = [('y', 'i', 0xc), ('vel_y', 'i', 0x1c), ('active', 'B', 0x54), ('direction', 'B', 0x56),
      ('draw_group', 'B', 0x57), ('draw_fx', 'B', 0x5b), ('visible', 'B', 0x5d), ('timer', 'i', 0x60)]
GHB = 0x200   # where a Platform's GetHitbox result lies (its animator's hitbox)
CTX = ['floor_mode', 'scene_tiles', 'scene_flags', 'zone_25e', 'zone_25f', 'collision_layers', 'zone_254',
       'zone_246', 'in_editor', 'mode_3510', 'ring_style']


def io(fields, var):
    return '\n'.join(f'    F({var}, {n}, 0x{o:x});' for n, _, o in fields)


WRAP = r'''
#include "animals.hpp"
#include "score_bonus.hpp"
#include <cstring>
#include <initializer_list>
#include <vector>
using namespace s3k_animals;
typedef long long i64;
#define F(s, m, off) std::memcpy(dir ? (void*)(b + (off)) : (void*)&(s).m, dir ? (const void*)&(s).m : (const void*)(b + (off)), sizeof((s).m))
static void aio(AnimalEntity& e, unsigned char* b, int dir) {
%s
}
static void pio(AnimalPlatform& e, unsigned char* b, int dir) {
%s
}
static void bio(AnimalBridge& e, unsigned char* b, int dir) {
%s
}
static void sio(s3k_score_bonus::ScoreBonusEntity& e, unsigned char* b, int dir) {
%s
}
static std::uint32_t mix(std::initializer_list<i64> v, int seed) {
    std::uint32_t h = (std::uint32_t)seed;
    for (i64 x : v) h = h * 31u + (std::uint32_t)x;
    return (std::uint32_t)((std::uint64_t)h * 2654435761u);
}
static int I(const unsigned char* b, int off) { int v; std::memcpy(&v, b + off, 4); return v; }
static int H(const unsigned char* b, int off) { short v; std::memcpy(&v, b + off, 2); return v; }
struct P1 { int x, y; };
struct Eng {
    unsigned char* ents; const int* par; const int* sin_t; const int* rnd; i64* log; int nlog;
    int rpos;
    AnimalEntity* self; std::vector<AnimalPlatform> plats; std::vector<AnimalBridge> bridges; P1 p1;
    void add(std::initializer_list<i64> v) { for (i64 x : v) log[nlog++] = x; }
    template <class E> void set_animation(E& e, std::uint16_t frames, std::uint16_t anim, bool force, std::int32_t frame) {
        add({2, frames, anim, force, frame}); e.frame_id = frame;
    }
    void set_animation(s3k_score_bonus::ScoreBonusEntity&, std::uint16_t anim, bool force, std::int32_t frame) {
        add({2, 0xbeef, anim, force, frame});
    }
    void process_animation(AnimalEntity&) { add({3}); }
    int rand(int lo, int hi) {
        add({4, lo, hi});
        int v = rnd[rpos++ % 32];
        return hi > lo ? lo + (int)((unsigned)v % (unsigned)(hi - lo)) : lo;
    }
    const P1* player1() { add({18, 0}); return &p1; }
    int player1_draw_group() { add({18, 0}); return ents[0x57]; }
    void entity_position(std::uint16_t slot, int& x, int& y) {
        add({18, slot}); x = I(ents + slot * 0x400, 8); y = I(ents + slot * 0x400, 0xc);
    }
    int sin512(int a) { add({8, a}); return sin_t[a & 0x1ff]; }
    int tile(AnimalEntity& e, std::uint8_t layers, std::uint8_t mode, std::uint8_t plane, int x, int y, bool set_pos) {
        add({9, layers, mode, plane, x, y, set_pos});
        int hit = par[0] == 1 ? 1 : par[0] == 2 ? 0 : (int)(mix({layers, mode, plane, x, y, e.x >> 16, e.y >> 16}, par[3]) >> 31);
        if (hit && set_pos) e.y += 0x1234;
        return hit;
    }
    template <class Fn> void for_each_platform(Fn f) {
        const bool has = (par[5] & 1) != 0;
        add({5, has ? %d : 0});
        if (has) for (auto& p : plats) if (f(p)) break;
    }
    template <class Fn> void for_each_bridge(Fn f) {
        const bool has = (par[5] & 2) != 0;
        add({5, has ? %d : 0});
        if (has) for (auto& b : bridges) if (f(b)) break;
    }
    int pidx(const AnimalPlatform& p) const { return 2 + int(&p - plats.data()); }
    Hitbox platform_hitbox(const AnimalPlatform& p) {
        add({10, pidx(p)});
        const unsigned char* b = ents + pidx(p) * 0x400 + 0x200;
        Hitbox h; h.left = H(b, 0); h.top = H(b, 2); h.right = H(b, 4); h.bottom = H(b, 6); return h;
    }
    int box_or_touch(int x, int y, const Hitbox& h, AnimalEntity& e, int salt) {
        return (int)(mix({x >> 16, y >> 16, h.left, h.top, h.right, h.bottom, e.x >> 16, e.y >> 16, e.hitbox.left,
                          e.hitbox.top, e.hitbox.right, e.hitbox.bottom}, par[3] + salt) >> 30);
    }
    int platform_box(AnimalPlatform& p, const Hitbox& h, AnimalEntity& e) {
        add({11, pidx(p), h.left, h.top, h.right, h.bottom});
        int side = par[2] == 1 ? 1 : par[2] == 2 ? 0 : box_or_touch(p.x, p.y, h, e, 7);
        if (side) e.y += 0x777;
        return side;
    }
    bool platform_touch(AnimalPlatform& p, AnimalEntity& e) {
        add({12, pidx(p), p.hitbox.left, p.hitbox.top, p.hitbox.right, p.hitbox.bottom});
        return par[1] == 1 ? true : par[1] == 2 ? false : (box_or_touch(p.x, p.y, p.hitbox, e, 9) & 1);
    }
    int bridge_touch(const AnimalBridge& b, const Hitbox& h, AnimalEntity& e) {
        const int i = 5 + int(&b - bridges.data());
        add({12, i, h.left, h.top, h.right, h.bottom});
        return par[1] == 1 ? 1 : par[1] == 2 ? 0 : (box_or_touch(I(ents + i * 0x400, 8), b.y, h, e, 9) & 1);
    }
    int* lay;
    void layer_scroll(std::uint16_t layer, int field, int v) { lay[0] = layer; lay[field == 0xc ? 1 : 2] = v; }
    bool on_screen(const AnimalEntity&) { add({14}); return par[4] != 0; }
    template <class E> void reset(E&) { add({15}); }
    void draw_sprite(const AnimalEntity&, std::uint8_t dir) { add({16, dir}); }
    std::uint16_t load_frames(const char* p) { add({17, (i64)std::strlen(p)}); return (std::uint16_t)(0x60 + std::strlen(p)); }
    bool has_platforms() { return par[5] & 1; }
    bool has_bridges() { return (par[5] & 2) != 0; }
    void editable(int type, const char* name, std::uint8_t id, int off) { add({19, type, (i64)std::strlen(name), id, off}); }
    void run_state(std::uint64_t) { add({99}); }
};
extern "C" int step(int mode, unsigned char* ents, unsigned char* ast, unsigned char* sbst, const int* ctx, const int* par,
                    const int* sin_t, const int* rnd, i64* log, int* lay) {
    AnimalEntity e; aio(e, ents + 0x400, 0);
    AnimalsStatic s; std::memcpy(&s, ast, sizeof(s));
    AnimalsContext c;
    c.floor_mode = ctx[0]; c.scene_tiles = ctx[1]; c.scene_flags = ctx[2]; c.zone_25e = ctx[3]; c.zone_25f = ctx[4];
    c.collision_layers = ctx[5]; c.zone_254 = ctx[6]; c.zone_246 = ctx[7];
    Eng g{ents, par, sin_t, rnd, log, 0, par[6], &e, {}, {}, {I(ents, 8), I(ents, 0xc)}, lay};
    for (int i = 0; i < par[7]; ++i) { AnimalPlatform p; pio(p, ents + (2 + i) * 0x400, 0); g.plats.push_back(p); }
    for (int i = 0; i < par[8]; ++i) { AnimalBridge b; bio(b, ents + (5 + i) * 0x400, 0); g.bridges.push_back(b); }
    const int data = par[9];
    s3k_score_bonus::ScoreBonusEntity sb; sio(sb, ents + 0x400, 0);
    s3k_score_bonus::ScoreBonusContext sc;
    sc.in_editor = ctx[8]; sc.zone_25e = ctx[3]; sc.mode_3510 = ctx[9]; sc.ring_style = ctx[10];
    switch (mode) {
        case 0: create(e, par[10] ? &data : nullptr, s, c, g); break;
        case 1: update(e, s, c, g); break;
        case 2: draw(e, c, g); break;
        case 3: stage_load(s, g); break;
        case 4: serialize(s, g); break;
        case 5: static_init(s); break;
        case 6: s3k_score_bonus::create(sb, sc, g); break;
        case 7: s3k_score_bonus::update(sb, sc, g); break;
        case 8: { const char* p = s3k_score_bonus::sprites(sc.ring_style); if (p) { std::uint16_t f = g.load_frames(p); std::memcpy(sbst + 4, &f, 2); } break; }
    }
    if (mode >= 6) {
        sio(sb, ents + 0x400, 1);
    } else {
        aio(e, ents + 0x400, 1);
        for (int i = 0; i < par[7]; ++i) pio(g.plats[i], ents + (2 + i) * 0x400, 1);
        std::memcpy(ast, &s, sizeof(s));
    }
    return g.nlog;
}
'''


def s32(v):
    v &= 0xffffffff
    return v - (1 << 32) if v >> 31 else v


def mix(vals, seed):
    h = seed & 0xffffffff
    for v in vals:
        h = (h * 31 + v) & 0xffffffff
    return (h * 2654435761) & 0xffffffff


class Original:
    def __init__(self, exe):
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_64)
        load(mu, exe)
        for va, size in ((API, 0x1000), (STUBS, 0x1000), (DATA, 0x8000), (ENTS, 0x3000), (RET, 0x1000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        mu.mem_map(STACK - 0x10000, 0x20000, UC_PROT_ALL)
        mu.mem_map(SCENE, 0x4c4000, UC_PROT_ALL)
        for ptr, va in ((API_PTR, API), (SCENEINFO_PTR, SINFO), (SCENE_PTR, SCENE), (ANIMALS_PTR, ASTATIC),
                        (SB_PTR, SBSTATIC), (ZONE_PTR, ZSTATIC)):
            mu.mem_write(ptr, struct.pack('<Q', va))
        for off in FN:
            mu.mem_write(API + off, struct.pack('<Q', STUBS + off))
            mu.mem_write(STUBS + off, b'\xc3')
        mu.mem_write(RET, b'\xf4')
        mu.hook_add(UC_HOOK_CODE, self.stub, begin=STUBS, end=STUBS + 0xfff)

    def rd(self, a, f):
        return struct.unpack('<' + f, self.mu.mem_read(a, struct.calcsize(f)))[0]

    def wr(self, a, f, v):
        self.mu.mem_write(a, struct.pack('<' + f, v))

    def string(self, a):
        return bytes(self.mu.mem_read(a, 64)).split(b'\0')[0]

    def hb(self, a):
        return [self.rd(a + 2 * i, 'h') for i in range(4)]

    def stub(self, mu, address, size, _):
        name = FN[address - STUBS]
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        r8, r9 = mu.reg_read(UC_X86_REG_R8), mu.reg_read(UC_X86_REG_R9)
        rsp = mu.reg_read(UC_X86_REG_RSP)
        arg = lambda i, f='i': self.rd(rsp + 0x28 + 8 * i, f)
        par, log = self.par, self.log
        value = None
        me = ENTS + SELF * STRIDE
        if name == 'active':
            cls = rcx & 0xffff
            if self.rd(rdx, 'Q') == 0:
                log += [5, cls]
                self.it = 0
            lst = [ENTS + s * STRIDE for s in (PLATS[:par[7]] if cls == PLATFORM_CLASS else BRIDGES[:par[8]] if cls == BRIDGE_CLASS else ())]
            if self.it < len(lst):
                self.wr(rdx, 'Q', lst[self.it])
                self.it += 1
                value = 1
            else:
                value = 0
        elif name == 'editable':
            log += [19, rcx & 0xff, len(self.string(rdx)), r8 & 0xff, r9 & 0xffffffff]
        elif name == 'get':
            slot = rcx & 0xffff
            log += [18, slot]
            value = ENTS + slot * STRIDE
        elif name == 'reset':
            assert rcx == me and rdx & 0xffff == 0 and r8 == 0
            log.append(15)
        elif name == 'onscreen':
            assert rcx == me and rdx == 0
            log.append(14)
            value = 1 if par[4] else 0
        elif name == 'sin512':
            a = s32(rcx)
            log += [8, a]
            value = self.sin_t[a & 0x1ff] & 0xffffffff
        elif name == 'rand':
            assert r8 == ZSTATIC + 0x890
            lo, hi = s32(rcx), s32(rdx)
            log += [4, lo, hi]
            v = self.rnd[self.rpos % 32]
            self.rpos += 1
            value = (lo + (v & 0xffffffff) % (hi - lo)) if hi > lo else lo
        elif name == 'draw':
            assert rcx == me + 0x80 and rdx == 0 and r8 & 0xff == 0
            log += [16, self.rd(me + 0x56, 'B')]
        elif name == 'frames':
            log += [17, len(self.string(rcx))]
            assert rdx & 0xff == 2
            value = 0x60 + len(self.string(rcx))
        elif name == 'anim':
            frame = arg(0)
            if r8 == me + 0x80:
                log += [2, rcx & 0xffff, rdx & 0xffff, 1 if r9 & 0xff else 0, frame]
                self.wr(me + 0x88, 'i', frame)
            else:
                assert r8 == me + 0x68
                log += [2, 0xbeef, rdx & 0xffff, 1 if r9 & 0xff else 0, frame]
        elif name == 'hitbox':
            slot = (rcx - 0xd0 - ENTS) // STRIDE
            assert rcx == ENTS + slot * STRIDE + 0xd0 and rdx == 0
            log += [10, slot]
            value = ENTS + slot * STRIDE + GHB
        elif name in ('touch', 'box'):
            slot = (rcx - ENTS) // STRIDE
            assert r8 == me and r9 == me + 0xa0
            h = self.hb(rdx)
            log += [12 if name == 'touch' else 11, slot] + h
            x, y = self.rd(rcx + 8, 'i'), self.rd(rcx + 0xc, 'i')
            ex, ey = self.rd(me + 8, 'i'), self.rd(me + 0xc, 'i')
            m = mix([x >> 16, y >> 16] + h + [ex >> 16, ey >> 16] + self.hb(me + 0xa0), par[3] + (9 if name == 'touch' else 7)) >> 30
            if name == 'touch':
                value = 1 if par[1] == 1 else 0 if par[1] == 2 else (m & 1)
            else:
                assert arg(0) & 0xff == 1
                value = 1 if par[2] == 1 else 0 if par[2] == 2 else m
                if value:
                    self.wr(me + 0xc, 'i', s32(ey + 0x777))
        elif name == 'tile':
            assert rcx == me
            layers, mode, plane, x, y, sp = rdx & 0xff, r8 & 0xff, r9 & 0xff, arg(0), arg(1), arg(2) & 0xff
            log += [9, layers, mode, plane, x, y, 1 if sp else 0]
            ex, ey = self.rd(me + 8, 'i'), self.rd(me + 0xc, 'i')
            hit = 1 if par[0] == 1 else 0 if par[0] == 2 else mix([layers, mode, plane, x, y, ex >> 16, ey >> 16], par[3]) >> 31
            if hit and sp:
                self.wr(me + 0xc, 'i', s32(ey + 0x1234))
            value = hit
        elif name == 'layer':
            log_layer = rcx & 0xffff
            self.layer_id = log_layer
            value = LAYER
        elif name == 'process':
            assert rcx == me + 0x80
            log.append(3)
        rsp = mu.reg_read(UC_X86_REG_RSP)
        mu.reg_write(UC_X86_REG_RIP, self.rd(rsp, 'Q'))
        mu.reg_write(UC_X86_REG_RSP, rsp + 8)
        if value is not None:
            mu.reg_write(UC_X86_REG_RAX, value & 0xffffffffffffffff)

    def run(self, mode, ents, ast, sbst, ctx, par, sin_t, rnd):
        mu = self.mu
        self.par, self.log, self.it, self.sin_t, self.rnd, self.rpos = par, [], 0, sin_t, rnd, par[6]
        self.layer_id = None
        ents = bytearray(ents)
        v = struct.unpack_from('<Q', ents, STRIDE + 0x60)[0]
        if v and mode in ('create', 'update', 'draw'):
            struct.pack_into('<Q', ents, STRIDE + 0x60, v + BASE)
        for s in PLATS:
            v = struct.unpack_from('<Q', ents, s * STRIDE + 0x60)[0]
            struct.pack_into('<Q', ents, s * STRIDE + 0x60, v + BASE if v else 0)
        mu.mem_write(ENTS, bytes(ents))
        mu.mem_write(ASTATIC, bytes(ast))
        mu.mem_write(SBSTATIC, bytes(sbst))
        mu.mem_write(LAYER, bytes(0x40))
        self.wr(PLATFORM_PTR, 'Q', PSTATIC if par[5] & 1 else 0)
        self.wr(BRIDGE_PTR, 'Q', BSTATIC if par[5] & 2 else 0)
        self.wr(PSTATIC, 'H', PLATFORM_CLASS)
        self.wr(BSTATIC, 'H', BRIDGE_CLASS)
        floor, tiles, flags, z25e, z25f, layers, z254, z246, editor, m3510, ring_style = ctx
        self.wr(SCENE + 0x4c34ac, 'B', floor)
        self.wr(SCENE + 0x4c34a8, 'i', tiles)
        self.wr(SCENE + 0x4c33f0, 'I', flags)
        self.wr(SCENE + 0x4c3510, 'i', m3510)
        self.wr(SCENE + 0x4c3404, 'i', ring_style)
        self.wr(ZSTATIC + 0x25e, 'B', z25e)
        self.wr(ZSTATIC + 0x25f, 'B', z25f)
        self.wr(ZSTATIC + 0x240, 'B', layers)
        self.wr(ZSTATIC + 0x254, 'I', z254)
        self.wr(ZSTATIC + 0x246, 'H', z246)
        self.wr(SINFO + 0x2c, 'i', editor)
        me = ENTS + SELF * STRIDE
        self.wr(SINFO, 'Q', me)
        sp = STACK - 0x100
        self.wr(sp, 'Q', RET)
        mu.reg_write(UC_X86_REG_RSP, sp)
        datap = DATA + 0x7000
        self.wr(datap, 'i', par[9])
        if mode == 'init':
            mu.reg_write(UC_X86_REG_RCX, 0)
            mu.reg_write(UC_X86_REG_RDX, ASTATIC)
        else:
            mu.reg_write(UC_X86_REG_RCX, me)
            mu.reg_write(UC_X86_REG_RDX, datap if par[10] else 0)
        mu.emu_start(BASE + ENTRY[mode], RET, count=2000000)
        out = bytearray(mu.mem_read(ENTS, NSLOT * STRIDE))
        v = struct.unpack_from('<Q', out, STRIDE + 0x60)[0]
        if v and mode not in ('sb_create', 'sb_update', 'sb_load'):
            struct.pack_into('<Q', out, STRIDE + 0x60, v - BASE if v >= BASE else v)
        for s in PLATS:
            v = struct.unpack_from('<Q', out, s * STRIDE + 0x60)[0]
            struct.pack_into('<Q', out, s * STRIDE + 0x60, v - BASE if v else 0)
        # the tile layer's scroll writes, as calls
        lay = bytes(mu.mem_read(LAYER, 0x40))
        return out, bytearray(mu.mem_read(ASTATIC, 0xd8)), bytearray(mu.mem_read(SBSTATIC, 6)), self.log, lay


def scenario(r):
    mode = r.choice(MODES + ['update'] * 14 + ['create'] * 4 + ['sb_update'] * 2)
    ents = bytearray(r.getrandbits(8) for _ in range(NSLOT * STRIDE))
    me = STRIDE
    struct.pack_into('<Q', ents, me + 0x60, r.choice(STATES + [0x1be5e0, 0x1be4d0, 0x1be770] * 2))
    ents[me + 0x6f] = r.choice([0, 0, 0, 1, 0xff])
    struct.pack_into('<i', ents, me + 0x68, r.choice([0, 0, 2]))
    struct.pack_into('<i', ents, me + 0x74, r.choice([r.randint(0, 11), 0, 5, 8]))
    struct.pack_into('<i', ents, me + 0x78, r.choice([0, 0, 1, 1, 2, 3, 4, r.randint(-2, 6)]))
    struct.pack_into('<i', ents, me + 0x70, r.choice([0, 1, 2, 3, 7, -1, r.randint(-5, 40)]))
    struct.pack_into('<i', ents, me + 0x38, r.choice([0, 0, 8, 9]))
    struct.pack_into('<i', ents, me + 0x1c, r.choice([0, 1, -1, 0x3800, 0x37ff, 0x8000, 0x7fff, -0x40000, 0x40000,
                                                      r.randint(-0x80000, 0x80000)]))
    struct.pack_into('<i', ents, me + 0x18, r.choice([0, 0x28000, -0x28000, 0x27fff, r.randint(-0x40000, 0x40000)]))
    struct.pack_into('<i', ents, me + 0x8, r.randint(-0x1000000, 0x1000000))
    struct.pack_into('<i', ents, me + 0x28, r.choice([0xf8, r.randint(0, 0x1ff), r.randint(-0x1000, 0x1000)]))
    if r.random() < 0.3:
        struct.pack_into('<i', ents, me + 0x8, struct.unpack_from('<i', ents, 8)[0] + r.choice([0, -1, 1]))
    if r.random() < 0.4:   # a speed that reaches a bound after this frame's gravity
        g = r.choice([0x3800, -0x3800, 0x1800, -0x1800, 0])
        bound = r.choice([0, 0x3800, 0x8000, -0x3800, -0x8000])
        struct.pack_into('<i', ents, me + 0x1c, s32(bound - g + r.choice([0, 0, -1, 1])))
    if r.random() < 0.15:
        struct.pack_into('<i', ents, me + 0x18, r.choice([0xc00, -0xc00, 0xbff, -0xbff, 0]))
    if r.random() < 0.3:
        py = struct.unpack_from('<i', ents, 0xc)[0]
        struct.pack_into('<i', ents, me + 0xac, s32(py - 0x400000 + r.choice([0, 0x8000, -0x8000, 0x4000, -0x4000])))
    for s in PLATS:
        b = s * STRIDE
        struct.pack_into('<Q', ents, b + 0x60, r.choice([0, 0x1ab6d0, 0x1ac9c0, 0x123456]))
        ents[b + 0x95] = r.choice([0, 1, 2, 2, 3, 4, 5, 19, 20, r.randint(0, 255)])
    for s in BRIDGES:
        b = s * STRIDE
        ax = struct.unpack_from('<i', ents, me + 8)[0]
        center = r.choice([r.randint(1, 0x400000), 0x10000, 1])
        start = s32(ax - r.choice([r.randint(1, 0x400000), 0, -1, center, center + 1, center - 1]))
        end = s32(start + center + r.choice([r.randint(1, 0x400000), 0x10000, 1]))
        if r.random() < 0.15:
            end = s32(ax + r.choice([0, 1]))
        struct.pack_into('<iii', ents, b + 0x88 - 0x18, 0, 0, 0)
        struct.pack_into('<i', ents, b + 0x70, center)
        struct.pack_into('<i', ents, b + 0x78, r.choice([0x100000, r.randint(-0x400000, 0x400000)]))
        struct.pack_into('<ii', ents, b + 0x88, start, end)
    ast = bytearray(0xd8)
    struct.pack_into('<H', ast, 0, r.randint(0, 50))
    struct.pack_into('<H', ast, 4, r.randint(0, 0xffff))
    struct.pack_into('<i', ast, 0x10, r.choice([0, 1, 1, 2]))
    struct.pack_into('<i', ast, 0x14, r.choice([0, 1, 1, 2]))
    tables = ([7, 7, 0xc, 0xa, 8, 8, 8, 8, 7, 5, 7, 6], None, None, None)
    for i in range(12):
        struct.pack_into('<i', ast, 0x18 + 4 * i, r.choice([tables[0][i] << 16, r.randint(-0x100000, 0x100000)]))
        struct.pack_into('<i', ast, 0x48 + 4 * i, r.choice([0x1800, 0x3800, r.randint(-0x8000, 0x8000)]))
        struct.pack_into('<i', ast, 0x78 + 4 * i, r.choice([-0x40000, -0x30000, r.randint(-0x80000, 0x80000)]))
        struct.pack_into('<i', ast, 0xa8 + 4 * i, r.choice([-0x30000, -0x20000, r.randint(-0x80000, 0x80000)]))
    sbst = bytearray(r.getrandbits(8) for _ in range(6))
    ctx = [r.choice([0, 0, 0, 2, 2, 1, 3]), r.randint(-5, 5), r.choice([0, 0, 0, 1, 2, 3]), r.randint(0, 255),
           r.randint(0, 255), r.randint(0, 255), r.choice([0, 0xffffffff, r.getrandbits(32)]), r.randint(0, 9),
           r.choice([0, 0, 1, 2]), r.choice([0, 0, 3, 1, 4]), r.choice([3, 4, 5, 6, 0, 1, 2, 7, -1])]
    par = [0] * NPAR
    par[0] = r.choice([0, 0, 1, 2])
    par[1] = r.choice([0, 0, 1, 2])
    par[2] = r.choice([0, 0, 1, 2])
    par[3] = r.getrandbits(31)
    par[4] = r.choice([0, 1, 1])
    par[5] = r.choice([0, 1, 2, 3, 3])
    par[6] = r.randint(0, 31)
    par[7] = r.choice([0, 1, 2, 3, 3])
    par[8] = r.choice([0, 1, 2, 3, 3])
    par[9] = r.choice([1, 2, 3, 6, 9, 12, r.randint(1, 12)])
    par[10] = r.choice([0, 1])
    sin_t = [r.randint(-512, 512) for _ in range(512)]
    rnd = [r.choice([0x15, 0, 1, 2, r.getrandbits(31)]) for _ in range(32)]
    return mode, ents, ast, sbst, ctx, par, sin_t, rnd


def fields_of(buf, slot, fields):
    return [struct.unpack_from('<' + f, buf, slot * STRIDE + o)[0] for _, f, o in fields]


def main(exe, iterations=20000):
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'w.cpp'
        text = WRAP
        for v in (io(AF, 'e'), io(PF, 'e'), io(BF, 'e'), io(SF, 'e'), PLATFORM_CLASS, BRIDGE_CLASS):
            k = min(i for i in (text.find('%s'), text.find('%d')) if i >= 0)
            text = text[:k] + str(v) + text[k + 2:]
        src.write_text(text)
        lib = Path(tmp) / 'w.so'
        subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', f'-I{ROOT}',
                        str(src), '-o', str(lib)], check=True)
        dll = ctypes.CDLL(str(lib))
        orig = Original(exe)
        r = random.Random(0x414e494d)
        bad = {m: 0 for m in MODES}
        runs = {m: 0 for m in MODES}
        for it in range(iterations):
            mode, ents, ast, sbst, ctx, par, sin_t, rnd = scenario(r)
            runs[mode] += 1
            try:
                oe, oa, osb, olog, olay = orig.run(mode, ents, ast, sbst, ctx, par, sin_t, rnd)
            except Exception:
                print('CRASH', it, mode, hex(orig.mu.reg_read(UC_X86_REG_RIP)), ctx, par)
                raise
            ge = (ctypes.c_ubyte * len(ents)).from_buffer_copy(ents)
            ga = (ctypes.c_ubyte * len(ast)).from_buffer_copy(ast)
            gs = (ctypes.c_ubyte * len(sbst)).from_buffer_copy(sbst)
            log = (ctypes.c_longlong * 4000)()
            glay = (ctypes.c_int * 3)()
            nl = dll.step(MODES.index(mode), ge, ga, gs, (ctypes.c_int * len(ctx))(*[s32(v) for v in ctx]),
                          (ctypes.c_int * NPAR)(*par), (ctypes.c_int * 512)(*sin_t), (ctypes.c_int * 32)(*rnd), log, glay)
            glog = list(log[:nl])
            # the layer scroll the original wrote into the layer: compare with the logged calls
            olog2 = list(olog)
            diffs = []
            sb = mode.startswith('sb')
            if sb:
                a, b = fields_of(oe, SELF, SF), fields_of(bytes(ge), SELF, SF)
                if a != b:
                    diffs.append(('scorebonus', [(n, x, y) for (n, _, _), x, y in zip(SF, a, b) if x != y]))
            else:
                a, b = fields_of(oe, SELF, AF), fields_of(bytes(ge), SELF, AF)
                if a != b:
                    diffs.append(('animal', [(n, x, y) for (n, _, _), x, y in zip(AF, a, b) if x != y]))
                for s in PLATS:
                    a, b = fields_of(oe, s, PF), fields_of(bytes(ge), s, PF)
                    if a != b:
                        diffs.append(('platform', s, [(n, x, y) for (n, _, _), x, y in zip(PF, a, b) if x != y]))
                if bytes(oa) != bytes(ga):
                    diffs.append(('static', [(i, oa[i], ga[i]) for i in range(0xd8) if oa[i] != ga[i]][:8]))
                lay = [orig.layer_id if orig.layer_id is not None else 0,
                                                         s32(struct.unpack_from('<i', olay, 0xc)[0]),
                                                         s32(struct.unpack_from('<i', olay, 0x10)[0])]
                if list(glay) != lay:
                    diffs.append(('layer', lay, list(glay)))
            if sb and bytes(osb[4:6]) != bytes(gs[4:6]):
                diffs.append(('sb static', list(osb), list(gs)))
            if olog2 != glog:
                n = next((k for k, (x, y) in enumerate(zip(olog2, glog)) if x != y), min(len(olog2), len(glog)))
                diffs.append(('calls', n, olog2[max(0, n - 6):n + 10], glog[max(0, n - 6):n + 10]))
            if diffs:
                bad[mode] += 1
                if sum(bad.values()) <= 10:
                    print('MISMATCH', it, mode, diffs[:3], ctx, par[:11])
        for m in MODES:
            print(f'{m}: {runs[m] - bad[m]}/{runs[m]} identical')
        total = iterations - sum(bad.values())
        print(f'{total}/{iterations} identical')
        return 0 if total == iterations else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000))
