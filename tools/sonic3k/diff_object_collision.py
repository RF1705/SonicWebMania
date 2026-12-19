#!/usr/bin/env python3
"""Differential test of object_collision.hpp against the engine's object collision checks.

The original routines (CheckObjectCollisionTouch 0x0e3f90, Circle 0x0e4080, Box 0x0e2f90 and
Platform 0x0e15d0, with the hitbox helper 0x0e2b90) run in the Unicorn emulator on random pairs of
entities (positions near each other, velocities, ground state, tile collision mode, direction,
collision mode) and hitboxes (also one hitbox passed twice, and missing entities or hitboxes);
the core runs on the same data. The return value, both entities and both hitboxes are compared.

    python3 diff_object_collision.py /path/to/SonicOrigins.exe [iterations]
"""
import ctypes
import os
import random
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from unicorn import UC_ARCH_X86, UC_MODE_64, UC_PROT_ALL, Uc
from unicorn.x86_const import (UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX,
                               UC_X86_REG_RIP, UC_X86_REG_RSP)

ROOT = Path(__file__).resolve().parent
CODE_VA, CODE_FILE = 0x140001000, 0x600
ROUTINES = {'touch': 0x1400e3f90, 'circle': 0x1400e4080, 'box': 0x1400e2f90, 'platform': 0x1400e15d0}
TEST, SELF, OTHER, HB_SELF, HB_OTHER, STACK, DONE = (0x3f0000000, 0x3f0000000, 0x3f0000100, 0x3f0000200,
                                                     0x3f0000208, 0x3f0040000, 0x3f003f000)
FIELDS = [(0x8, 'i'), (0xc, 'i'), (0x18, 'i'), (0x1c, 'i'), (0x28, 'i'), (0x34, 'i'), (0x48, 'i'), (0x50, 'i'),
          (0x56, 'B'), (0x5a, 'B')]

WRAPPER = r'''
#include "object_collision.hpp"
using namespace s3k_object_collision;
static void load(ObjectEntity& e, const int* v) {
    e.x = v[0]; e.y = v[1]; e.vx = v[2]; e.vy = v[3]; e.angle = v[4]; e.ground_vel = v[5];
    e.tile_collisions = v[6]; e.on_ground = v[7]; e.direction = (unsigned char)v[8]; e.collision_mode = (unsigned char)v[9];
}
static void store(const ObjectEntity& e, int* v) {
    v[0] = e.x; v[1] = e.y; v[2] = e.vx; v[3] = e.vy; v[4] = e.angle; v[5] = e.ground_vel;
    v[6] = e.tile_collisions; v[7] = e.on_ground; v[8] = e.direction; v[9] = e.collision_mode;
}
// flags: bit 0..3 null self / self box / other / other box, bit 4 one hitbox for both
extern "C" int step(int which, int* s, int* o, short* hb, int flags, int arg0, int arg1, int set_values) {
    ObjectEntity a, b;
    load(a, s); load(b, o);
    Hitbox boxes[2] = {{hb[0], hb[1], hb[2], hb[3]}, {hb[4], hb[5], hb[6], hb[7]}};
    Hitbox* sb = (flags & 2) ? nullptr : &boxes[0];
    Hitbox* ob = (flags & 8) ? nullptr : ((flags & 16) ? &boxes[0] : &boxes[1]);
    const ObjectEntity* sp = (flags & 1) ? nullptr : &a;
    ObjectEntity* op = (flags & 4) ? nullptr : &b;
    int r = 0;
    switch (which) {
    case 0: r = check_touch(sp, sb, op, ob) ? 1 : 0; break;
    case 1: r = check_circle(a, arg0, b, arg1) ? 1 : 0; break;
    case 2: r = check_box(sp, sb, op, ob, set_values); break;
    default: r = check_platform(sp, sb, op, ob, set_values) ? 1 : 0; break;
    }
    store(a, s); store(b, o);
    for (int i = 0; i < 2; ++i) {
        hb[i * 4] = boxes[i].left; hb[i * 4 + 1] = boxes[i].top; hb[i * 4 + 2] = boxes[i].right; hb[i * 4 + 3] = boxes[i].bottom;
    }
    return r;
}
'''


