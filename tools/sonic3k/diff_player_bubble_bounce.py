#!/usr/bin/env python3
"""Differential test of player_bubble_bounce.hpp against the original routine.

State_BubbleBounce (RVA 0x1e66a0) runs in the Unicorn emulator with the original slot setter. A
logging stub replaces air control 0x1deb50; engine stubs stand in for Sin256/Cos256 (+0x158/+0x160),
SetSpriteAnimation (+0x388), GetEntitySlot (+0x40), GetEntity (+0x38, the test's shield entity)
and PlaySfx (+0x4d0). The camera (+0x130), the shield entity and the Shield static (0x143db5a70)
are test memory.

    python3 diff_player_bubble_bounce.py /path/to/SonicOrigins.exe [iterations]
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
from unicorn.x86_const import UC_X86_REG_RAX, UC_X86_REG_RCX

from diff_player_abilities import SHIELD, SHIELD_LAYOUT, SHIELD_STATIC, AbilityEmu
from diff_player_ground import BASE, CODE_FILE, CODE_VA, ROOT
from diff_player_jump import LINK, STATIC
from diff_player_roll_spindash import compare, run_emu, slot
from diff_player_state_air import Log

BUBBLE = 0x1401e66a0
AIR_CONTROL = 0x1401deb50
STATES = [0x1e66a0, 0x1e66a0, 0x1e63a0, 0]
CTYPE = {'i': 'std::int32_t', 'B': 'std::uint8_t', 'H': 'std::uint16_t', 'Q': 'std::uint64_t'}
LAYOUT = [('vx', 'i', 0x18), ('vy', 'i', 0x1c), ('angle', 'i', 0x28), ('ground_speed', 'i', 0x34),
          ('on_ground', 'i', 0x50), ('collision_mode', 'B', 0x5a), ('shield', 'B', 0xe8), *slot('state', 0xf0),
          ('frame_id', 'i', 0x140), ('animation', 'H', 0x144), ('anim_speed', 'H', 0x148), ('ani_frames', 'H', 0x190),
          ('invincibility', 'i', 0x1c4), ('underwater', 'i', 0x1dc), ('super_state', 'i', 0x1f4),
          ('field_2a4', 'i', 0x2a4), ('apply_jump_cap', 'i', 0x2c0), ('ability_flag', 'i', 0x2c4)]
N, NS = len(LAYOUT), len(SHIELD_LAYOUT)
GET = '\n'.join(f'    p.{n} = ({CTYPE[f]})v[{i}];' for i, (n, f, _) in enumerate(LAYOUT))
PUT = '\n'.join(f'    v[{i}] = (long long)p.{n};' for i, (n, _, _) in enumerate(LAYOUT))
SGET = '\n'.join(f'    e.shield.{n} = ({CTYPE[f]})v[{N + i}];' for i, (n, f, _) in enumerate(SHIELD_LAYOUT))
SPUT = '\n'.join(f'    v[{N + i}] = (long long)e.shield.{n};' for i, (n, _, _) in enumerate(SHIELD_LAYOUT))
WRAPPER = r'''
#include <cmath>
#include "player_bubble_bounce.hpp"
using namespace s3k_player;
struct Log { int n; long long e[16][5]; };
static void add(Log* l, long long a, long long b, long long c, long long d, long long e) {
    if (l->n < 16) { long long* x = l->e[l->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; x[4]=e; }
    ++l->n;
}
struct Eng {
    Log* log; int slot; ShieldEntity shield;
    void air_control(BubblePlayer&) { add(log, 11, 0, 0, 0, 0); }
    std::int32_t sin256(std::int32_t a) { return (int)(std::sin((a & 0xff) * M_PI / 128) * 256); }
    std::int32_t cos256(std::int32_t a) { return (int)(std::cos((a & 0xff) * M_PI / 128) * 256); }
    template <class P> void set_animation(P& p, std::uint16_t af, std::uint16_t a, bool force, std::int32_t frame) {
        add(log, 1, af, a, force, frame);
        if (p.animation != a || force) {
            p.animation = a; p.frame_id = frame; p.anim_speed = (std::uint16_t)((a * 37 + 5) & 0xff);
        }
    }
    std::int32_t play_sfx(std::uint16_t sfx) { add(log, 3, sfx, 0, 0xff, 0); return 0; }
    std::uint16_t entity_slot(BubblePlayer&) { add(log, 23, 0, 0, 0, 0); return (std::uint16_t)slot; }
    ShieldEntity& shield_at(std::uint16_t s) { add(log, 21, s, 0, 0, 0); return shield; }
};
extern "C" void step(long long* v, const int* sc, Log* log) {
    BubblePlayer p;
%s
    Eng e{log, sc[5], {}};
%s
    BubbleCamera cam{sc[7], sc[8]};
    p.camera = sc[6] ? &cam : nullptr;
    BubbleScene s;
    s.floor_mode = (unsigned char)sc[0]; s.scene_4c34dc = sc[1]; s.shield_slot_base = (unsigned short)sc[2];
    s.shield_frames = (unsigned short)sc[3]; s.sfx_bounce = (unsigned short)sc[4];
    state_bubble_bounce(p, s, e);
%s
%s
    v[%d] = cam.field_b8; v[%d] = cam.field_bc;
}
''' % (GET, SGET, PUT, SPUT, N + NS, N + NS + 1)


def build_lib(tmp):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(WRAPPER)
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-fwrapv', '-Wall', '-Wextra', '-Werror', '-shared',
                    '-fPIC', f'-I{ROOT}', str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    dll.step.argtypes = [ctypes.POINTER(ctypes.c_longlong), ctypes.POINTER(ctypes.c_int), ctypes.POINTER(Log)]
    return dll


class BubbleEmu(AbilityEmu):
    def __init__(self, exe):
        super().__init__(exe)
        mu = self.mu
        data = Path(exe).read_bytes()
        for lo in (0x1401de000, 0x1401e6000):
            try:
                mu.mem_map(lo, 0x1000, UC_PROT_ALL)
                mu.mem_write(lo, data[CODE_FILE + lo - CODE_VA:CODE_FILE + lo + 0x1000 - CODE_VA])
            except UcError:
                pass   # already mapped by a base class
        self.stubs = {**self.stubs, AIR_CONTROL: 11}
        mu.mem_write(AIR_CONTROL, b'\xc3')
        mu.hook_add(UC_HOOK_CODE, self.on_callee, begin=AIR_CONTROL, end=AIR_CONTROL)

    def on_callee(self, mu, address, size, _):
        if self.stubs[address] == 11:
            assert mu.reg_read(UC_X86_REG_RCX) == self.PLAYER
        super().on_callee(mu, address, size, _)

    def on_entity(self, mu, address, size, _):
        super().on_entity(mu, address, size, _)
        if address == self.get:
            mu.reg_write(UC_X86_REG_RAX, SHIELD)


def rnd(r):
    v = dict(vx=r.randint(-0x100000, 0x100000), vy=r.choice([0, -1, 1, r.randint(-0x100000, 0x100000)]),
             angle=r.choice([0, 0, 0x20, 0x40, 0x80, 0xc0, 0xe0, r.randint(0, 255), r.randint(-600, 600)]),
             ground_speed=r.choice([0, 1, -1, 0x10000, -0x10000, 0x5ffff, 0x60000, 0x60001, -0x60000, 0x5fff, 0x6000,
                                    0x18000, 0x17fff, -0x18000, 0x100000, 0x110000, -2**31, 2**31 - 1,
                                    r.randint(-0x200000, 0x200000), r.randint(-2**31, 2**31 - 1),
                                    # wing speed (|gs| * 240 / 0x60000 + 0x30) right at the 0xf0 cap
                                    r.choice([1, -1]) * (int(r.choice([0xbf, 0xc0, 0xc1, 0xc2]) * 1638.4) + r.randint(0, 2))]),
             on_ground=r.choice([0, 0, 1, 1, 2]), collision_mode=r.randint(0, 3), shield=r.choice([2, 2, 2, 2, 0, 1, 3]),
             **{'state.callback': r.choice(STATES), 'state.timer': r.choice([0, 2]), 'state.priority': r.choice([0, 0, 1, 0xff])},
             frame_id=r.randint(-2, 9), animation=r.choice([15, 15, 0x46, r.randint(0, 0x60)]), anim_speed=r.randint(0, 0xffff),
             ani_frames=r.randint(0, 0xffff), invincibility=r.choice([0, 0, 0, 1, -8]), underwater=r.choice([0, 0, 1, 2]),
             super_state=r.choice([0, 0, 0, 2, 1]), field_2a4=r.randint(-3, 3), apply_jump_cap=r.randint(0, 2),
             ability_flag=r.randint(0, 3))
    shield = {n: r.randint(0, 255) if f == 'B' else r.randint(0, 0xffff) if f == 'H' else r.randint(-50, 50)
              for n, f, _ in SHIELD_LAYOUT}
    shield['state.callback'] = r.choice([0, 0x1f3820, 0x123450])
    shield['state.priority'] = r.choice([0, 0, 1, 0xff])
    shield['anim.animation'] = r.choice([0, 10, r.randint(0, 20)])
    shield['anim2.animation'] = r.choice([0, 10, r.randint(0, 20)])
    sc = [r.choice([0, 0, 1, 2, 3]), r.choice([0, 0, 1]), r.randint(0, 0xffff), r.randint(0, 0xffff), r.randint(0, 0xffff),
          r.randint(0, 0xffff), r.choice([0, 1, 1]), r.randint(-9, 9), r.randint(-9, 9)]
    return v, shield, sc


def main(exe, iterations):
    r = random.Random(0x42554242)
    emu = BubbleEmu(exe)
    bad = {'bubble_bounce': 0}
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        for _ in range(iterations):
            v, shield, sc = rnd(r)
            emu.slot = sc[5]

            def pre(mu):
                raw = bytearray(0x100)
                for n, f, off in SHIELD_LAYOUT:
                    x = shield[n]
                    if n.endswith('callback') and x:
                        x += BASE
                    struct.pack_into('<' + f, raw, off, x)
                mu.mem_write(SHIELD, bytes(raw))
                mu.mem_write(emu.PLAYER + 0x130, struct.pack('<Q', LINK if sc[6] else 0))
                mu.mem_write(LINK + 0xb8, struct.pack('<ii', sc[7], sc[8]))
                mu.mem_write(emu.SCENE + 0x4c34dc, struct.pack('<i', sc[1]))
                mu.mem_write(STATIC + 0x1174, struct.pack('<H', sc[2]))
                mu.mem_write(SHIELD_STATIC + 4, struct.pack('<H', sc[3]))
                mu.mem_write(SHIELD_STATIC + 0x10, struct.pack('<H', sc[4]))
            extra = {}

            def post(mu):
                raw = bytes(mu.mem_read(SHIELD, 0x100))
                out = {}
                for n, f, off in SHIELD_LAYOUT:
                    x = struct.unpack_from('<' + f, raw, off)[0]
                    out[n] = x - BASE if n.endswith('callback') and x else x
                extra['shield'] = out
                extra['camera'] = struct.unpack('<ii', bytes(mu.mem_read(LINK + 0xb8, 8)))
            want = run_emu(emu, BUBBLE, LAYOUT, v, sc[0], 0, pre=pre, post=post)
            want.update(extra)
            log = Log()
            arr = (ctypes.c_longlong * (N + NS + 2))(*[v[n] for n, _, _ in LAYOUT], *[shield[n] for n, _, _ in SHIELD_LAYOUT], 0, 0)
            dll.step(arr, (ctypes.c_int * len(sc))(*sc), ctypes.byref(log))
            mask = lambda k, f: arr[k] & ((1 << 64) - 1) if f == 'Q' else arr[k]
            got = {n: mask(k, f) for k, (n, f, _) in enumerate(LAYOUT)}
            got['calls'] = [tuple(log.e[k]) for k in range(min(log.n, 16))]
            got['shield'] = {n: mask(N + k, f) for k, (n, f, _) in enumerate(SHIELD_LAYOUT)}
            got['camera'] = (arr[N + NS], arr[N + NS + 1])
            compare(bad, 'bubble_bounce', v, want, got)
        print(f"routine bubble_bounce: {iterations - bad['bubble_bounce']}/{iterations} identical")
        return 1 if bad['bubble_bounce'] else 0


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 50000))
