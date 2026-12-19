#!/usr/bin/env python3
"""Differential test of player_hammer.hpp against the original routines.

Amy's hammer drop (RVA 0x1ea5e0) and the hammer rush (0x1ea4a0) run in the Unicorn emulator with
the original slot setter and the original charge reset 0x1e36b0. A logging stub replaces air
control 0x1deb50; engine stubs stand in for SetSpriteAnimation (+0x388), PlaySfx (+0x4d0) and
StopSfx (+0x4d8). The Player static sounds and scene +0xc2cb4 are test memory.

    python3 diff_player_hammer.py /path/to/SonicOrigins.exe [iterations]
"""
import ctypes
import os
import random
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from unicorn import UC_PROT_ALL
from unicorn.unicorn import UcError

from diff_player_ground import CODE_FILE, CODE_VA, ROOT
from diff_player_glide import GlideEmu
from diff_player_jump import STATIC
from diff_player_roll_spindash import compare, run_emu, slot
from diff_player_state_air import Log

ROUTINES = {'hammer_drop': 0x1401ea5e0, 'hammer_rush': 0x1401ea4a0}
STATES = [0x1ea5e0, 0x1ea4a0, 0x1ea160, 0x1e63a0, 0]
CTYPE = {'i': 'std::int32_t', 'B': 'std::uint8_t', 'H': 'std::uint16_t', 'Q': 'std::uint64_t'}
LAYOUT = [('angle', 'i', 0x28), ('ground_speed', 'i', 0x34), ('on_ground', 'i', 0x50), ('flags', 'B', 0x56),
          *slot('state', 0xf0), *slot('gravity_state', 0x120), ('frame_id', 'i', 0x140), ('animation', 'H', 0x144),
          ('anim_speed', 'H', 0x148), ('ani_frames', 'H', 0x190), ('input_left', 'i', 0x2b0), ('input_right', 'i', 0x2b4),
          ('jump_hold', 'i', 0x2bc), ('hammer_timer', 'i', 0x3b4), ('hammer_flag', 'B', 0x3b8)]
N = len(LAYOUT)
GET = '\n'.join(f'    p.{n} = ({CTYPE[f]})v[{i}];' for i, (n, f, _) in enumerate(LAYOUT))
PUT = '\n'.join(f'    v[{i}] = (long long)p.{n};' for i, (n, _, _) in enumerate(LAYOUT))
WRAPPER = r'''
#include "player_hammer.hpp"
using namespace s3k_player;
struct Log { int n; long long e[16][5]; };
static void add(Log* l, long long a, long long b, long long c, long long d, long long e) {
    if (l->n < 16) { long long* x = l->e[l->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; x[4]=e; }
    ++l->n;
}
struct Eng {
    Log* log;
    void air_control(HammerPlayer&) { add(log, 11, 0, 0, 0, 0); }
    void set_animation(HammerPlayer& p, std::uint16_t af, std::uint16_t a, bool force, std::int32_t frame) {
        add(log, 1, af, a, force, frame);
        if (p.animation != a || force) {
            p.animation = a; p.frame_id = frame; p.anim_speed = (std::uint16_t)((a * 37 + 5) & 0xff);
        }
    }
    std::int32_t play_sfx(std::uint16_t sfx) { add(log, 3, sfx, 0, 0xff, 0); return 0; }
    void stop_sfx(std::uint16_t sfx) { add(log, 8, sfx, 0, 0, 0); }
};
extern "C" void step(int which, long long* v, const int* sc, Log* log) {
    HammerPlayer p;
%s
    Eng e{log};
    HammerScene s;
    s.floor_mode = (unsigned char)sc[0]; s.flags_c2cb4 = (unsigned)sc[1];
    s.sfx_charge = (unsigned short)sc[2]; s.sfx_slam = (unsigned short)sc[3];
    if (which == 0) state_hammer_drop(p, s, e);
    else state_hammer_rush(p, s, e);
%s
}
''' % (GET, PUT)


