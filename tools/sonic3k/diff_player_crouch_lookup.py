#!/usr/bin/env python3
"""Differential test of player_crouch_lookup.hpp against the original routines.

State_Crouch (RVA 0x1e74e0) and State_LookUp (0x1eb2f0) run in the Unicorn emulator with the
original slot helpers. Logging stubs replace the ground movement 0x1dec10 (it logs the inputs
and animator speed it sees and writes a new frame, so the test checks which values are read
after the call), the jump
start 0x1ddbb0, State_Ground 0x1ea160 and the callback in the +0x2d8 slot; engine stubs stand
in for CreateEntity (+0x70), SetSpriteAnimation (+0x388) and PlaySfx (+0x4d0).

    python3 diff_player_crouch_lookup.py /path/to/SonicOrigins.exe [iterations]
"""
import ctypes
import os
import random
import struct
import sys
import subprocess
import tempfile
from pathlib import Path

from unicorn import UC_HOOK_CODE, UC_PROT_ALL
from unicorn.unicorn import UcError

from diff_player_ground import BASE, CODE_FILE, CODE_VA, ROOT
from diff_player_ground_animation import DUST, DUST_CLASS
from diff_player_jump import LINK, STATIC
from diff_player_roll_spindash import RollEmu, compare, run_emu, slot, slot_values
from diff_player_state_air import Log

CROUCH, LOOKUP = 0x1401e74e0, 0x1401eb2f0
UP_JUMP = 0x1e31d0   # stands in for a callback in the +0x2d8 slot
STUBS = {0x1401dec10: 12, 0x1401ddbb0: 13, 0x1401ea160: 16, BASE + UP_JUMP: 17}
STATES = [0, 0x1ea160, 0x1e74e0, 0x1eb2f0, 0x1ebb40, 0x123450]
CTYPE = {'i': 'std::int32_t', 'B': 'std::uint8_t', 'H': 'std::uint16_t', 'Q': 'std::uint64_t'}
LAYOUT = [('x', 'i', 0x8), ('y', 'i', 0xc), ('rotation', 'i', 0x30), ('ground_speed', 'i', 0x34),
          ('draw_group', 'B', 0x57), *slot('state', 0xf0), *slot('air_state', 0x100), *slot('gravity_state', 0x120),
          ('frame_id', 'i', 0x140), ('animation', 'H', 0x144), ('anim_speed', 'H', 0x148), ('ani_frames', 'H', 0x190),
          ('look_timer', 'i', 0x1ac), ('charge', 'i', 0x1b4), ('charge_count', 'i', 0x1b8), ('swap_inputs', 'i', 0x1e4),
          ('input_up', 'i', 0x2a8), ('input_down', 'i', 0x2ac), ('input_left', 'i', 0x2b0), ('input_right', 'i', 0x2b4),
          ('jump_press', 'i', 0x2b8), *slot('up_jump', 0x2d8), ('field_36c', 'i', 0x36c)]
