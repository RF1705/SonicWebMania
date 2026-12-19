#!/usr/bin/env python3
"""Differential test of player_ground_animation.hpp against the original routines.

Runs RVA 0x1e0e00 (ground animation, which calls the idle animation 0x1e1940) of your local
SonicOrigins.exe in the Unicorn emulator on random player states. Stubs stand in for
SetSpriteAnimation (API +0x388), PlaySfx (+0x4d0), CreateEntity (+0x70, the skid dust) and
ObjectTileGrip (+0x438, the ledge probes): the probes return values chosen by the test and
move the player, so the test also checks that the position is restored. Every field, the
dust entity's state slot and the order and arguments of all engine calls are compared.

    python3 diff_player_ground_animation.py /path/to/SonicOrigins.exe [iterations]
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
from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8,
                               UC_X86_REG_R9, UC_X86_REG_RSP)

from diff_player_ground import BASE, ROOT
from diff_player_jump import STATIC, JumpEmu
from diff_player_state_air import Log

ANIM = 0x1401e0e00
DUST, DUST_CLASS = 0x380000000, 0x390000000
STATES = [0x1ea160, 0x1ea160, 0x1e63a0, 0x1eba50, 0]
CTYPE = {'i': 'std::int32_t', 'B': 'std::uint8_t', 'H': 'std::uint16_t', 'Q': 'std::uint64_t'}

LAYOUT = [
    ('x', 'i', 0x8), ('y', 'i', 0xc), ('angle', 'i', 0x28), ('ground_speed', 'i', 0x34), ('flags', 'B', 0x56),
    ('collision_layers', 'B', 0x58), ('collision_plane', 'B', 0x59), ('state', 'Q', 0xf0),
    ('frame_id', 'i', 0x140), ('animation', 'H', 0x144), ('anim_speed', 'H', 0x148), ('frame_count', 'H', 0x14e),
    ('jog_threshold', 'i', 0x178), ('dash_threshold', 'i', 0x17c), ('ani_frames', 'H', 0x190),
    ('character_id', 'i', 0x1a8), ('field_1ac', 'i', 0x1ac), ('idle_timer', 'i', 0x1b0), ('skid_timer', 'i', 0x1d4),
    ('push', 'i', 0x1d8), ('swap_inputs', 'i', 0x1e4), ('field_1e8', 'i', 0x1e8), ('field_1f4', 'i', 0x1f4),
    ('acceleration', 'i', 0x224), ('balance_mask', 'i', 0x250),
    ('sensor[0]', 'i', 0x254), ('sensor[1]', 'i', 0x258), ('sensor[2]', 'i', 0x25c), ('sensor[3]', 'i', 0x260),
    ('sensor[4]', 'i', 0x264), ('sensor_depth', 'i', 0x268), ('field_36c', 'i', 0x36c),
]
FIELDS = {n: (off, fmt) for n, fmt, off in LAYOUT}
NAMES = [n for n, _, _ in LAYOUT]
N = len(NAMES)

WRAPPER = '''
#include "player_ground_animation.hpp"
using namespace s3k_player;
struct Log { int n; long long e[16][5]; };
static void add(Log* l, long long a, long long b, long long c, long long d, long long e) {
    if (l->n < 16) { long long* x = l->e[l->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; x[4]=e; }
    ++l->n;
}
struct Eng {
    Log* log; const int* grip; int grips; StateSlot dust;
    void set_animation(GroundAnimPlayer& p, std::uint16_t af, std::uint16_t a, bool force, std::int32_t frame) {
        add(log, 1, af, a, force, frame);
        if (p.animation != a || force) {
            p.animation = a; p.frame_id = frame; p.anim_speed = (std::uint16_t)((a * 37 + 5) & 0xff);
        }
    }
    void play_sfx(std::uint16_t sfx) { add(log, 3, sfx, 0, 0xff, 0); }
    StateSlot& spawn_dust(GroundAnimPlayer&, std::uint16_t cls, std::int32_t x, std::int32_t y) {
        add(log, 4, cls, 1, x, y); return dust;
    }
    std::int32_t tile_grip(GroundAnimPlayer& p, std::uint8_t layers, std::uint8_t mode, std::uint8_t plane,
                           std::int32_t xo, std::int32_t yo, std::int32_t tol) {
        add(log, 5, layers | (mode << 8) | (plane << 16), xo, yo, tol);
        p.x = (std::int32_t)((std::uint32_t)p.x + 0x10000u * (std::uint32_t)(grips + 1)); p.y -= 7;
        return grip[grips++];
    }
};
extern "C" void run(long long* v, const int* scene, const int* grip, Log* log) {
    GroundAnimPlayer p;
%s
    GroundAnimScene s; s.floor_mode = (unsigned char)scene[0]; s.flags_c2cb4 = (unsigned char)scene[1];
    s.byte_4 = (unsigned char)scene[2]; s.sfx_skid = (unsigned short)scene[3]; s.dust_class = (unsigned short)scene[4];
    Eng e{log, grip, 0, {}};
    e.dust.callback = (unsigned long long)v[%d]; e.dust.timer = (int)v[%d]; e.dust.priority = (unsigned char)v[%d];
    ground_animation(p, s, e);
%s
    v[%d] = (long long)e.dust.callback; v[%d] = e.dust.timer; v[%d] = e.dust.priority;
}
''' % ('\n'.join(f'    p.{n} = ({CTYPE[f]})v[{i}];' for i, (n, f, _) in enumerate(LAYOUT)),
       N, N + 1, N + 2,
       '\n'.join(f'    v[{i}] = (long long)p.{n};' for i, (n, _, _) in enumerate(LAYOUT)),
       N, N + 1, N + 2)


def build_lib(tmp):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(WRAPPER)
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-fwrapv', '-Wall', '-Wextra', '-Werror', '-shared',
                    '-fPIC', f'-I{ROOT}', str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    ip = ctypes.POINTER(ctypes.c_int)
    dll.run.argtypes = [ctypes.POINTER(ctypes.c_longlong), ip, ip, ctypes.POINTER(Log)]
    return dll


class AnimEmu(JumpEmu):
    def __init__(self, exe):
        super().__init__(exe)
        mu = self.mu
        for va in (self.SCENE, self.SCENE + 0xc2000, DUST, DUST_CLASS):
            mu.mem_map(va, 0x1000, UC_PROT_ALL)
        mu.mem_write(0x143db5520, struct.pack('<Q', DUST_CLASS))
        self.create, self.grip = self.STUBS + 0xa0, self.STUBS + 0xc0
        mu.mem_write(self.API + 0x70, struct.pack('<Q', self.create))
        mu.mem_write(self.API + 0x438, struct.pack('<Q', self.grip))
        mu.mem_write(self.create, b'\xc3')
        mu.mem_write(self.grip, b'\xc3')
        mu.hook_add(UC_HOOK_CODE, self.on_engine, begin=self.create, end=self.grip)
        self.grips = []

    def on_engine(self, mu, address, size, _):
        if address == self.create:
            rdx = mu.reg_read(UC_X86_REG_RDX)
            self.log.append((4, mu.reg_read(UC_X86_REG_RCX) & 0xffff, int(rdx == self.PLAYER),
                             struct.unpack('<i', struct.pack('<I', mu.reg_read(UC_X86_REG_R8) & 0xffffffff))[0],
                             struct.unpack('<i', struct.pack('<I', mu.reg_read(UC_X86_REG_R9) & 0xffffffff))[0]))
            mu.reg_write(UC_X86_REG_RAX, DUST)
        elif address == self.grip:
            assert mu.reg_read(UC_X86_REG_RCX) == self.PLAYER
            sp = mu.reg_read(UC_X86_REG_RSP)
            xo, yo, tol = struct.unpack('<iii', bytes(mu.mem_read(sp + 0x28, 4)) + bytes(mu.mem_read(sp + 0x30, 4)) +
                                        bytes(mu.mem_read(sp + 0x38, 4)))
            key = (mu.reg_read(UC_X86_REG_RDX) & 0xff) | ((mu.reg_read(UC_X86_REG_R8) & 0xff) << 8) | \
                  ((mu.reg_read(UC_X86_REG_R9) & 0xff) << 16)
            self.log.append((5, key, xo, yo, tol))
            i = sum(1 for e in self.log if e[0] == 5) - 1
            x, y = struct.unpack('<ii', bytes(mu.mem_read(self.PLAYER + 8, 8)))
            mu.mem_write(self.PLAYER + 8, struct.pack('<ii', (x + 0x10000 * (i + 1) + 2**31) % 2**32 - 2**31,
                                                      (y - 7 + 2**31) % 2**32 - 2**31))
            mu.reg_write(UC_X86_REG_RAX, self.grips[i] & 0xffffffff)


def rnd_state(r):
    gs = r.choice([0, 0, 0, 1, -1, r.randint(-0x100000, 0x100000), r.randint(-0x20000, 0x20000),
                   0x60000, -0x60000, 0x5ffff, 0xa0000, 0x9ffff, 0x58000, 0x70000, 0x6ffff, 0x68000, 0x98000, -2**31])
    v = dict(x=r.randint(-2**31, 2**31 - 1), y=r.randint(-2**31, 2**31 - 1),
             angle=r.choice([0, 0, 0x10, 0x1f, 0x20, 0xe0, 0xe1, 0x40, 0x80, r.randint(0, 255), r.randint(-300, 600)]),
             ground_speed=gs, flags=r.randint(0, 255), collision_layers=r.randint(0, 255), collision_plane=r.randint(0, 255),
             state=r.choice(STATES), frame_id=r.choice([0, 1, 9, 0x29, 0x2d, 0x43, 0x45, r.randint(-2, 80)]),
             animation=r.choice([0, 1, 2, 5, 7, 9, 11, 13, 18, 19, 21, 25, r.randint(0, 60)]), anim_speed=r.randint(0, 0xffff),
             frame_count=r.choice([1, 10, 0x2a, 0x46, r.randint(0, 100)]),
             jog_threshold=r.choice([0x60000, 0x58000, r.randint(0, 0xc0000)]),
             dash_threshold=r.choice([0x70000, 0xa0000, 0x68000, 0x98000, r.randint(0, 0xc0000)]),
             ani_frames=r.randint(0, 0xffff), character_id=r.choice([1, 1, 2, 4, 8, 3, 0]),
             field_1ac=r.randint(-9, 9), idle_timer=r.choice([0, 0xef, 0xf0, 0xf1, 0x2cf, 0x2d0, 0x43e, 0x43f, r.randint(-5, 0x500)]),
             skid_timer=r.choice([0, 0, 0, -1, 1, 2, 8, 30, r.randint(-50, 50)]), push=r.choice([0, 0, 1, -1, 2, -2, 3, -3, 4, -4, r.randint(-40, 40)]),
             swap_inputs=r.choice([0, 0, 1, 2]), field_1e8=r.choice([0, 0, 1]), field_1f4=r.choice([0, 0, 2, 1]),
             acceleration=r.choice([0xc00, 0x1800, r.randint(0, 0x10000)]), balance_mask=r.choice([0, 0, 0, -1, 4]),
             sensor_depth=r.choice([0x140000, r.randint(-0x200000, 0x200000)]), field_36c=r.choice([0, 0, 1]))
    for i in range(5):
        v[f'sensor[{i}]'] = r.choice([(i - 2) * 0x50000, r.randint(-0x200000, 0x200000)])
    if r.random() < 0.3:   # speed right on a threshold, after the 2px raise when +0x1f4 is 2
        extra = 0x20000 if v['field_1f4'] == 2 else 0
        v['ground_speed'] = (extra + r.choice([v['jog_threshold'], v['dash_threshold'], 0x60000 + 2 * v['acceleration'], 0x70000])
                             + r.randint(-1, 1)) * r.choice([1, -1])
    if r.random() < 0.25:   # directed idle scenario: standing on level ground, bored animations running
        v.update(ground_speed=0, push=0, skid_timer=0, angle=r.choice([0, 0x10, 0xf0]), balance_mask=r.choice([0, -1]),
                 animation=r.choice([0, 1, 2]), character_id=r.choice([1, 2, 4, 8]), field_36c=r.choice([0, 1]),
                 field_1e8=r.choice([0, 0, 1]), field_1f4=r.choice([0, 0, 2]),
                 idle_timer=r.choice([0xef, 0xf0, 0x100, 0x2d0, 0x43f, r.randint(0, 0x500)]))
        v['frame_id'] = r.choice([0x29, 0x2d, 0x43, 0x45, v['frame_count'] - 1, r.randint(0, 80)])
    return v


def main(exe, iterations):
    r = random.Random(0x414e494d)
    emu = AnimEmu(exe)
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        bad = 0
        for _ in range(iterations):
            v = rnd_state(r)
            fm = r.choice([0, 0, 0, 1, 2, 3, 4])
            scene = [fm, r.choice([0, 4, 0xff, r.randint(0, 255)]), r.choice([0, 1, 1, 2]), r.randint(0, 0xffff), r.randint(0, 0xffff)]
            pattern = r.choice([0, 1, 2, 3, 8, 16, 24, 0x1f, 0x11, r.randint(0, 31)])
            emu.grips = [(pattern >> i) & 1 for i in range(5)]
            if r.random() < 0.1:
                emu.grips = [r.choice([0, 1, 2, -1]) for _ in range(5)]
            dust = (r.choice([0, 0x123450]), r.randint(-3, 3), r.choice([0, 0, 1, 0xff]))

            def pre(mu):
                mu.mem_write(emu.SCENE + 0xc2cb4, bytes([scene[1]]))
                mu.mem_write(emu.SCENE + 4, bytes([scene[2]]))
                mu.mem_write(STATIC + 0x1260, struct.pack('<H', scene[3]))
                mu.mem_write(DUST_CLASS, struct.pack('<H', scene[4]))
                mu.mem_write(DUST + 0x60, struct.pack('<QiBBBB', dust[0] + BASE if dust[0] else 0, dust[1], 0, 0, 0, dust[2]))
            out = {}

            def post(mu):
                cb, timer, _, _, _, prio = struct.unpack('<QiBBBB', bytes(mu.mem_read(DUST + 0x60, 16)))
                out['dust'] = (cb - BASE if cb else 0, timer, prio)
            emu.log = []
            ev = dict(v)
            if ev['state']:
                ev['state'] += BASE
            want = emu.run(ANIM, ev, fm, 0, fields=FIELDS, pre=pre, post=post)
            if want['state']:
                want['state'] -= BASE
            want['dust'] = out['dust']
            want['calls'] = emu.log
            arr = (ctypes.c_longlong * (N + 3))(*[v[n] for n in NAMES], *dust)
            log = Log()
            dll.run(arr, (ctypes.c_int * 5)(*scene), (ctypes.c_int * 5)(*emu.grips), ctypes.byref(log))
            got = {n: arr[i] & ((1 << 64) - 1) if FIELDS[n][1] == 'Q' else arr[i] for i, n in enumerate(NAMES)}
            got['dust'] = (arr[N] & ((1 << 64) - 1), arr[N + 1], arr[N + 2])
            got['calls'] = [tuple(log.e[i]) for i in range(min(log.n, 16))]
            if got != want:
                bad += 1
                if bad <= 3:
                    diff = {n: (v.get(n), want[n], got[n]) for n in want if want[n] != got[n]}
                    print(f'MISMATCH scene={scene} grips={emu.grips}: {diff}')
        print(f'routine ground_animation: {iterations - bad}/{iterations} identical')
        return 1 if bad else 0


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 50000))
