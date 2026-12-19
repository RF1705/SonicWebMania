#!/usr/bin/env python3
"""Differential test of player_glide.hpp against the original routines.

State_GlideLeft (RVA 0x1e9290), State_GlideRight (0x1e9930), State_GlideDrop (0x1e8fc0) and
State_GlideSlide (0x1e9f70) run in the Unicorn emulator with the original slot setter.
Logging stubs replace air control 0x1deb50, Gravitytrue 0x1e31e0, the jump start 0x1ddbb0
(which writes a new +0x1f0, so the test checks the value read after it) and the camera shake
0x1c1f30; engine stubs stand in for Cos512 (+0x138, the test's own table), ObjectTileCollision
(+0x430: it moves the player by a chosen amount and returns a chosen result), CreateEntity
(+0x70), SetSpriteAnimation (+0x388) and PlaySfx (+0x4d0).

    python3 diff_player_glide.py /path/to/SonicOrigins.exe [iterations]
"""
import ctypes
import math
import os
import random
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from unicorn import UC_HOOK_CODE, UC_PROT_ALL
from unicorn.unicorn import UcError
from unicorn.x86_const import UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_RSP

from diff_player_ground import BASE, CODE_FILE, CODE_VA, ROOT
from diff_player_ground_animation import DUST, DUST_CLASS
from diff_player_jump import LINK, STATIC
from diff_player_roll_spindash import RollEmu, compare, run_emu, slot
from diff_player_state_air import Log

ROUTINES = {'glide_left': 0x1401e9290, 'glide_right': 0x1401e9930, 'glide_drop': 0x1401e8fc0, 'glide_slide': 0x1401e9f70}
STUBS = {0x1401deb50: 11, 0x1401e31e0: 12, 0x1401ddbb0: 13, 0x1401c1f30: 26}
INFO = 0x3c0000000
COS512 = [round(512 * math.cos(2 * math.pi * i / 512)) for i in range(512)]
STATES = [0x1e9290, 0x1e9930, 0x1e8fc0, 0x1e9f70, 0x1ea160, 0]
CTYPE = {'i': 'std::int32_t', 'B': 'std::uint8_t', 'H': 'std::uint16_t', 'Q': 'std::uint64_t'}
LAYOUT = [('x', 'i', 0x8), ('y', 'i', 0xc), ('vx', 'i', 0x18), ('vy', 'i', 0x1c), ('ground_speed', 'i', 0x34),
          ('on_ground', 'i', 0x50), ('flags', 'B', 0x56), ('draw_group', 'B', 0x57), ('collision_layers', 'B', 0x58),
          ('collision_plane', 'B', 0x59), ('collision_mode', 'B', 0x5a), *slot('state', 0xf0),
          ('frame_id', 'i', 0x140), ('animation', 'H', 0x144), ('anim_speed', 'H', 0x148), ('anim_14a', 'H', 0x14a),
          ('ani_frames', 'H', 0x190), ('glide_angle', 'i', 0x1ac), ('field_1b0', 'i', 0x1b0), ('charge', 'i', 0x1b4),
          ('charge_count', 'i', 0x1b8), ('skid_timer', 'i', 0x1d4), ('field_1e8', 'i', 0x1e8), ('jumping', 'i', 0x1f0),
          ('field_1f4', 'i', 0x1f4), ('ability_speed', 'i', 0x244), ('input_down', 'i', 0x2ac), ('input_left', 'i', 0x2b0),
          ('input_right', 'i', 0x2b4), ('jump_press', 'i', 0x2b8), ('jump_hold', 'i', 0x2bc), ('ability_timer', 'i', 0x2c4),
          ('field_36c', 'i', 0x36c), ('field_3a4', 'i', 0x3a4)]