def build_lib(tmp):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(WRAPPER)
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', f'-I{ROOT}',
                    str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    ip = ctypes.POINTER(ctypes.c_int)
    dll.step.argtypes = [ctypes.c_int, ip, ip, ctypes.POINTER(ctypes.c_short), ctypes.c_int, ctypes.c_int,
                         ctypes.c_int, ctypes.c_int]
    dll.step.restype = ctypes.c_int
    return dll


class CollisionEmu:
    def __init__(self, exe):
        data = Path(exe).read_bytes()
        mu = self.mu = Uc(UC_ARCH_X86, UC_MODE_64)
        mu.mem_map(0x1400e1000, 0x4000, UC_PROT_ALL)
        mu.mem_write(0x1400e1000, data[CODE_FILE + 0x1400e1000 - CODE_VA:CODE_FILE + 0x1400e5000 - CODE_VA])
        mu.mem_map(TEST, 0x40000, UC_PROT_ALL)
        mu.mem_write(DONE, b'\xc3')

    def put(self, base, v):
        self.mu.mem_write(base, bytes(0x60))
        for (off, f), x in zip(FIELDS, v):
            self.mu.mem_write(base + off, struct.pack('<' + f, x))

    def get(self, base):
        return [struct.unpack('<' + f, bytes(self.mu.mem_read(base + off, struct.calcsize(f))))[0] for off, f in FIELDS]

    def run(self, which, s, o, hb, flags, arg0, arg1, set_values):
        mu = self.mu
        self.put(SELF, s)
        self.put(OTHER, o)
        mu.mem_write(HB_SELF, struct.pack('<8h', *hb))
        sb = 0 if flags & 2 else HB_SELF
        ob = 0 if flags & 8 else (HB_SELF if flags & 16 else HB_OTHER)
        sp = 0 if flags & 1 else SELF
        op = 0 if flags & 4 else OTHER
        rsp = STACK - 0x100
        mu.mem_write(rsp, struct.pack('<Q', DONE) + bytes(0x20) + struct.pack('<I', set_values & 0xffffffff) + b'\x5a' * 4)
        mu.reg_write(UC_X86_REG_RSP, rsp)
        name = list(ROUTINES)[which]
        if name == 'circle':
            mu.reg_write(UC_X86_REG_RCX, SELF)
            mu.reg_write(UC_X86_REG_RDX, 0xa5a5a5a500000000 | (arg0 & 0xffffffff))
            mu.reg_write(UC_X86_REG_R8, OTHER)
            mu.reg_write(UC_X86_REG_R9, 0x5a5a5a5a00000000 | (arg1 & 0xffffffff))
        else:
            mu.reg_write(UC_X86_REG_RCX, sp)
            mu.reg_write(UC_X86_REG_RDX, sb)
            mu.reg_write(UC_X86_REG_R8, op)
            mu.reg_write(UC_X86_REG_R9, ob)
        mu.emu_start(ROUTINES[name], DONE, count=100000)
        if mu.reg_read(UC_X86_REG_RIP) != DONE:
            raise RuntimeError('emulation did not return')
        return (mu.reg_read(UC_X86_REG_RAX) & 0xffffffff, self.get(SELF), self.get(OTHER),
                list(struct.unpack('<8h', bytes(mu.mem_read(HB_SELF, 16)))))


def s32(v):
    return (v + 2**31) % 2**32 - 2**31


def hitbox(r):
    if r.random() < 0.1:
        return [r.randint(-0x8000, 0x7fff) for _ in range(4)]
    h = r.choice([[-16, -16, 16, 16], [-10, -20, 10, 20], [-8, -8, 8, 8], [-24, -8, 24, 8], [-32, -4, 32, 4]])
    if r.random() < 0.5:
        h = [-r.randint(0, 40), -r.randint(0, 40), r.randint(0, 40), r.randint(0, 40)]
    if r.random() < 0.15:
        h = [r.randint(-40, 40) for _ in range(4)]
    return h


