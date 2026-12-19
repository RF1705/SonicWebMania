#!/usr/bin/env python3
"""Differential test of player_fly.hpp against the original routine.

State_Fly (RVA 0x1e80b0) runs in the Unicorn emulator with the original slot setter. Logging
stubs replace air control 0x1deb50 (it writes a chosen on-ground flag, so the test checks it
is read afterwards) and the carry routine 0x1db2d0 (it writes a chosen leader state and vy);
engine stubs stand in for GetEntity (+0x38, the test's leader entity) and SetSpriteAnimation
(+0x388).

    python3 diff_player_fly.py /path/to/SonicOrigins.exe [iterations]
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
from unicorn.unicorn import UcError
from unicorn.x86_const import UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX

from diff_player_ground import BASE, CODE_FILE, CODE_VA, ROOT
from diff_player_glide import INFO, GlideEmu
from diff_player_roll_spindash import compare, run_emu, slot
from diff_player_state_air import Log

FLY = 0x1401e80b0
CARRY = 0x1401db2d0
LEADER = 0x3e0000000
STATES = [0x1e80b0, 0x1e8540, 0x1e89f0, 0x1ea160, 0]
LEADER_STATES = [0x1e69b0, 0x1e69b0, 0x1ea160, 0x1e63a0, 0]
CTYPE = {'i': 'std::int32_t', 'B': 'std::uint8_t', 'H': 'std::uint16_t', 'Q': 'std::uint64_t'}
LAYOUT = [('y', 'i', 0xc), ('vy', 'i', 0x1c), ('on_ground', 'i', 0x50), *slot('state', 0xf0),
          *slot('gravity_state', 0x120), ('frame_id', 'i', 0x140), ('animation', 'H', 0x144),
          ('anim_speed', 'H', 0x148), ('ani_frames', 'H', 0x190), ('fly_timer', 'i', 0x1ac), ('hover_timer', 'i', 0x1bc),
          ('underwater', 'i', 0x1dc), ('field_1e8', 'i', 0x1e8), ('field_20c', 'i', 0x20c), ('fly_accel', 'i', 0x244),
          ('jump_press', 'i', 0x2b8), ('field_36c', 'i', 0x36c)]
N = len(LAYOUT)
GET = '\n'.join(f'    p.{n} = ({CTYPE[f]})v[{i}];' for i, (n, f, _) in enumerate(LAYOUT))
PUT = '\n'.join(f'    v[{i}] = (long long)p.{n};' for i, (n, _, _) in enumerate(LAYOUT))
WRAPPER = r'''
#include "player_fly.hpp"
using namespace s3k_player;
struct Log { int n; long long e[16][5]; };
static void add(Log* l, long long a, long long b, long long c, long long d, long long e) {
    if (l->n < 16) { long long* x = l->e[l->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; x[4]=e; }
    ++l->n;
}
struct Leader { StateSlot state; std::int32_t field_1e8 = 0, field_30c = 0; };
struct Eng {
    Log* log; const int* sc; Leader leader;
    void air_control(FlyPlayer& p) { add(log, 11, 0, 0, 0, 0); p.on_ground = sc[12]; }
    Leader& leader_entity(std::uint16_t slot) { add(log, 32, slot, 0, 0, 0); return leader; }
    void carry(FlyPlayer& p, Leader& l) {
        add(log, 14, 0, 0, 0, 0); l.state.callback = (std::uint64_t)(unsigned)sc[13];
        if (sc[15]) p.vy = sc[14];
    }
    void set_animation(FlyPlayer& p, std::uint16_t af, std::uint16_t a, bool force, std::int32_t frame) {
        add(log, 1, af, a, force, frame);
        if (p.animation != a || force) {
            p.animation = a; p.frame_id = frame; p.anim_speed = (std::uint16_t)((a * 37 + 5) & 0xff);
        }
    }
};
extern "C" void step(long long* v, const int* sc, Log* log) {
    FlyPlayer p;
%s
    Eng e{log, sc, {}};
    e.leader.state.callback = (std::uint64_t)(unsigned)sc[16]; e.leader.field_1e8 = sc[17]; e.leader.field_30c = sc[18];
    FlyScene s;
    s.floor_mode = (unsigned char)sc[0]; s.scene_0 = sc[1]; s.slot = (unsigned short)sc[2];
    for (int i = 0; i < 4; ++i) { s.bounds_top[i] = sc[3 + i]; s.bounds_bottom[i] = sc[7 + i]; }
    state_fly(p, s, e);
%s
    v[%d] = (long long)e.leader.state.callback;
}
''' % (GET, PUT, N)


def build_lib(tmp):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(WRAPPER)
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-fwrapv', '-Wall', '-Wextra', '-Werror', '-shared',
                    '-fPIC', f'-I{ROOT}', str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    dll.step.argtypes = [ctypes.POINTER(ctypes.c_longlong), ctypes.POINTER(ctypes.c_int), ctypes.POINTER(Log)]
    return dll


class FlyEmu(GlideEmu):
    def __init__(self, exe):
        super().__init__(exe)
        mu = self.mu
        data = Path(exe).read_bytes()
        for lo in (0x1401db000, 0x1401e8000):
            try:
                mu.mem_map(lo, 0x1000, UC_PROT_ALL)
                mu.mem_write(lo, data[CODE_FILE + lo - CODE_VA:CODE_FILE + lo + 0x1000 - CODE_VA])
            except UcError:
                pass   # already mapped by a base class
        self.stubs = {**self.stubs, CARRY: 14}
        mu.mem_write(CARRY, b'\xc3')
        mu.hook_add(UC_HOOK_CODE, self.on_callee, begin=CARRY, end=CARRY)
        mu.mem_map(LEADER, 0x1000, UC_PROT_ALL)
        self.entity = self.STUBS + 0x150
        mu.mem_write(self.API + 0x38, struct.pack('<Q', self.entity))
        mu.mem_write(self.entity, b'\xc3')
        mu.hook_add(UC_HOOK_CODE, self.on_entity, begin=self.entity, end=self.entity)
        self.sc = [0] * 19

    def on_callee(self, mu, address, size, _):
        kind = self.stubs[address]
        assert mu.reg_read(UC_X86_REG_RCX) == self.PLAYER
        self.log.append((kind, 0, 0, 0, 0))
        if kind == 11:
            mu.mem_write(self.PLAYER + 0x50, struct.pack('<i', self.sc[12]))
        elif kind == 14:
            assert mu.reg_read(UC_X86_REG_RDX) == LEADER
            cb = self.sc[13]
            mu.mem_write(LEADER + 0xf0, struct.pack('<Q', cb + BASE if cb else 0))
            if self.sc[15]:
                mu.mem_write(self.PLAYER + 0x1c, struct.pack('<i', self.sc[14]))

    def on_entity(self, mu, address, size, _):
        self.log.append((32, mu.reg_read(UC_X86_REG_RCX) & 0xffff, 0, 0, 0))
        mu.reg_write(UC_X86_REG_RAX, LEADER)


def rnd_player(r):
    return dict(y=r.randint(-2**31, 2**31 - 1),
                vy=r.choice([0, 1, -1, 0x10000, 0x10001, -0x10000, -0x10001, 0xffff, -0xffff, r.randint(-0x80000, 0x80000)]),
                on_ground=r.choice([0, 0, 0, 1]), **{'state.callback': r.choice(STATES), 'state.timer': r.choice([0, 2, -1]),
                                                     'state.priority': r.choice([0, 0, 0, 1, 0xff])},
                **{'gravity_state.callback': r.choice([0x1e31a0, 0x1e31e0, 0]), 'gravity_state.timer': r.choice([0, 3]),
                   'gravity_state.priority': r.choice([0, 0, 1, 0xff])},
                frame_id=r.randint(-2, 9), animation=r.choice([0x4b, 0x4c, 0x4d, 0x4e, 0x4f, 0x50, 0x51, 0x52, r.randint(0, 0x60)]),
                anim_speed=r.randint(0, 0xffff), ani_frames=r.randint(0, 0xffff),
                fly_timer=r.choice([0, 0x1de, 0x1df, 0x1e0, 0x1e1, -1, r.randint(0, 0x1e0)]),
                hover_timer=r.choice([0, 58, 59, 60, 61, r.randint(-5, 70)]), underwater=r.choice([0, 0, 1, 2]),
                field_1e8=r.choice([0, 0, 0, 1]), field_20c=r.choice([0, 0, 1, 2]),
                fly_accel=r.choice([0x800, -0x2000, 0, r.randint(-0x10000, 0x10000)]), jump_press=r.choice([0, 0, 1, 2]),
                field_36c=r.choice([0, 0, 1, 2]))


def main(exe, iterations):
    r = random.Random(0x464c5920)
    emu = FlyEmu(exe)
    bad = {'fly': 0}
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        for _ in range(iterations):
            v = rnd_player(r)
            fm = r.choice([0, 0, 1, 2, 2, 3])
            near = lambda d: r.choice([v['y'] + d, v['y'] + d + 1, v['y'] + d - 1, r.randint(-2**31, 2**31 - 1)])
            wrap = lambda x: (x + 2**31) % 2**32 - 2**31
            tops = [wrap(near(-0x100000)) for _ in range(4)]
            bottoms = [wrap(near(0x100000)) for _ in range(4)]
            lead = r.choice(LEADER_STATES)
            sc = [fm, r.choice([0, 3, 1]), r.randint(0, 3), *tops, *bottoms, 0, r.choice([v['on_ground'], 0, 1]),
                  r.choice([lead, *LEADER_STATES]), r.choice([0, 1, -1, 0x20000, -0x20000]), r.choice([0, 0, 1]),
                  lead, r.choice([0, 0, 0, 1]), r.choice([3, 3, 0, 2])]
            emu.sc = sc

            def pre(mu):
                mu.mem_write(INFO + 0x26, struct.pack('<H', sc[2]))
                mu.mem_write(emu.ZONE + 0x1b0, struct.pack('<4i', *tops))
                mu.mem_write(emu.ZONE + 0x1c0, struct.pack('<4i', *bottoms))
                mu.mem_write(emu.SCENE, struct.pack('<i', sc[1]))
                mu.mem_write(LEADER + 0xf0, struct.pack('<Q', lead + BASE if lead else 0))
                mu.mem_write(LEADER + 0x1e8, struct.pack('<i', sc[17]))
                mu.mem_write(LEADER + 0x30c, struct.pack('<i', sc[18]))
            extra = {}

            def post(mu):
                cb = struct.unpack('<Q', bytes(mu.mem_read(LEADER + 0xf0, 8)))[0]
                extra['leader'] = cb - BASE if cb else 0
            want = run_emu(emu, FLY, LAYOUT, v, fm, 0, pre=pre, post=post)
            want['leader'] = extra['leader']
            log = Log()
            arr = (ctypes.c_longlong * (N + 1))(*[v[n] for n, _, _ in LAYOUT], 0)
            dll.step(arr, (ctypes.c_int * len(sc))(*sc), ctypes.byref(log))
            got = {n: arr[k] & ((1 << 64) - 1) if f == 'Q' else arr[k] for k, (n, f, _) in enumerate(LAYOUT)}
            got['calls'] = [tuple(log.e[k]) for k in range(min(log.n, 16))]
            got['leader'] = arr[N]
            compare(bad, 'fly', v, want, got)
        print(f"routine fly: {iterations - bad['fly']}/{iterations} identical")
        return 1 if bad['fly'] else 0


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 50000))
