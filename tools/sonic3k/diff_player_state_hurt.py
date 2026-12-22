#!/usr/bin/env python3
"""Differential check of state_hurt (player_hurt.hpp) against State_Hurt 0x1eaa20 in SonicOrigins.exe.

Runs the original routine (with its state-slot setter 0x1400ad920) in the Unicorn emulator on random players: in the
air or on the ground, speeds around the 2 px limits, under water or not, the gravity flag (scene +0x4c34ac) 0, 2 or
another, a camera (+0x130) or none, state slots with locked priorities; compares every field the core models and
the camera's +0xb8 and +0xbc. The executable is read locally and never committed.

    python3 diff_player_state_hurt.py /path/to/SonicOrigins.exe [iterations]
"""
import ctypes
import random
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from unicorn import UC_ARCH_X86, UC_MODE_64, UC_PROT_ALL, Uc
from unicorn.x86_const import UC_X86_REG_RCX, UC_X86_REG_RIP, UC_X86_REG_RSP

ROOT = Path(__file__).resolve().parent
BASE = 0x140000000
SCENE_PTR = 0x144000210
PLAYER, CAMERA, SCENE, STACK, RET = 0x300000000, 0x301000000, 0x380000000, 0x7ff00000, 0x370000000
STATE_HURT = 0x1eaa20

# (offset, format), in the order of the core's fields below (the camera's two last).
FIELDS = [(0x18, 'i'), (0x1c, 'i'), (0x34, 'i'), (0x50, 'i'), (0x5a, 'B'),
          (0xf0, 'Q'), (0xf8, 'i'), (0xff, 'B'), (0x120, 'Q'), (0x128, 'i'), (0x12f, 'B'),
          (0x1ac, 'i'), (0x1d4, 'i'), (0x1d8, 'i'), (0x1dc, 'i'), (0x2a4, 'i')]
CAM = [(0xb8, 'i'), (0xbc, 'i')]

WRAP = r'''
#include "player_hurt.hpp"
using namespace s3k_player_hurt;
typedef long long i64;
extern "C" void run(i64* v, int has_camera, int floor_mode) {
    HurtStatePlayer p;
    int k = 0;
    p.vx = v[k++]; p.vy = v[k++]; p.ground_speed = v[k++]; p.on_ground = v[k++]; p.collision_mode = v[k++];
    p.state.callback = v[k++]; p.state.timer = v[k++]; p.state.priority = v[k++];
    p.gravity_state.callback = v[k++]; p.gravity_state.timer = v[k++]; p.gravity_state.priority = v[k++];
    p.field_1ac = v[k++]; p.field_1d4 = v[k++]; p.field_1d8 = v[k++]; p.underwater = v[k++]; p.field_2a4 = v[k++];
    p.linked_b8 = v[k++]; p.linked_bc = v[k++];
    p.has_linked = has_camera != 0;
    state_hurt(p, (std::uint8_t)floor_mode);
    i64 o[] = {p.vx, p.vy, p.ground_speed, p.on_ground, p.collision_mode, (i64)p.state.callback, p.state.timer,
               p.state.priority, (i64)p.gravity_state.callback, p.gravity_state.timer, p.gravity_state.priority,
               p.field_1ac, p.field_1d4, p.field_1d8, p.underwater, p.field_2a4, p.linked_b8, p.linked_bc};
    for (unsigned i = 0; i < sizeof(o) / sizeof(o[0]); ++i) v[i] = o[i];
}
'''


def load(mu, exe):
    data = Path(exe).read_bytes()
    pe = struct.unpack_from('<I', data, 0x3c)[0]
    count, opt = struct.unpack_from('<H', data, pe + 6)[0], struct.unpack_from('<H', data, pe + 20)[0]
    for i in range(count):
        o = pe + 24 + opt + 40 * i
        vsize, va, rsize, raw = struct.unpack_from('<IIII', data, o + 8)
        mu.mem_map(BASE + va, (max(vsize, rsize) + 0xfff) & ~0xfff, UC_PROT_ALL)
        mu.mem_write(BASE + va, data[raw:raw + min(rsize, vsize)])


def norm(vals, fields):
    out = []
    for v, (_, f) in zip(vals, fields):
        size = struct.calcsize(f)
        v &= (1 << (8 * size)) - 1
        if f.islower() and v >= 1 << (8 * size - 1):
            v -= 1 << (8 * size)
        out.append(v)
    return out