def entity(r, near, direction_max):
    spread = r.choice([8, 32, 64])
    x = near[0] + (r.randint(-spread, spread) << 16) + r.choice([0, 0, r.randint(0, 0xffff)])
    y = near[1] + (r.randint(-spread, spread) << 16) + r.choice([0, 0, r.randint(0, 0xffff)])
    speed = lambda: r.choice([0, 0, 0x10000, -0x10000, 0x40000, -0x40000, r.randint(-0x100000, 0x100000)])
    return [s32(x), s32(y), speed(), speed(), r.choice([0, 0x40, 0x80, r.randint(0, 255)]), speed(),
            r.choice([0, 1, 1, 2, 2, 3]), r.choice([0, 0, 1, 1, 2]), r.randint(0, direction_max),
            r.choice([0, 0, 1, 2, 2, 3])]


def main(exe, iterations):
    r = random.Random(0x4f424a43)
    emu = CollisionEmu(exe)
    names = list(ROUTINES)
    bad = {n: 0 for n in names}
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        for it in range(iterations):
            base = [r.choice([0, r.randint(-0x7000, 0x7000)]) << 16, r.choice([0, r.randint(-0x7000, 0x7000)]) << 16]
            if r.random() < 0.02:
                base = [r.randint(-2**31, 2**31 - 1), r.randint(-2**31, 2**31 - 1)]
            for which, name in enumerate(names):
                # the box helper leaves its result unwritten for directions above 3: only 0..3 there
                dmax = 3 if name in ('touch', 'box') else 255
                s, o = entity(r, base, dmax), entity(r, base, dmax)
                if name == 'platform' and r.random() < 0.5:   # just across the surface
                    hb = hitbox(r) + hitbox(r)
                    o[1] = s32(s[1] + ((hb[1] - hb[7]) << 16) + r.randint(-3, 3) * 0x10000 + r.randint(-0xffff, 0xffff))
                    o[3] = r.choice([0, 0x10000, 0x40000, -0x40000, 0x80000])
                elif name == 'box' and r.random() < 0.3:   # at a corner, with equal depths for the tie rules
                    hb = hitbox(r) + hitbox(r)
                    s[8] = o[8] = 0
                    k = r.randint(0, 8) << 16
                    sx, sy = r.choice([-1, 1]), r.choice([-1, 1])
                    o[0] = s32(s[0] + (((hb[0] - hb[6]) if sx < 0 else (hb[2] - hb[4])) << 16) - sx * k)
                    o[1] = s32(s[1] + (((hb[1] - hb[7]) if sy < 0 else (hb[3] - hb[5])) << 16) - sy * (k + r.choice([0, 0, 0x10000, -0x10000])))
                else:
                    hb = hitbox(r) + hitbox(r)
                flags = r.choice([0] * 40 + [1, 2, 4, 8, 16, 16, 16])
                if name == 'circle':
                    flags = 0
                arg0, arg1 = (r.randint(0, 64) << 16) | r.choice([0, r.randint(0, 0xffff)]), r.randint(0, 64) << 16
                if r.random() < 0.02:
                    arg0, arg1 = s32(r.getrandbits(32)), s32(r.getrandbits(32))
                set_values = r.choice([1, 1, 1, 0, 2])
                want = emu.run(which, s, o, hb, flags, arg0, arg1, set_values)
                cs, co, ch = (ctypes.c_int * 10)(*s), (ctypes.c_int * 10)(*o), (ctypes.c_short * 8)(*hb)
                ret = dll.step(which, cs, co, ch, flags, arg0, arg1, set_values)
                got = (ret & 0xffffffff, [v & 0xff if i >= 8 else v for i, v in enumerate(cs)],
                       [v & 0xff if i >= 8 else v for i, v in enumerate(co)], list(ch))
                if got != want:
                    bad[name] += 1
                    if bad[name] <= 3:
                        print(f'MISMATCH {name}: self {s} other {o} hb {hb} flags {flags} args {arg0} {arg1} '
                              f'set {set_values}\n  want {want}\n  got  {got}')
        for name in names:
            print(f'routine {name}: {iterations - bad[name]}/{iterations} identical')
        return 1 if any(bad.values()) else 0


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 30000))
