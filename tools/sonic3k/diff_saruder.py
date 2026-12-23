#!/usr/bin/env python3
"""Differential check of saruder.hpp against the Saruder object (Monkey Dude) of SonicOrigins.exe.

Runs Saruder's Update 0x108c90 (with State_Init 0x285e10, State_Wait 0x285fa0, State_ClimbHands 0x2860a0,
State_ClimbBody 0x286010, State_Coconut 0x285d00, the states' end 0x2854d0, the segments' states 0x285bc0 and
0x285c60 and their swing 0x285870), Draw 0x2851f0, Create 0x284fe0 (with and without data), the Debris' state
0x2850f0, StageLoad 0x2859c0 and the static's initialiser 0x284f20 in the Unicorn emulator: four players in slots 0..3
(any of them iterated, any the nearest), the monkey in slot 5, the coconut CreateEntity makes in slot 4, the Debris in
slot 6, the linked entity GetEntity gives in slot 7; the statics and the Zone's values. Stubs for the engine calls (the
iterator +0x18, GetEntity +0x38, GetEntitySlot +0x40, ResetEntity +0x60, CreateEntity +0x70, CheckOnScreen +0x80,
CheckPosOnScreen +0x88, Sin256 +0x158, Cos256 +0x160, Rand +0x180, DrawSprite +0x2e8, LoadSpriteAnimation +0x378,
SetSpriteAnimation +0x388, ProcessAnimation +0x3c8, GetSfx +0x4c8, PlaySfx +0x4d0) and for Player_CheckBadnikTouch
0x1dffe0, Player_CheckBadnikBreak 0x1dd0d0 (that may clear the monkey as a destroy does), Player_CheckCollisionTouch
0x1dff50, Player_ProjectileHurt 0x1de0f0, the nearest player 0x1e2990, the debug list 0x1c6c70 and the class list
0x1fd460. Every field of the monkey, the coconut and the Debris, the static and the order and arguments of all calls
are compared with the core. The executable is read locally and never committed.

    python3 diff_saruder.py /path/to/SonicOrigins.exe [iterations]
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
API_PTR, SCENEINFO_PTR = 0x142e70150, 0x142e70188
SAR_PTR, DEB_PTR, ZONE_PTR, PLAYER_PTR = 0x143db7e60, 0x143db5470, 0x143db5ce0, 0x143db5958
FOLDERS = 0x140c6db80
API, STUBS, DATA, ENTS, STACK, RET = 0x310000000, 0x320000000, 0x330000000, 0x340000000, 0x7ff00000, 0x370000000
SINFO, SSTATIC, ZSTATIC, PSTATIC, DSTATIC = (DATA + 0x1000 * i for i in range(5))
STRIDE, NSLOT, SELF, COCO, DEB, LINK = 0x400, 8, 5, 4, 6, 7
PLAYER_CLASS, SAR_CLASS = 3, 0x21
ENTRY = {'update': 0x108c90, 'draw': 0x2851f0, 'create': 0x284fe0, 'follow': 0x2850f0, 'load': 0x2859c0,
         'staticinit': 0x284f20}
MODES = list(ENTRY)
FN = {0x18: 'active', 0x38: 'get', 0x40: 'slot', 0x60: 'reset', 0x70: 'create', 0x80: 'onscreen', 0x88: 'posonscreen',
      0x158: 'sin', 0x160: 'cos', 0x180: 'rand', 0x2e8: 'draw', 0x378: 'frames', 0x388: 'anim', 0x3c8: 'process',
      0x4c8: 'sfx', 0x4d0: 'play'}
HOOKS = {0x1dffe0: 'touch', 0x1dd0d0: 'break', 0x1dff50: 'ptouch', 0x1de0f0: 'phurt', 0x1e2990: 'nearest',
         0x1c6c70: 'debug', 0x1fd460: 'classlist'}
STATES = [0, 0x285e10, 0x285fa0, 0x2860a0, 0x286010, 0x285d00]
ARMS = [0, 0x285bc0, 0x285c60]
NPAR = 16   # 0 seed, 1 on screen, 2 touch, 3 player touch, 4 player mask, 5 a Player static, 6 the folder's length,
            # 7 create's data, 8 the wrapper's player class, 9 the nearest, 10 rand's base, 11 the start on screen,
            # 12 the break

TF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('vel_x', 'i', 0x18), ('vel_y', 'i', 0x1c), ('update_range_x', 'i', 0x20),
      ('update_range_y', 'i', 0x24), ('link', 'i', 0x38), ('class_id', 'H', 0x3e), ('active', 'B', 0x54),
      ('direction', 'B', 0x56), ('draw_group', 'B', 0x57), ('draw_fx', 'B', 0x5b), ('visible', 'B', 0x5d),
      ('on_screen', 'B', 0x5e), ('state.callback', 'Q', 0x60), ('state.timer', 'i', 0x68),
      ('state.priority', 'B', 0x6f), ('timer', 'i', 0x70), ('done', 'i', 0x74), ('target', 'i', 0x78)]
for _i in range(4):
    TF += [(f'arm_state[{_i}].callback', 'Q', 0x80 + 16 * _i), (f'arm_state[{_i}].timer', 'i', 0x88 + 16 * _i),
           (f'arm_state[{_i}].priority', 'B', 0x8f + 16 * _i), (f'angle[{_i}]', 'i', 0xc0 + 4 * _i),
           (f'arm_dir[{_i}]', 'i', 0xd0 + 4 * _i), (f'delay[{_i}]', 'i', 0xe0 + 4 * _i)]
TF += [('arm', 'B', 0xf0), ('start_x', 'i', 0xf4), ('start_y', 'i', 0xf8), ('start_dir', 'B', 0xfc),
       ('hands_y', 'i', 0x100), ('moves', 'i', 0x104), ('nummoves', 'i', 0x108), ('throw_state', 'i', 0x10c),
       ('speed', 'i', 0x110), ('body_frame', 'i', 0x120), ('field_158', 'i', 0x158)]
DF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('link', 'i', 0x38), ('permanent', 'i', 0x44), ('direction', 'B', 0x56),
      ('draw_group', 'B', 0x57), ('state.callback', 'Q', 0x60), ('state.timer', 'i', 0x68),
      ('state.priority', 'B', 0x6f)]
SF = [('class_id', 'H', 0), ('hitbox.left', 'h', 4), ('hitbox.top', 'h', 6), ('hitbox.right', 'h', 8),
      ('hitbox.bottom', 'h', 0xa), ('hitbox_coconut.left', 'h', 0xc), ('hitbox_coconut.top', 'h', 0xe),
      ('hitbox_coconut.right', 'h', 0x10), ('hitbox_coconut.bottom', 'h', 0x12), ('frames', 'H', 0x78),
      ('sfx_drop', 'H', 0x7a)]
CALLBACKS = [0x80 + 16 * i for i in range(4)] + [0x60]


def io(fields, var):
    return '\n'.join(f'    F({var}, {n}, 0x{o:x});' for n, _, o in fields)


WRAP = r'''
#include "saruder.hpp"
#include <cstring>
#include <initializer_list>
using namespace s3k_saruder;
typedef long long i64;
#define F(s, m, off) std::memcpy(dir ? (void*)(b + (off)) : (void*)&(s).m, dir ? (const void*)&(s).m : (const void*)(b + (off)), sizeof((s).m))
static void tio(SaruderEntity& e, unsigned char* b, int dir) {
@TF@
}
static void dio(SaruderDebris& e, unsigned char* b, int dir) {
@DF@
}
static void sio(SaruderStatic& e, unsigned char* b, int dir) {
@SF@
}
static std::uint32_t mix(std::initializer_list<i64> v, int seed) {
    std::uint32_t h = (std::uint32_t)seed;
    for (i64 x : v) h = h * 31u + (std::uint32_t)x;
    return (std::uint32_t)((std::uint64_t)h * 2654435761u);
}
struct P { int slot; };
struct Pos { std::int32_t x, y; };
static unsigned char* slotp(unsigned char* ents, int s) { return ents + 0x400 * s; }
struct Eng {
    unsigned char* ents; const int* par; i64* log; int nlog;
    SaruderEntity* self;
    SaruderEntity coco; bool made = false;
    SaruderDebris deb; bool dmade = false;
    int nrand = 0;
    void add(std::initializer_list<i64> v) { for (i64 x : v) log[nlog++] = x; }
    int pick(int p, int slot, int seed) { return p == 1 ? 1 : p == 2 ? 0 : p == 3 ? 2 : (int)(mix({slot}, par[0] + seed) >> 31); }
    void set_animation(SaruderEntity&, Animator a, std::uint16_t frames, std::uint16_t anim, bool force, std::int32_t frame) {
        add({2, frames, anim, force, frame, a});
    }
    void set_debris_animation(SaruderDebris&, std::uint16_t frames, std::uint16_t anim) { add({2, frames, anim, 1, 0, 0x70}); }
    void set_static_animation(Animator a, std::uint16_t frames, std::uint16_t anim) { add({2, frames, anim, 1, 0, 0x1000 + a}); }
    void process_animation(SaruderEntity&) { add({3}); }
    template <class Fn> void for_each_player(Fn f) {
        add({5, par[8]});
        for (int s = 0; s < 4; ++s) if (par[4] >> s & 1) { P p{s}; f(p); }
    }
    int badnik_touch(P& p, SaruderEntity&, const Hitbox&) { add({20, p.slot}); return pick(par[2], p.slot, 4); }
    int badnik_break(P& p, SaruderEntity& e, int destroy) {
        add({21, p.slot, destroy});
        int b = par[12] == 0 ? 0 : par[12] == 3 ? pick(0, p.slot, 6) : 1;
        if (par[12] == 2) { std::memset(slotp(ents, 5), 0, 0x160); tio(e, slotp(ents, 5), 0); }
        return b;
    }
    int player_touch(P& p, SaruderEntity&, const Hitbox&) { add({25, p.slot}); return pick(par[3], p.slot, 5); }
    void projectile_hurt(P& p, SaruderEntity&) { add({26, p.slot}); }
    void reset_slot(int slot) { add({8, slot, 15, 7}); }
    void reset(SaruderEntity&) { add({15, 5}); }
    Pos nearest_player(const SaruderEntity&) {
        add({30});
        Pos p; std::memcpy(&p.x, slotp(ents, par[9]) + 8, 4); std::memcpy(&p.y, slotp(ents, par[9]) + 12, 4);
        return p;
    }
    int rand(int a, int b) { add({31, a, b}); return (par[10] + 13 * nrand++) % 0x61; }
    int sin256(int a) { add({32, a}); return (int)(((unsigned)a * 37u) & 0x1ff) - 0x100; }
    int cos256(int a) { add({33, a}); return (int)(((unsigned)a * 53u) & 0x1ff) - 0x100; }
    int on_screen(const SaruderEntity&) { add({14}); return par[1]; }
    int pos_on_screen(const SaruderEntity&) { add({34}); return par[11]; }
    SaruderEntity& create_coconut(std::uint16_t cls, int x, int y) {
        add({7, cls, 1, x, y});
        tio(coco, slotp(ents, 4), 0);
        made = true;
        return coco;
    }
    SaruderDebris& create_debris(std::uint16_t cls, int x, int y) {
        add({7, cls, 3, x, y});
        dio(deb, slotp(ents, 6), 0);
        dmade = true;
        return deb;
    }
    int slot_of(const SaruderEntity&) { add({35, 5}); return 5; }
    int slot_of_debris(const SaruderDebris&) { add({35, 6}); return 6; }
    void play_sfx(std::uint16_t sfx) { add({6, sfx}); }
    void draw(Animator a, bool has, int x, int y) { add({16, a < 0x100 ? 0x1000 + a : a, has, has ? x : 0, has ? y : 0}); }
    std::uint16_t load_zone_frames(const char* name) { int n = par[6] + 1 + (int)std::strlen(name) + 4; add({17, n}); return (std::uint16_t)(0x40 + n); }
    std::uint16_t get_sfx(const char* p) { add({22, (i64)std::strlen(p)}); return (std::uint16_t)(0x70 + std::strlen(p)); }
    void debug_add(std::uint16_t cls) { add({23, cls}); }
    void badnik_class(std::uint16_t cls, int a, int b, int c) { add({24, cls, a, b, c}); }
    void run_state(SaruderEntity&, std::uint64_t) { add({99}); }
};
extern "C" int step(int mode, unsigned char* ents, unsigned char* cst, const int* ctx, const int* par, i64* log) {
    SaruderEntity e; tio(e, slotp(ents, 5), 0);
    SaruderStatic s; sio(s, cst, 0);
    SaruderContext c; c.zone_25e = (std::uint8_t)ctx[0]; c.zone_25f = (std::uint8_t)ctx[2]; c.debris_class = (std::uint16_t)ctx[3];
    Eng g{ents, par, log, 0, &e, {}, false, {}, false, 0};
    switch (mode) {
        case 0: update(e, s, c, g); break;
        case 1: draw(e, g); break;
        case 2: create(e, par[7] != 0, s, c, g); break;
        case 3: {
            SaruderDebris d; dio(d, slotp(ents, 6), 0);
            SaruderEntity parent; tio(parent, slotp(ents, 7), 0);
            g.add({8, *(std::uint16_t*)(slotp(ents, 6) + 0x38)});
            debris_follow(d, parent);
            dio(d, slotp(ents, 6), 1);
            return g.nlog;
        }
        case 4: stage_load(s, g); break;
        case 5: static_init(s); break;
    }
    if (mode != 5) tio(e, slotp(ents, 5), 1);
    if (g.made) tio(g.coco, slotp(ents, 4), 1);
    if (g.dmade) dio(g.deb, slotp(ents, 6), 1);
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


def unbase(buf):
    for slot in range(NSLOT):
        for off in CALLBACKS:
            v = struct.unpack_from('<Q', buf, slot * STRIDE + off)[0]
            if BASE <= v < BASE + 0x10000000:
                struct.pack_into('<Q', buf, slot * STRIDE + off, v - BASE)


ANIMATORS = {0x118: 0x118, 0x138: 0x138}


class Original:
    def __init__(self, exe):
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_64)
        load(mu, exe)
        for va, size in ((API, 0x1000), (STUBS, 0x1000), (DATA, 0x8000), (ENTS, 0x2000), (RET, 0x1000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        mu.mem_map(STACK - 0x10000, 0x20000, UC_PROT_ALL)
        for ptr, va in ((API_PTR, API), (SCENEINFO_PTR, SINFO), (SAR_PTR, SSTATIC), (ZONE_PTR, ZSTATIC),
                        (DEB_PTR, DSTATIC)):
            mu.mem_write(ptr, struct.pack('<Q', va))
        for off in FN:
            mu.mem_write(API + off, struct.pack('<Q', STUBS + off))
            mu.mem_write(STUBS + off, b'\xc3')
        mu.mem_write(RET, b'\xf4')
        mu.hook_add(UC_HOOK_CODE, self.stub, begin=STUBS, end=STUBS + 0xfff)
        for a in HOOKS:
            mu.hook_add(UC_HOOK_CODE, self.hook, begin=BASE + a, end=BASE + a)
        self.folders = [bytes(mu.mem_read(FOLDERS + i * 0x6c, 0x6c)).split(b'\0')[0] for i in range(16)]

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

    def slot_of(self, a, limit=4):
        s = (a - ENTS) // STRIDE
        assert a == ENTS + s * STRIDE and s < limit, hex(a)
        return s

    def pick(self, p, slot, seed):
        return 1 if p == 1 else 0 if p == 2 else 2 if p == 3 else mix([slot], self.par[0] + seed) >> 31

    def hook(self, mu, address, size, _):
        name = HOOKS[address - BASE]
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        r8, r9 = mu.reg_read(UC_X86_REG_R8), mu.reg_read(UC_X86_REG_R9)
        me = ENTS + SELF * STRIDE
        value = None
        if name == 'touch':
            assert rdx == me and r8 == SSTATIC + 4
            slot = self.slot_of(rcx)
            self.log += [20, slot]
            value = self.pick(self.par[2], slot, 4)
        elif name == 'break':
            assert rdx == me
            slot = self.slot_of(rcx)
            self.log += [21, slot, r8 & 0xffffffff]
            b = self.par[12]
            value = 0 if b == 0 else self.pick(0, slot, 6) if b == 3 else 1
            if b == 2:
                mu.mem_write(me, bytes(0x160))
        elif name == 'ptouch':
            assert rdx == me and r8 == SSTATIC + 0xc
            slot = self.slot_of(rcx)
            self.log += [25, slot]
            value = self.pick(self.par[3], slot, 5)
        elif name == 'phurt':
            assert rdx == me
            self.log += [26, self.slot_of(rcx)]
            value = 0
        elif name == 'nearest':
            self.log.append(30)
            value = ENTS + self.par[9] * STRIDE
        elif name == 'debug':
            assert rdx == BASE + 0x285140 and r8 == BASE + 0x285190
            self.log += [23, rcx & 0xffff]
        elif name == 'classlist':
            self.log += [24, rcx & 0xffff, rdx & 0xff, r8 & 0xff, r9 & 0xff]
        self.ret(value)

    def animator(self, a):
        me = ENTS + SELF * STRIDE
        if me <= a < me + STRIDE:
            assert a - me in (0x118, 0x138), hex(a - me)
            return a - me
        if a == ENTS + DEB * STRIDE + 0x70:
            return 0x70
        assert SSTATIC <= a < SSTATIC + 0x80 and a - SSTATIC in (0x18, 0x38, 0x58), hex(a)
        return 0x1000 + a - SSTATIC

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
            lst = [ENTS + s * STRIDE for s in range(4) if par[4] >> s & 1] if cls == PLAYER_CLASS and self.has_player else []
            if self.it < len(lst):
                self.wr(rdx, 'Q', lst[self.it])
                self.it += 1
                value = 1
            else:
                value = 0
        elif name == 'get':
            log += [8, s32(rcx)]
            value = ENTS + LINK * STRIDE
        elif name == 'slot':
            log += [35, self.slot_of(rcx, NSLOT)]
            value = self.slot_of(rcx, NSLOT)
        elif name == 'reset':
            assert rdx & 0xffff == 0 and r8 == 0
            log += [15, self.slot_of(rcx, NSLOT)]
        elif name == 'create':
            log += [7, rcx & 0xffff, rdx, s32(r8), s32(r9)]
            assert rdx in (1, 3)
            value = ENTS + (COCO if rdx == 1 else DEB) * STRIDE
        elif name == 'onscreen':
            assert rcx == me and rdx == 0
            log.append(14)
            value = par[1]
        elif name == 'posonscreen':
            assert rcx == me + 0xf4 and rdx == me + 0x20
            log.append(34)
            value = par[11]
        elif name == 'sin':
            log += [32, s32(rcx)]
            value = ((s32(rcx) * 37) & 0x1ff) - 0x100
        elif name == 'cos':
            log += [33, s32(rcx)]
            value = ((s32(rcx) * 53) & 0x1ff) - 0x100
        elif name == 'rand':
            log += [31, s32(rcx), s32(rdx)]
            value = (par[10] + 13 * self.nrand) % 0x61
            self.nrand += 1
        elif name == 'draw':
            assert r8 & 0xff == 0
            a = self.animator(rcx)
            if rdx:
                log += [16, a, 1, self.rd(rdx, 'i'), self.rd(rdx + 4, 'i')]
            else:
                log += [16, a, 0, 0, 0]
        elif name == 'frames':
            s = self.string(rcx)
            assert rdx & 0xff == 2 and s.endswith(b'/Saruder.bin'), s
            log += [17, len(s)]
            value = 0x40 + len(s)
        elif name == 'sfx':
            assert self.string(rcx) == b'Stage/Drop.wav'
            log += [22, len(self.string(rcx))]
            value = 0x70 + len(self.string(rcx))
        elif name == 'play':
            assert rdx & 0xffffffff == 0 and r8 & 0xff == 0xff
            log += [6, rcx & 0xffff]
        elif name == 'anim':
            log += [2, rcx & 0xffff, rdx & 0xffff, 1 if r9 & 0xff else 0, arg(0), self.animator(r8)]
        elif name == 'process':
            assert rcx == me + 0x118
            log.append(3)
        self.ret(value)

    def run(self, mode, ents, cst, ctx, par):
        mu = self.mu
        self.par, self.log, self.it, self.nrand = par, [], 0, 0
        ents = bytearray(ents)
        me = SELF * STRIDE
        for off in CALLBACKS:
            v = struct.unpack_from('<Q', ents, me + off)[0]
            if v:
                struct.pack_into('<Q', ents, me + off, v + BASE)
        mu.mem_write(ENTS, bytes(ents))
        mu.mem_write(SSTATIC, bytes(cst))
        self.has_player = par[5] != 0
        self.wr(PLAYER_PTR, 'Q', PSTATIC if self.has_player else 0)
        self.wr(PSTATIC, 'H', PLAYER_CLASS)
        self.wr(DSTATIC, 'H', ctx[3])
        self.wr(ZSTATIC + 0x25e, 'B', ctx[0])
        self.wr(ZSTATIC + 0x25f, 'B', ctx[2])
        self.wr(ZSTATIC + 0x894, 'H', ctx[1])
        self.wr(SINFO, 'Q', ENTS + me)
        sp = STACK - 0x100
        self.wr(sp, 'Q', RET)
        mu.reg_write(UC_X86_REG_RSP, sp)
        rcx = {'staticinit': SSTATIC, 'follow': ENTS + DEB * STRIDE}.get(mode, ENTS + me)
        mu.reg_write(UC_X86_REG_RCX, rcx)
        mu.reg_write(UC_X86_REG_RDX, par[7])
        mu.emu_start(BASE + ENTRY[mode], RET, count=2000000)
        out = bytearray(mu.mem_read(ENTS, NSLOT * STRIDE))
        unbase(out)
        return out, bytearray(mu.mem_read(SSTATIC, 0x80)), self.log


def scenario(r):
    mode = r.choice(MODES + ['update'] * 24 + ['draw', 'create', 'follow'])
    ents = bytearray(r.getrandbits(8) for _ in range(NSLOT * STRIDE))
    me = SELF * STRIDE
    put = lambda f, o, v, base=me: struct.pack_into('<' + f, ents, base + o, s32(v) if f == 'i' else v)
    state = r.choice(STATES + [0x285fa0, 0x2860a0, 0x286010] * 2)
    put('Q', 0x60, state)
    put('i', 0x68, r.choice([0, 0, 2]))
    ents[me + 0x6f] = r.choice([0, 0, 0, 1, 0xff])
    put('H', 0x3e, r.choice([SAR_CLASS] * 6 + [0, r.getrandbits(16)]))
    put('i', 0x70, r.choice([0, 1, 1, 2, 8, -1, r.randint(-100, 100), 0x7fffffff, -0x80000000]))
    done = r.choice([0, 0xf, 0xf, 0xe, 0x7, r.getrandbits(4), r.getrandbits(32)])
    put('i', 0x74, done)
    put('i', 0x78, r.choice([0x20, 0x60, 0x80, 0xb0, r.randint(-0x100, 0x200), r.getrandbits(32)]))
    for i in range(4):
        put('Q', 0x80 + 16 * i, r.choice(ARMS + [0x285bc0, 0x285c60] * 2))
        put('i', 0x88 + 16 * i, r.choice([0, 0, 3]))
        ents[me + 0x8f + 16 * i] = r.choice([0, 0, 0, 1, 0xff])
        put('i', 0xc0 + 4 * i, r.choice([0, 0x20, 0x7f, 0x80, 0x81, 0xa4, 0xa5, 0xb0, r.randint(-0x100, 0x200),
                                         r.getrandbits(32)]))
        put('i', 0xd0 + 4 * i, r.choice([0, 1, 1, 2, r.getrandbits(32)]))
        put('i', 0xe0 + 4 * i, r.choice([0, 0, 0, 1, 2, 8, r.getrandbits(32)]))
    put('i', 0x10c, r.choice([0, 0, 1, 2, 3, 3, 4, 5, r.getrandbits(32)]))
    put('i', 0x110, r.choice([4, 5, r.randint(-10, 10)]))
    put('i', 0x104, r.choice([0, 1, 2, 3, r.randint(-5, 5)]))
    put('i', 0x108, r.choice([0, 0, 3, r.randint(-5, 5)]))
    put('i', 0x120, r.choice([0, 0, 1, r.getrandbits(32)]))
    ents[me + 0x56] = r.choice([0, 1, 0, 1, 2, r.getrandbits(8)])
    ents[me + 0x5e] = r.choice([0, 1, 1, 2])
    put('i', 0x38, r.choice([0, 0, 6, r.getrandbits(16)]))
    x, y = r.getrandbits(31) - (1 << 30), r.getrandbits(31) - (1 << 30)
    if r.random() < 0.8:
        x, y = r.randint(0, 0x10000000), r.randint(0, 0x10000000)
    put('i', 0x8, x)
    put('i', 0xc, y)
    for s in range(4):
        if r.random() < 0.8:
            put('i', 0x8, x + r.choice([-1, 1, 0, 0x800000, -0x800000, 0x800001]) * r.choice([1, 1, r.randint(0, 0x80)]),
                s * STRIDE)
            put('i', 0xc, y + r.choice([-0x200000, -0x1fffff, 0, 0x800000, 0x800001, r.randint(-0x300000, 0x900000)]),
                s * STRIDE)
    put('i', 0x1c, r.choice([0x10000, -0x10000, r.randint(-0x80000, 0x80000), 0x7fffffff]))
    cst = bytearray(r.getrandbits(8) for _ in range(0x80))
    struct.pack_into('<H', cst, 0, SAR_CLASS)
    ctx = [r.getrandbits(8), r.randint(0, 15), r.getrandbits(8), r.getrandbits(16)]
    par = [0] * NPAR
    par[0] = r.getrandbits(31)
    par[1] = r.choice([0, 1, 1, 1, 2])
    par[2] = r.choice([0, 0, 1, 2, 3])
    par[3] = r.choice([0, 1, 2, 3])
    par[4] = r.choice([0, 1, 3, 0xf, r.getrandbits(4)])
    par[5] = r.choice([0, 1, 1, 1])
    par[7] = r.choice([0, 1])
    par[9] = r.randint(0, 3)
    par[10] = r.getrandbits(16)
    par[11] = r.choice([0, 1])
    par[12] = r.choice([0, 1, 2, 3])
    return mode, ents, cst, ctx, par


def fields_of(buf, base, fields):
    return [struct.unpack_from('<' + f, buf, base + o)[0] for _, f, o in fields]


def main(exe, iterations=20000):
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'w.cpp'
        src.write_text(WRAP.replace('@TF@', io(TF, 'e')).replace('@DF@', io(DF, 'e')).replace('@SF@', io(SF, 'e')))
        lib = Path(tmp) / 'w.so'
        subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', f'-I{ROOT}',
                        str(src), '-o', str(lib)], check=True)
        dll = ctypes.CDLL(str(lib))
        orig = Original(exe)
        r = random.Random(0x53415231)
        bad = {m: 0 for m in MODES}
        runs = {m: 0 for m in MODES}
        for it in range(iterations):
            mode, ents, cst, ctx, par = scenario(r)
            runs[mode] += 1
            par[6] = len(orig.folders[ctx[1]])
            try:
                oe, ocs, olog = orig.run(mode, ents, cst, ctx, par)
            except Exception:
                print('CRASH', it, mode, hex(orig.mu.reg_read(UC_X86_REG_RIP)), ctx, par)
                raise
            gents = bytearray(ents)
            ge = (ctypes.c_ubyte * len(gents)).from_buffer(gents)
            gc = (ctypes.c_ubyte * 0x80).from_buffer_copy(cst)
            log = (ctypes.c_longlong * 8000)()
            gpar = list(par)
            gpar[8] = PLAYER_CLASS if par[5] else 0
            if not par[5]:
                gpar[4] = 0
            nl = dll.step(MODES.index(mode), ge, gc, (ctypes.c_int * 4)(*ctx), (ctypes.c_int * NPAR)(*gpar), log)
            glog = list(log[:nl])
            unbase(gents)
            diffs = []
            for name, slot, fl in (('monkey', SELF, TF), ('coconut', COCO, TF), ('debris', DEB, DF)):
                a, b = fields_of(oe, slot * STRIDE, fl), fields_of(bytes(gents), slot * STRIDE, fl)
                if a != b:
                    diffs.append((name, [(n, x, y) for (n, _, _), x, y in zip(fl, a, b) if x != y]))
            if fields_of(ocs, 0, SF) != fields_of(bytes(gc), 0, SF):
                diffs.append(('static', fields_of(ocs, 0, SF), fields_of(bytes(gc), 0, SF)))
            if olog != glog:
                n = next((k for k, (x, y) in enumerate(zip(olog, glog)) if x != y), min(len(olog), len(glog)))
                diffs.append(('calls', n, olog[max(0, n - 6):n + 10], glog[max(0, n - 6):n + 10]))
            if diffs:
                bad[mode] += 1
                if sum(bad.values()) <= 10:
                    print('MISMATCH', it, mode, diffs[:3], ctx, par[:13])
        for m in MODES:
            print(f'{m}: {runs[m] - bad[m]}/{runs[m]} identical')
        total = iterations - sum(bad.values())
        print(f'{total}/{iterations} identical')
        return 0 if total == iterations else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000))
