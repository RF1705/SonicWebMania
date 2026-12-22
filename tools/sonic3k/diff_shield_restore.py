#!/usr/bin/env python3
"""Differential check of shield_restore (player_shield.hpp) against 0x1e3040 of SonicOrigins.exe.

The routine makes the player's shield entity again: with a sidekick (+0x20c == 1) player 0's, its slot the
player's (GetEntitySlot +0x40) plus Player static +0x1174 (GetEntity +0x38), reset (ResetEntity +0x60) to a Shield
with the player as data unless super or invincible, the old animation kept (SetSpriteAnimation +0x388) when the
type stays; without a shield a Shield there is destroyed unless it is an insta-shield. It runs in the Unicorn
emulator with stubs for the engine calls (ResetEntity also writes a new type and animator, as Create would) on
random players, shield entities and statics; every field and the order and arguments of all calls are compared.
The executable is read locally and never committed.

    python3 diff_shield_restore.py /path/to/SonicOrigins.exe [iterations]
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
API_PTR, PLAYER_PTR, SHIELD_PTR = 0x142e70150, 0x143db5958, 0x143db5a70
ENTRY = 0x1401e3040
API, STUBS, DATA, ENTS, STACK, RET = 0x310000000, 0x320000000, 0x330000000, 0x340000000, 0x7ff00000, 0x370000000
PSTATIC, SSTATIC = DATA, DATA + 0x2000
ESIZE = 0x400
FN = {0x38: 'get', 0x40: 'slot', 0x60: 'reset', 0x388: 'anim'}
NENT = 8   # slots 0..7: 0 the leader, the test player in one of 1..3, shield entities in the rest

WRAP = r'''
#include "player_shield.hpp"
#include <cstring>
using namespace s3k_player;
struct P { std::int8_t shield; std::int32_t invincibility, super_state, sidekick; int slot; };
struct Eng {
    P* ps; RestoreShield* es; long long* log; int n = 0; int reset_type, reset_frame, reset_anim;
    void add(long long a, long long b, long long c, long long d, long long f) {
        long long* x = log + 5 * n++; x[0] = a; x[1] = b; x[2] = c; x[3] = d; x[4] = f;
    }
    P* leader() { add(1, 0, 0, 0, 0); return &ps[0]; }
    std::uint16_t slot_of(P& p) { add(2, p.slot, 0, 0, 0); return (std::uint16_t)p.slot; }
    RestoreShield& entity_at(std::uint16_t slot) { add(1, slot, 0, 0, 0); return es[slot]; }
    void reset_shield(RestoreShield& s, std::uint16_t cls, P* data) {
        add(3, &s - es, cls, data ? data->slot : -1, 0);
        s.class_id = cls; s.state = 0; s.type = reset_type; s.frame_id = reset_frame; s.animation = (std::uint16_t)reset_anim;
    }
    void set_shield_animation(RestoreShield& s, std::uint16_t f, std::uint16_t a, bool force, std::int32_t frame) {
        add(4, &s - es, f, a, (long long)force * 0x100000000ll + (unsigned)frame);
        s.animation = a; s.frame_id = frame;
    }
};
extern "C" int step(long long* v, int pi, int count, int cls, int frames, int rt, int rf, int ra, long long* log) {
    P ps[8]; RestoreShield es[8];
    for (int i = 0; i < 8; ++i) {
        long long* x = v + 10 * i;
        ps[i] = { (std::int8_t)x[0], (std::int32_t)x[1], (std::int32_t)x[2], (std::int32_t)x[3], i };
        es[i].class_id = (std::uint16_t)x[4]; es[i].state = (unsigned long long)x[5]; es[i].type = (std::int32_t)x[6];
        es[i].frame_id = (std::int32_t)x[7]; es[i].animation = (std::uint16_t)x[8];
    }
    Eng e{ ps, es, log, 0, rt, rf, ra };
    shield_restore(ps[pi], (std::uint16_t)count, (std::uint16_t)cls, (std::uint16_t)frames, e);
    for (int i = 0; i < 8; ++i) {
        long long* x = v + 10 * i;
        x[4] = es[i].class_id; x[5] = (long long)es[i].state; x[6] = es[i].type; x[7] = es[i].frame_id; x[8] = es[i].animation;
    }
    return e.n;
}
'''


def s32(v):
    v &= 0xffffffff
    return v - (1 << 32) if v >> 31 else v


class Original:
    def __init__(self, exe):
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_64)
        load(mu, exe)
        for va, size in ((API, 0x1000), (STUBS, 0x1000), (DATA, 0x4000), (ENTS, NENT * ESIZE), (RET, 0x1000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        mu.mem_map(STACK - 0x10000, 0x20000, UC_PROT_ALL)
        mu.mem_write(API_PTR, struct.pack('<Q', API))
        mu.mem_write(PLAYER_PTR, struct.pack('<Q', PSTATIC))
        mu.mem_write(SHIELD_PTR, struct.pack('<Q', SSTATIC))
        for off in FN:
            mu.mem_write(API + off, struct.pack('<Q', STUBS + off))
            mu.mem_write(STUBS + off, b'\xc3')
        mu.mem_write(RET, b'\xf4')
        mu.hook_add(UC_HOOK_CODE, self.stub, begin=STUBS, end=STUBS + 0xfff)

    def rd(self, a, fmt):
        return struct.unpack('<' + fmt, self.mu.mem_read(a, struct.calcsize(fmt)))[0]

    def wr(self, a, fmt, v):
        self.mu.mem_write(a, struct.pack('<' + fmt, v))

    def slot(self, e):
        assert ENTS <= e < ENTS + NENT * ESIZE and (e - ENTS) % ESIZE == 0, hex(e)
        return (e - ENTS) // ESIZE

    def stub(self, mu, address, size, _):
        name = FN[address - STUBS]
        rcx, rdx, r8 = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX), mu.reg_read(UC_X86_REG_R8)
        ret = None
        if name == 'get':
            s = rcx & 0xffff
            # Player 0 is fetched with slot 0, the shield with the player's slot plus the count.
            self.log.append((1, s, 0, 0, 0))
            assert s < NENT
            ret = ENTS + ESIZE * s
        elif name == 'slot':
            self.log.append((2, self.slot(rcx), 0, 0, 0))
            ret = self.slot(rcx)
        elif name == 'reset':
            e = self.slot(rcx)
            self.log.append((3, e, rdx & 0xffff, self.slot(r8) if r8 else -1, 0))
            b = ENTS + ESIZE * e
            self.wr(b + 0x3e, 'H', rdx & 0xffff)
            self.wr(b + 0x68, 'Q', 0)
            self.wr(b + 0x78, 'i', self.rt)
            self.wr(b + 0x90, 'i', self.rf)
            self.wr(b + 0x94, 'H', self.ra)
        else:
            frame = self.rd(mu.reg_read(UC_X86_REG_RSP) + 0x28, 'i')
            e = self.slot(r8 - 0x88)
            self.log.append((4, e, rcx & 0xffff, rdx & 0xffff,
                             (mu.reg_read(UC_X86_REG_R9) & 0xff) * 0x100000000 + (frame & 0xffffffff)))
            self.wr(r8 + 0xc, 'H', rdx & 0xffff)
            self.wr(r8 + 8, 'i', frame)
        rsp = mu.reg_read(UC_X86_REG_RSP)
        mu.reg_write(UC_X86_REG_RIP, self.rd(rsp, 'Q'))
        mu.reg_write(UC_X86_REG_RSP, rsp + 8)
        if ret is not None:
            mu.reg_write(UC_X86_REG_RAX, ret)

    def run(self, v, pi, count, cls, frames, rt, rf, ra):
        mu = self.mu
        self.log, self.rt, self.rf, self.ra = [], rt, rf, ra
        mu.mem_write(ENTS, bytes(NENT * ESIZE))
        for i in range(NENT):
            b = ENTS + ESIZE * i
            x = v[10 * i:10 * i + 10]
            self.wr(b + 0xe8, 'b', x[0])
            self.wr(b + 0x1c4, 'i', x[1])
            self.wr(b + 0x1f4, 'i', x[2])
            self.wr(b + 0x20c, 'i', x[3])
            self.wr(b + 0x3e, 'H', x[4])
            self.wr(b + 0x68, 'Q', x[5] + BASE if x[5] else 0)
            self.wr(b + 0x78, 'i', x[6])
            self.wr(b + 0x90, 'i', x[7])
            self.wr(b + 0x94, 'H', x[8])
        self.wr(PSTATIC + 0x1174, 'H', count)
        self.wr(SSTATIC, 'H', cls)
        self.wr(SSTATIC + 4, 'H', frames)
        sp = STACK - 0x100
        self.wr(sp, 'Q', RET)
        mu.reg_write(UC_X86_REG_RSP, sp)
        mu.reg_write(UC_X86_REG_RCX, ENTS + ESIZE * pi)
        mu.emu_start(ENTRY, RET, count=100000)
        out = list(v)
        for i in range(NENT):
            b = ENTS + ESIZE * i
            st = self.rd(b + 0x68, 'Q')
            out[10 * i + 4:10 * i + 9] = [self.rd(b + 0x3e, 'H'), st - BASE if st else 0, self.rd(b + 0x78, 'i'),
                                          self.rd(b + 0x90, 'i'), self.rd(b + 0x94, 'H')]
        return out, self.log


def scenario(r):
    count = r.choice([1, 2, 3, 4])
    pi = r.randint(0, min(3, NENT - 1 - count))
    cls = r.choice([5, 9, r.randint(0, 0xffff)])
    v = []
    for i in range(NENT):
        v += [r.choice([0, 0, 1, 2, 3, 4, 5, 6, 9, -1, -128]), r.choice([0, 0, 0, 1, -1, 0x4ec]),
              r.choice([0, 0, 1, 2, 3]), r.choice([0, 0, 1, 2, -1]),
              r.choice([cls, cls, cls, 0, r.randint(0, 0xffff)]), r.choice([0, 0x1f3990, 0x1f3ac0, 0x1f3ac0, 0x1f3a10]),
              r.choice([0, 1, 2, 3, 4, 5, 6, -1]), r.randint(-3, 30), r.randint(0, 12), 0]
    # The shield entity often holds the same type as the player's shield (the animation is then kept).
    for i in range(NENT):
        if r.random() < 0.4:
            j = r.randint(0, NENT - 1)
            v[10 * j + 6] = v[10 * i]
    return v, pi, count, cls, r.randint(0, 0xffff), r.choice([0, 1, 2, 3, 4, -1]), r.randint(-3, 30), r.randint(0, 12)


def main(exe, iterations=20000):
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'w.cpp'
        src.write_text(WRAP)
        lib = Path(tmp) / 'w.so'
        subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', f'-I{ROOT}',
                        str(src), '-o', str(lib)], check=True)
        dll = ctypes.CDLL(str(lib))
        dll.step.restype = ctypes.c_int
        orig = Original(exe)
        r = random.Random(0x5245)
        bad = 0
        for it in range(iterations):
            v, pi, count, cls, frames, rt, rf, ra = scenario(r)
            want, wlog = orig.run(v, pi, count, cls, frames, rt, rf, ra)
            arr = (ctypes.c_longlong * len(v))(*v)
            log = (ctypes.c_longlong * 50)()
            n = dll.step(arr, pi, count, cls, frames, rt, rf, ra, log)
            got = list(arr)
            glog = [tuple(log[5 * k:5 * k + 5]) for k in range(n)]
            if got != want or glog != [tuple(x) for x in wlog]:
                bad += 1
                if bad <= 3:
                    print('MISMATCH', it, pi, count, cls, [(k, want[k], got[k]) for k in range(len(v)) if want[k] != got[k]],
                          wlog, glog)
        print(f'{iterations - bad}/{iterations} identical')
        return 1 if bad else 0


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000))