def rnd32(r):
    return r.choice([r.randint(-0x80000000, 0x7fffffff), r.randint(-0x100000, 0x100000), 0])


def main(exe, iterations=20000):
    r = random.Random(5)
    mu = Uc(UC_ARCH_X86, UC_MODE_64)
    load(mu, exe)
    for va, size in ((PLAYER, 0x1000), (CAMERA, 0x1000), (SCENE, 0x4c4000), (RET, 0x1000)):
        mu.mem_map(va, size, UC_PROT_ALL)
    mu.mem_map(STACK - 0x10000, 0x20000, UC_PROT_ALL)
    mu.mem_write(RET, b'\xf4')
    mu.mem_write(SCENE_PTR, struct.pack('<Q', SCENE))
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'w.cpp'
        src.write_text(WRAP)
        lib = Path(tmp) / 'w.so'
        subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-Wno-narrowing', '-shared',
                        '-fPIC', f'-I{ROOT}', str(src), '-o', str(lib)], check=True)
        dll = ctypes.CDLL(str(lib))
        dll.run.argtypes = [ctypes.POINTER(ctypes.c_longlong), ctypes.c_int, ctypes.c_int]
        for it in range(iterations):
            vals = [r.choice([0, -0x20000, -0x20001, -0x1ffff, 0x20000, 0x20001, 0x1ffff, rnd32(r)]), rnd32(r),
                    rnd32(r), r.choice([0, 0, 1, r.randint(-2, 2)]), r.randint(0, 255),
                    r.choice([STATE_HURT, 0x1e63a0, rnd32(r) & 0xffffff]), r.randint(0, 3), r.choice([0, 0, 1, 2, 0xff]),
                    r.choice([0x1e31d0, 0x1e31e0, 0]), r.randint(0, 3), r.choice([0, 0, 1, 2, 0xff]),
                    rnd32(r), rnd32(r), rnd32(r), r.choice([0, 0, 1, rnd32(r)]), rnd32(r)]
            cam = [rnd32(r), rnd32(r)]
            has_camera = r.random() < 0.6
            floor_mode = r.choice([0, 0, 2, 2, 1, 3, r.randint(0, 255)])
            mu.mem_write(PLAYER, bytes(0x1000))
            mu.mem_write(CAMERA, bytes(0x1000))
            for (off, f), v in zip(FIELDS, vals):
                mu.mem_write(PLAYER + off, struct.pack('<' + f, v))
            for (off, f), v in zip(CAM, cam):
                mu.mem_write(CAMERA + off, struct.pack('<' + f, v))
            # absolute callbacks in the original
            for off in (0xf0, 0x120):
                cb = struct.unpack('<Q', mu.mem_read(PLAYER + off, 8))[0]
                if cb:
                    mu.mem_write(PLAYER + off, struct.pack('<Q', cb + BASE))
            mu.mem_write(PLAYER + 0x130, struct.pack('<Q', CAMERA if has_camera else 0))
            mu.mem_write(SCENE + 0x4c34ac, bytes([floor_mode]))
            mu.mem_write(STACK, struct.pack('<Q', RET))
            mu.reg_write(UC_X86_REG_RSP, STACK)
            mu.reg_write(UC_X86_REG_RCX, PLAYER)
            mu.emu_start(BASE + STATE_HURT, RET, count=10000)
            assert mu.reg_read(UC_X86_REG_RIP) == RET
            orig = [struct.unpack('<' + f, mu.mem_read(PLAYER + off, struct.calcsize(f)))[0] for off, f in FIELDS]
            for k in (5, 8):
                if orig[k]:
                    orig[k] -= BASE
            orig += [struct.unpack('<' + f, mu.mem_read(CAMERA + off, 4))[0] for off, f in CAM]
            if not has_camera:
                orig[-2:] = cam   # untouched: the core's copies stay as given
            core = (ctypes.c_longlong * 18)(*(vals + cam))
            dll.run(core, has_camera, floor_mode)
            core = norm(list(core), FIELDS + CAM)
            if orig != core:
                bad += 1
                if bad <= 5:
                    print(it, [(i, a, b) for i, (a, b) in enumerate(zip(orig, core)) if a != b])
    print(f'{iterations - bad}/{iterations} identical')
    return bad


if __name__ == '__main__':
    sys.exit(1 if main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000) else 0)
