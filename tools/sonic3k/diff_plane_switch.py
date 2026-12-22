#!/usr/bin/env python3
"""Differential check of plane_switch.hpp against PlaneSwitch's Create and Update in SonicOrigins.exe.

Runs Create (0x1d7640) and Update (0x1d7bc0) in the Unicorn emulator with the engine API stubbed (the active
entity loop +0x18, Sin256 +0x158 and Cos256 +0x160 from a random table, SetSpriteAnimation +0x388 logged) on random
switches and random passing entities of the Player and CompItem classes, against the core. Compared: the switch's
fields Create and Update set, and every passer's draw group and collision plane. The executable is read locally
and never committed.

    python3 diff_plane_switch.py /path/to/SonicOrigins.exe [iterations]
"""
import ctypes
import random
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64, UC_PROT_ALL, Uc
from unicorn.x86_const import (UC_X86_REG_R8, UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_RIP,
                               UC_X86_REG_RSP)

ROOT = Path(__file__).resolve().parent
BASE = 0x140000000
CREATE, UPDATE = 0x1d7640, 0x1d7bc0
API_PTR, SCENE_PTR = 0x142e70150, 0x142e70188
STATIC, DEBUG, PLAYER, COMPITEM, ZONE = 0x143db5900, 0x143db54c8, 0x143db5958, 0x143fba2c8, 0x143db5ce0
API, STUBS, DATA, ENTS, STACK, RET = 0x310000000, 0x320000000, 0x330000000, 0x340000000, 0x7ff00000, 0x350000000
PLAYER_CLASS, COMP_CLASS = 7, 9
FN = {0x18: 'active', 0x158: 'sin', 0x160: 'cos', 0x388: 'anim'}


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
#include "plane_switch.hpp"
using namespace s3k_plane_switch;
struct Eng {
    const int* table; Passer* passers; const int* kinds; int count;
    int sin256(int a) const { return table[a & 0xff]; }
    int cos256(int a) const { return table[(a + 64) & 0xff]; }
    template <class F> void for_each_passer(int kind, F f) {
        for (int i = 0; i < count; ++i) if (kinds[i] == kind) f(passers[i]);
    }
};
extern "C" void run(int which, int* sw, const unsigned char* zone, int debug, const int* table, int* pp,
                    const int* kinds, int count) {
    PlaneSwitchEntity e;
    e.x = sw[0]; e.y = sw[1]; e.update_range_x = sw[2]; e.update_range_y = sw[3]; e.angle = sw[4];
    e.active = sw[5]; e.draw_group = sw[6]; e.visible = sw[7]; e.flags = sw[8]; e.size = sw[9];
    e.on_path = sw[10]; e.neg_angle = sw[11];
    ZoneGroups z{zone[0], zone[1], zone[2], zone[3], zone[4]};
    Passer ps[16];
    for (int i = 0; i < count; ++i) {
        int* q = pp + i * 7;
        ps[i].x = q[0]; ps[i].y = q[1]; ps[i].vel_x = q[2]; ps[i].vel_y = q[3]; ps[i].on_ground = q[4];
        ps[i].draw_group = q[5]; ps[i].collision_plane = q[6];
    }
    Eng eng{table, ps, kinds, count};
    if (which == 0) create(e, z, eng); else update(e, z, debug == 1, eng);
    int out[12] = {e.x, e.y, e.update_range_x, e.update_range_y, e.angle, e.active, e.draw_group, e.visible,
                   e.flags, e.size, e.on_path, e.neg_angle};
    for (int i = 0; i < 12; ++i) sw[i] = out[i];
    for (int i = 0; i < count; ++i) { pp[i * 7 + 5] = ps[i].draw_group; pp[i * 7 + 6] = ps[i].collision_plane; }
}
'''


def build_lib(tmp):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(WRAP)
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', f'-I{ROOT}',
                    str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    i32p = ctypes.POINTER(ctypes.c_int)
    dll.run.argtypes = [ctypes.c_int, i32p, ctypes.POINTER(ctypes.c_ubyte), ctypes.c_int, i32p, i32p, i32p,
                        ctypes.c_int]
    return dll


SW_FIELDS = [(0x8, 'i'), (0xc, 'i'), (0x20, 'i'), (0x24, 'i'), (0x28, 'i'), (0x54, 'B'), (0x57, 'B'), (0x5d, 'B'),
             (0x60, 'i'), (0x64, 'i'), (0x68, 'B'), (0x6c, 'i')]


class Original:
    def __init__(self, exe):
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_64)
        load(mu, exe)
        for va, size in ((API, 0x1000), (STUBS, 0x1000), (DATA, 0x10000), (ENTS, 0x10000), (RET, 0x1000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        mu.mem_map(STACK - 0x10000, 0x20000, UC_PROT_ALL)
        mu.mem_write(API_PTR, struct.pack('<Q', API))
        for off in FN:
            mu.mem_write(API + off, struct.pack('<Q', STUBS + off))
            mu.mem_write(STUBS + off, b'\xc3')
        mu.mem_write(RET, b'\xf4')
        mu.hook_add(UC_HOOK_CODE, self.stub, begin=STUBS, end=STUBS + 0xfff)
        # 0x1b1110 / 0x1b1230: no debug viewer
        mu.mem_write(0x143fba480, bytes(8))
        mu.mem_write(0x143db5048, bytes(8))

    def stub(self, mu, address, size, user):
        name = FN.get(address - STUBS)
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        if name == 'sin':
            mu.reg_write(UC_X86_REG_RAX, self.table[rcx & 0xff] & 0xffffffff)
        elif name == 'cos':
            mu.reg_write(UC_X86_REG_RAX, self.table[(rcx + 64) & 0xff] & 0xffffffff)
        elif name == 'anim':
            self.log.append(('anim', rcx & 0xffff, rdx & 0xffff, mu.reg_read(UC_X86_REG_R8)))
        elif name == 'active':
            cls = rcx & 0xffff
            cur = struct.unpack('<Q', mu.mem_read(rdx, 8))[0]
            lst = [ENTS + 0x200 * i for i, k in enumerate(self.kinds) if (PLAYER_CLASS, COMP_CLASS)[k] == cls]
            nxt = lst[0] if cur == 0 and lst else (lst[lst.index(cur) + 1] if cur in lst and lst.index(cur) + 1 < len(lst) else 0)
            mu.mem_write(rdx, struct.pack('<Q', nxt))
            mu.reg_write(UC_X86_REG_RAX, 1 if nxt else 0)

    def run(self, which, sw, zone, debug, table, passers, kinds, editor, comp_static):
        mu = self.mu
        self.table, self.kinds, self.log = table, kinds, []
        mu.mem_write(DATA, bytes(0x10000))
        mu.mem_write(ENTS, bytes(0x10000))
        me = DATA + 0x1000
        for (off, f), v in zip(SW_FIELDS, sw):
            mu.mem_write(me + off, struct.pack('<' + f, v))
        mu.mem_write(DATA + 0x100 + 4, struct.pack('<H', 0x1234))   # PlaneSwitch static: its sprites
        mu.mem_write(STATIC, struct.pack('<Q', DATA + 0x100))
        mu.mem_write(DATA + 0x200 + 0x2230, struct.pack('<B', debug))
        mu.mem_write(DEBUG, struct.pack('<Q', DATA + 0x200))
        mu.mem_write(DATA + 0x3000, struct.pack('<H', PLAYER_CLASS))
        mu.mem_write(PLAYER, struct.pack('<Q', DATA + 0x3000))
        mu.mem_write(DATA + 0x3100, struct.pack('<H', COMP_CLASS))
        mu.mem_write(COMPITEM, struct.pack('<Q', DATA + 0x3100 if comp_static else 0))
        mu.mem_write(DATA + 0x4000 + 0x25e, bytes(zone))
        mu.mem_write(ZONE, struct.pack('<Q', DATA + 0x4000))
        mu.mem_write(DATA + 0x5000 + 0x2c, struct.pack('<i', editor))
        mu.mem_write(DATA + 0x5000, struct.pack('<Q', me))
        mu.mem_write(SCENE_PTR, struct.pack('<Q', DATA + 0x5000))
        for i, p in enumerate(passers):
            e = ENTS + 0x200 * i
            mu.mem_write(e + 8, struct.pack('<iiii', p[0], p[1], 0, 0))
            mu.mem_write(e + 0x18, struct.pack('<ii', p[2], p[3]))
            mu.mem_write(e + 0x50, struct.pack('<i', p[4]))
            mu.mem_write(e + 0x57, struct.pack('<B', p[5]))
            mu.mem_write(e + 0x59, struct.pack('<B', p[6]))
        mu.mem_write(STACK, struct.pack('<Q', RET))
        mu.reg_write(UC_X86_REG_RSP, STACK)
        mu.reg_write(UC_X86_REG_RCX, me)
        mu.reg_write(UC_X86_REG_RDX, 0)
        mu.emu_start(BASE + (CREATE if which == 0 else UPDATE), RET, count=200000)
        assert mu.reg_read(UC_X86_REG_RIP) == RET, hex(mu.reg_read(UC_X86_REG_RIP))
        out = [struct.unpack('<' + f, mu.mem_read(me + off, struct.calcsize(f)))[0] for off, f in SW_FIELDS]
        res = [(mu.mem_read(ENTS + 0x200 * i + 0x57, 1)[0], mu.mem_read(ENTS + 0x200 * i + 0x59, 1)[0])
               for i in range(len(passers))]
        return out, res, self.log


def rnd32(r):
    return r.choice([r.randint(-0x80000000, 0x7fffffff), r.randint(-0x1000000, 0x1000000), 0])


def scenario(r):
    table = [r.choice([r.randint(-256, 256), 0, 256, -256]) for _ in range(256)]
    sx, sy = r.randint(-0x4000000, 0x4000000), r.randint(-0x4000000, 0x4000000)
    angle = r.choice([0, 0x40, 0x80, 0xc0, r.randint(0, 255), r.randint(-0x400, 0x400)])
    size = r.choice([r.randint(0, 16), r.randint(-4, 4), r.randint(0, 0x2000), rnd32(r)])
    sw = [sx, sy, rnd32(r), rnd32(r), angle, r.randint(0, 255), r.randint(0, 255), r.randint(0, 255),
          r.randint(0, 15) if r.random() < 0.9 else rnd32(r), size, r.choice([0, 1, 2, r.randint(0, 255)]),
          r.choice([(-angle) & 0xff, r.randint(0, 255)])]
    zone = [r.randint(0, 255) for _ in range(5)]
    n = r.randint(0, 6)
    passers, kinds = [], []
    for _ in range(n):
        near = r.random() < 0.8
        px = sx + r.randint(-0x200000, 0x200000) if near else rnd32(r)
        py = sy + r.randint(-0x900000, 0x900000) if near else rnd32(r)
        passers.append([px, py, r.choice([r.randint(-0xc0000, 0xc0000), 0, rnd32(r)]),
                        r.choice([r.randint(-0xc0000, 0xc0000), 0]), r.choice([0, 1, 1, 0, r.randint(-2, 3)]),
                        r.randint(0, 255), r.randint(0, 255)])
        kinds.append(r.choice([0, 0, 1]))
    if r.random() < 0.3:
        # Edges: no turn (Sin256 0 at angle 0; Cos256 256, or 1 so the turned offset is the offset >> 8 and
        # can be any value), passers exactly at the box's edges or one in, and switches and passers far apart
        # across the 32-bit wrap.
        unit = r.random() < 0.5
        table[0], table[64] = 0, 1 if unit else 256
        scale = 256 if unit else 1
        sw[11] = 0
        sw[9] = r.randint(0, 7) if unit else r.randint(0, 0x2000)
        wrap = not unit and r.random() < 0.4
        if wrap:
            sw[0] = r.choice([0x7fe00000, -0x7fe00000]) + r.randint(-0x100000, 0x100000)
        h = (sw[9] << 19) & 0xffffffff
        h = h - 0x100000000 if h >= 0x80000000 else h
        for p in passers:
            dx = r.choice([0x180000, -0x180000, 0x17ffff, -0x17ffff, 0x17ff00, 0, r.randint(-0x180000, 0x180000)])
            dx *= scale
            if wrap:
                dx += r.choice([0x80000000, -0x80000000, 0x7ff00000, -0x7ff00000])
            p[0] = ((sw[0] + dx + 0x80000000) & 0xffffffff) - 0x80000000
            dy = r.choice([h, -h, h - 1, -(h - 1), h - 0x100, 0]) * scale
            p[1] = ((sw[1] + dy + 0x80000000) & 0xffffffff) - 0x80000000
            p[2] = r.choice([0, -0x100, 0x100])
    return table, sw, zone, passers, kinds


def main(exe, iterations=3000):
    r = random.Random(7)
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        emu = Original(exe)
        for it in range(iterations):
            table, sw, zone, passers, kinds = scenario(r)
            which = r.choice([0, 1, 1])
            debug = r.choice([0, 1, 2])
            o_sw, o_pp, log = emu.run(which, sw, zone, debug, table, passers, kinds, 0, True)
            csw = (ctypes.c_int * 12)(*sw)
            flat = [v for p in passers for v in p] or [0]
            cpp = (ctypes.c_int * len(flat))(*flat)
            ck = (ctypes.c_int * max(1, len(kinds)))(*(kinds or [0]))
            dll.run(which, csw, (ctypes.c_ubyte * 5)(*zone), debug, (ctypes.c_int * 256)(*table), cpp, ck,
                    len(passers))
            c_sw = [csw[i] for i in range(12)]
            c_sw = [v & 0xff if f == 'B' else v for v, (_, f) in zip(c_sw, SW_FIELDS)]
            c_pp = [(cpp[i * 7 + 5], cpp[i * 7 + 6]) for i in range(len(passers))]
            if which == 0 and log != [('anim', 0x1234, 0, DATA + 0x1000 + 0x70)]:
                print('create: animation', log)
                bad += 1
            if o_sw != c_sw or o_pp != c_pp:
                bad += 1
                if bad < 10:
                    print(f'iteration {it} which {which}: sw {sw} zone {zone} passers {passers} kinds {kinds}')
                    print('  original', o_sw, o_pp)
                    print('  core    ', c_sw, c_pp)
        # in the editor Create only sets the animation
        table, sw, zone, passers, kinds = scenario(r)
        o_sw, _, log = emu.run(0, sw, zone, 0, table, [], [], 1, True)
        if o_sw != [v & 0xff if f == 'B' else v for v, (_, f) in zip(sw, SW_FIELDS)] or len(log) != 1:
            bad += 1
            print('editor create changed the switch', o_sw, sw)
    print(f'{iterations - bad}/{iterations} identical')
    return bad


if __name__ == '__main__':
    sys.exit(1 if main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 3000) else 0)