def build_lib(tmp):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(WRAPPER)
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-fwrapv', '-Wall', '-Wextra', '-Werror', '-shared',
                    '-fPIC', f'-I{ROOT}', str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    dll.step.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.c_longlong), ctypes.POINTER(ctypes.c_int), ctypes.POINTER(Log)]
    return dll


class HammerEmu(GlideEmu):
    def __init__(self, exe):
        super().__init__(exe)
        mu = self.mu
        data = Path(exe).read_bytes()
        for lo in (0x1401e3000, 0x1401ea000):
            try:
                mu.mem_map(lo, 0x1000, UC_PROT_ALL)
                mu.mem_write(lo, data[CODE_FILE + lo - CODE_VA:CODE_FILE + lo + 0x1000 - CODE_VA])
            except UcError:
                pass   # already mapped by a base class


def rnd(r, which):
    timer = r.choice([0, 1, 18, 19, 20, 21, 58, 59, 60, 61, -1, r.randint(-5, 80)])
    v = dict(angle=r.choice([0, 0x40, 0x41, 0x42, 0x80, 0xbf, 0xc0, 0xc1, 0x100, -1, r.randint(0, 255), r.randint(-2**31, 2**31 - 1)]),
             ground_speed=r.choice([0, 0, 1, -1, 0x60000, -0x60000, r.randint(-0x100000, 0x100000)]),
             on_ground=r.choice([0, 0, 1, 2]), flags=r.choice([0, 1, 2, 3, 4, 5, r.randint(0, 255)]),
             **{'state.callback': r.choice(STATES), 'state.timer': r.choice([0, 2]), 'state.priority': r.choice([0, 0, 1, 0xff])},
             **{'gravity_state.callback': r.choice([0x1e31e0, 0x1e31a0, 0]), 'gravity_state.timer': 0,
                'gravity_state.priority': r.choice([0, 0, 1, 0xff])},
             frame_id=r.randint(-2, 9), animation=r.choice([0x46, 0x47, r.randint(0, 0x60)]), anim_speed=r.randint(0, 0xffff),
             ani_frames=r.randint(0, 0xffff), input_left=r.choice([0, 0, 1, 2]), input_right=r.choice([0, 0, 1, 2]),
             jump_hold=r.choice([0, 1, 1, 2]), hammer_timer=timer, hammer_flag=r.choice([0, 1, 1, 2]))
    sc = [r.choice([0, 0, 1, 2, 2, 3]), r.choice([0, 0x10, 0xffffffef, r.randint(0, 2**31 - 1)]),
          r.randint(0, 0xffff), r.randint(0, 0xffff)]
    return v, sc


def main(exe, iterations):
    r = random.Random(0x48414d52)
    emu = HammerEmu(exe)
    names = list(ROUTINES)
    bad = {n: 0 for n in names}
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        for it in range(2 * iterations):
            which = it % 2
            v, sc = rnd(r, which)

            def pre(mu):
                mu.mem_write(emu.SCENE + 0xc2cb4, struct.pack('<I', sc[1] & 0xffffffff))
                mu.mem_write(STATIC + 0x1258, struct.pack('<H', sc[2]))
                mu.mem_write(STATIC + 0x128c, struct.pack('<H', sc[3]))
            want = run_emu(emu, ROUTINES[names[which]], LAYOUT, v, sc[0], 0, pre=pre)
            log = Log()
            arr = (ctypes.c_longlong * N)(*[v[n] for n, _, _ in LAYOUT])
            dll.step(which, arr, (ctypes.c_int * len(sc))(*[x - 2**32 if x >= 2**31 else x for x in sc]), ctypes.byref(log))
            got = {n: arr[k] & ((1 << 64) - 1) if f == 'Q' else arr[k] for k, (n, f, _) in enumerate(LAYOUT)}
            got['calls'] = [tuple(log.e[k]) for k in range(min(log.n, 16))]
            compare(bad, names[which], v, want, got)
        for name, b in bad.items():
            print(f'routine {name}: {iterations - b}/{iterations} identical')
        return 1 if any(bad.values()) else 0


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 50000))
