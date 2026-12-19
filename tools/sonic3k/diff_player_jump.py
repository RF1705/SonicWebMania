#!/usr/bin/env python3
"""Differential test of player_jump_logic.hpp against the original jump start.

Runs RVA 0x1ddbb0 (jump start, with the state-slot setter 0x1400ad920) of your local
SonicOrigins.exe in the Unicorn emulator on random player states and compares every field,
plus the order and arguments of the engine calls (SetSpriteAnimation API +0x388, PlaySfx
API +0x4d0), with the core. Reuses the setup of diff_player_state_air.py.

    python3 diff_player_jump.py /path/to/SonicOrigins.exe [iterations]
"""
import ctypes
import os
import random
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from unicorn import UC_HOOK_CODE, UC_PROT_ALL
from unicorn.x86_const import UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8

from diff_player_ground import BASE, CODE_FILE, CODE_VA, COS, ROOT, SIN
from diff_player_state_air import Log, StateAirEmu

JUMP = 0x1401ddbb0
STATIC = 0x370000000           # stands in for the Player static object (0x143db5958)
LINK = 0x360000000
STATES = [0, 0x1ea160, 0x1eba50, 0x1e63a0, 0x1ebb40, 0x123450]

LAYOUT = [
    ('y', 'i', 0xc), ('vx', 'i', 0x18), ('vy', 'i', 0x1c), ('angle', 'i', 0x28), ('ground_speed', 'i', 0x34),
    ('on_ground', 'i', 0x50), ('collision_mode', 'B', 0x5a), ('field_5e', 'B', 0x5e),
    ('field_78', 'i', 0x78), ('field_7c', 'i', 0x7c),
    ('state.callback', 'Q', 0xf0), ('state.timer', 'i', 0xf8), ('state.priority', 'B', 0xff),
    ('frame_id', 'i', 0x140), ('animation', 'H', 0x144), ('anim_speed', 'H', 0x148), ('ani_frames', 'H', 0x190),
    ('character_id', 'i', 0x1a8), ('field_1cc', 'i', 0x1cc), ('skid_timer', 'i', 0x1d4), ('jumping', 'i', 0x1f0),
    ('field_20c', 'i', 0x20c), ('jump_offset', 'i', 0x214), ('jump_strength', 'i', 0x248),
    ('control_lock', 'i', 0x2a4), ('apply_jump_cap', 'i', 0x2c0), ('jump_ability', 'i', 0x2c4),
]
FIELDS = {n: (off, fmt) for n, fmt, off in LAYOUT}
NAMES = [n for n, _, _ in LAYOUT]
CTYPE = {'i': 'std::int32_t', 'B': 'std::uint8_t', 'H': 'std::uint16_t', 'Q': 'std::uint64_t'}
EXTRA = ['has_linked', 'linked_b8', 'linked_bc']

WRAPPER = '''
#include "player_jump_logic.hpp"
using namespace s3k_player;
struct Log { int n; long long e[16][5]; };
static void add(Log* l, long long a, long long b, long long c, long long d, long long e) {
    if (l->n < 16) { long long* x = l->e[l->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; x[4]=e; }
    ++l->n;
}
static int S[256], C[256];
struct Eng {
    Log* log;
    std::int32_t sin256(std::int32_t a) { return S[a & 255]; }
    std::int32_t cos256(std::int32_t a) { return C[a & 255]; }
    void set_animation(JumpPlayer& p, std::uint16_t af, std::uint16_t a, bool force, std::int32_t frame) {
        add(log, 1, af, a, force, frame);
        if (p.animation != a || force) {
            p.animation = a; p.frame_id = frame; p.anim_speed = (std::uint16_t)((a * 37 + 5) & 0xff);
        }
    }
    void play_sfx(std::uint16_t sfx) { add(log, 3, sfx, 0, 0xff, 0); }
};
extern "C" void set_tables(const int* s, const int* c) { for (int i = 0; i < 256; ++i) { S[i] = s[i]; C[i] = c[i]; } }
extern "C" void run(long long* v, int floor_mode, int sfx, Log* log) {
    JumpPlayer p;
%s
    p.has_linked = v[%d] != 0; p.linked_b8 = (int)v[%d]; p.linked_bc = (int)v[%d];
    Eng e{log};
    jump_start(p, (unsigned char)floor_mode, (unsigned short)sfx, e);
%s
    v[%d] = p.linked_b8; v[%d] = p.linked_bc;
}
''' % ('\n'.join(f'    p.{n} = ({CTYPE[f]})v[{i}];' for i, (n, f, _) in enumerate(LAYOUT)),
       len(NAMES), len(NAMES) + 1, len(NAMES) + 2,
       '\n'.join(f'    v[{i}] = (long long)p.{n};' for i, (n, _, _) in enumerate(LAYOUT)),
       len(NAMES) + 1, len(NAMES) + 2)


def build_lib(tmp):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(WRAPPER)
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-fwrapv', '-Wall', '-Wextra', '-Werror', '-shared',
                    '-fPIC', f'-I{ROOT}', str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    arr = ctypes.c_int * 256
    dll.set_tables(arr(*SIN), arr(*COS))
    dll.run.argtypes = [ctypes.POINTER(ctypes.c_longlong), ctypes.c_int, ctypes.c_int, ctypes.POINTER(Log)]
    return dll


