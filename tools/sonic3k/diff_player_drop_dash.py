#!/usr/bin/env python3
"""Differential test of player_drop_dash.hpp against the original routine.

State_DropDash (RVA 0x1e7c20) runs in the Unicorn emulator with the original slot setter. Logging
stubs replace air control 0x1deb50, the camera shake 0x1c1f30 and the roll start 0x1de460 (the
tail call); engine stubs stand in for GetHitbox (+0x3b0, the test's hitbox), CreateEntity
(+0x70, the test's dust entity), SetSpriteAnimation (+0x388), PlaySfx (+0x4d0) and StopSfx
(+0x4d8). The camera (+0x130), the Dust static (0x143db5520) and the Player static sounds are test
memory.

    python3 diff_player_drop_dash.py /path/to/SonicOrigins.exe [iterations]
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
from diff_player_ground_animation import DUST, DUST_CLASS
from diff_player_glide import GlideEmu
from diff_player_jump import LINK, STATIC
from diff_player_roll_spindash import compare, run_emu, slot
from diff_player_state_air import Log

DROP_DASH, ROLL_START = 0x1401e7c20, 0x1401de460
HB = 0x3f0000000
STATES = [0x1e7c20, 0x1e7c20, 0x1e63a0, 0x1ea160, 0]
CTYPE = {'i': 'std::int32_t', 'B': 'std::uint8_t', 'H': 'std::uint16_t', 'Q': 'std::uint64_t'}
LAYOUT = [('x', 'i', 0x8), ('y', 'i', 0xc), ('vx', 'i', 0x18), ('angle', 'i', 0x28), ('ground_speed', 'i', 0x34),
          ('on_ground', 'i', 0x50), ('flags', 'B', 0x56), ('draw_group', 'B', 0x57), *slot('state', 0xf0),
          *slot('gravity_state', 0x120), ('frame_id', 'i', 0x140), ('animation', 'H', 0x144), ('anim_speed', 'H', 0x148),
          ('ani_frames', 'H', 0x190), ('camera_lag', 'i', 0x1d0), ('swap_inputs', 'i', 0x1e4), ('super_state', 'i', 0x1f4),
          ('ability_flag', 'i', 0x2c4), ('input_left', 'i', 0x2b0), ('input_right', 'i', 0x2b4), ('jump_hold', 'i', 0x2bc)]
DUSTL = [('x', 'i', 0x8), ('y', 'i', 0xc), ('flags', 'B', 0x56), ('draw_group', 'B', 0x57), *slot('state', 0x60)]
N, ND = len(LAYOUT), len(DUSTL)
GET = '\n'.join(f'    p.{n} = ({CTYPE[f]})v[{i}];' for i, (n, f, _) in enumerate(LAYOUT))
PUT = '\n'.join(f'    v[{i}] = (long long)p.{n};' for i, (n, _, _) in enumerate(LAYOUT))
DGET = '\n'.join(f'    e.dust.{n} = ({CTYPE[f]})v[{N + i}];' for i, (n, f, _) in enumerate(DUSTL))
DPUT = '\n'.join(f'    v[{N + i}] = (long long)e.dust.{n};' for i, (n, _, _) in enumerate(DUSTL))
WRAPPER = r'''
#include "player_drop_dash.hpp"
using namespace s3k_player;
struct Log { int n; long long e[16][5]; };
static void add(Log* l, long long a, long long b, long long c, long long d, long long e) {
    if (l->n < 16) { long long* x = l->e[l->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; x[4]=e; }
    ++l->n;
}
struct Eng {
    Log* log; Hitbox hb; DropDashDust dust;
    void air_control(DropDashPlayer&) { add(log, 11, 0, 0, 0, 0); }
    void camera_shake(std::int32_t screen, int a, int b, int c, int d) { add(log, 26, (unsigned)screen, a, b, c * 16 + d); }
    const Hitbox* hitbox(DropDashPlayer&, std::uint8_t id) { add(log, 30, id, 0, 0, 0); return &hb; }
    DropDashDust& spawn_dust(DropDashPlayer&, std::uint16_t cls, std::int32_t x, std::int32_t y) {
        add(log, 4, cls, 1, x, y); return dust;
    }
    void set_dust_animation(DropDashDust&, std::uint16_t af, std::uint16_t a, bool force, std::int32_t frame) {
        add(log, 1, af, a, force, frame);
    }
    void set_animation(DropDashPlayer& p, std::uint16_t af, std::uint16_t a, bool force, std::int32_t frame) {
        add(log, 1, af, a, force, frame);
        if (p.animation != a || force) {
            p.animation = a; p.frame_id = frame; p.anim_speed = (std::uint16_t)((a * 37 + 5) & 0xff);
        }
    }
    void stop_sfx(std::uint16_t sfx) { add(log, 8, sfx, 0, 0, 0); }
    std::int32_t play_sfx(std::uint16_t sfx) { add(log, 3, sfx, 0, 0xff, 0); return 0; }
    void roll_start(DropDashPlayer&) { add(log, 15, 0, 0, 0, 0); }
};
extern "C" void step(long long* v, const int* sc, Log* log) {
    DropDashPlayer p;
%s
    Eng e{log, {}, {}};
%s
    e.hb.bottom = (short)sc[2];
    p.has_camera = sc[3] != 0; p.camera_screen = sc[4];
    p.camera_state.callback = (unsigned long long)(unsigned)sc[5]; p.camera_state.timer = sc[6];
    p.camera_state.priority = (unsigned char)sc[7];
    DropDashScene s;
    s.floor_mode = (unsigned char)sc[0]; s.zone_220 = sc[1]; s.dust_class = (unsigned short)sc[8];
    s.dust_frames = (unsigned short)sc[9]; s.sfx_charge = (unsigned short)sc[10]; s.sfx_release = (unsigned short)sc[11];
    s.sfx_release_super = (unsigned short)sc[12];
    state_drop_dash(p, s, e);
%s
%s
    v[%d] = (long long)p.camera_state.callback; v[%d] = p.camera_state.timer; v[%d] = p.camera_state.priority;
}
''' % (GET, DGET, PUT, DPUT, N + ND, N + ND + 1, N + ND + 2)


def build_lib(tmp):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(WRAPPER)
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-fwrapv', '-Wall', '-Wextra', '-Werror', '-shared',
                    '-fPIC', f'-I{ROOT}', str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    dll.step.argtypes = [ctypes.POINTER(ctypes.c_longlong), ctypes.POINTER(ctypes.c_int), ctypes.POINTER(Log)]
    return dll


def pack(layout, v, size):
    raw = bytearray(size)
    for n, f, off in layout:
        x = v[n]
        if n.endswith('callback') and x:
            x += BASE
        struct.pack_into('<' + f, raw, off, x if f == 'i' else x & ((1 << 8 * struct.calcsize(f)) - 1))
    return bytes(raw)


def unpack(layout, raw):
    out = {}
    for n, f, off in layout:
        x = struct.unpack_from('<' + f, raw, off)[0]
        out[n] = x - BASE if n.endswith('callback') and x else x
    return out


class DropDashEmu(GlideEmu):
    def __init__(self, exe):
        super().__init__(exe)
        mu = self.mu
        data = Path(exe).read_bytes()
        for lo in (0x1401c1000, 0x1401de000, 0x1401e7000):
            try:
                mu.mem_map(lo, 0x1000, UC_PROT_ALL)
                mu.mem_write(lo, data[CODE_FILE + lo - CODE_VA:CODE_FILE + lo + 0x1000 - CODE_VA])
            except UcError:
                pass   # already mapped by a base class
        mu.mem_map(HB, 0x1000, UC_PROT_ALL)
        self.stubs = {**self.stubs, ROLL_START: 15}
        mu.mem_write(ROLL_START, b'\xc3')
        mu.hook_add(UC_HOOK_CODE, self.on_callee, begin=ROLL_START, end=ROLL_START)
        self.hitbox = self.STUBS + 0x160
        mu.mem_write(self.API + 0x3b0, struct.pack('<Q', self.hitbox))
        mu.mem_write(self.hitbox, b'\xc3')
        mu.hook_add(UC_HOOK_CODE, self.on_hitbox, begin=self.hitbox, end=self.hitbox)

    def on_hitbox(self, mu, address, size, _):
        assert mu.reg_read(UC_X86_REG_RCX) == self.PLAYER + 0x138
        self.log.append((30, mu.reg_read(UC_X86_REG_RDX) & 0xff, 0, 0, 0))
        mu.reg_write(UC_X86_REG_RAX, HB)


def rnd_slot(r, name, cbs):
    return {name + '.callback': r.choice(cbs), name + '.timer': r.choice([0, 0, 2, -1]),
            name + '.priority': r.choice([0, 0, 0, 1, 0xff])}


def rnd(r):
    v = dict(x=r.randint(-2**31, 2**31 - 1), y=r.randint(-2**31, 2**31 - 1),
             vx=r.choice([0, 0, 1, -1, r.randint(-0x100000, 0x100000)]),
             angle=r.choice([0, 0, 1, 0x80, r.randint(-300, 600)]),
             ground_speed=r.choice([0, 1, -1, 0x10000, -0x10000, 0x10000 * 16, -0x10000 * 16, 0x100000, -0x100000,
                                    0x13ffff, 0x140000, 0x140001, -0x140000, -0x140001, 0x10ffff, 0x110000, 0x110004,
                                    -0x110000, -0x110004, -2**31, 2**31 - 1, r.randint(-0x200000, 0x200000)]),
             on_ground=r.choice([0, 1, 1, 2]), flags=r.randint(0, 255), draw_group=r.randint(0, 15),
             **rnd_slot(r, 'state', STATES), **rnd_slot(r, 'gravity_state', [0x1e31e0, 0x1e31a0, 0]),
             frame_id=r.randint(-2, 9), animation=r.choice([15, 0x46, r.randint(0, 0x60)]),
             anim_speed=r.choice([0, 0xf8, 0xf9, 0x100, 0x101, 0xfff9, 0xfffc, r.randint(0, 0xffff)]),
             ani_frames=r.randint(0, 0xffff), camera_lag=r.randint(-3, 20), swap_inputs=r.choice([0, 0, 1, 2]),
             super_state=r.choice([0, 0, 2, 1, 3]), ability_flag=r.choice([0, 1, 2, 22]),
             input_left=r.choice([0, 0, 1, 2]), input_right=r.choice([0, 0, 1, 2]), jump_hold=r.choice([0, 1, 1, 2]))
    dust = dict(x=r.randint(-2**31, 2**31 - 1), y=r.randint(-2**31, 2**31 - 1), flags=r.randint(0, 255),
                draw_group=r.randint(0, 15), **rnd_slot(r, 'state', [0, 0x123450, 0x1c74b0]))
    sc = [r.choice([0, 0, 1, 2, 2, 3]), r.choice([0, 0, 1]), r.choice([0, 1, -1, 0x10, -0x10, 0x7fff, -0x8000, r.randint(-0x8000, 0x7fff)]),
          r.choice([0, 1, 1]), r.randint(0, 3), r.choice([0, 0x1c2560, 0x123450]), r.choice([0, 2]),
          r.choice([0, 0, 1, 0xff]), *[r.randint(0, 0xffff) for _ in range(5)]]
    return v, dust, sc


def main(exe, iterations):
    r = random.Random(0x44524f50)
    emu = DropDashEmu(exe)
    bad = {'drop_dash': 0}
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        for _ in range(iterations):
            v, dust, sc = rnd(r)

            def pre(mu):
                mu.mem_write(DUST, pack(DUSTL, dust, 0x100))
                mu.mem_write(HB, struct.pack('<hhhh', 1, 2, 3, sc[2]))
                mu.mem_write(emu.PLAYER + 0x130, struct.pack('<Q', LINK if sc[3] else 0))
                mu.mem_write(LINK + 0x60, struct.pack('<QiBBBB', sc[5] + BASE if sc[5] else 0, sc[6], 0, 0, 0, sc[7]))
                mu.mem_write(LINK + 0x78, struct.pack('<i', sc[4]))
                mu.mem_write(DUST_CLASS, struct.pack('<HHH', sc[8], 0, sc[9]))
                mu.mem_write(0x143db5520, struct.pack('<Q', DUST_CLASS))
                mu.mem_write(STATIC + 0x1252, struct.pack('<HHH', sc[11], 0, sc[12]))
                mu.mem_write(STATIC + 0x1258, struct.pack('<H', sc[10]))
            extra = {}

            def post(mu):
                extra['dust'] = unpack(DUSTL, bytes(mu.mem_read(DUST, 0x100)))
                cb, timer, _, _, _, prio = struct.unpack('<QiBBBB', bytes(mu.mem_read(LINK + 0x60, 16)))
                extra['camera'] = (cb - BASE if cb else 0, timer, prio)
            want = run_emu(emu, DROP_DASH, LAYOUT, v, sc[0], sc[1], pre=pre, post=post)
            want.update(extra)
            log = Log()
            arr = (ctypes.c_longlong * (N + ND + 3))(*[v[n] for n, _, _ in LAYOUT], *[dust[n] for n, _, _ in DUSTL], 0, 0, 0)
            dll.step(arr, (ctypes.c_int * len(sc))(*sc), ctypes.byref(log))
            mask = lambda k, f: arr[k] & ((1 << 64) - 1) if f == 'Q' else arr[k]
            got = {n: mask(k, f) for k, (n, f, _) in enumerate(LAYOUT)}
            got['calls'] = [tuple(log.e[k]) for k in range(min(log.n, 16))]
            got['dust'] = {n: mask(N + k, f) for k, (n, f, _) in enumerate(DUSTL)}
            got['camera'] = (arr[N + ND] & ((1 << 64) - 1), arr[N + ND + 1], arr[N + ND + 2])
            compare(bad, 'drop_dash', v, want, got)
        print(f"routine drop_dash: {iterations - bad['drop_dash']}/{iterations} identical")
        return 1 if bad['drop_dash'] else 0


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 50000))
