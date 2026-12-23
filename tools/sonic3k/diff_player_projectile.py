#!/usr/bin/env python3
"""Differential check of player_projectile.hpp against Player_ProjectileHurt 0x1de0f0 of SonicOrigins.exe.

Runs the routine in the Unicorn emulator on a player (slot 0), a shot (slot 1) and the player's Shield entity (the
slot the player count plus the player id names, or none), with stubs for GetEntity +0x38, Sin256 +0x158, Cos256
+0x160 and ATan2 +0x198 (fixed functions of their arguments) and Player_Hurt 0x1e3360 hooked; random characters,
animations, shields, states, timers, positions and the scene's gravity. The return value, every field of the player
and the shot and the order and arguments of all calls are compared with the core. The executable is read locally
and never committed.

    python3 diff_player_projectile.py /path/to/SonicOrigins.exe [iterations]
"""
import ctypes
import random
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64, UC_PROT_ALL, Uc
from unicorn.x86_const import UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_RIP, UC_X86_REG_RSP

from diff_item_box import load

ROOT = Path(__file__).resolve().parent
BASE = 0x140000000
API_PTR, SCENE_PTR, PLAYER_PTR = 0x142e70150, 0x144000210, 0x143db5958
API, STUBS, DATA, ENTS, STACK, RET, SCENE = 0x310000000, 0x320000000, 0x330000000, 0x340000000, 0x7ff00000, 0x370000000, 0x380000000
PSTATIC = DATA
STRIDE = 0x400
ENTRY = 0x1de0f0
FN = {0x38: 'get', 0x158: 'sin', 0x160: 'cos', 0x198: 'atan2'}
HOOKS = {0x1e3360: 'hurt'}
STATES = [0x1eaa20, 0x1e7ac0, 0x1e7f80, 0x1e9000, 0]

PF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('vel_x', 'i', 0x18), ('shield', 'B', 0xe8), ('state', 'Q', 0xf0),
      ('animation', 'H', 0x144), ('player_id', 'H', 0x196), ('character', 'i', 0x1a8),
      ('invincible_timer', 'i', 0x1c4), ('blink_timer', 'i', 0x1cc)]
BF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('vel_x', 'i', 0x18), ('vel_y', 'i', 0x1c), ('interaction', 'i', 0x4c)]


def io(fields, var):
    return '\n'.join(f'    F({var}, {n}, 0x{o:x});' for n, _, o in fields)


