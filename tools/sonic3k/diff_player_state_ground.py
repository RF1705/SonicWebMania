#!/usr/bin/env python3
"""Differential test of player_state_ground.hpp against the original routines.

State_Ground (RVA 0x1ea160) runs in the Unicorn emulator with its callees replaced by
logging stubs (rotation 0x1e5530, ground movement 0x1dec10, ground animation 0x1e0e00, jump
0x1ddbb0, roll 0x1de460; the first two and the jump are verified by their own tests). The
movement stub sets a new ground speed and the jump stub a jumping flag, so the test also
checks which values State_Ground reads after those calls. The roll start 0x1de460 is then
compared directly. Reuses the setup of diff_player_jump.py.

    python3 diff_player_state_ground.py /path/to/SonicOrigins.exe [iterations]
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

from diff_player_ground import BASE, CODE_FILE, CODE_VA, ROOT
from diff_player_jump import LINK, STATIC, JumpEmu
from diff_player_state_air import Log

STATE_GROUND, ROLL = 0x1401ea160, 0x1401de460
CALLEES = {0x1401e5530: 10, 0x1401dec10: 11, 0x1401e0e00: 12, 0x1401ddbb0: 13, 0x1401de460: 14}
STATES = [0, 0x1ea160, 0x1e74e0, 0x1eb2f0, 0x1eba50, 0x1e63a0, 0x123450]
CTYPE = {'i': 'std::int32_t', 'B': 'std::uint8_t', 'H': 'std::uint16_t', 'Q': 'std::uint64_t'}

GROUND = [
    ('angle', 'i', 0x28), ('ground_speed', 'i', 0x34), ('on_ground', 'i', 0x50), ('collision_mode', 'B', 0x5a),
    ('state.callback', 'Q', 0xf0), ('state.timer', 'i', 0xf8), ('state.priority', 'B', 0xff),
    ('gravity_state.callback', 'Q', 0x120), ('gravity_state.timer', 'i', 0x128), ('gravity_state.priority', 'B', 0x12f),
    ('frame_id', 'i', 0x140), ('animation', 'H', 0x144), ('anim_speed', 'H', 0x148), ('ani_frames', 'H', 0x190),
    ('field_1ac', 'i', 0x1ac), ('field_1b0', 'i', 0x1b0), ('push', 'i', 0x1d8), ('swap_inputs', 'i', 0x1e4),
    ('jumping', 'i', 0x1f0), ('field_36c', 'i', 0x36c), ('field_370', 'i', 0x370), ('input_up', 'i', 0x2a8),
    ('input_down', 'i', 0x2ac), ('input_left', 'i', 0x2b0), ('input_right', 'i', 0x2b4), ('jump_press', 'i', 0x2b8),
]
ROLLL = [
    ('x', 'i', 0x8), ('y', 'i', 0xc), ('collision_mode', 'B', 0x5a),
    ('state.callback', 'Q', 0xf0), ('state.timer', 'i', 0xf8), ('state.priority', 'B', 0xff),
    ('frame_id', 'i', 0x140), ('animation', 'H', 0x144), ('anim_speed', 'H', 0x148), ('ani_frames', 'H', 0x190),
    ('push', 'i', 0x1d8), ('jump_offset', 'i', 0x214),
]


def unpack(layout, base):
    return '\n'.join(f'    p.{n} = ({CTYPE[f]})v[{base + i}];' for i, (n, f, _) in enumerate(layout))


def pack(layout, base):
    return '\n'.join(f'    v[{base + i}] = (long long)p.{n};' for i, (n, _, _) in enumerate(layout))


NG, NR = len(GROUND), len(ROLLL)
WRAPPER = '''
#include "player_state_ground.hpp"
using namespace s3k_player;
struct Log { int n; long long e[16][5]; };
static void add(Log* l, long long a, long long b, long long c, long long d, long long e) {
    if (l->n < 16) { long long* x = l->e[l->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; x[4]=e; }
    ++l->n;
}
struct Eng {
    Log* log; int speed_after; int jumping_after;
    template <class P> void set_animation(P& p, std::uint16_t af, std::uint16_t a, bool force, std::int32_t frame) {
        add(log, 1, af, a, force, frame);
        if (p.animation != a || force) {
            p.animation = a; p.frame_id = frame; p.anim_speed = (std::uint16_t)((a * 37 + 5) & 0xff);
        }
    }
    void play_sfx(std::uint16_t sfx) { add(log, 3, sfx, 0, 0xff, 0); }
    void smooth_rotation(GroundStatePlayer&) { add(log, 10, 0, 0, 0, 0); }
    void ground_movement(GroundStatePlayer& p) { add(log, 11, 0, 0, 0, 0); p.ground_speed = speed_after; }
    void ground_animation(GroundStatePlayer&) { add(log, 12, 0, 0, 0, 0); }
    void jump_start(GroundStatePlayer& p) { add(log, 13, 0, 0, 0, 0); p.jumping = jumping_after; }
    void roll_start(GroundStatePlayer&) { add(log, 14, 0, 0, 0, 0); }
};
extern "C" void ground(long long* v, int floor_mode, int sfx, int speed_after, int jumping_after, Log* log) {
    GroundStatePlayer p;
%s
    Eng e{log, speed_after, jumping_after};
    state_ground(p, (unsigned char)floor_mode, (unsigned short)sfx, e);
%s
}
extern "C" void roll(long long* v, Log* log) {
    RollPlayer p;
%s
    p.has_linked = v[%d] != 0; p.linked_c4 = (int)v[%d];
    Eng e{log, 0, 0};
    roll_start(p, e);
%s
    v[%d] = p.linked_c4;
}
''' % (unpack(GROUND, 0), pack(GROUND, 0), unpack(ROLLL, 0), NR, NR + 1, pack(ROLLL, 0), NR + 1)


def build_lib(tmp):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(WRAPPER)
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-fwrapv', '-Wall', '-Wextra', '-Werror', '-shared',
                    '-fPIC', f'-I{ROOT}', str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    ll = ctypes.POINTER(ctypes.c_longlong)
    dll.ground.argtypes = [ll, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.POINTER(Log)]
    dll.roll.argtypes = [ll, ctypes.POINTER(Log)]
    return dll


class GroundEmu(JumpEmu):
    def __init__(self, exe, stub_callees):
        super().__init__(exe)
        mu = self.mu
        data = Path(exe).read_bytes()
        lo, hi = 0x1401ea000, 0x1401eb000
        mu.mem_map(lo, hi - lo, UC_PROT_ALL)
        mu.mem_write(lo, data[CODE_FILE + lo - CODE_VA:CODE_FILE + hi - CODE_VA])
        self.speed_after = self.jumping_after = 0
        if stub_callees:
            for va in CALLEES:
                mu.mem_write(va, b'\xc3')
                mu.hook_add(UC_HOOK_CODE, self.on_callee, begin=va, end=va)

    def on_callee(self, mu, address, size, _):
        kind = CALLEES[address]
        self.log.append((kind, 0, 0, 0, 0))
        if kind == 11:
            mu.mem_write(self.PLAYER + 0x34, struct.pack('<i', self.speed_after))
        elif kind == 13:
            mu.mem_write(self.PLAYER + 0x1f0, struct.pack('<i', self.jumping_after))


def run_emu(emu, entry, layout, v, fm, pre=None, post=None):
    fields = {n: (off, fmt) for n, fmt, off in layout}
    ev = {n: (x + BASE if n.endswith('callback') and x else x) for n, x in v.items() if n in fields}
    emu.log = []
    out = emu.run(entry, ev, fm, 0, fields=fields, pre=pre, post=post)
    out = {n: (x - BASE if n.endswith('callback') and x else x) for n, x in out.items()}
    out['calls'] = emu.log
    return out


def run_cxx(fn, layout, v, extra, *args):
    names = [n for n, _, _ in layout]
    arr = (ctypes.c_longlong * (len(names) + len(extra)))(*[v[n] for n in names], *extra)
    log = Log()
    fn(arr, *args, ctypes.byref(log))
    got = {n: arr[i] & ((1 << 64) - 1) if f == 'Q' else arr[i] for i, (n, f, _) in enumerate(layout)}
    got['calls'] = [tuple(log.e[i]) for i in range(min(log.n, 16))]
    return got, arr


def speed(r):
    return r.choice([0, 0, 1, -1, 0x10000, -0x10000, 0xffff, -0xffff, 0x10001, -0x10001, 0x20000, -0x20000,
                     0x1ffff, -0x1ffff, r.randint(-0x80000, 0x80000), -2**31])


def rnd_ground(r):
    v = dict(angle=r.choice([0, 0x80, 0x20, 0x1f, 0xe0, 0xe1, 0x21, 0x5f, 0x60, 0x61, 0x9f, 0xa0, 0xa1, 0xdf,
                             r.randint(0, 255), r.randint(-300, 600)]),
             ground_speed=speed(r), on_ground=r.choice([1, 1, 1, 1, 0, 2]), collision_mode=r.choice([0, 0, 1, 2, 3, 4]),
             frame_id=r.randint(-2, 9), animation=r.choice([0, 3, 4, 15, r.randint(0, 60)]), anim_speed=r.randint(0, 0xffff),
             ani_frames=r.randint(0, 0xffff), field_1ac=r.randint(-9, 9), field_1b0=r.randint(-9, 9),
             push=r.randint(-40, 40), swap_inputs=r.choice([0, 0, 1]), jumping=r.choice([0, 1]),
             field_36c=r.choice([0, 0, 1]), field_370=r.choice([0, 0, 1]),
             input_up=r.choice([0, 0, 1, 2]), input_down=r.choice([0, 0, 1, 2]), input_left=r.choice([0, 0, 1, 2]),
             input_right=r.choice([0, 0, 1, 2]), jump_press=r.choice([0, 0, 0, 1, 2]))
    for slot, cbs in (('state', STATES), ('gravity_state', [0, 0x1e31a0, 0x1e31e0])):
        v[slot + '.callback'] = r.choice(cbs) if r.random() < 0.3 else (0x1ea160 if slot == 'state' else 0x1e31a0)
        v[slot + '.timer'] = r.choice([0, 0, 2])
        v[slot + '.priority'] = r.choice([0, 0, 0, 1, 0xff])
    return v


def rnd_roll(r):
    v = dict(x=r.randint(-2**31, 2**31 - 1), y=r.randint(-2**31, 2**31 - 1), collision_mode=r.choice([0, 1, 2, 3, 4, 200]),
             frame_id=r.randint(-2, 9), animation=r.choice([15, 0, r.randint(0, 60)]), anim_speed=r.randint(0, 0xffff),
             ani_frames=r.randint(0, 0xffff), push=r.randint(-40, 40),
             jump_offset=r.choice([0x50000, 0x10000, r.randint(-2**31, 2**31 - 1)]))
    v['state.callback'] = r.choice(STATES)
    v['state.timer'] = r.randint(-2, 2)
    v['state.priority'] = r.choice([0, 0, 1, 0xff])
    return v


def main(exe, iterations):
    r = random.Random(0x47524e44)
    emu, roll_emu = GroundEmu(exe, True), GroundEmu(exe, False)
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        bad = 0
        for _ in range(iterations):
            v = rnd_ground(r)
            fm = r.choice([0, 0, 0, 1, 2, 3, 4])
            sfx = r.randint(0, 0xffff)
            emu.speed_after = speed(r) if r.random() < 0.5 else v['ground_speed']
            emu.jumping_after = r.choice([0, 1])

            def pre(mu):
                mu.mem_write(STATIC + 0x124e, struct.pack('<H', sfx))
            want = run_emu(emu, STATE_GROUND, GROUND, v, fm, pre=pre)
            got, _ = run_cxx(dll.ground, GROUND, v, [], fm, sfx, emu.speed_after, emu.jumping_after)
            if got != want:
                bad += 1
                if bad <= 3:
                    diff = {n: (v.get(n), want[n], got[n]) for n in want if want[n] != got[n]}
                    print(f'MISMATCH state_ground floor_mode={fm} speed_after={emu.speed_after}: {diff}')
        print(f'routine state_ground: {iterations - bad}/{iterations} identical')
        bad_roll = 0
        for _ in range(iterations):
            v = rnd_roll(r)
            linked, c4 = r.random() < 0.5, r.randint(-9, 9)

            def pre(mu):
                mu.mem_write(roll_emu.PLAYER + 0x130, struct.pack('<Q', LINK if linked else 0))
                mu.mem_write(LINK + 0xc4, struct.pack('<i', c4))
            link = {}

            def post(mu):
                link['c4'] = struct.unpack('<i', bytes(mu.mem_read(LINK + 0xc4, 4)))[0]
            want = run_emu(roll_emu, ROLL, ROLLL, v, 0, pre=pre, post=post)
            want['linked_c4'] = link['c4']
            got, arr = run_cxx(dll.roll, ROLLL, v, [int(linked), c4])
            got['linked_c4'] = arr[len(ROLLL) + 1]
            if got != want:
                bad_roll += 1
                if bad_roll <= 3:
                    diff = {n: (v.get(n), want[n], got[n]) for n in want if want[n] != got[n]}
                    print(f'MISMATCH roll_start: {diff}')
        print(f'routine roll_start: {iterations - bad_roll}/{iterations} identical')
        return 1 if bad or bad_roll else 0


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 50000))
