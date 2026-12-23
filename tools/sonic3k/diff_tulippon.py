#!/usr/bin/env python3
"""Differential check of tulippon.hpp against the Tulippon object (Bloominator) of SonicOrigins.exe.

Runs Tulippon's Update 0x108c90 (with State_Init 0x289000, State_Idle 0x288f50, State_Shoot 0x288dc0, State_Ball
0x2892d0 and the players' touch 0x288ba0), Draw 0x2201c0, Create 0x2889a0 (with and without data) and StageLoad
0x288c40 and the static's initialiser 0x12ad30 in the Unicorn emulator: four players in slots 0..3 (any of them iterated), the Tulippon in slot 5, the
ball CreateEntity makes in slot 4; the statics and the Zone's values. Stubs for the engine calls (the iterator +0x18,
ResetEntity +0x60, CreateEntity +0x70, CheckOnScreen +0x80, DrawSprite +0x2e8, LoadSpriteAnimation +0x378,
SetSpriteAnimation +0x388, ProcessAnimation +0x3c8, GetSfx +0x4c8, PlaySfx +0x4d0) and for Player_CheckBadnikTouch
0x1dffe0, Player_CheckBadnikBreak 0x1dd0d0, Player_CheckCollisionTouch 0x1dff50, Player_ProjectileHurt 0x1de0f0
(checked on its own by diff_player_projectile.py), the debug list 0x1c6c70 and the class list 0x1fd460. Every field
of the Tulippon and of the ball, the static and the order and arguments of all calls are compared with the core. The
executable is read locally and never committed.

    python3 diff_tulippon.py /path/to/SonicOrigins.exe [iterations]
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
TUL_PTR, ZONE_PTR, PLAYER_PTR = 0x143db7fc0, 0x143db5ce0, 0x143db5958
FOLDERS = 0x140c7b590
API, STUBS, DATA, ENTS, STACK, RET = 0x310000000, 0x320000000, 0x330000000, 0x340000000, 0x7ff00000, 0x370000000
SINFO, TSTATIC, ZSTATIC, PSTATIC = (DATA + 0x1000 * i for i in range(4))
STRIDE, NSLOT, SELF, BALL = 0x400, 6, 5, 4
PLAYER_CLASS = 3
ENTRY = {'update': 0x108c90, 'draw': 0x2201c0, 'create': 0x2889a0, 'load': 0x288c40, 'staticinit': 0x12ad30}
MODES = list(ENTRY)
FN = {0x18: 'active', 0x60: 'reset', 0x70: 'create', 0x80: 'onscreen', 0x2e8: 'draw', 0x378: 'frames',
      0x388: 'anim', 0x3c8: 'process', 0x4c8: 'sfx', 0x4d0: 'play'}
HOOKS = {0x1dffe0: 'touch', 0x1dd0d0: 'break', 0x1dff50: 'ptouch', 0x1de0f0: 'phurt', 0x1c6c70: 'debug',
         0x1fd460: 'classlist'}
STATES = [0, 0x289000, 0x288f50, 0x288dc0, 0x2892d0]
NPAR = 12   # 0 seed, 1 on screen, 2 touch, 3 player touch, 4 player mask, 5 a Player static, 6 the folder's length,
            # 7 create's data, 8 the wrapper's player class

TF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('vel_x', 'i', 0x18), ('vel_y', 'i', 0x1c), ('update_range_x', 'i', 0x20),
      ('update_range_y', 'i', 0x24), ('interaction', 'i', 0x4c), ('active', 'B', 0x54), ('draw_group', 'B', 0x57),
      ('draw_fx', 'B', 0x5b), ('visible', 'B', 0x5d), ('on_screen', 'B', 0x5e), ('state.callback', 'Q', 0x60),
      ('state.timer', 'i', 0x68), ('state.priority', 'B', 0x6f), ('timer', 'i', 0x70)]
SF = [('class_id', 'H', 0), ('hitbox.left', 'h', 4), ('hitbox.top', 'h', 6), ('hitbox.right', 'h', 8),
      ('hitbox.bottom', 'h', 0xa), ('hitbox_ball.left', 'h', 0xc), ('hitbox_ball.top', 'h', 0xe),
      ('hitbox_ball.right', 'h', 0x10), ('hitbox_ball.bottom', 'h', 0x12), ('frames', 'H', 0x14),
      ('sfx_shot', 'H', 0x16)]


def io(fields, var):
    return '\n'.join(f'    F({var}, {n}, 0x{o:x});' for n, _, o in fields)


WRAP = r'''
#include "tulippon.hpp"
#include <cstring>
#include <initializer_list>
using namespace s3k_tulippon;
typedef long long i64;
#define F(s, m, off) std::memcpy(dir ? (void*)(b + (off)) : (void*)&(s).m, dir ? (const void*)&(s).m : (const void*)(b + (off)), sizeof((s).m))
static void tio(TulipponEntity& e, unsigned char* b, int dir) {
@TF@
}
static void sio(TulipponStatic& e, unsigned char* b, int dir) {
@SF@
}
static std::uint32_t mix(std::initializer_list<i64> v, int seed) {
    std::uint32_t h = (std::uint32_t)seed;
    for (i64 x : v) h = h * 31u + (std::uint32_t)x;
    return (std::uint32_t)((std::uint64_t)h * 2654435761u);
}
struct P { int slot; };
struct Eng {
    unsigned char* ents; const int* par; i64* log; int nlog;
    TulipponEntity ball; bool made = false;
    void add(std::initializer_list<i64> v) { for (i64 x : v) log[nlog++] = x; }
    int pick(int p, int slot, int seed) { return p == 1 ? 1 : p == 2 ? 0 : p == 3 ? 2 : (int)(mix({slot}, par[0] + seed) >> 31); }
    void set_animation(TulipponEntity&, std::uint16_t frames, std::uint16_t anim, bool force, std::int32_t frame) {
        add({2, frames, anim, force, frame});
    }
    void process_animation(TulipponEntity&) { add({3}); }
    template <class Fn> void for_each_player(Fn f) {
        add({5, par[8]});
        for (int s = 0; s < 4; ++s) if (par[4] >> s & 1) { P p{s}; f(p); }
    }
    int badnik_touch(P& p, TulipponEntity&, const Hitbox&) { add({20, p.slot}); return pick(par[2], p.slot, 4); }
    void badnik_break(P& p, TulipponEntity&, int destroy) { add({21, p.slot, destroy}); }
    int player_touch(P& p, TulipponEntity&, const Hitbox&) { add({25, p.slot}); return pick(par[3], p.slot, 5); }
    void projectile_hurt(P& p, TulipponEntity&) { add({26, p.slot}); }
    int on_screen(const TulipponEntity&) { add({14}); return par[1]; }
    TulipponEntity& create_ball(std::uint16_t cls, int x, int y) {
        add({7, cls, x, y});
        tio(ball, ents + 0x400 * 4, 0);
        made = true;
        return ball;
    }
    void play_sfx(std::uint16_t sfx) { add({6, sfx}); }
    void reset(TulipponEntity&) { add({15}); }
    void draw_sprite(const TulipponEntity&) { add({16}); }
    std::uint16_t load_zone_frames(const char* name) { int n = par[6] + 1 + (int)std::strlen(name) + 4; add({17, n}); return (std::uint16_t)(0x40 + n); }
    std::uint16_t get_sfx(const char* p) { add({22, (i64)std::strlen(p)}); return (std::uint16_t)(0x70 + std::strlen(p)); }
    void debug_add(std::uint16_t cls) { add({23, cls}); }
    void badnik_class(std::uint16_t cls, int a, int b, int c) { add({24, cls, a, b, c}); }
    void run_state(std::uint64_t) { add({99}); }
};
extern "C" int step(int mode, unsigned char* ents, unsigned char* cst, const int* ctx, const int* par, i64* log) {
    TulipponEntity e; tio(e, ents + 0x400 * 5, 0);
    TulipponStatic s; sio(s, cst, 0);
    TulipponContext c; c.zone_25e = (std::uint8_t)ctx[0];
    Eng g{ents, par, log, 0, {}, false};
    switch (mode) {
        case 0: update(e, s, c, g); break;
        case 1: draw(e, g); break;
        case 2: create(e, par[7] != 0, s, c, g); break;
        case 3: stage_load(s, g); break;
        case 4: static_init(s); break;
    }
    tio(e, ents + 0x400 * 5, 1);
    if (g.made) tio(g.ball, ents + 0x400 * 4, 1);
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
        for ptr, va in ((API_PTR, API), (SCENEINFO_PTR, SINFO), (TUL_PTR, TSTATIC), (ZONE_PTR, ZSTATIC)):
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

    def slot_of(self, a):
        s = (a - ENTS) // STRIDE
        assert a == ENTS + s * STRIDE and s < 4, hex(a)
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
            assert rdx == me and r8 == TSTATIC + 4
            slot = self.slot_of(rcx)
            self.log += [20, slot]
            value = self.pick(self.par[2], slot, 4)
        elif name == 'break':
            assert rdx == me
            self.log += [21, self.slot_of(rcx), r8 & 0xffffffff]
            value = 0
        elif name == 'ptouch':
            assert rdx == me and r8 == TSTATIC + 0xc
            slot = self.slot_of(rcx)
            self.log += [25, slot]
            value = self.pick(self.par[3], slot, 5)
        elif name == 'phurt':
            assert rdx == me
            self.log += [26, self.slot_of(rcx)]
            value = 0
        elif name == 'debug':
            assert rdx == BASE + 0x288a60 and r8 == BASE + 0x288a90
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
        elif name == 'reset':
            assert rcx == me and rdx & 0xffff == 0 and r8 == 0
            log.append(15)
        elif name == 'create':
            assert rdx == 1
            log += [7, rcx & 0xffff, s32(r8), s32(r9)]
            value = ENTS + BALL * STRIDE
        elif name == 'onscreen':
            assert rcx == me and rdx == 0
            log.append(14)
            value = par[1]
        elif name == 'draw':
            assert rcx == me + 0x78 and rdx == 0 and r8 & 0xff == 0
            log.append(16)
        elif name == 'frames':
            s = self.string(rcx)
            assert rdx & 0xff == 2 and s.endswith(b'/Tulippon.bin'), s
            log += [17, len(s)]
            value = 0x40 + len(s)
        elif name == 'sfx':
            assert self.string(rcx) == b'Stage/Shot.wav'
            log += [22, len(self.string(rcx))]
            value = 0x70 + len(self.string(rcx))
        elif name == 'play':
            assert rdx & 0xffffffff == 0 and r8 & 0xff == 0xff
            log += [6, rcx & 0xffff]
        elif name == 'anim':
            assert r8 == me + 0x78
            log += [2, rcx & 0xffff, rdx & 0xffff, 1 if r9 & 0xff else 0, arg(0)]
        elif name == 'process':
            assert rcx == me + 0x78
            log.append(3)
        self.ret(value)

    def run(self, mode, ents, cst, ctx, par):
        mu = self.mu
        self.par, self.log, self.it = par, [], 0
        ents = bytearray(ents)
        me = SELF * STRIDE
        v = struct.unpack_from('<Q', ents, me + 0x60)[0]
        if v:
            struct.pack_into('<Q', ents, me + 0x60, v + BASE)
        mu.mem_write(ENTS, bytes(ents))
        mu.mem_write(TSTATIC, bytes(cst))
        self.has_player = par[5] != 0
        self.wr(PLAYER_PTR, 'Q', PSTATIC if self.has_player else 0)
        self.wr(PSTATIC, 'H', PLAYER_CLASS)
        self.wr(ZSTATIC + 0x25e, 'B', ctx[0])
        self.wr(ZSTATIC + 0x894, 'H', ctx[1])
        self.wr(SINFO, 'Q', ENTS + me)
        sp = STACK - 0x100
        self.wr(sp, 'Q', RET)
        mu.reg_write(UC_X86_REG_RSP, sp)
        mu.reg_write(UC_X86_REG_RCX, TSTATIC if mode == 'staticinit' else ENTS + me)
        mu.reg_write(UC_X86_REG_RDX, par[7])
        mu.emu_start(BASE + ENTRY[mode], RET, count=2000000)
        out = bytearray(mu.mem_read(ENTS, NSLOT * STRIDE))
        v = struct.unpack_from('<Q', out, me + 0x60)[0]
        if v:
            struct.pack_into('<Q', out, me + 0x60, v - BASE if v >= BASE else v)
        return out, bytearray(mu.mem_read(TSTATIC, 0x18)), self.log


def scenario(r):
    mode = r.choice(MODES + ['update'] * 16 + ['create'] * 2)
    ents = bytearray(r.getrandbits(8) for _ in range(NSLOT * STRIDE))
    me = SELF * STRIDE
    put = lambda f, o, v: struct.pack_into('<' + f, ents, me + o, v)
    put('Q', 0x60, r.choice(STATES + [0x288f50, 0x288dc0, 0x288dc0, 0x2892d0]))
    put('i', 0x68, r.choice([0, 0, 2]))
    ents[me + 0x6f] = r.choice([0, 0, 0, 1, 0xff])
    put('i', 0x70, r.choice([0, 0xd, 0xe, 0xf, 0x1c, 0x1d, 0x2b, 0x2c, 0x30, 0x31, 0x32, 0x3b, 0x3c, 0x3d, -1, -0x3c,
                             r.randint(-100, 100), r.getrandbits(31), 0x7fffffff]))
    ents[me + 0x5e] = r.choice([0, 1, 2])
    put('i', 0x18, r.choice([0x10000, -0x10000, r.getrandbits(31)]))
    put('i', 0x1c, r.choice([-0x50000, r.randint(-0x80000, 0x80000), 0x7fffffff]))
    cst = bytearray(r.getrandbits(8) for _ in range(0x18))
    ctx = [r.getrandbits(8), r.randint(0, 15)]
    par = [0] * NPAR
    par[0] = r.getrandbits(31)
    par[1] = r.choice([0, 1, 1, 1, 2])
    par[2] = r.choice([0, 1, 2, 3])
    par[3] = r.choice([0, 1, 2, 3])
    par[4] = r.choice([0, 1, 3, 0xf, r.getrandbits(4)])
    par[5] = r.choice([0, 1, 1, 1])
    par[7] = r.choice([0, 1])
    return mode, ents, cst, ctx, par


def fields_of(buf, base, fields):
    return [struct.unpack_from('<' + f, buf, base + o)[0] for _, f, o in fields]


def main(exe, iterations=20000):
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'w.cpp'
        src.write_text(WRAP.replace('@TF@', io(TF, 'e')).replace('@SF@', io(SF, 'e')))
        lib = Path(tmp) / 'w.so'
        subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', f'-I{ROOT}',
                        str(src), '-o', str(lib)], check=True)
        dll = ctypes.CDLL(str(lib))
        orig = Original(exe)
        r = random.Random(0x54554c31)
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
            gc = (ctypes.c_ubyte * 0x18).from_buffer_copy(cst)
            log = (ctypes.c_longlong * 4000)()
            gpar = list(par)
            gpar[8] = PLAYER_CLASS if par[5] else 0
            if not par[5]:
                gpar[4] = 0
            nl = dll.step(MODES.index(mode), ge, gc, (ctypes.c_int * 2)(*ctx), (ctypes.c_int * NPAR)(*gpar), log)
            glog = list(log[:nl])
            diffs = []
            for name, slot in (('tulippon', SELF), ('ball', BALL)):
                a, b = fields_of(oe, slot * STRIDE, TF), fields_of(bytes(gents), slot * STRIDE, TF)
                if a != b:
                    diffs.append((name, [(n, x, y) for (n, _, _), x, y in zip(TF, a, b) if x != y]))
            if fields_of(ocs, 0, SF) != fields_of(bytes(gc), 0, SF):
                diffs.append(('static', fields_of(ocs, 0, SF), fields_of(bytes(gc), 0, SF)))
            if olog != glog:
                n = next((k for k, (x, y) in enumerate(zip(olog, glog)) if x != y), min(len(olog), len(glog)))
                diffs.append(('calls', n, olog[max(0, n - 6):n + 10], glog[max(0, n - 6):n + 10]))
            if diffs:
                bad[mode] += 1
                if sum(bad.values()) <= 10:
                    print('MISMATCH', it, mode, diffs[:3], ctx, par[:8])
        for m in MODES:
            print(f'{m}: {runs[m] - bad[m]}/{runs[m]} identical')
        total = iterations - sum(bad.values())
        print(f'{total}/{iterations} identical')
        return 0 if total == iterations else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000))