N = len(LAYOUT)
GET = '\n'.join(f'    p.{n} = ({CTYPE[f]})v[{i}];' for i, (n, f, _) in enumerate(LAYOUT))
PUT = '\n'.join(f'    v[{i}] = (long long)p.{n};' for i, (n, _, _) in enumerate(LAYOUT))
WRAPPER = r'''
#include "player_crouch_lookup.hpp"
using namespace s3k_player;
struct Log { int n; long long e[16][5]; };
static void add(Log* l, long long a, long long b, long long c, long long d, long long e) {
    if (l->n < 16) { long long* x = l->e[l->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; x[4]=e; }
    ++l->n;
}
struct Eng {
    Log* log; int frame_after; SpindashDust dust;
    template <class P> void set_animation(P& p, std::uint16_t af, std::uint16_t a, bool force, std::int32_t frame) {
        add(log, 1, af, a, force, frame);
        if (p.animation != a || force) {
            p.animation = a; p.frame_id = frame; p.anim_speed = (std::uint16_t)((a * 37 + 5) & 0xff);
        }
    }
    void ground_movement(CrouchPlayer& p) {
        add(log, 12, p.input_left, p.input_right, p.anim_speed, 0); p.frame_id = frame_after;
    }
    void jump_start(CrouchPlayer&) { add(log, 13, 0, 0, 0, 0); }
    void state_ground(CrouchPlayer&) { add(log, 16, 0, 0, 0, 0); }
    void run_state(CrouchPlayer&, std::uint64_t) { add(log, 17, 0, 0, 0, 0); }
    SpindashDust& spawn_spindash_dust(CrouchPlayer&, std::uint16_t cls, std::int32_t x, std::int32_t y) {
        add(log, 4, cls, 1, x, y); return dust;
    }
    std::int32_t play_sfx(std::uint16_t sfx) { add(log, 3, sfx, 0, 0xff, 0); return 0; }
};
extern "C" void step(int which, long long* v, const int* scene, int frame_after, Log* log) {
    CrouchPlayer p;
%s
    p.has_linked = v[%d] != 0; p.camera_offset = (int)v[%d];
    Eng e{log, frame_after, {}};
    e.dust.state.callback = (std::uint64_t)v[%d]; e.dust.state.timer = (int)v[%d]; e.dust.state.priority = (unsigned char)v[%d];
    e.dust.draw_group = (unsigned char)v[%d];
    CrouchScene s; s.floor_mode = (unsigned char)scene[0]; s.look_delay = (short)scene[1]; s.look_limit = (short)scene[2];
    s.sfx_charge = (unsigned short)scene[3]; s.dust_class = (unsigned short)scene[4]; s.dust_frames = (unsigned short)scene[5];
    if (which == 0) state_crouch(p, s, e); else state_lookup(p, s, e);
%s
    v[%d] = p.camera_offset;
    v[%d] = (long long)e.dust.state.callback; v[%d] = e.dust.state.timer; v[%d] = e.dust.state.priority;
    v[%d] = e.dust.draw_group;
}
''' % (GET, N, N + 1, N + 2, N + 3, N + 4, N + 5, PUT, N + 1, N + 2, N + 3, N + 4, N + 5)


def build_lib(tmp):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(WRAPPER)
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-fwrapv', '-Wall', '-Wextra', '-Werror', '-shared',
                    '-fPIC', f'-I{ROOT}', str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    ll, ip = ctypes.POINTER(ctypes.c_longlong), ctypes.POINTER(ctypes.c_int)
    dll.step.argtypes = [ctypes.c_int, ll, ip, ctypes.c_int, ctypes.POINTER(Log)]
    return dll


class CrouchEmu(RollEmu):
    def __init__(self, exe):
        super().__init__(exe, {})
        data = Path(exe).read_bytes()
        for lo in (0x1401e7000, 0x1401ea000):
            try:
                self.mu.mem_map(lo, 0x1000, UC_PROT_ALL)
                self.mu.mem_write(lo, data[CODE_FILE + lo - CODE_VA:CODE_FILE + lo + 0x1000 - CODE_VA])
            except UcError:
                pass   # already mapped by a base class
        self.stubs = STUBS
        for va in STUBS:
            self.mu.mem_write(va, b'\xc3')
            self.mu.hook_add(UC_HOOK_CODE, self.on_callee, begin=va, end=va)
        self.frame_after = 0

    def on_callee(self, mu, address, size, _):
        kind = self.stubs[address]
        if kind == 12:   # inputs and animator speed as seen by the movement; it then changes the frame
            left, right = struct.unpack('<ii', bytes(mu.mem_read(self.PLAYER + 0x2b0, 8)))
            speed = struct.unpack('<H', bytes(mu.mem_read(self.PLAYER + 0x148, 2)))[0]
            self.log.append((kind, left, right, speed, 0))
            mu.mem_write(self.PLAYER + 0x140, struct.pack('<i', self.frame_after))
        else:
            self.log.append((kind, 0, 0, 0, 0))


