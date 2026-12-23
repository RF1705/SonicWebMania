#!/usr/bin/env python3
"""Differential check of cyclone.hpp against the Cyclone object (Rhinobot) of SonicOrigins.exe.

Runs Cyclone's Update 0x27c550 (with all its states, the second state slot, the ground check 0x27c5d0, the players'
touch 0x27cbf0, the off-screen reset 0x27d300 and Player's nearest-player search 0x1e2990), Draw 0x27ca40, Create
0x27c8e0, StageLoad 0x27cd20 and Serialize 0x27cc90 in the Unicorn emulator: four players in slots 0..3 (any of
them iterated), the Cyclone in slot 5; the statics, the Zone's and the scene's values. Stubs for the engine calls
(the iterator +0x18, SetEditableVar +0x30, GetEntity +0x38, ResetEntity +0x60, CheckOnScreen +0x80, CheckPosOnScreen
+0x88, DrawSprite +0x2e8, LoadSpriteAnimation +0x378, SetSpriteAnimation +0x388, ProcessAnimation +0x3c8, GetTile
+0x3e8, ObjectTileCollision +0x430, ObjectTileGrip +0x438, GetTileAngle +0x498, GetSfx +0x4c8, PlaySfx +0x4d0) and
for Player_CheckBadnikTouch 0x1dffe0, Player_CheckBadnikBreak 0x1dd0d0, the debug list 0x1c6c70 and the class list
0x1fd460; the tiles and collisions are fixed functions of their arguments (mirrored in the wrapper), the grips and
collisions with a position move the Cyclone. Every field of the Cyclone, its static and the order and arguments of
all calls are compared with the core. The executable is read locally and never committed.

    python3 diff_cyclone.py /path/to/SonicOrigins.exe [iterations]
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
CYC_PTR, ZONE_PTR, PLAYER_PTR = 0x143db7ba0, 0x143db5ce0, 0x143db5958
API, STUBS, DATA, ENTS, STACK, RET, SCENE = 0x310000000, 0x320000000, 0x330000000, 0x340000000, 0x7ff00000, 0x370000000, 0x380000000
SINFO, CSTATIC, ZSTATIC, PSTATIC = (DATA + 0x1000 * i for i in range(4))
STRIDE, NSLOT, SELF = 0x400, 6, 5
PLAYER_CLASS = 3
ENTRY = {'update': 0x27c550, 'draw': 0x27ca40, 'create': 0x27c8e0, 'load': 0x27cd20, 'serialize': 0x27cc90}
MODES = list(ENTRY)
FN = {0x18: 'active', 0x30: 'editable', 0x38: 'get', 0x60: 'reset', 0x80: 'onscreen', 0x88: 'posonscreen',
      0x2e8: 'draw', 0x378: 'frames', 0x388: 'anim', 0x3c8: 'process', 0x3e8: 'tile', 0x430: 'collide',
      0x438: 'grip', 0x498: 'angle', 0x4c8: 'sfx', 0x4d0: 'play'}
HOOKS = {0x1dffe0: 'touch', 0x1dd0d0: 'break', 0x1c6c70: 'debug', 0x1fd460: 'classlist'}
STATES = [0, 0x27d020, 0x27d0d0, 0x27d2a0, 0x27ce60, 0x27cf00]
TURNS = [0, 0x27cb70, 0x27d380, 0x27ccc0]
NPAR = 16   # 0 grip, 1 collision, 2 tile, 3 seed, 4 on screen, 5 start on screen, 6 touch, 7 player mask,
            # 8 the folder's length, 9 a Player static, 10 its class (the wrapper's)

CF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('vel_x', 'i', 0x18), ('vel_y', 'i', 0x1c), ('update_range_x', 'i', 0x20),
      ('update_range_y', 'i', 0x24), ('angle', 'i', 0x28), ('active', 'B', 0x54), ('direction', 'B', 0x56),
      ('draw_group', 'B', 0x57), ('draw_fx', 'B', 0x5b), ('visible', 'B', 0x5d), ('on_screen', 'B', 0x5e),
      ('state.callback', 'Q', 0x60), ('state.timer', 'i', 0x68), ('state.priority', 'B', 0x6f),
      ('turn.callback', 'Q', 0x70), ('turn.timer', 'i', 0x78), ('turn.priority', 'B', 0x7f),
      ('field_80', 'i', 0x80), ('timer', 'i', 0x84), ('facing', 'i', 0x88), ('moving', 'i', 0x8c),
      ('dust', 'i', 0x90), ('accel', 'i', 0x94), ('top_speed', 'i', 0x98), ('start_x', 'i', 0x9c),
      ('start_y', 'i', 0xa0), ('start_dir', 'B', 0xa4)]
SF = [('class_id', 'H', 0), ('hitbox.left', 'h', 4), ('hitbox.top', 'h', 6), ('hitbox.right', 'h', 8),
      ('hitbox.bottom', 'h', 0xa), ('frames', 'H', 0xc), ('sfx_huff', 'H', 0xe)]


def io(fields, var):
    return '\n'.join(f'    F({var}, {n}, 0x{o:x});' for n, _, o in fields)


WRAP = r'''
#include "cyclone.hpp"
#include <cstring>
#include <initializer_list>
#include <vector>
using namespace s3k_cyclone;
typedef long long i64;
#define F(s, m, off) std::memcpy(dir ? (void*)(b + (off)) : (void*)&(s).m, dir ? (const void*)&(s).m : (const void*)(b + (off)), sizeof((s).m))
static void cio(CycloneEntity& e, unsigned char* b, int dir) {
@CF@
}
static void sio(CycloneStatic& e, unsigned char* b, int dir) {
@SF@
}
static std::uint32_t mix(std::initializer_list<i64> v, int seed) {
    std::uint32_t h = (std::uint32_t)seed;
    for (i64 x : v) h = h * 31u + (std::uint32_t)x;
    return (std::uint32_t)((std::uint64_t)h * 2654435761u);
}
static int I(const unsigned char* b, int off) { int v; std::memcpy(&v, b + off, 4); return v; }
struct P { int x, y, slot; };
struct Pos { int x, y; };
struct Eng {
    unsigned char* ents; const int* par; i64* log; int nlog; int folder_len;
    void add(std::initializer_list<i64> v) { for (i64 x : v) log[nlog++] = x; }
    void set_animation(CycloneEntity&, std::uint16_t frames, int which, std::uint16_t anim, bool force, std::int32_t frame) {
        add({2, frames, which, anim, force, frame});
    }
    void process_animation(CycloneEntity&, int which) { add({3, which}); }
    int tile_grip(CycloneEntity& e, std::uint8_t layers, std::uint8_t mode, std::uint8_t plane, int x, int y, int tol) {
        add({9, layers, mode, plane, x, y, tol});
        int hit = par[0] == 1 ? 1 : par[0] == 2 ? 0 : (int)(mix({layers, mode, plane, x, y, e.x >> 16, e.y >> 16}, par[3]) >> 31);
        if (hit) e.y += 0x111 + (x >> 12);
        return hit;
    }
    int tile_collision(CycloneEntity& e, std::uint8_t layers, std::uint8_t mode, std::uint8_t plane, int x, int y, bool set_pos) {
        add({10, layers, mode, plane, x, y, set_pos});
        int hit = par[1] == 1 ? 1 : par[1] == 2 ? 0 : (int)(mix({layers, mode, plane, x, y, e.x >> 16, e.y >> 16}, par[3] + 1) >> 31);
        if (hit && set_pos) e.x += 0x222;
        return hit;
    }
    std::uint16_t get_tile(std::uint16_t layer, int tx, int ty) {
        add({11, layer, tx, ty});
        std::uint32_t m = mix({layer, tx, ty}, par[3] + 2);
        return par[2] == 1 ? 0xffff : par[2] == 2 ? (std::uint16_t)(m & 0x3ff) : (m >> 31) ? (std::uint16_t)(m | 0xfff) : (std::uint16_t)(m & 0xf3ff);
    }
    std::uint8_t tile_angle(std::uint16_t tile, int plane, int mode) {
        add({12, tile, plane, mode});
        static const std::uint8_t edges[] = {0, 0xf, 0x10, 0x7f, 0x80, 0xf0, 0xf1, 0xff};
        std::uint32_t m = mix({tile}, par[3] + 3);
        return (m >> 31) ? edges[m & 7] : (std::uint8_t)(m >> 8);
    }
    template <class Fn> void for_each_player(Fn f) {
        add({5, par[10]});
        for (int s = 0; s < 4; ++s) if (par[7] >> s & 1) { P p{I(ents + s * 0x400, 8), I(ents + s * 0x400, 0xc), s}; f(p); }
    }
    Pos player_position(std::uint16_t slot) { add({18, slot}); return {I(ents + slot * 0x400, 8), I(ents + slot * 0x400, 0xc)}; }
    CycloneEntity* self;
    int badnik_touch(P& p, CycloneEntity&, const Hitbox&) {
        add({20, p.slot}); return par[6] == 1 ? 1 : par[6] == 2 ? 0 : par[6] == 3 ? 2 : (int)(mix({p.slot}, par[3] + 4) >> 31);
    }
    void badnik_break(P& p, CycloneEntity&, int destroy) { add({21, p.slot, destroy}); }
    bool on_screen(const CycloneEntity&) { add({14}); return par[4] != 0; }
    bool pos_on_screen(int x, int y, int rx, int ry) { add({13, x, y, rx, ry}); return par[5] != 0; }
    void play_sfx(std::uint16_t sfx) { add({6, sfx}); }
    void reset(CycloneEntity&) { add({15}); }
    void draw_sprite(const CycloneEntity&, int which, bool has_pos, int x, int y) { add({16, which, has_pos, has_pos ? x : 0, has_pos ? y : 0}); }
    std::uint16_t load_zone_frames(const char* name) { int n = folder_len + 1 + (int)std::strlen(name) + 4; add({17, n}); return (std::uint16_t)(0x40 + n); }
    std::uint16_t get_sfx(const char* p) { add({22, (i64)std::strlen(p)}); return (std::uint16_t)(0x70 + std::strlen(p)); }
    void debug_add(std::uint16_t cls) { add({23, cls}); }
    void badnik_class(std::uint16_t cls, int a, int b, int c) { add({24, cls, a, b, c}); }
    void run_state(std::uint64_t) { add({99}); }
};
extern "C" int step(int mode, unsigned char* ents, unsigned char* cst, const int* ctx, const int* par, i64* log, int* editable) {
    CycloneEntity e; cio(e, ents + 0x400 * 5, 0);
    CycloneStatic s; sio(s, cst, 0);
    CycloneContext c;
    c.collision_layers = ctx[0]; c.fg_low = ctx[1]; c.fg_high = ctx[2]; c.zone_25e = ctx[3]; c.zone_190 = ctx[4];
    c.mode_3510 = ctx[5];
    Eng g{ents, par, log, 0, par[8], &e};
    switch (mode) {
        case 0: update(e, s, c, g); break;
        case 1: draw(e, g); break;
        case 2: create(e, s, c, g); break;
        case 3: stage_load(s, g); break;
        case 4: editable[0] = 1; break;
    }
    cio(e, ents + 0x400 * 5, 1);
    sio(s, cst, 1);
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
        for va, size in ((API, 0x1000), (STUBS, 0x1000), (DATA, 0x8000), (ENTS, 0x2000), (RET, 0x1000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        mu.mem_map(STACK - 0x10000, 0x20000, UC_PROT_ALL)
        mu.mem_map(SCENE, 0x4c4000, UC_PROT_ALL)
        for ptr, va in ((API_PTR, API), (SCENEINFO_PTR, SINFO), (SCENE_PTR, SCENE), (CYC_PTR, CSTATIC),
                        (ZONE_PTR, ZSTATIC)):
            mu.mem_write(ptr, struct.pack('<Q', va))
        for off in FN:
            mu.mem_write(API + off, struct.pack('<Q', STUBS + off))
            mu.mem_write(STUBS + off, b'\xc3')
        mu.mem_write(RET, b'\xf4')
        mu.hook_add(UC_HOOK_CODE, self.stub, begin=STUBS, end=STUBS + 0xfff)
        for a in HOOKS:
            mu.hook_add(UC_HOOK_CODE, self.hook, begin=BASE + a, end=BASE + a)
        self.folders = [bytes(mu.mem_read(0x140c527a0 + i * 0x6c, 0x6c)).split(b'\0')[0] for i in range(16)]

    def rd(self, a, f):
        return struct.unpack('<' + f, self.mu.mem_read(a, struct.calcsize(f)))[0]

    def wr(self, a, f, v):
        self.mu.mem_write(a, struct.pack('<' + f, v))

    def string(self, a):
        return bytes(self.mu.mem_read(a, 128)).split(b'\0')[0]

    def ret(self, value):
        mu = self.mu
        rsp = mu.reg_read(UC_X86_REG_RSP)
        mu.reg_write(UC_X86_REG_RIP, self.rd(rsp, 'Q'))
        mu.reg_write(UC_X86_REG_RSP, rsp + 8)
        if value is not None:
            mu.reg_write(UC_X86_REG_RAX, value & 0xffffffffffffffff)

    def slot_of(self, a):
        s = (a - ENTS) // STRIDE
        assert a == ENTS + s * STRIDE, hex(a)
        return s

    def hook(self, mu, address, size, _):
        name = HOOKS[address - BASE]
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        r8, r9 = mu.reg_read(UC_X86_REG_R8), mu.reg_read(UC_X86_REG_R9)
        me = ENTS + SELF * STRIDE
        value = None
        if name == 'touch':
            assert rdx == me and r8 == CSTATIC + 4
            slot = self.slot_of(rcx)
            self.log += [20, slot]
            p = self.par[6]
            value = 1 if p == 1 else 0 if p == 2 else 2 if p == 3 else mix([slot], self.par[3] + 4) >> 31
        elif name == 'break':
            assert rdx == me
            self.log += [21, self.slot_of(rcx), r8 & 0xffffffff]
            value = 0
        elif name == 'debug':
            assert rdx == BASE + 0x27c9b0 and r8 == BASE + 0x27c9e0
            self.log += [23, rcx & 0xffff]
        elif name == 'classlist':
            self.log += [24, rcx & 0xffff, rdx & 0xff, r8 & 0xff, r9 & 0xff]
        self.ret(value)

    def stub(self, mu, address, size, _):
        name = FN[address - STUBS]
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        r8, r9 = mu.reg_read(UC_X86_REG_R8), mu.reg_read(UC_X86_REG_R9)
        rsp = mu.reg_read(UC_X86_REG_RSP)
        arg = lambda i, f='i': self.rd(rsp + 0x28 + 8 * i, f)
        par, log = self.par, self.log
        value = None
        me = ENTS + SELF * STRIDE
        which = lambda a: {me + 0xa8: 0, me + 0xc8: 1}[a]
        if name == 'active':
            cls = rcx & 0xffff
            if self.rd(rdx, 'Q') == 0:
                log += [5, cls]
                self.it = 0
            lst = [ENTS + s * STRIDE for s in range(4) if par[7] >> s & 1] if cls == PLAYER_CLASS and self.has_player else []
            if self.it < len(lst):
                self.wr(rdx, 'Q', lst[self.it])
                self.it += 1
                value = 1
            else:
                value = 0
        elif name == 'editable':
            self.editable = (rcx & 0xff, self.string(rdx), r8 & 0xffff, r9 & 0xffffffff)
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
        elif name == 'posonscreen':
            assert rcx == me + 0x9c and rdx == me + 0x20
            log += [13, self.rd(rcx, 'i'), self.rd(rcx + 4, 'i'), self.rd(rdx, 'i'), self.rd(rdx + 4, 'i')]
            value = 1 if par[5] else 0
        elif name == 'draw':
            assert r8 & 0xff == 0
            log += [16, which(rcx), 1 if rdx else 0, self.rd(rdx, 'i') if rdx else 0, self.rd(rdx + 4, 'i') if rdx else 0]
        elif name == 'frames':
            s = self.string(rcx)
            assert rdx & 0xff == 2 and s.endswith(b'/Cyclone.bin'), s
            log += [17, len(s)]
            value = 0x40 + len(s)
        elif name == 'sfx':
            log += [22, len(self.string(rcx))]
            value = 0x70 + len(self.string(rcx))
        elif name == 'play':
            assert rdx & 0xffffffff == 0 and r8 & 0xff == 0xff
            log += [6, rcx & 0xffff]
        elif name == 'anim':
            log += [2, rcx & 0xffff, which(r8), rdx & 0xffff, 1 if r9 & 0xff else 0, arg(0)]
        elif name == 'process':
            log += [3, which(rcx)]
        elif name in ('grip', 'collide'):
            assert rcx == me
            layers, mode, plane, x, y, last = rdx & 0xff, r8 & 0xff, r9 & 0xff, arg(0), arg(1), arg(2)
            ex, ey = self.rd(me + 8, 'i'), self.rd(me + 0xc, 'i')
            if name == 'grip':
                log += [9, layers, mode, plane, x, y, last]
                hit = 1 if par[0] == 1 else 0 if par[0] == 2 else mix([layers, mode, plane, x, y, ex >> 16, ey >> 16], par[3]) >> 31
                if hit:
                    self.wr(me + 0xc, 'i', s32(ey + 0x111 + (x >> 12)))
            else:
                sp = 1 if last & 0xff else 0
                log += [10, layers, mode, plane, x, y, sp]
                hit = 1 if par[1] == 1 else 0 if par[1] == 2 else mix([layers, mode, plane, x, y, ex >> 16, ey >> 16], par[3] + 1) >> 31
                if hit and sp:
                    self.wr(me + 8, 'i', s32(ex + 0x222))
            value = hit
        elif name == 'tile':
            layer, tx, ty = rcx & 0xffff, s32(rdx), s32(r8)
            log += [11, layer, tx, ty]
            m = mix([layer, tx, ty], par[3] + 2)
            value = 0xffff if par[2] == 1 else (m & 0x3ff) if par[2] == 2 else ((m | 0xfff) & 0xffff) if m >> 31 else (m & 0xf3ff)
        elif name == 'angle':
            tile = rcx & 0xffff
            log += [12, tile, rdx & 0xff, r8 & 0xff]
            m = mix([tile], par[3] + 3)
            value = [0, 0xf, 0x10, 0x7f, 0x80, 0xf0, 0xf1, 0xff][m & 7] if m >> 31 else (m >> 8) & 0xff
        self.ret(value)

    def run(self, mode, ents, cst, ctx, par):
        mu = self.mu
        self.par, self.log, self.it, self.editable = par, [], 0, None
        ents = bytearray(ents)
        me = SELF * STRIDE
        for off in (0x60, 0x70):
            v = struct.unpack_from('<Q', ents, me + off)[0]
            if v:
                struct.pack_into('<Q', ents, me + off, v + BASE)
        mu.mem_write(ENTS, bytes(ents))
        mu.mem_write(CSTATIC, bytes(cst))
        layers, low, high, z25e, z190, m3510, folder = ctx
        self.has_player = par[9] != 0
        self.wr(PLAYER_PTR, 'Q', PSTATIC if self.has_player else 0)
        self.wr(PSTATIC, 'H', PLAYER_CLASS)
        self.wr(ZSTATIC + 0x240, 'B', layers)
        self.wr(ZSTATIC + 0x242, 'H', low)
        self.wr(ZSTATIC + 0x244, 'H', high)
        self.wr(ZSTATIC + 0x25e, 'B', z25e)
        self.wr(ZSTATIC + 0x190, 'i', z190)
        self.wr(ZSTATIC + 0x894, 'H', folder)
        self.wr(SCENE + 0x4c3510, 'i', m3510)
        self.wr(SINFO, 'Q', ENTS + me)
        sp = STACK - 0x100
        self.wr(sp, 'Q', RET)
        mu.reg_write(UC_X86_REG_RSP, sp)
        mu.reg_write(UC_X86_REG_RCX, ENTS + me)
        mu.emu_start(BASE + ENTRY[mode], RET, count=2000000)
        out = bytearray(mu.mem_read(ENTS, NSLOT * STRIDE))
        for off in (0x60, 0x70):
            v = struct.unpack_from('<Q', out, me + off)[0]
            if v:
                struct.pack_into('<Q', out, me + off, v - BASE if v >= BASE else v)
        return out, bytearray(mu.mem_read(CSTATIC, 0x10)), self.log, self.editable


def scenario(r):
    mode = r.choice(MODES + ['update'] * 20 + ['draw'] * 2)
    ents = bytearray(r.getrandbits(8) for _ in range(NSLOT * STRIDE))
    me = SELF * STRIDE
    put = lambda f, o, v: struct.pack_into('<' + f, ents, me + o, v)
    put('Q', 0x60, r.choice(STATES + [0x27d0d0] * 4))
    put('Q', 0x70, r.choice(TURNS))
    put('i', 0x68, r.choice([0, 0, 2]))
    put('i', 0x78, r.choice([0, 0, 2]))
    ents[me + 0x6f] = r.choice([0, 0, 0, 1, 0xff])
    ents[me + 0x7f] = r.choice([0, 0, 0, 1, 0xff])
    facing, moving = r.choice([0, 1]), r.choice([0, 1])
    put('i', 0x88, r.choice([facing, facing, r.randint(-1, 3)]))
    put('i', 0x8c, r.choice([moving, moving, r.randint(-1, 3)]))
    put('i', 0x90, r.choice([0, 0, 1, 2]))
    put('i', 0x84, r.choice([0, 1, 2, 0x20, -1]))
    sgn = 1 if moving else -1
    put('i', 0x94, r.choice([0x1000, -0x1000, r.randint(-0x4000, 0x4000)]))
    top = r.choice([0x30000, -0x30000])
    put('i', 0x98, top)
    acc = struct.unpack_from('<i', ents, me + 0x94)[0]
    put('i', 0x18, r.choice([0, -acc, top - acc, top - acc - 1, top - acc + 1, 0x28000 - acc, -0x28000 - acc,
                             0x28000 - acc - 1, -0x28000 - acc + 1, 0x40000 * sgn, r.randint(-0x50000, 0x50000)]))
    ents[me + 0x56] = r.choice([0, 1, r.getrandbits(8)])
    ents[me + 0xa4] = r.choice([0, 1, r.getrandbits(8)])
    ents[me + 0x5e] = r.choice([0, 1, 2])
    x = r.randint(-0x10000000, 0x10000000)
    y = r.randint(-0x10000000, 0x10000000)
    put('i', 0x8, x)
    put('i', 0xc, y)
    for s in range(4):
        b = s * STRIDE
        struct.pack_into('<i', ents, b + 8, s32(x + r.choice([0, 1, -1, 0x600000, 0x600001, -0x600000, -0x600001,
                                                                 r.randint(-0x800000, 0x800000), 0x7fffffff, 0x7ffffffe])))
        struct.pack_into('<i', ents, b + 0xc, s32(y + r.choice([0, 0x200000, 0x200001, -0x200000, -0x200001,
                                                                   r.randint(-0x400000, 0x400000)])))
    if r.random() < 0.2:   # two players as far from it, on either side
        a, d = r.sample(range(4), 2)
        off = r.randint(1, 0x600000)
        struct.pack_into('<ii', ents, a * STRIDE + 8, s32(x + off), y)
        struct.pack_into('<ii', ents, d * STRIDE + 8, s32(x - off), y)
    cst = bytearray(r.getrandbits(8) for _ in range(0x10))
    ctx = [r.getrandbits(8), r.randint(0, 7), r.randint(0, 7), r.getrandbits(8),
           r.choice([x, x + 1, x - 1, r.getrandbits(31)]), r.choice([0, 0, 4, 3]), r.randint(0, 15)]
    par = [0] * NPAR
    par[0] = r.choice([0, 0, 1, 2])
    par[1] = r.choice([0, 0, 1, 2])
    par[2] = r.choice([0, 0, 1, 2])
    par[3] = r.getrandbits(31)
    par[4] = r.choice([0, 1, 1])
    par[5] = r.choice([0, 1])
    par[6] = r.choice([0, 1, 2, 3])
    par[7] = r.choice([0, 1, 3, 0xf, r.getrandbits(4)])
    par[9] = r.choice([0, 1, 1, 1])
    if r.random() < 0.05:   # one player, as far as the search's start
        a = r.randint(1, 3)
        par[7] = 1 << a
        struct.pack_into('<ii', ents, a * STRIDE + 8, s32(x + r.choice([0x7ffffffe, 0x7fffffff])), y)
    return mode, ents, cst, ctx, par


def fields_of(buf, base, fields):
    return [struct.unpack_from('<' + f, buf, base + o)[0] for _, f, o in fields]


def main(exe, iterations=20000):
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'w.cpp'
        text = WRAP.replace('@CF@', io(CF, 'e')).replace('@SF@', io(SF, 'e'))
        src.write_text(text)
        lib = Path(tmp) / 'w.so'
        subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', f'-I{ROOT}',
                        str(src), '-o', str(lib)], check=True)
        dll = ctypes.CDLL(str(lib))
        orig = Original(exe)
        r = random.Random(0x43594331)
        bad = {m: 0 for m in MODES}
        runs = {m: 0 for m in MODES}
        for it in range(iterations):
            mode, ents, cst, ctx, par = scenario(r)
            runs[mode] += 1
            par[8] = len(orig.folders[ctx[6]])
            try:
                oe, ocs, olog, oed = orig.run(mode, ents, cst, ctx, par)
            except Exception:
                print('CRASH', it, mode, hex(orig.mu.reg_read(UC_X86_REG_RIP)), ctx, par)
                raise
            gents = bytearray(ents)
            ge = (ctypes.c_ubyte * len(gents)).from_buffer(gents)
            gc = (ctypes.c_ubyte * 0x10).from_buffer_copy(cst)
            log = (ctypes.c_longlong * 4000)()
            ed = (ctypes.c_int * 1)()
            gpar = list(par)
            gpar[10] = PLAYER_CLASS if par[9] else 0
            if not par[9]:
                gpar[7] = 0
            nl = dll.step(MODES.index(mode), ge, gc, (ctypes.c_int * 7)(*ctx), (ctypes.c_int * NPAR)(*gpar), log, ed)
            glog = list(log[:nl])
            diffs = []
            a, b = fields_of(oe, SELF * STRIDE, CF), fields_of(bytes(gents), SELF * STRIDE, CF)
            if a != b:
                diffs.append(('cyclone', [(n, x, y) for (n, _, _), x, y in zip(CF, a, b) if x != y]))
            if mode in ('load',) and bytes(ocs) != bytes(gc):
                diffs.append(('static', list(ocs), list(gc)))
            if mode == 'serialize' and oed != (0, b'direction', struct.unpack_from('<H', cst, 0)[0], 0x56):
                diffs.append(('serialize', oed))
            if olog != glog:
                n = next((k for k, (x, y) in enumerate(zip(olog, glog)) if x != y), min(len(olog), len(glog)))
                diffs.append(('calls', n, olog[max(0, n - 6):n + 10], glog[max(0, n - 6):n + 10]))
            if diffs:
                bad[mode] += 1
                if sum(bad.values()) <= 10:
                    print('MISMATCH', it, mode, diffs[:3], ctx, par[:10])
        for m in MODES:
            print(f'{m}: {runs[m] - bad[m]}/{runs[m]} identical')
        total = iterations - sum(bad.values())
        print(f'{total}/{iterations} identical')
        return 0 if total == iterations else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000))
