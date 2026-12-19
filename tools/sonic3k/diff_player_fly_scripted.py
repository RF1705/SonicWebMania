#!/usr/bin/env python3
"""Differential test of player_fly_scripted.hpp against the original routines.

State_FlyBoss (RVA 0x1e8540, which ends in the original State_Fly 0x1e80b0) and
State_FlyToPlayer (0x1e89e0) run in the Unicorn emulator with the original slot setter. Logging
stubs replace air control 0x1deb50 (writes a chosen on-ground flag), the carry routine 0x1db2d0
(writes a chosen leader state and vy), the input restore 0x1e46c0, the camera target 0x1c2000
and the arrival 0x1dde30; engine stubs stand in for GetEntity (+0x38, the test's leader),
Sin512 (+0x130), SetSpriteAnimation (+0x388) and PlaySfx (+0x4d0). The screen info, the water
object, the marker +0x328, the camera +0x130 and the Zone stand-in +0x2c8 are test memory.

    python3 diff_player_fly_scripted.py /path/to/SonicOrigins.exe [iterations]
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
from unicorn.x86_const import UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX

from diff_player_ground import BASE, CODE_FILE, CODE_VA, ROOT
from diff_player_glide import INFO, GlideEmu
from diff_player_jump import LINK, STATIC
from diff_player_roll_spindash import compare, run_emu, slot
from diff_player_state_air import Log

ROUTINES = {'fly_boss': 0x1401e8540, 'fly_to_player': 0x1401e89e0}
CARRY, RESTORE, CAMERA, ARRIVE = 0x1401db2d0, 0x1401e46c0, 0x1401c2000, 0x1401dde30
LEADER, MARKER, WATER, SCREEN = 0x3e0000000, 0x3e1000000, 0x3e2000000, 0x3e3000000
SIN512 = [round(512 * math.sin(2 * math.pi * i / 512)) for i in range(512)]
STATES = [0x1e8540, 0x1e89e0, 0x1e80b0, 0x1ea160, 0]
PARTNER_STATES = [0x1e69b0, 0x1e69b0, 0x15fa20, 0x1ea160, 0x1e63a0, 0x1e7ac0, 0x1e7f80, 0x1ec680, 0]
INPUTS = [0x1e4590, 0x1e3a90, 0x1e4110, 0]
CTYPE = {'i': 'std::int32_t', 'B': 'std::uint8_t', 'H': 'std::uint16_t', 'Q': 'std::uint64_t'}
PLAYER = [('x', 'i', 0x8), ('y', 'i', 0xc), ('scale_x', 'i', 0x10), ('scale_y', 'i', 0x14), ('vx', 'i', 0x18),
          ('vy', 'i', 0x1c), ('angle', 'i', 0x28), ('field_48', 'i', 0x48), ('field_4c', 'i', 0x4c),
          ('on_ground', 'i', 0x50), ('flags', 'B', 0x56), ('draw_group', 'B', 0x57), ('draw_flags', 'B', 0x5b),
          ('field_5d', 'B', 0x5d), *slot('state', 0xf0), *slot('gravity_state', 0x120), ('frame_id', 'i', 0x140),
          ('animation', 'H', 0x144), ('anim_speed', 'H', 0x148), ('ani_frames', 'H', 0x190), ('field_196', 'H', 0x196),
          ('character_id', 'i', 0x1a8), ('fly_timer', 'i', 0x1ac), ('hover_timer', 'i', 0x1bc), ('field_1c4', 'i', 0x1c4),
          ('field_1cc', 'i', 0x1cc), ('underwater', 'i', 0x1dc), ('field_1e8', 'i', 0x1e8), ('field_20c', 'i', 0x20c),
          ('fly_accel', 'i', 0x244), ('input_up', 'i', 0x2a8), ('input_down', 'i', 0x2ac), ('input_left', 'i', 0x2b0),
          ('input_right', 'i', 0x2b4), ('jump_press', 'i', 0x2b8), ('jump_hold', 'i', 0x2bc), ('arrived', 'i', 0x308),
          ('field_30c', 'i', 0x30c), ('field_36c', 'i', 0x36c)]
PARTNER = [('x', 'i', 0x8), ('y', 'i', 0xc), ('vx', 'i', 0x18), ('vy', 'i', 0x1c), ('field_3e', 'H', 0x3e),
           ('flags', 'B', 0x56), ('draw_group', 'B', 0x57), *slot('state', 0xf0), *slot('gravity_state', 0x120),
           *slot('input_state', 0x290), *slot('saved_input', 0x378), ('underwater', 'i', 0x1dc), ('field_1e8', 'i', 0x1e8),
           ('input_up', 'i', 0x2a8), ('input_down', 'i', 0x2ac), ('input_left', 'i', 0x2b0), ('input_right', 'i', 0x2b4),
           ('jump_press', 'i', 0x2b8), ('jump_hold', 'i', 0x2bc), ('field_30c', 'i', 0x30c)]
NP, NQ = len(PLAYER), len(PARTNER)


def io(layout, var, base):
    get = '\n'.join(f'    {var}.{n} = ({CTYPE[f]})v[{base + i}];' for i, (n, f, _) in enumerate(layout))
    put = '\n'.join(f'    v[{base + i}] = (long long){var}.{n};' for i, (n, _, _) in enumerate(layout))
    return get, put


PG, PP = io(PLAYER, 'p', 0)
LG, LP = io(PARTNER, 'e.leader', NP)
ZG, ZP = io(PARTNER, 'e.zone', NP + NQ)
X = NP + 2 * NQ   # extra outputs: marker x, y, camera x, y, static +0x1218
WRAPPER = r'''
#include "player_fly_scripted.hpp"
using namespace s3k_player;
struct Log { int n; long long e[16][5]; };
static void add(Log* l, long long a, long long b, long long c, long long d, long long e) {
    if (l->n < 16) { long long* x = l->e[l->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; x[4]=e; }
    ++l->n;
}
static int S[512];
struct Eng {
    Log* log; const int* sc; FlyPartner leader, zone; FlyMarker marker; FlyCamera camera;
    void air_control(FlyScriptPlayer& p) { add(log, 11, 0, 0, 0, 0); p.on_ground = sc[11]; }
    FlyPartner& leader_entity(std::uint16_t slot) { add(log, 32, slot, 0, 0, 0); return leader; }
    FlyPartner& zone_player() { return zone; }
    void carry(FlyScriptPlayer& p, FlyPartner& l) {
        add(log, 14, 0, 0, 0, 0); l.state.callback = (std::uint64_t)(unsigned)sc[12];
        if (sc[14]) p.vy = sc[13];
    }
    void restore_input(FlyPartner&) { add(log, 40, 0, 0, 0, 0); }
    void camera_set_target(std::int32_t screen, FlyMarker& m) { add(log, 41, screen, &m == &marker, 0, 0); }
    void arrive(FlyScriptPlayer&, FlyPartner& t) { add(log, 42, 1, &t == &zone, 0, 0); }
    std::int32_t sin512(std::int32_t a) { return S[a & 0x1ff]; }
    void set_animation(FlyScriptPlayer& p, std::uint16_t af, std::uint16_t a, bool force, std::int32_t frame) {
        add(log, 1, af, a, force, frame);
        if (p.animation != a || force) {
            p.animation = a; p.frame_id = frame; p.anim_speed = (std::uint16_t)((a * 37 + 5) & 0xff);
        }
    }
    std::int32_t play_sfx(std::uint16_t sfx) { add(log, 3, sfx, 0, 0xff, 0); return 0; }
};
extern "C" void set_table(const int* s) { for (int i = 0; i < 512; ++i) S[i] = s[i]; }
extern "C" void step(int which, long long* v, const int* sc, Log* log) {
    FlyScriptPlayer p;
    Eng e{log, sc, {}, {}, {}, {}};
%s
%s
%s
    e.marker.x = sc[34]; e.marker.y = sc[35]; p.marker = &e.marker;
    e.camera.x = sc[32]; e.camera.y = sc[33]; e.camera.targets_marker = sc[30] != 0; e.camera.screen = sc[31];
    p.camera = sc[29] ? &e.camera : nullptr;
    if (which == 0) {
        FlyBossScene s;
        s.fly.floor_mode = (unsigned char)sc[0]; s.fly.scene_0 = sc[1]; s.fly.slot = (unsigned short)sc[2];
        for (int i = 0; i < 4; ++i) { s.fly.bounds_top[i] = sc[3 + i]; s.fly.bounds_bottom[i] = sc[7 + i]; }
        s.screen_y = sc[15]; s.screen_h = sc[17]; s.sfx_boss = (unsigned short)sc[28];
        state_fly_boss(p, s, e);
        v[%d + 4] = sc[36];
    } else {
        FlyToScene s;
        s.floor_mode = (unsigned char)sc[0]; s.scene_0 = sc[1]; s.scene_4c34a8 = sc[27];
        s.screen_y = sc[15]; s.screen_w = sc[16]; s.screen_h = sc[17]; s.center_x = sc[18]; s.center_y = sc[19];
        s.has_water = sc[20] != 0; s.water_level = sc[21]; s.zone_220 = sc[22]; s.zone_261 = (unsigned char)sc[23];
        s.static_0 = (unsigned short)sc[24]; s.dest_x = sc[25]; s.dest_y = sc[26]; s.static_1218 = sc[36];
        state_fly_to_player(p, s, e);
        v[%d + 4] = s.static_1218;
    }
%s
%s
%s
    v[%d] = e.marker.x; v[%d + 1] = e.marker.y; v[%d + 2] = e.camera.x; v[%d + 3] = e.camera.y;
}
''' % (PG, LG, ZG, X, X, PP, LP, ZP, X, X, X, X)


def build_lib(tmp):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(WRAPPER)
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-fwrapv', '-Wall', '-Wextra', '-Werror', '-shared',
                    '-fPIC', f'-I{ROOT}', str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    dll.set_table((ctypes.c_int * 512)(*SIN512))
    dll.step.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.c_longlong), ctypes.POINTER(ctypes.c_int), ctypes.POINTER(Log)]
    return dll


def s32(v):
    return (v + 2**31) % 2**32 - 2**31


def pack(layout, v):
    raw = bytearray(0x400)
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


class FlyScriptEmu(GlideEmu):
    def __init__(self, exe):
        super().__init__(exe)
        mu = self.mu
        data = Path(exe).read_bytes()
        for lo in (0x1401c2000, 0x1401db000, 0x1401dd000, 0x1401e4000, 0x1401e8000):
            try:
                mu.mem_map(lo, 0x1000, UC_PROT_ALL)
                mu.mem_write(lo, data[CODE_FILE + lo - CODE_VA:CODE_FILE + lo + 0x1000 - CODE_VA])
            except UcError:
                pass   # already mapped by a base class
        for va in (LEADER, MARKER, WATER, SCREEN + 0x96000):
            mu.mem_map(va, 0x1000, UC_PROT_ALL)
        mu.mem_write(0x142e70190, struct.pack('<Q', SCREEN))
        self.stubs = {**self.stubs, CARRY: 14, RESTORE: 40, CAMERA: 41, ARRIVE: 42}
        for va in (CARRY, RESTORE, CAMERA, ARRIVE):
            mu.mem_write(va, b'\xc3')
            mu.hook_add(UC_HOOK_CODE, self.on_callee, begin=va, end=va)
        self.entity, self.sin = self.STUBS + 0x150, self.STUBS + 0x158
        for va, off in ((self.entity, 0x38), (self.sin, 0x130)):
            mu.mem_write(self.API + off, struct.pack('<Q', va))
            mu.mem_write(va, b'\xc3')
        mu.hook_add(UC_HOOK_CODE, self.on_script_api, begin=self.entity, end=self.sin)
        self.sc = [0] * 37

    def on_callee(self, mu, address, size, _):
        kind = self.stubs[address]
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        if kind == 40:
            assert rcx == LEADER
            self.log.append((40, 0, 0, 0, 0))
        elif kind == 41:
            self.log.append((41, s32(rcx & 0xffffffff), int(rdx == MARKER), 0, 0))
        elif kind == 42:
            assert rcx == self.PLAYER and rdx in (LEADER, self.ZONE + 0x2c8)
            self.log.append((42, 1, int(rdx != LEADER), 0, 0))
        else:
            assert rcx == self.PLAYER
            self.log.append((kind, 0, 0, 0, 0))
            if kind == 11:
                mu.mem_write(self.PLAYER + 0x50, struct.pack('<i', self.sc[11]))
            elif kind == 14:
                assert rdx == LEADER
                cb = self.sc[12]
                mu.mem_write(LEADER + 0xf0, struct.pack('<Q', cb + BASE if cb else 0))
                if self.sc[14]:
                    mu.mem_write(self.PLAYER + 0x1c, struct.pack('<i', self.sc[13]))

    def on_script_api(self, mu, address, size, _):
        rcx = mu.reg_read(UC_X86_REG_RCX)
        if address == self.entity:
            self.log.append((32, rcx & 0xffff, 0, 0, 0))
            mu.reg_write(UC_X86_REG_RAX, LEADER)
        else:
            mu.reg_write(UC_X86_REG_RAX, SIN512[rcx & 0x1ff] & 0xffffffff)


def ypos(r, base):
    """A y whose pixel word sits near base (signed 16-bit)."""
    pix = r.choice([base + d for d in (-0x31, -0x30, -0x2f, -0x19, -0x18, -0x17, -1, 0, 1, 0x1f, 0x20, 0x21)] +
                   [r.randint(-0x8000, 0x7fff)])
    return s32(((pix & 0xffff) << 16) | r.randint(0, 0xffff))


def rnd_partner(r, near_y):
    v = dict(x=r.randint(-2**31, 2**31 - 1), y=near_y, vx=r.randint(-0x80000, 0x80000), vy=r.randint(-0x80000, 0x80000),
             field_3e=r.choice([0, 1, 2]), flags=r.randint(0, 255), draw_group=r.randint(0, 15),
             underwater=r.choice([0, 0, 1]), field_1e8=r.choice([0, 0, 0, 1]),
             input_up=r.choice([0, 0, 1, 2]), input_down=r.choice([0, 0, 1]), input_left=r.randint(0, 1),
             input_right=r.randint(0, 1), jump_press=r.randint(0, 1), jump_hold=r.randint(0, 1),
             field_30c=r.choice([0, 1, 2, 3, 4, 5, -1]))
    for name, choices in (('state', PARTNER_STATES), ('gravity_state', [0x1e31e0, 0x1e31a0, 0]),
                          ('input_state', INPUTS), ('saved_input', INPUTS)):
        v.update({name + '.callback': r.choice(choices), name + '.timer': r.choice([0, 2, -1]),
                  name + '.priority': r.choice([0, 0, 0, 1, 0xff])})
    return v


def scenario(r, which):
    fm = r.choice([0, 0, 1, 2, 2, 3])
    sy, sh = r.choice([0, 0x100, r.randint(-0x200, 0x1000)]), r.choice([224, 240, r.randint(0, 400)])
    w, cx, cy = r.choice([424, 398, 320]), r.choice([212, 199, 160]), r.choice([112, 120])
    bottom = sh + 0x40 + sy
    p = dict(x=r.randint(-2**31, 2**31 - 1), y=ypos(r, r.choice([bottom, sh - 0x38 + sy, bottom - 0x18])),
             scale_x=r.randint(0, 0x3000), scale_y=r.randint(0, 0x3000), vx=r.randint(-0x80000, 0x80000),
             vy=r.choice([0, 0x10c00, 0x10bff, 0x10c01, -0x10000, r.randint(-0x80000, 0x80000)]),
             angle=r.choice([0, 0x16a, 0x16c, 0x16d, 0x16e, 0x1fc, 0x1fd, 0x1fe, 0x200, r.randint(0, 0x200)]),
             field_48=r.randint(-9, 9), field_4c=r.randint(-9, 9), on_ground=r.choice([0, 0, 0, 1]), flags=r.randint(0, 255),
             draw_group=r.randint(0, 15), draw_flags=r.randint(0, 255), field_5d=r.randint(0, 3),
             **{'state.callback': r.choice(STATES), 'state.timer': r.choice([0, 2]), 'state.priority': r.choice([0, 0, 1, 0xff])},
             **{'gravity_state.callback': r.choice([0x1e31e0, 0]), 'gravity_state.timer': 0,
                'gravity_state.priority': r.choice([0, 0, 0xff])},
             frame_id=r.randint(-1, 5), animation=r.choice([0x4b, 0x50, 0x47, 15, 0x4c, r.randint(0, 0x60)]),
             anim_speed=r.randint(0, 0xffff), ani_frames=r.randint(0, 0xffff), field_196=r.choice([0, 1, 1, 2]),
             character_id=r.choice([1, 2, 2, 4, 4, 8, 0, 3, 6]), fly_timer=r.choice([0, 0x1df, 0x1e0, r.randint(0, 600)]),
             hover_timer=r.randint(0, 70), field_1c4=r.randint(-3, 3), field_1cc=r.randint(-3, 3),
             underwater=r.choice([0, 0, 1]), field_1e8=r.choice([0, 0, 0, 1]), field_20c=r.choice([0, 1]),
             fly_accel=r.choice([0x800, -0x2000, 0]), input_up=r.randint(0, 2), input_down=r.randint(0, 2),
             input_left=r.randint(0, 1), input_right=r.randint(0, 1), jump_press=r.randint(0, 2), jump_hold=r.randint(0, 1),
             arrived=r.choice([0, 0, 1]), field_30c=r.choice([0, 1, 2, 3, 4, 5]), field_36c=r.choice([0, 1]))
    leader = rnd_partner(r, ypos(r, r.choice([bottom, bottom + 0x20])))
    zone = rnd_partner(r, ypos(r, bottom))
    target = leader if p['field_196'] else zone
    has_water = r.random() < 0.6 or target['underwater'] != 0
    dest_x, dest_y = r.randint(-2**31, 2**31 - 1), r.randint(-2**31, 2**31 - 1)
    mx = r.choice([target['x'], s32(target['x'] + ((cx + w) << 16) + r.choice([-1, 0, 1])),
                   s32(target['x'] - ((cx + w) << 16) + r.choice([-1, 0, 1])),
                   s32(dest_x + r.choice([0, 0x20000, -0x20000, 0x1ffff, -0x1ffff, 0x200000, -0x200000])),
                   r.randint(-2**31, 2**31 - 1)])
    my = r.choice([target['y'], s32(target['y'] + ((cy + sh) << 16) + r.choice([-1, 0, 1])),
                   s32(target['y'] - ((cy + sh) << 16) + r.choice([-1, 0, 1])),
                   s32(dest_y + r.choice([0, 0x10000, -0x10000, 0x1fffff, -0x1fffff, 0x200000])), r.randint(-2**31, 2**31 - 1)])
    if r.random() < 0.5:
        dest_x = s32(mx + r.choice([0, 0x20000, -0x20000, 0x1ffff, -0x1ffff, 0x100000, -0x100000, 0x200000, -0x200000]))
        dest_y = s32(my + r.choice([0, 0x10000, -0x10000, 0x1ffff, 0x200000, -0x200000]))
    sc = [fm, r.choice([0, 0, 1, 3]), r.randint(0, 3), *[r.randint(-2**31, 2**31 - 1) for _ in range(8)],
          r.choice([p['on_ground'], 0]), r.choice([leader['state.callback'], 0x1e69b0, 0x1ea160]),
          r.choice([0, -0x20000, 0x20000]), r.choice([0, 0, 1]),
          sy, w, sh, cx, cy, int(has_water), r.choice([target['y'], my, r.randint(-2**31, 2**31 - 1)]),
          r.choice([0, 0, 0x10000, -0x10000, r.randint(-0x80000, 0x80000)]), r.randint(0, 15),
          r.choice([target['field_3e'], 0, 1]), dest_x, dest_y, r.choice([0, 1, 1, 2]), r.randint(0, 0xffff),
          r.choice([0, 1, 1]), r.choice([0, 1]), r.randint(0, 3), r.randint(-9, 9), r.randint(-9, 9), mx, my,
          r.randint(-9, 9)]
    if which == 1 and fm in (0, 2) and r.random() < 0.3:   # the drop-in marker lands exactly on the target
        sn = SIN512[p['angle'] & 0x1ff]
        if fm == 0:
            drop = ((sy + cy + 0x20) << 16) + (((cy - 0x20) * sn) << 8)
        else:
            drop = ((sy + cy - 0x20) << 16) + ((-((cy + 0x20) * sn)) << 8)
        target['y'] = s32(drop + r.choice([0, 0, 1, -1]))
    if which == 0 and r.random() < 0.2:   # exactly on the turn-back line
        owner = leader if p['field_196'] else p
        owner['field_30c'] = 2
        p['y'] = s32((((sh - 0x38 + sy) & 0xffff) << 16) | r.randint(0, 0xffff))
    return p, leader, zone, sc


def main(exe, iterations):
    r = random.Random(0x464c5953)
    emu = FlyScriptEmu(exe)
    names = list(ROUTINES)
    bad = {n: 0 for n in names}
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        for it in range(2 * iterations):
            which = it % 2
            p, leader, zone, sc = scenario(r, which)
            emu.sc = sc

            def pre(mu):
                mu.mem_write(LEADER, pack(PARTNER, leader))
                mu.mem_write(emu.ZONE + 0x2c8, pack(PARTNER, zone)[:0x400])
                mu.mem_write(emu.PLAYER + 0x130, struct.pack('<Q', LINK if sc[29] else 0))
                mu.mem_write(emu.PLAYER + 0x328, struct.pack('<Q', MARKER))
                mu.mem_write(MARKER + 8, struct.pack('<ii', sc[34], sc[35]))
                mu.mem_write(LINK + 8, struct.pack('<ii', sc[32], sc[33]))
                mu.mem_write(LINK + 0x70, struct.pack('<Qi', MARKER if sc[30] else LEADER, sc[31]))
                mu.mem_write(0x143db5258, struct.pack('<Q', WATER if sc[20] else 0))
                mu.mem_write(WATER + 4, struct.pack('<i', sc[21]))
                mu.mem_write(SCREEN + 0x96004, struct.pack('<5i', sc[15], sc[16], sc[17], sc[18], sc[19]))
                mu.mem_write(INFO + 0x26, struct.pack('<H', sc[2]))
                mu.mem_write(emu.ZONE + 0x1b0, struct.pack('<8i', *sc[3:11]))
                mu.mem_write(emu.ZONE + 0x220, struct.pack('<i', sc[22]))
                mu.mem_write(emu.ZONE + 0x261, bytes([sc[23]]))
                mu.mem_write(emu.SCENE, struct.pack('<i', sc[1]))
                mu.mem_write(emu.SCENE + 0x4c34a8, struct.pack('<i', sc[27]))
                mu.mem_write(STATIC, struct.pack('<H', sc[24]))
                mu.mem_write(STATIC + 0x120c, struct.pack('<ii', sc[25], sc[26]))
                mu.mem_write(STATIC + 0x1218, struct.pack('<i', sc[36]))
                mu.mem_write(STATIC + 0x1264, struct.pack('<H', sc[28]))
            extra = {}

            def post(mu):
                extra['leader'] = unpack(PARTNER, bytes(mu.mem_read(LEADER, 0x400)))
                extra['zone'] = unpack(PARTNER, bytes(mu.mem_read(emu.ZONE + 0x2c8, 0x400)))
                extra['marker'] = struct.unpack('<ii', bytes(mu.mem_read(MARKER + 8, 8)))
                extra['camera'] = struct.unpack('<ii', bytes(mu.mem_read(LINK + 8, 8)))
                extra['static_1218'] = struct.unpack('<i', bytes(mu.mem_read(STATIC + 0x1218, 4)))[0]
            want = run_emu(emu, ROUTINES[names[which]], PLAYER, p, sc[0], sc[22], pre=pre, post=post)
            want.update(extra)
            log = Log()
            arr = (ctypes.c_longlong * (X + 5))(*[p[n] for n, _, _ in PLAYER], *[leader[n] for n, _, _ in PARTNER],
                                                *[zone[n] for n, _, _ in PARTNER], 0, 0, 0, 0, 0)
            dll.step(which, arr, (ctypes.c_int * len(sc))(*sc), ctypes.byref(log))
            mask = lambda k, f: arr[k] & ((1 << 64) - 1) if f == 'Q' else arr[k]
            got = {n: mask(k, f) for k, (n, f, _) in enumerate(PLAYER)}
            got['calls'] = [tuple(log.e[k]) for k in range(min(log.n, 16))]
            got['leader'] = {n: mask(NP + k, f) for k, (n, f, _) in enumerate(PARTNER)}
            got['zone'] = {n: mask(NP + NQ + k, f) for k, (n, f, _) in enumerate(PARTNER)}
            got['marker'], got['camera'] = (arr[X], arr[X + 1]), (arr[X + 2], arr[X + 3])
            got['static_1218'] = arr[X + 4]
            compare(bad, names[which], p, want, got)
        for name, b in bad.items():
            print(f'routine {name}: {iterations - b}/{iterations} identical')
        return 1 if any(bad.values()) else 0


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 50000))