N = len(LAYOUT)
GET = '\n'.join(f'    p.{n} = ({CTYPE[f]})v[{i}];' for i, (n, f, _) in enumerate(LAYOUT))
PUT = '\n'.join(f'    v[{i}] = (long long)p.{n};' for i, (n, _, _) in enumerate(LAYOUT))
WRAPPER = r'''
#include "player_glide.hpp"
using namespace s3k_player;
struct Log { int n; long long e[16][5]; };
static void add(Log* l, long long a, long long b, long long c, long long d, long long e) {
    if (l->n < 16) { long long* x = l->e[l->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; x[4]=e; }
    ++l->n;
}
static int C[512];
struct Eng {
    Log* log; const int* hits; const int* moves; int jumping_after; int probes; SpindashDust dust;
    template <class P> void set_animation(P& p, std::uint16_t af, std::uint16_t a, bool force, std::int32_t frame) {
        add(log, 1, af, a, force, frame);
        if (p.animation != a || force) {
            p.animation = a; p.frame_id = frame; p.anim_speed = (std::uint16_t)((a * 37 + 5) & 0xff);
        }
    }
    std::int32_t play_sfx(std::uint16_t sfx) { add(log, 3, sfx, 0, 0xff, 0); return 0; }
    std::int32_t cos512(std::int32_t a) { return C[a & 0x1ff]; }
    bool tile_collision(GlidePlayer& p, std::uint8_t layers, std::uint8_t mode, std::uint8_t plane, std::int32_t xo, std::int32_t yo, bool set) {
        add(log, 25, layers | (mode << 8) | (plane << 16), xo, yo, set);
        p.x = (std::int32_t)((std::uint32_t)p.x + (std::uint32_t)moves[probes]);
        return hits[probes++] != 0;
    }
    void camera_shake(int a, int b, int c, int d, int e) { add(log, 26, a, b, c, d * 16 + e); }
    SpindashDust& spawn_spindash_dust(GlidePlayer&, std::uint16_t cls, std::int32_t x, std::int32_t y) { add(log, 4, cls, 1, x, y); return dust; }
    void air_control(GlidePlayer&) { add(log, 11, 0, 0, 0, 0); }
    void gravity_true(GlidePlayer&) { add(log, 12, 0, 0, 0, 0); }
    void jump_start(GlidePlayer& p) { add(log, 13, 0, 0, 0, 0); p.jumping = jumping_after; }
};
extern "C" void set_table(const int* c) { for (int i = 0; i < 512; ++i) C[i] = c[i]; }
extern "C" void step(int which, long long* v, const int* sc, const int* hits, const int* moves, Log* log) {
    GlidePlayer p;
%s
    p.has_linked = v[%d] != 0; p.camera_bc = (int)v[%d];
    Eng e{log, hits, moves, sc[13], 0, {}};
    e.dust.state.callback = (std::uint64_t)v[%d]; e.dust.state.timer = (int)v[%d]; e.dust.state.priority = (unsigned char)v[%d];
    e.dust.draw_group = (unsigned char)v[%d];
    GlideScene s;
    s.floor_mode = (unsigned char)sc[0]; s.zone_220 = sc[1]; s.bounds_top = sc[2]; s.bounds_bottom = sc[3];
    s.sfx_charge = (unsigned short)sc[4]; s.sfx_grab = (unsigned short)sc[5]; s.sfx_land = (unsigned short)sc[6];
    s.sfx_slide = (unsigned short)sc[7]; s.sfx_super_grab = (unsigned short)sc[8]; s.dust_class = (unsigned short)sc[9];
    s.dust_frames = (unsigned short)sc[10];
    if (which == 0) glide_state(p, s, false, e);
    else if (which == 1) glide_state(p, s, true, e);
    else if (which == 2) state_glide_drop(p, s, e);
    else state_glide_slide(p, s, e);
%s
    v[%d] = p.camera_bc;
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
    dll.set_table((ctypes.c_int * 512)(*COS512))
    ip = ctypes.POINTER(ctypes.c_int)
    dll.step.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.c_longlong), ip, ip, ip, ctypes.POINTER(Log)]
    return dll


class GlideEmu(RollEmu):
    def __init__(self, exe):
        super().__init__(exe, {})
        mu = self.mu
        data = Path(exe).read_bytes()
        for lo in (0x1401c1000, 0x1401e8000, 0x1401e9000, 0x1401ea000):
            try:
                mu.mem_map(lo, 0x1000, UC_PROT_ALL)
                mu.mem_write(lo, data[CODE_FILE + lo - CODE_VA:CODE_FILE + lo + 0x1000 - CODE_VA])
            except UcError:
                pass   # already mapped by a base class
        self.stubs = STUBS
        for va in STUBS:
            mu.mem_write(va, b'\xc3')
            mu.hook_add(UC_HOOK_CODE, self.on_callee, begin=va, end=va)
        mu.mem_map(INFO, 0x1000, UC_PROT_ALL)
        mu.mem_write(0x142e70188, struct.pack('<Q', INFO))
        self.cos, self.tile = self.STUBS + 0x120, self.STUBS + 0x128
        mu.mem_write(self.API + 0x138, struct.pack('<Q', self.cos))
        mu.mem_write(self.API + 0x430, struct.pack('<Q', self.tile))
        mu.mem_write(self.cos, b'\xc3')
        mu.mem_write(self.tile, b'\xc3')
        mu.hook_add(UC_HOOK_CODE, self.on_glide_api, begin=self.cos, end=self.tile)
        self.hits, self.moves, self.jumping_after, self.probes = [0, 0], [0, 0], 0, 0

    def on_callee(self, mu, address, size, _):
        kind = self.stubs[address]
        if kind == 26:
            sp = mu.reg_read(UC_X86_REG_RSP)
            fifth = struct.unpack('<i', bytes(mu.mem_read(sp + 0x28, 4)))[0]
            self.log.append((26, mu.reg_read(UC_X86_REG_RCX) & 0xffffffff, mu.reg_read(UC_X86_REG_RDX) & 0xffffffff,
                             mu.reg_read(UC_X86_REG_R8) & 0xffffffff, (mu.reg_read(UC_X86_REG_R9) & 0xffffffff) * 16 + fifth))
            return
        assert mu.reg_read(UC_X86_REG_RCX) == self.PLAYER
        self.log.append((kind, 0, 0, 0, 0))
        if kind == 13:
            mu.mem_write(self.PLAYER + 0x1f0, struct.pack('<i', self.jumping_after))

    def on_glide_api(self, mu, address, size, _):
        if address == self.cos:
            mu.reg_write(UC_X86_REG_RAX, COS512[mu.reg_read(UC_X86_REG_RCX) & 0x1ff] & 0xffffffff)
            return
        assert mu.reg_read(UC_X86_REG_RCX) == self.PLAYER
        sp = mu.reg_read(UC_X86_REG_RSP)
        xo, yo, setp = struct.unpack('<iii', bytes(mu.mem_read(sp + 0x28, 4)) + bytes(mu.mem_read(sp + 0x30, 4)) +
                                     bytes(mu.mem_read(sp + 0x38, 4)))
        key = (mu.reg_read(UC_X86_REG_RDX) & 0xff) | ((mu.reg_read(UC_X86_REG_R8) & 0xff) << 8) | \
              ((mu.reg_read(UC_X86_REG_R9) & 0xff) << 16)
        self.log.append((25, key, xo, yo, setp))
        x = struct.unpack('<i', bytes(mu.mem_read(self.PLAYER + 8, 4)))[0]
        mu.mem_write(self.PLAYER + 8, struct.pack('<i', (x + self.moves[self.probes] + 2**31) % 2**32 - 2**31))
        mu.reg_write(UC_X86_REG_RAX, self.hits[self.probes])
        self.probes += 1


def rnd_player(r, which):
    angle = [r.choice([0x100, 0x100, 0xfc, 0x80, 0x7f, 0x7c, 0, r.randint(0, 0x100), r.randint(-8, 0x110)]),
             r.choice([0, 0, 4, 0x80, 0x7f, 0x84, 0x100, r.randint(0, 0x100), r.randint(-8, 0x110)]),
             r.choice([0, 0, 1, 0xf, 0x10, 0x11, r.randint(-3, 20)]),
             r.choice([0, 0, 1, 7, 0xf, 0x10, r.randint(-3, 20)])][which]
    speed = r.choice([0x40000, 0x3ffff, 0x3f000, 0x45555, 0x45554, 0x180000, 0x17ffff, 0x17fc00, 0, r.randint(0, 0x200000)])
    v = dict(x=r.randint(-2**31, 2**31 - 1), y=r.choice([r.randint(-2**31, 2**31 - 1), r.randint(0, 0x400000)]),
             vx=r.choice([0, 0, 0x90000, -0x90000, r.randint(-0x200000, 0x200000)]),
             vy=r.choice([0, 0x8000, 0x8001, -0x8000, -0x8001, r.randint(-0x100000, 0x100000)]),
             ground_speed=r.choice([0, 0x2000, -0x2000, 0x2001, -0x1fff, r.randint(-0x100000, 0x100000)]),
             on_ground=r.choice([0, 0, 1, 2]), flags=r.randint(0, 255), draw_group=r.randint(0, 255),
             collision_layers=r.randint(0, 255), collision_plane=r.randint(0, 255), collision_mode=r.choice([0, 0, 1, 2, 3]),
             frame_id=r.choice([0, 1, 2, 3, r.randint(-2, 9)]), animation=r.choice([0x48, 0x49, 0x4a, r.randint(0, 0x60)]),
             anim_speed=r.randint(0, 0xffff), anim_14a=r.randint(0, 0xffff), ani_frames=r.randint(0, 0xffff),
             glide_angle=angle, field_1b0=r.randint(-5, 5), charge=r.randint(-9, 0x90000), charge_count=r.randint(-2, 12),
             skid_timer=r.randint(-5, 30), field_1e8=r.choice([0, 0, 1]), jumping=r.choice([0, 1]),
             field_1f4=r.choice([0, 0, 2, 1]), ability_speed=speed, input_down=r.choice([0, 0, 1, 2]),
             input_left=r.choice([0, 0, 0, 1, 2]), input_right=r.choice([0, 0, 0, 1, 2]), jump_press=r.choice([0, 1, 2]),
             jump_hold=r.choice([1, 1, 1, 0, 2]), ability_timer=r.randint(-2, 3), field_36c=r.choice([0, 0, 1]),
             field_3a4=r.choice([0, 0, 1]), **{'state.callback': r.choice(STATES), 'state.timer': r.choice([0, 0, 2, -1]),
                                             'state.priority': r.choice([0, 0, 0, 1, 0xff])})
    if which < 2 and r.random() < 0.3:   # directed: fully turned with no speed, probing the wall
        v.update(glide_angle=0 if which else 0x100, vx=0, on_ground=0, jump_hold=1, input_left=0, input_right=0)
    elif which < 2 and r.random() < 0.3:   # directed: the turn lands on a frame boundary
        g = r.choice([0x2c, 0x2d, 0x56, 0x57, 0xa9, 0xaa, 0xd3, 0xd4])
        v.update(glide_angle=g + 4 if which else g - 4, on_ground=0, jump_hold=1, field_36c=0)
    return v


def main(exe, iterations):
    r = random.Random(0x474c4944)
    emu = GlideEmu(exe)
    names = list(ROUTINES)
    bad = {n: 0 for n in names}
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        for i in range(4 * iterations):
            which = i % 4
            v = rnd_player(r, which)
            fm = r.choice([0, 0, 1, 2, 2, 3])
            idx = r.randint(0, 3)
            top = r.choice([v['y'] - 0x100000, v['y'] - 0x100001, v['y'] - 0xfffff, r.randint(-2**31, 2**31 - 1)])
            bottom = r.choice([v['y'] + 0x100000, v['y'] + 0x100001, v['y'] + 0xfffff, r.randint(-2**31, 2**31 - 1)])
            wrap = lambda x: (x + 2**31) % 2**32 - 2**31
            sc = [fm, r.choice([0, 0, 0x10000, 0x10001, -0x10000, -0x10001, 0x20000, 0x20001, -0x20000, -0x20001,
                                r.randint(-0x80000, 0x80000)]), wrap(top), wrap(bottom),
                  *[r.randint(0, 0xffff) for _ in range(7)], 0, 0, r.choice([0, 1])]
            emu.hits = [r.choice([0, 1]), r.choice([0, 1])]
            m = r.choice([0, -0x10000, 0x8000, r.randint(-0x100000, 0x100000)])
            emu.moves = [m, m if r.random() < 0.5 else r.choice([0, -0x10000, r.randint(-0x100000, 0x100000)])]
            emu.jumping_after = sc[13]
            emu.probes = 0
            linked = r.random() < 0.6
            cam = r.randint(-9, 9)
            dust = (r.choice([0, 0x123450]), r.randint(-2, 2), r.choice([0, 0, 1, 0xff]), r.randint(0, 255))

            def pre(mu):
                mu.mem_write(emu.PLAYER + 0x130, struct.pack('<Q', LINK if linked else 0))
                mu.mem_write(LINK + 0xbc, struct.pack('<i', cam))
                mu.mem_write(DUST, bytes(0x100))
                mu.mem_write(DUST + 0x57, bytes([dust[3]]))
                mu.mem_write(DUST + 0x60, struct.pack('<QiBBBB', dust[0] + BASE if dust[0] else 0, dust[1], 0, 0, 0, dust[2]))
                mu.mem_write(INFO + 0x26, struct.pack('<H', idx))
                mu.mem_write(emu.ZONE + 0x1b0 + 4 * idx, struct.pack('<i', sc[2]))
                mu.mem_write(emu.ZONE + 0x1c0 + 4 * idx, struct.pack('<i', sc[3]))
                mu.mem_write(STATIC + 0x1250, struct.pack('<H', sc[4]))
                mu.mem_write(STATIC + 0x1262, struct.pack('<H', sc[5]))
                mu.mem_write(STATIC + 0x1274, struct.pack('<HH', sc[6], sc[7]))
                mu.mem_write(STATIC + 0x1288, struct.pack('<H', sc[8]))
                mu.mem_write(DUST_CLASS, struct.pack('<HHH', sc[9], 0, sc[10]))
            extra = {}

            def post(mu):
                extra['cam'] = struct.unpack('<i', bytes(mu.mem_read(LINK + 0xbc, 4)))[0] if linked else cam
                cb, t, _, _, _, pr = struct.unpack('<QiBBBB', bytes(mu.mem_read(DUST + 0x60, 16)))
                extra['dust'] = (cb - BASE if cb else 0, t, pr, mu.mem_read(DUST + 0x57, 1)[0])
            want = run_emu(emu, ROUTINES[names[which]], LAYOUT, v, fm, sc[1], pre=pre, post=post)
            want['cam'], want['dust'] = extra['cam'], extra['dust']
            log = Log()
            arr = (ctypes.c_longlong * (N + 6))(*[v[n] for n, _, _ in LAYOUT], int(linked), cam, *dust)
            ia = ctypes.c_int * 2
            dll.step(which, arr, (ctypes.c_int * 14)(*sc), ia(*emu.hits), ia(*emu.moves), ctypes.byref(log))
            got = {n: arr[k] & ((1 << 64) - 1) if f == 'Q' else arr[k] for k, (n, f, _) in enumerate(LAYOUT)}
            got['calls'] = [tuple(log.e[k]) for k in range(min(log.n, 16))]
            got['cam'] = arr[N + 1]
            got['dust'] = (arr[N + 2] & ((1 << 64) - 1), arr[N + 3], arr[N + 4], arr[N + 5])
            compare(bad, names[which], v, want, got)
        for name, b in bad.items():
            print(f'routine {name}: {iterations - b}/{iterations} identical')
        return 1 if any(bad.values()) else 0


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 50000))