def main(exe, iterations):
    r = random.Random(0x43524f55)
    emu = CrouchEmu(exe)
    bad = {'state_crouch': 0, 'state_lookup': 0}
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        for i in range(2 * iterations):
            which = i & 1
            v = dict(x=r.randint(-2**31, 2**31 - 1), y=r.randint(-2**31, 2**31 - 1), rotation=r.randint(-3, 300),
                     ground_speed=r.randint(-0x80000, 0x80000), draw_group=r.randint(0, 255),
                     frame_id=r.choice([0, 1, 4, 5, r.randint(-2, 9)]), animation=r.choice([0, 3, 4, 20, r.randint(0, 60)]),
                     anim_speed=r.randint(0, 0xffff), ani_frames=r.randint(0, 0xffff),
                     look_timer=r.choice([0, 0x3b, 0x3c, 0x3d, 0x77, 0x78, 0x79, -1, r.randint(-5, 200)]),
                     charge=r.randint(-9, 0x90000), charge_count=r.randint(-2, 12), swap_inputs=r.choice([0, 0, 1, 2]),
                     input_up=r.choice([0, 1, 1, 2]), input_down=r.choice([0, 1, 1, 2]), input_left=r.choice([0, 1, 2]),
                     input_right=r.choice([0, 1, 2]), jump_press=r.choice([0, 1, 1, 2]), field_36c=r.choice([0, 0, 1]),
                     **slot_values(r, 'state', STATES), **slot_values(r, 'air_state', [0, 0x1e63a0, 0x123450]),
                     **slot_values(r, 'gravity_state', [0, 0x1e31a0, 0x1e31e0]), **slot_values(r, 'up_jump', [0, UP_JUMP]))
            emu.frame_after = r.choice([0, 0, 1, 4, 5, r.randint(-2, 9)])
            fm = r.choice([0, 0, 1, 2, 3])
            limit = r.choice([0x60, 0x58, 1, 0, -4, r.randint(-0x8000, 0x7fff)])
            scene = [fm, r.choice([0x78, 0x3c, 0, -1, r.randint(-0x8000, 0x7fff)]), limit, r.randint(0, 0xffff),
                     r.randint(0, 0xffff), r.randint(0, 0xffff)]
            linked = r.random() < 0.7
            lim = 0x60 if which == 0 else limit
            cam = r.choice([0, lim, lim - 1, lim - 2, lim + 1, -lim, -lim + 1, -lim - 1, -lim + 2, r.randint(-0x200, 0x200)])
            dust = (r.choice([0, 0x123450]), r.randint(-2, 2), r.choice([0, 0, 1, 0xff]), r.randint(0, 255))

            def pre(mu):
                mu.mem_write(emu.PLAYER + 0x130, struct.pack('<Q', LINK if linked else 0))
                mu.mem_write(LINK + 0xb0, struct.pack('<i', cam))
                mu.mem_write(DUST, bytes(0x100))
                mu.mem_write(DUST + 0x57, bytes([dust[3]]))
                mu.mem_write(DUST + 0x60, struct.pack('<QiBBBB', dust[0] + BASE if dust[0] else 0, dust[1], 0, 0, 0, dust[2]))
                mu.mem_write(STATIC + 0x12c4, struct.pack('<hh', scene[1], scene[2]))
                mu.mem_write(STATIC + 0x1250, struct.pack('<H', scene[3]))
                mu.mem_write(DUST_CLASS, struct.pack('<HHH', scene[4], 0, scene[5]))
            extra = {}

            def post(mu):
                extra['cam'] = struct.unpack('<i', bytes(mu.mem_read(LINK + 0xb0, 4)))[0] if linked else cam
                cb, t, _, _, _, pr = struct.unpack('<QiBBBB', bytes(mu.mem_read(DUST + 0x60, 16)))
                extra['dust'] = (cb - BASE if cb else 0, t, pr, mu.mem_read(DUST + 0x57, 1)[0])
            want = run_emu(emu, LOOKUP if which else CROUCH, LAYOUT, v, fm, pre=pre, post=post)
            want['cam'], want['dust'] = extra['cam'], extra['dust']
            log = Log()
            names = [n for n, _, _ in LAYOUT]
            arr = (ctypes.c_longlong * (N + 6))(*[v[n] for n in names], int(linked), cam, *dust)
            dll.step(which, arr, (ctypes.c_int * 6)(*scene), emu.frame_after, ctypes.byref(log))
            got = {n: arr[k] & ((1 << 64) - 1) if f == 'Q' else arr[k] for k, (n, f, _) in enumerate(LAYOUT)}
            got['calls'] = [tuple(log.e[k]) for k in range(min(log.n, 16))]
            got['cam'] = arr[N + 1]
            got['dust'] = (arr[N + 2] & ((1 << 64) - 1), arr[N + 3], arr[N + 4], arr[N + 5])
            compare(bad, 'state_lookup' if which else 'state_crouch', v, want, got)
        for name, b in bad.items():
            print(f'routine {name}: {iterations - b}/{iterations} identical')
        return 1 if any(bad.values()) else 0


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 50000))