class JumpEmu(StateAirEmu):
    def __init__(self, exe):
        super().__init__(exe)
        mu = self.mu
        data = Path(exe).read_bytes()
        lo, hi = 0x1401dd000, 0x1401de000
        mu.mem_map(lo, hi - lo, UC_PROT_ALL)
        mu.mem_write(lo, data[CODE_FILE + lo - CODE_VA:CODE_FILE + hi - CODE_VA])
        mu.mem_map(STATIC, 0x2000, UC_PROT_ALL)
        mu.mem_map(LINK, 0x1000, UC_PROT_ALL)
        mu.mem_write(0x143db5958, struct.pack('<Q', STATIC))
        self.sfx = self.STUBS + 0x80
        mu.mem_write(self.API + 0x4d0, struct.pack('<Q', self.sfx))
        mu.mem_write(self.sfx, b'\xc3')
        mu.hook_add(UC_HOOK_CODE, self.on_sfx, begin=self.sfx, end=self.sfx)

    def on_sfx(self, mu, address, size, _):
        self.log.append((3, mu.reg_read(UC_X86_REG_RCX) & 0xffff, mu.reg_read(UC_X86_REG_RDX) & 0xffffffff,
                         mu.reg_read(UC_X86_REG_R8) & 0xff, 0))


def rnd_state(r):
    strength = r.choice([0x68000, 0x60000, 0x38000, r.randint(0, 0x100000), r.randint(-2**31, 2**31 - 1)])
    gs = r.choice([0, r.randint(-0x100000, 0x100000), r.randint(-0x200000, 0x200000), 0x5ffff, 0x60000,
                   -0x60000, 0x5fff * 0x10 + 1, r.randint(-2**31, 2**31 - 1), -2**31, 0xf0000, 0x10f000])
    v = dict(y=r.randint(-2**31, 2**31 - 1), vx=r.randint(-9, 9), vy=r.randint(-9, 9), angle=r.choice([r.randint(0, 255), r.randint(-600, 600)]),
             ground_speed=gs, on_ground=r.choice([0, 1]), collision_mode=r.choice([0, 0, 1, 2, 3]),
             field_5e=r.choice([0, 0, 1]), field_78=r.randint(-9, 9), field_7c=r.randint(-9, 9),
             **{'state.callback': r.choice(STATES), 'state.timer': r.randint(-3, 3), 'state.priority': r.choice([0, 0, 1, 0xff])},
             frame_id=r.randint(-3, 9), animation=r.choice([0, 15, 9, r.randint(0, 60)]), anim_speed=r.randint(0, 0xffff),
             ani_frames=r.randint(0, 0xffff), character_id=r.choice([0, 1, 2, 2, 3, 4]), field_1cc=r.choice([0, 0, 1]),
             skid_timer=r.randint(-3, 3), jumping=r.choice([0, 1]), field_20c=r.choice([0, 1, 1]),
             jump_offset=r.choice([0, 0x10000, r.randint(-2**31, 2**31 - 1)]), jump_strength=strength,
             control_lock=r.randint(-3, 30), apply_jump_cap=r.randint(-2, 2), jump_ability=r.randint(-2, 2))
    if r.random() < 0.3:   # ground speed exactly on a speed step or the 0xf0 limit
        k = r.randint(0, 0x30)
        v['ground_speed'] = (k * 0x60000 // 0xf0 + r.randint(-1, 1)) * r.choice([1, -1])
    return v


def main(exe, iterations):
    r = random.Random(0x4a554d50)
    emu = JumpEmu(exe)
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        bad = 0
        for _ in range(iterations):
            v = rnd_state(r)
            fm = r.choice([0, 0, 1, 2, 3])
            sfx = r.randint(0, 0xffff)
            linked = r.random() < 0.5
            b8, bc = r.randint(-9, 9), r.randint(-9, 9)

            def pre(mu):
                mu.mem_write(STATIC + 0x124c, struct.pack('<H', sfx))
                mu.mem_write(emu.PLAYER + 0x130, struct.pack('<Q', LINK if linked else 0))
                mu.mem_write(LINK + 0xb8, struct.pack('<ii', b8, bc))
            link = {}

            def post(mu):
                link['v'] = struct.unpack('<ii', bytes(mu.mem_read(LINK + 0xb8, 8))) if linked else (b8, bc)
            emu.log = []
            ev = dict(v)
            if ev['state.callback']:
                ev['state.callback'] += BASE
            want = emu.run(JUMP, ev, fm, 0, fields=FIELDS, pre=pre, post=post)
            if want['state.callback']:
                want['state.callback'] -= BASE
            want['linked'] = link['v']
            want['calls'] = emu.log
            arr = (ctypes.c_longlong * (len(NAMES) + 3))(*[v[n] for n in NAMES], int(linked), b8, bc)
            log = Log()
            dll.run(arr, fm, sfx, ctypes.byref(log))
            got = {n: arr[i] & ((1 << 64) - 1) if FIELDS[n][1] == 'Q' else arr[i] for i, n in enumerate(NAMES)}
            got['linked'] = (arr[len(NAMES) + 1], arr[len(NAMES) + 2])
            got['calls'] = [tuple(log.e[i]) for i in range(min(log.n, 16))]
            if got != want:
                bad += 1
                if bad <= 3:
                    diff = {n: (v.get(n), want[n], got[n]) for n in want if want[n] != got[n]}
                    print(f'MISMATCH floor_mode={fm} (input, original, cxx): {diff}')
        print(f'routine jump_start: {iterations - bad}/{iterations} identical')
        return 1 if bad else 0


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 50000))
