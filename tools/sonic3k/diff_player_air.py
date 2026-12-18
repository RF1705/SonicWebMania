#!/usr/bin/env python3
"""Differential test of player_air_logic.hpp against the original routines.

Runs RVA 0x1deb50 (air control) and 0x1e31e0 (airborne update) of your local
SonicOrigins.exe in the Unicorn emulator on random player states and compares every
field with the portable core. Reuses the emulator setup of diff_player_ground.py.

    python3 diff_player_air.py /path/to/SonicOrigins.exe [iterations]
"""
import ctypes
import os
import random
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from diff_player_ground import ROOT, Emu

AIR_CONTROL, AIR_UPDATE = 0x1401deb50, 0x1401e31e0
LINK = 0x360000000   # stands in for the entity behind the pointer at +0x130

# (name, struct format, offset in the entity); order mirrors the C++ struct
LAYOUT = [('vx', 'i', 0x18), ('vy', 'i', 0x1c), ('rotation', 'i', 0x30), ('flags', 'B', 0x56),
          ('collision_mode', 'B', 0x5a), ('draw_mode', 'B', 0x151), ('animation', 'H', 0x144),
          ('look_timer', 'i', 0x1d8), ('top_speed', 'i', 0x220), ('air_acceleration', 'i', 0x22c),
          ('gravity', 'i', 0x240), ('jump_cap', 'i', 0x24c), ('input_left', 'i', 0x2b0),
          ('input_right', 'i', 0x2b4), ('jump_hold', 'i', 0x2bc), ('apply_jump_cap', 'i', 0x2c0)]
FIELDS = {n: (off, fmt) for n, fmt, off in LAYOUT}
CTYPES = {'i': ctypes.c_int32, 'B': ctypes.c_uint8, 'H': ctypes.c_uint16}


class Struct(ctypes.Structure):
    _fields_ = ([(n, CTYPES[f]) for n, f, _ in LAYOUT] +
                [('has_linked', ctypes.c_bool), ('linked_b8', ctypes.c_int32), ('linked_bc', ctypes.c_int32)])


WRAPPER = r'''
#include "player_air_logic.hpp"
using namespace s3k_player;
extern "C" void run(int which, AirPlayer* p, int floor_mode) {
    if (which == 0) air_control(*p, (unsigned char)floor_mode);
    else air_update(*p, (unsigned char)floor_mode);
}
'''


def build_lib(tmp):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(WRAPPER)
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-fwrapv', '-Wall', '-Wextra', '-Werror', '-shared',
                    '-fPIC', f'-I{ROOT}', str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    dll.run.argtypes = [ctypes.c_int, ctypes.POINTER(Struct), ctypes.c_int]
    return dll


def rnd_state(r, which):
    top = r.choice([0x60000, 0xc0000, r.randint(0x10000, 0x180000)])
    cap = r.choice([-0x40000, -0x40000, r.randint(-0x80000, -1), r.randint(1, 0x80000)])
    v = dict(vx=r.choice([0, r.randint(-0x100000, 0x100000), r.randint(-0x70000, 0x70000), top, -top, top + 1, -top - 1, top - 1, 1 - top]),
             vy=r.choice([0, r.randint(-0x100000, 0x100000), r.randint(-0x50000, 0x20000),
                          cap, cap + r.randint(-3, 3), -cap + r.randint(-3, 3), -0x3ffff, -1, 1, -0x40000, -0x40001]),
             rotation=r.choice([r.randint(0, 511), r.randint(-700, 900), 0, 0x100, 0x200, 0xfc, 0x104, 0x1fc, 0x1fd, 4, 3, 5, -4, -3]),
             flags=r.randint(0, 255), collision_mode=r.randint(0, 3), draw_mode=r.choice([0, 0, 5]),
             animation=r.choice([0xf, 0xf, 0xf, r.randint(0, 0x40)]), look_timer=r.randint(-5, 5),
             top_speed=top, air_acceleration=r.choice([0x1800, r.randint(0, 0x4000)]),
             gravity=r.choice([0x3800, 0x1000, r.randint(-0x4000, 0x6000)]), jump_cap=cap,
             input_left=r.choice([0, 1, 1, 2]), input_right=r.choice([0, 1, 1, 2]),
             jump_hold=r.choice([0, 0, 0, 1]), apply_jump_cap=r.choice([1, 1, 1, 0, 2]))
    if which == 1 and r.random() < 0.5:   # vy right at the cap after gravity is added
        v['vy'] = cap - v['gravity'] + r.randint(-2, 2)
        if r.random() < 0.3:
            v['vy'] = -cap - v['gravity'] + r.randint(-2, 2)
    return v


def main(exe, iterations):
    r = random.Random(0x41495253)
    emu = Emu(exe)
    emu.mu.mem_map(LINK, 0x1000)
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        total = 0
        for which, entry in ((0, AIR_CONTROL), (1, AIR_UPDATE)):
            bad = 0
            for _ in range(iterations):
                v = rnd_state(r, which)
                gm = r.choice([0, 0, 0, 1, 2, 2, 3])
                linked = r.random() < 0.5
                b8, bc = r.randint(-9, 9), r.randint(-9, 9)
                ptr = struct.pack('<Q', LINK if linked else 0)

                def pre(mu):
                    mu.mem_write(emu.PLAYER + 0x130, ptr)
                    mu.mem_write(LINK + 0xb8, struct.pack('<ii', b8, bc))
                got_link = {}

                def post(mu):
                    got_link['v'] = struct.unpack('<ii', bytes(mu.mem_read(LINK + 0xb8, 8)))

                want = emu.run(entry, v, gm, 0, fields=FIELDS, pre=pre, post=post)
                want['linked'] = got_link['v'] if linked else (b8, bc)
                s = Struct(**v, has_linked=linked, linked_b8=b8, linked_bc=bc)
                dll.run(which, ctypes.byref(s), gm)
                got = {n: getattr(s, n) for n, _, _ in LAYOUT}
                got['linked'] = (s.linked_b8, s.linked_bc)
                if got != want:
                    bad += 1
                    if bad <= 3:
                        diff = {n: (v.get(n), want[n], got[n]) for n in want if want[n] != got[n]}
                        print(f'MISMATCH routine {which} floor_mode={gm} (input, original, cxx): {diff}')
            print(f'routine {["air_control", "air_update"][which]}: {iterations - bad}/{iterations} identical')
            total += bad
        return 1 if total else 0


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 50000))