WRAP = r'''
#include "player_projectile.hpp"
#include <cstring>
#include <initializer_list>
using namespace s3k_player_projectile;
typedef long long i64;
#define F(s, m, off) std::memcpy(dir ? (void*)(b + (off)) : (void*)&(s).m, dir ? (const void*)&(s).m : (const void*)(b + (off)), sizeof((s).m))
static void pio(ProjPlayer& e, unsigned char* b, int dir) {
@PF@
}
static void bio(Projectile& e, unsigned char* b, int dir) {
@BF@
}
static std::uint32_t mix(std::initializer_list<i64> v, int seed) {
    std::uint32_t h = (std::uint32_t)seed;
    for (i64 x : v) h = h * 31u + (std::uint32_t)x;
    return (std::uint32_t)((std::uint64_t)h * 2654435761u);
}
struct Eng {
    unsigned char* ents; const int* par; i64* log; int nlog;
    std::uint64_t st;
    void add(std::initializer_list<i64> v) { for (i64 x : v) log[nlog++] = x; }
    const std::uint64_t* entity_state(std::uint16_t slot) {
        add({1, slot});
        if (!par[1]) return nullptr;
        std::memcpy(&st, ents + 2 * 0x400 + 0x68, 8);
        return &st;
    }
    int atan2(int x, int y) { add({2, x, y}); return (int)(mix({x, y}, par[0]) & 0xff); }
    int cos256(int a) { add({3, a}); return (int)(mix({a}, par[0] + 1) % 513) - 256; }
    int sin256(int a) { add({4, a}); return (int)(mix({a}, par[0] + 2) % 513) - 256; }
    void hurt(ProjPlayer& p) { add({5, p.vel_x}); }
};
extern "C" int step(unsigned char* ents, const int* ctx, const int* par, i64* log, int* ret) {
    ProjPlayer p; pio(p, ents, 0);
    Projectile b; bio(b, ents + 0x400, 0);
    ProjContext c; c.player_count = (std::uint16_t)ctx[0]; c.gravity = (std::uint8_t)ctx[1];
    Eng g{ents, par, log, 0, 0};
    ret[0] = projectile_hurt(p, b, c, g) ? 1 : 0;
    pio(p, ents, 1);
    bio(b, ents + 0x400, 1);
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
        for va, size in ((API, 0x1000), (STUBS, 0x1000), (DATA, 0x2000), (ENTS, 0x1000), (RET, 0x1000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        mu.mem_map(STACK - 0x10000, 0x20000, UC_PROT_ALL)
        mu.mem_map(SCENE, 0x4c4000, UC_PROT_ALL)
        for ptr, va in ((API_PTR, API), (SCENE_PTR, SCENE), (PLAYER_PTR, PSTATIC)):
            mu.mem_write(ptr, struct.pack('<Q', va))
        for off in FN:
            mu.mem_write(API + off, struct.pack('<Q', STUBS + off))
            mu.mem_write(STUBS + off, b'\xc3')
        mu.mem_write(RET, b'\xf4')
        mu.hook_add(UC_HOOK_CODE, self.stub, begin=STUBS, end=STUBS + 0xfff)
        for a in HOOKS:
            mu.hook_add(UC_HOOK_CODE, self.hook, begin=BASE + a, end=BASE + a)

    def rd(self, a, f):
        return struct.unpack('<' + f, self.mu.mem_read(a, struct.calcsize(f)))[0]

    def wr(self, a, f, v):
        self.mu.mem_write(a, struct.pack('<' + f, v))

    def ret(self, value):
        mu = self.mu
        rsp = mu.reg_read(UC_X86_REG_RSP)
        mu.reg_write(UC_X86_REG_RIP, self.rd(rsp, 'Q'))
        mu.reg_write(UC_X86_REG_RSP, rsp + 8)
        if value is not None:
            mu.reg_write(UC_X86_REG_RAX, value & 0xffffffffffffffff)

    def hook(self, mu, address, size, _):
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        assert rcx == ENTS and rdx & 0xffffffff == 0
        self.log += [5, self.rd(ENTS + 0x18, 'i')]
        self.ret(0)

    def stub(self, mu, address, size, _):
        name = FN[address - STUBS]
        rcx, rdx = s32(mu.reg_read(UC_X86_REG_RCX)), s32(mu.reg_read(UC_X86_REG_RDX))
        par, log = self.par, self.log
        if name == 'get':
            log += [1, rcx & 0xffff]
            value = ENTS + 2 * STRIDE if par[1] else 0
        elif name == 'atan2':
            log += [2, rcx, rdx]
            value = mix([rcx, rdx], par[0]) & 0xff
        elif name == 'cos':
            log += [3, rcx]
            value = mix([rcx], par[0] + 1) % 513 - 256
        else:
            log += [4, rcx]
            value = mix([rcx], par[0] + 2) % 513 - 256
        self.ret(value)

    def run(self, ents, ctx, par):
        mu = self.mu
        self.par, self.log = par, []
        mu.mem_write(ENTS, bytes(ents))
        self.wr(PSTATIC + 0x1174, 'H', ctx[0])
        self.wr(SCENE + 0x4c34ac, 'B', ctx[1])
        sp = STACK - 0x100
        self.wr(sp, 'Q', RET)
        mu.reg_write(UC_X86_REG_RSP, sp)
        mu.reg_write(UC_X86_REG_RCX, ENTS)
        mu.reg_write(UC_X86_REG_RDX, ENTS + STRIDE)
        mu.emu_start(BASE + ENTRY, RET, count=100000)
        return bytearray(mu.mem_read(ENTS, 3 * STRIDE)), mu.reg_read(UC_X86_REG_RAX) & 0xffffffff, self.log


def scenario(r):
    ents = bytearray(r.getrandbits(8) for _ in range(3 * STRIDE))
    put = lambda o, f, v: struct.pack_into('<' + f, ents, o, v)
    put(0x1a8, 'i', r.choice([0, 1, 2, 2, 4, 4, 8, r.randint(-2, 20)]))
    put(0x144, 'H', r.choice([0x46, 0x47, 0x48, 0x49, 0x4a, 0x4b, 0x4c, 0x4d, 0x4e, 0x4f, 0x10047, 0, r.getrandbits(16)]) & 0xffff)
    ents[0xe8] = r.choice([0, 1, 2, 3, 4, 5, r.getrandbits(8)])
    put(0xf0, 'Q', r.choice(STATES))
    put(0x1c4, 'i', r.choice([0, 0, 0, 5, -1]))
    put(0x1cc, 'i', r.choice([0, 0, 0, 5, -1]))
    put(0x196, 'H', r.choice([0, 1, 2, 3, 0xffff]))
    x, y = r.randint(-0x10000000, 0x10000000), r.randint(-0x10000000, 0x10000000)
    put(0x8, 'i', x)
    put(0xc, 'i', y)
    put(STRIDE + 8, 'i', s32(x + r.choice([0, 1, -1, r.randint(-0x400000, 0x400000), 0x7fffffff])))
    put(STRIDE + 0xc, 'i', s32(y + r.choice([0, 1, -1, r.randint(-0x400000, 0x400000), -0x7fffffff])))
    put(2 * STRIDE + 0x68, 'Q', r.choice([0x1f3ac0, 0x1f3ac0 + BASE, 0, r.getrandbits(64)]))
    ctx = [r.choice([1, 2, 4, 0xffff, r.getrandbits(16)]), r.choice([0, 0, 1, 2, 3, r.getrandbits(8)])]
    par = [r.getrandbits(31), r.choice([0, 1, 1])]
    return ents, ctx, par


def fields_of(buf, base, fields):
    return [struct.unpack_from('<' + f, buf, base + o)[0] for _, f, o in fields]


def main(exe, iterations=20000):
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'w.cpp'
        src.write_text(WRAP.replace('@PF@', io(PF, 'e')).replace('@BF@', io(BF, 'e')))
        lib = Path(tmp) / 'w.so'
        subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', f'-I{ROOT}',
                        str(src), '-o', str(lib)], check=True)
        dll = ctypes.CDLL(str(lib))
        orig = Original(exe)
        r = random.Random(0x50524f4a)
        bad = 0
        for it in range(iterations):
            ents, ctx, par = scenario(r)
            # the original compares the Shield's state as an address: the core gets it as an RVA
            gents = bytearray(ents)
            st = struct.unpack_from('<Q', gents, 2 * STRIDE + 0x68)[0]
            if st >= BASE:
                struct.pack_into('<Q', gents, 2 * STRIDE + 0x68, st - BASE)
            elif st == 0x1f3ac0:
                struct.pack_into('<Q', gents, 2 * STRIDE + 0x68, 1)
            st0 = struct.unpack_from('<Q', ents, 0xf0)[0]
            if st0:
                struct.pack_into('<Q', ents, 0xf0, st0 + BASE)
            oe, oret, olog = orig.run(ents, ctx, par)
            if st0:
                struct.pack_into('<Q', oe, 0xf0, st0)
            ge = (ctypes.c_ubyte * len(gents)).from_buffer(gents)
            log = (ctypes.c_longlong * 64)()
            ret = (ctypes.c_int * 1)()
            nl = dll.step(ge, (ctypes.c_int * 2)(*ctx), (ctypes.c_int * 2)(*par), log, ret)
            glog = list(log[:nl])
            diffs = []
            for name, base, fl in (('player', 0, PF), ('shot', STRIDE, BF)):
                a, b = fields_of(oe, base, fl), fields_of(bytes(gents), base, fl)
                if a != b:
                    diffs.append((name, [(n, x, y) for (n, _, _), x, y in zip(fl, a, b) if x != y]))
            if oret != ret[0]:
                diffs.append(('return', oret, ret[0]))
            if olog != glog:
                diffs.append(('calls', olog, glog))
            if diffs:
                bad += 1
                if bad <= 10:
                    print('MISMATCH', it, diffs, ctx, par)
        print(f'{iterations - bad}/{iterations} identical')
        return 0 if bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000))
