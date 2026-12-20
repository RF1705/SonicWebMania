#!/usr/bin/env python3
"""Differential test of player_physics.hpp against the original physics values.

First runs the Player static initialiser 0x1d8270 of your local SonicOrigins.exe in the Unicorn
emulator (with 0x1400ad720 stubbed) and compares the four physics tables it writes with the core's
constants. Then runs 0x1e5670 with random players (character, speed shoes, underwater, super state,
the +0x1e8 flag), game modes, floor modes and scene flags, half of them with the real tables in the
Player static and half with random ones, and compares all movement fields +0x220..+0x24c (and the
untouched +0x244) with the core.

    python3 diff_player_physics.py /path/to/SonicOrigins.exe [iterations]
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
from unicorn.x86_const import UC_X86_REG_RCX, UC_X86_REG_RIP, UC_X86_REG_RSP

ROOT = Path(__file__).resolve().parent
CODE = ((0x1400ad000, 0x1400ae000), (0x1401d8000, 0x1401db000), (0x1401e5000, 0x1401e6000),
        (0x140abd000, 0x140abe000), (0x140b93000, 0x140b95000))
INIT, PHYS, STUB = 0x1401d8270, 0x1401e5670, 0x1400ad720
PLAYER, SCENE, PSTATIC, STACK, DONE = 0x300000000, 0x333000000, 0x334000000, 0x7ff00000, 0x360000000
BASES = (0x4, 0x164, 0x2c4, 0x624)   # Sonic, Tails, Knuckles, Amy
IN = [(0x1a8, 'i'), (0x1c8, 'i'), (0x1dc, 'i'), (0x1e8, 'i'), (0x1f4, 'i')]
OUT = list(range(0x220, 0x250, 4))   # +0x220..+0x24c, 12 fields

WRAPPER = r'''
#include "player_physics.hpp"
using namespace s3k_player_physics;
static Table tabs[4];
static void fill(Table& t, const int* v) {
    for (int r = 0; r < 8; ++r) for (int i = 0; i < 8; ++i) t.rows[r][i] = v[r*8 + i];
    for (int r = 0; r < 3; ++r) for (int i = 0; i < 8; ++i) t.competition[r][i] = v[64 + r*8 + i];
}
static void dump(const Table& t, int* v) {
    for (int r = 0; r < 8; ++r) for (int i = 0; i < 8; ++i) v[r*8 + i] = t.rows[r][i];
    for (int r = 0; r < 3; ++r) for (int i = 0; i < 8; ++i) v[64 + r*8 + i] = t.competition[r][i];
}
extern "C" void builtin(int* v) { dump(SONIC, v); dump(TAILS, v + 88); dump(KNUCKLES, v + 176); dump(AMY, v + 264); }
extern "C" void run(const int* in, int* out, const int* cx, const int* tables) {
    Tables t;
    if (tables) {
        for (int i = 0; i < 4; ++i) fill(tabs[i], tables + 88*i);
        t.sonic = &tabs[0]; t.tails = &tabs[1]; t.knuckles = &tabs[2]; t.amy = &tabs[3];
    }
    PhysicsPlayer p;
    p.character_id = in[0]; p.speed_shoes = in[1]; p.underwater = in[2]; p.field_1e8 = in[3]; p.super_state = in[4];
    std::int32_t* f[12] = {&p.top_speed, &p.acceleration, &p.friction, &p.air_acceleration, &p.field_230, &p.deceleration,
                           &p.roll_friction, &p.roll_deceleration, &p.gravity, nullptr, &p.jump_strength, &p.jump_cap};
    for (int i = 0; i < 12; ++i) if (f[i]) *f[i] = out[i];
    PhysicsContext c;
    c.game_mode = cx[0]; c.floor_mode = (std::uint8_t)cx[1]; c.scene_flags = (std::uint8_t)cx[2];
    update_physics_state(p, c, t);
    for (int i = 0; i < 12; ++i) if (f[i]) out[i] = *f[i];
}
'''


def build_lib(tmp):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(WRAPPER)
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-fwrapv', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC',
                    f'-I{ROOT}', str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    ip = ctypes.POINTER(ctypes.c_int)
    dll.run.argtypes = [ip, ip, ip, ip]
    dll.builtin.argtypes = [ip]
    return dll


class PhysicsEmu:
    def __init__(self, exe):
        data = Path(exe).read_bytes()
        mu = self.mu = Uc(UC_ARCH_X86, UC_MODE_64)
        pe = struct.unpack_from('<I', data, 0x3c)[0]
        count, opt = struct.unpack_from('<H', data, pe + 6)[0], struct.unpack_from('<H', data, pe + 20)[0]
        sections = [struct.unpack_from('<IIII', data, pe + 24 + opt + 40 * k + 8) for k in range(count)]

        def file_offset(va):   # the constants live in other sections than the code
            rva = va - 0x140000000
            for vsize, sva, rsize, raw in sections:
                if sva <= rva < sva + max(vsize, rsize):
                    return raw + rva - sva
            raise ValueError(hex(va))
        for lo, hi in CODE:
            mu.mem_map(lo, hi - lo, UC_PROT_ALL)
            mu.mem_write(lo, data[file_offset(lo):file_offset(lo) + hi - lo])
        mu.mem_write(STUB, b'\xc3')
        for va in (0x143db5000, 0x144000000):
            mu.mem_map(va, 0x1000, UC_PROT_ALL)
        for va, size in ((PLAYER, 0x1000), (SCENE, 0x1000), (SCENE + 0x4c3000, 0x1000), (PSTATIC, 0x2000),
                         (DONE, 0x1000), (STACK - 0x10000, 0x20000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        mu.mem_write(0x143db5958, struct.pack('<Q', PSTATIC))
        mu.mem_write(0x144000210, struct.pack('<Q', SCENE))
        mu.mem_write(DONE, b'\xc3')

    def call(self, fn, rcx):
        mu = self.mu
        sp = STACK - 0x100
        mu.mem_write(sp, struct.pack('<Q', DONE) + bytes(0x40))
        mu.reg_write(UC_X86_REG_RSP, sp)
        mu.reg_write(UC_X86_REG_RCX, rcx)
        mu.emu_start(fn, DONE, count=200000)
        if mu.reg_read(UC_X86_REG_RIP) != DONE:
            raise RuntimeError('emulation did not return')

    def tables(self, junk):
        self.mu.mem_write(PSTATIC, junk)
        self.call(INIT, PSTATIC)
        out = []
        for b in BASES:
            out += struct.unpack('<64i', bytes(self.mu.mem_read(PSTATIC + b, 0x100)))
            out += struct.unpack('<24i', bytes(self.mu.mem_read(PSTATIC + b + 0x100, 0x60)))
        return out

    def run(self, inp, out, cx, tables, junk):
        mu = self.mu
        mu.mem_write(PLAYER, junk)
        for (off, f), v in zip(IN, inp):
            mu.mem_write(PLAYER + off, struct.pack('<' + f, v))
        mu.mem_write(PLAYER + 0x220, struct.pack('<12i', *out))
        for i, b in enumerate(BASES):
            mu.mem_write(PSTATIC + b, struct.pack('<88i', *tables[88 * i:88 * i + 88]))
        mu.mem_write(SCENE, struct.pack('<i', cx[0]))
        mu.mem_write(SCENE + 0x4c33f0, bytes([cx[2]]))
        mu.mem_write(SCENE + 0x4c34ac, bytes([cx[1]]))
        self.call(PHYS, PLAYER)
        return list(struct.unpack('<12i', bytes(mu.mem_read(PLAYER + 0x220, 0x30))))


def rnd_value(r):
    return r.choice([0, 1, -1, 0x7fffffff, -2**31, r.randint(-0x100, 0x100), r.randint(-0x100000, 0x100000),
                     r.randint(-2**31, 2**31 - 1), r.randint(-0x1000000, 0x1000000)])


def scenario(r, real):
    inp = [r.choice([1, 1, 2, 4, 8, 0, 3, 16, -1, r.randint(-2**31, 2**31 - 1)]),
           r.choice([0, 0, 1, -1, 2, -2, 0x7fffffff, -2**31, r.randint(-2**31, 2**31 - 1)]),
           r.choice([0, 0, 1, -1, 2, r.randint(-2**31, 2**31 - 1)]),
           r.choice([0, 0, 1, 1, 2, -1, r.randint(-2**31, 2**31 - 1)]),
           r.choice([0, 0, 2, 2, 1, 3, -2, r.randint(-2**31, 2**31 - 1)])]
    out = [r.randint(-2**31, 2**31 - 1) for _ in range(12)]
    cx = [r.choice([0, 1, 2, 3, 3, 3, 4, -1, r.randint(-2**31, 2**31 - 1)]),
          r.choice([0, 0, 1, 2, 3, 4, 0xff, r.randint(0, 255)]),
          r.choice([0, 0, 8, 8, 0xff, 0xf7, r.randint(0, 255)])]
    tables = real if r.random() < 0.5 else [rnd_value(r) for _ in range(352)]
    junk = bytes(r.randint(0, 255) for _ in range(0x400))
    return inp, out, cx, tables, junk


def main(exe, iterations):
    r = random.Random(0x50485931)
    emu = PhysicsEmu(exe)
    rc = 0
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        mine = (ctypes.c_int * 352)()
        dll.builtin(mine)
        bad = 0
        for k in range(3):
            real = emu.tables(bytes(r.randint(0, 255) for _ in range(0x2000)) if k else bytes(0x2000))
            if real != list(mine):
                bad += 1
                diff = [i for i in range(352) if real[i] != mine[i]]
                print(f'MISMATCH tables at {[(BASES[i // 88], i % 88) for i in diff[:8]]}')
        print(f'routine static_init tables: {3 - bad}/3 identical')
        rc |= 1 if bad else 0
        bad = 0
        for _ in range(iterations):
            inp, out, cx, tables, junk = scenario(r, real)
            want = emu.run(inp, out, cx, tables, junk)
            oc = (ctypes.c_int * 12)(*out)
            dll.run((ctypes.c_int * 5)(*inp), oc, (ctypes.c_int * 3)(*cx), (ctypes.c_int * 352)(*tables))
            got = list(oc)
            if got != want:
                bad += 1
                if bad <= 3:
                    print(f'MISMATCH update_physics_state in={inp} cx={cx} real={tables is real}:\n'
                          f'  want {[hex(x & 0xffffffff) for x in want]}\n  got  {[hex(x & 0xffffffff) for x in got]}')
        print(f'routine update_physics_state: {iterations - bad}/{iterations} identical')
        rc |= 1 if bad else 0
    return rc


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 100000))
