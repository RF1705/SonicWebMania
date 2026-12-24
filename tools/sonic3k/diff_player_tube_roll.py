#!/usr/bin/env python3
"""Differential check of player_tube_roll.hpp against SonicOrigins.exe.

Runs State_TubeRoll (RVA 0x1ec680) and State_TubeAirRoll (0x1ec590) in the Unicorn emulator with their callees
replaced by logging stubs (rotation 0x1e5530; roll movement 0x1deef0 and air control 0x1deb50, which log the left and
right inputs they see and set a new ground speed and on-ground flag; gravity 0x1e31e0), and a camera linked at +0x130
or none. Every field, the state slots and the order of the calls are compared with the core. The executable is read
locally and never committed.

    python3 diff_player_tube_roll.py /path/to/SonicOrigins.exe [iterations]
"""
import ctypes
import os
import random
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from diff_player_ground import BASE, ROOT
from diff_player_jump import LINK
from diff_player_roll_spindash import CTYPE, RollEmu, compare, run_emu, slot, slot_values, speed
from diff_player_state_air import Log

TUBE_ROLL, TUBE_AIR_ROLL = 0x1401ec680, 0x1401ec590
STUBS = {0x1401e5530: 10, 0x1401deef0: 11, 0x1401deb50: 12, 0x1401e31e0: 16}
STATES = [0, 0x1ec680, 0x1ec590, 0x1eba50, 0x123450]
TUBE = [('ground_speed', 'i', 0x34), ('on_ground', 'i', 0x50), *slot('state', 0xf0), *slot('state_110', 0x110),
        ('anim_speed', 'H', 0x148), ('character_id', 'i', 0x1a8), ('control_lock', 'i', 0x2a4),
        ('input_left', 'i', 0x2b0), ('input_right', 'i', 0x2b4), ('apply_jump_cap', 'i', 0x2c0),
        ('field_2c4', 'i', 0x2c4)]
N = len(TUBE)

GET = '\n'.join(f'    p.{n} = ({CTYPE[f]})v[{i}];' for i, (n, f, _) in enumerate(TUBE))
PUT = '\n'.join(f'    v[{i}] = (long long)p.{n};' for i, (n, _, _) in enumerate(TUBE))
WRAPPER = r'''
#include "player_tube_roll.hpp"
using namespace s3k_player;
struct Log { int n; long long e[16][5]; };
static void add(Log* l, long long a, long long b, long long c, long long d, long long e) {
    if (l->n < 16) { long long* x = l->e[l->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; x[4]=e; }
    ++l->n;
}
struct Eng {
    Log* log; int speed_after; int on_ground_after;
    void smooth_rotation(TubePlayer&) { add(log, 10, 0, 0, 0, 0); }
    void moved(TubePlayer& p, int kind) {
        add(log, kind, p.input_left, p.input_right, 0, 0);
        p.ground_speed = speed_after; p.on_ground = on_ground_after;
    }
    void roll_movement(TubePlayer& p) { moved(p, 11); }
    void air_control(TubePlayer& p) { moved(p, 12); }
    void gravity_true(TubePlayer&) { add(log, 16, 0, 0, 0, 0); }
};
extern "C" void tube(long long* v, int air, int speed_after, int on_ground_after, Log* log) {
    TubePlayer p;
%s
    p.has_linked = v[%d] != 0; p.linked_bc = (int)v[%d];
    Eng e{log, speed_after, on_ground_after};
    if (air) state_tube_air_roll(p, e); else state_tube_roll(p, e);
%s
    v[%d] = p.linked_bc;
}
''' % (GET, N, N + 1, PUT, N + 1)


class TubeEmu(RollEmu):
    def on_callee(self, mu, address, size, _):
        kind = self.stubs[address]
        if kind in (11, 12):
            left, right = struct.unpack('<ii', bytes(mu.mem_read(self.PLAYER + 0x2b0, 8)))
            self.log.append((kind, left, right, 0, 0))
            mu.mem_write(self.PLAYER + 0x34, struct.pack('<i', self.speed_after))
            mu.mem_write(self.PLAYER + 0x50, struct.pack('<i', self.on_ground_after))
        else:
            self.log.append((kind, 0, 0, 0, 0))


def main(exe, iterations):
    r = random.Random(0x54554245)
    emu = TubeEmu(exe, STUBS)
    bad = {'state_tube_roll': 0, 'state_tube_air_roll': 0}
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'wrap.cpp'
        src.write_text(WRAPPER)
        lib = Path(tmp) / 'wrap.so'
        subprocess.run(['c++', '-std=c++17', '-O1', '-fwrapv', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC',
                        f'-I{ROOT}', str(src), '-o', str(lib)], check=True)
        dll = ctypes.CDLL(str(lib))
        dll.tube.argtypes = [ctypes.POINTER(ctypes.c_longlong), ctypes.c_int, ctypes.c_int, ctypes.c_int,
                             ctypes.POINTER(Log)]
        for _ in range(iterations):
            for air, name, entry in ((0, 'state_tube_roll', TUBE_ROLL), (1, 'state_tube_air_roll', TUBE_AIR_ROLL)):
                v = dict(ground_speed=speed(r), on_ground=r.choice([0, 1, 1]), anim_speed=r.randint(0, 0xffff),
                         character_id=r.choice([1, 2, 4, 8]), control_lock=r.choice([0, 0, 1, 2, 30, -1]),
                         input_left=r.choice([0, 1, 1, 2]), input_right=r.choice([0, 1, 1, 2]),
                         apply_jump_cap=r.randint(-1, 2), field_2c4=r.choice([0, 1, 3]),
                         **slot_values(r, 'state', STATES), **slot_values(r, 'state_110', STATES))
                emu.speed_after = speed(r) if r.random() < 0.7 else -2**31
                emu.on_ground_after = r.choice([0, 0, 1, 1, 2])
                linked, bc = r.random() < 0.6, r.randint(-5, 5)

                def pre(mu):
                    mu.mem_write(emu.PLAYER + 0x130, struct.pack('<Q', LINK if linked else 0))
                    mu.mem_write(LINK + 0xbc, struct.pack('<i', bc))
                out = {}

                def post(mu):
                    out['bc'] = struct.unpack('<i', bytes(mu.mem_read(LINK + 0xbc, 4)))[0]
                want = run_emu(emu, entry, TUBE, v, 0, pre=pre, post=post)
                want['bc'] = out['bc']
                names = [n for n, _, _ in TUBE]
                arr = (ctypes.c_longlong * (N + 2))(*[v[n] for n in names], int(linked), bc)
                log = Log()
                dll.tube(arr, air, emu.speed_after, emu.on_ground_after, ctypes.byref(log))
                got = {n: arr[i] & ((1 << 64) - 1) if f == 'Q' else arr[i] for i, (n, f, _) in enumerate(TUBE)}
                got['calls'] = [tuple(log.e[i]) for i in range(min(log.n, 16))]
                got['bc'] = arr[N + 1]
                compare(bad, name, v, want, got)
        for name, b in bad.items():
            print(f'routine {name}: {iterations - b}/{iterations} identical')
        return 1 if any(bad.values()) else 0


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000))
