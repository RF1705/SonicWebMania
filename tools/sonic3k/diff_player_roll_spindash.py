#!/usr/bin/env python3
"""Differential test of player_roll_spindash.hpp against the original routines.

* State_Roll (RVA 0x1eba50) with its callees replaced by logging stubs (rotation 0x1e5530,
  roll movement 0x1deef0, which sets a new ground speed and on-ground flag, and the jump
  0x1ddbb0), so the test checks which values are read after these calls.
* Roll movement 0x1deef0 with the original code (leaving the ground 0x1e5010 stubbed).
* State_Spindash 0x1ebb40 with the original code (roll start 0x1de460 stubbed); stubs stand in
  for the engine: entity iteration (+0x18), CreateEntity (+0x70), SetSpriteAnimation (+0x388),
  ProcessAnimation (+0x3c8), PlaySfx (+0x4d0, returns a channel), StopSfx (+0x4d8) and
  SetChannelAttributes (+0x4e8, float arguments compared bit for bit).

    python3 diff_player_roll_spindash.py /path/to/SonicOrigins.exe [iterations]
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
from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_XMM1,
                               UC_X86_REG_XMM2, UC_X86_REG_XMM3)

from diff_player_ground import BASE, CODE_FILE, CODE_VA, ROOT, SIN
from diff_player_ground_animation import DUST, DUST_CLASS, AnimEmu
from diff_player_jump import LINK, STATIC
from diff_player_state_air import Log

STATE_ROLL, ROLL_MOVE, SPINDASH = 0x1401eba50, 0x1401deef0, 0x1401ebb40
ROLL_STUBS = {0x1401e5530: 10, 0x1401deef0: 11, 0x1401ddbb0: 13}
OTHER_STUBS = {0x1401e5010: 15, 0x1401de460: 14}
ENTS = 0x3a0000000
STATES = [0, 0x1ea160, 0x1eba50, 0x1ec680, 0x1ec680, 0x1e63a0, 0x123450]
CTYPE = {'i': 'std::int32_t', 'B': 'std::uint8_t', 'H': 'std::uint16_t', 'Q': 'std::uint64_t'}


def slot(name, off):
    return [(name + '.callback', 'Q', off), (name + '.timer', 'i', off + 8), (name + '.priority', 'B', off + 0xf)]


ROLL = [('ground_speed', 'i', 0x34), ('on_ground', 'i', 0x50), *slot('state', 0xf0), *slot('gravity_state', 0x120),
        ('anim_speed', 'H', 0x148), ('character_id', 'i', 0x1a8), ('jump_press', 'i', 0x2b8), ('apply_jump_cap', 'i', 0x2c0)]
MOVE = [('y', 'i', 0xc), ('angle', 'i', 0x28), ('ground_speed', 'i', 0x34), ('flags', 'B', 0x56),
        ('collision_mode', 'B', 0x5a), *slot('state', 0xf0), ('frame_id', 'i', 0x140), ('animation', 'H', 0x144),
        ('anim_speed', 'H', 0x148), ('ani_frames', 'H', 0x190), ('swap_inputs', 'i', 0x1e4), ('jump_offset', 'i', 0x214),
        ('roll_friction', 'i', 0x238), ('roll_deceleration', 'i', 0x23c), ('input_left', 'i', 0x2b0),
        ('input_right', 'i', 0x2b4)]
SPIN = [('x', 'i', 0x8), ('y', 'i', 0xc), ('angle', 'i', 0x28), ('ground_speed', 'i', 0x34), ('on_ground', 'i', 0x50),
        ('flags', 'B', 0x56), ('draw_group', 'B', 0x57), *slot('state', 0xf0), *slot('air_state', 0x100),
        ('frame_id', 'i', 0x140), ('animation', 'H', 0x144), ('anim_speed', 'H', 0x148), ('ani_frames', 'H', 0x190),
        ('charge', 'i', 0x1b4), ('charge_count', 'i', 0x1b8), ('camera_lag', 'i', 0x1d0), ('field_1e0', 'i', 0x1e0),
        ('field_1f4', 'i', 0x1f4), ('input_down', 'i', 0x2ac), ('jump_press', 'i', 0x2b8)]
SPIN_EXTRA = ['has_linked', *[f'linked_state.{k}' for k in ('callback', 'timer', 'priority')],
              *[f'dust.state.{k}' for k in ('callback', 'timer', 'priority')], 'dust.draw_group']


def io(layout, struct_name, var='p', base=0):
    get = '\n'.join(f'    {var}.{n} = ({CTYPE[f]})v[{base + i}];' for i, (n, f, _) in enumerate(layout))
    put = '\n'.join(f'    v[{base + i}] = (long long){var}.{n};' for i, (n, _, _) in enumerate(layout))
    return get, put


RG, RP = io(ROLL, 'RollStatePlayer')
MG, MP = io(MOVE, 'RollMovePlayer')
SG, SP = io(SPIN, 'SpindashPlayer')
NS = len(SPIN)
WRAPPER = r'''
#include "player_roll_spindash.hpp"
#include <cstring>
using namespace s3k_player;
struct Log { int n; long long e[16][5]; };
static void add(Log* l, long long a, long long b, long long c, long long d, long long e) {
    if (l->n < 16) { long long* x = l->e[l->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; x[4]=e; }
    ++l->n;
}
static long long bits(float f) { unsigned u; std::memcpy(&u, &f, 4); return u; }
static int S[256];
struct Eng {
    Log* log; int speed_after; int on_ground_after; int channel;
    const long long* ents; int n_ents; const float* pitch; SpindashDust dust;
    std::int32_t sin256(std::int32_t a) { return S[a & 255]; }
    template <class P> void set_animation(P& p, std::uint16_t af, std::uint16_t a, bool force, std::int32_t frame) {
        add(log, 1, af, a, force, frame);
        if (p.animation != a || force) {
            p.animation = a; p.frame_id = frame; p.anim_speed = (std::uint16_t)((a * 37 + 5) & 0xff);
        }
    }
    void smooth_rotation(RollStatePlayer&) { add(log, 10, 0, 0, 0, 0); }
    void roll_movement(RollStatePlayer& p) { add(log, 11, 0, 0, 0, 0); p.ground_speed = speed_after; p.on_ground = on_ground_after; }
    void jump_start(RollStatePlayer&) { add(log, 13, 0, 0, 0, 0); }
    void leave_ground(RollMovePlayer&) { add(log, 15, 0, 0, 0, 0); }
    void roll_start(SpindashPlayer&) { add(log, 14, 0, 0, 0, 0); }
    void process_animation(SpindashPlayer&) { add(log, 6, 0, 0, 0, 0); }
    template <class F> void for_each_entity(std::uint16_t cls, F f) {
        add(log, 7, cls, 0, 0, 0);
        for (int i = 0; i < n_ents; ++i) f((std::uint64_t)ents[2 * i], ents[2 * i + 1] ? (const void*)selfp : (const void*)&dust);
    }
    const void* selfp = nullptr;
    SpindashDust& spawn_spindash_dust(SpindashPlayer&, std::uint16_t cls, std::int32_t x, std::int32_t y) {
        add(log, 4, cls, 1, x, y); return dust;
    }
    std::int32_t play_sfx(std::uint16_t sfx) { add(log, 3, sfx, 0, 0xff, 0); return channel; }
    void stop_sfx(std::uint16_t sfx) { add(log, 8, sfx, 0, 0, 0); }
    void set_channel_attributes(std::int32_t ch, float v, float pan, float sp) { add(log, 9, ch & 0xff, bits(v), bits(pan), bits(sp)); }
    float spindash_pitch(std::int32_t count) { return pitch[count + 4]; }
};
extern "C" void set_tables(const int* s) { for (int i = 0; i < 256; ++i) S[i] = s[i]; }
extern "C" void roll(long long* v, int speed_after, int on_ground_after, Log* log) {
    RollStatePlayer p;
%s
    Eng e{log, speed_after, on_ground_after, 0, nullptr, 0, nullptr, {}};
    state_roll(p, e);
%s
}
extern "C" void move(long long* v, int floor_mode, Log* log) {
    RollMovePlayer p;
%s
    Eng e{log, 0, 0, 0, nullptr, 0, nullptr, {}};
    roll_movement(p, (unsigned char)floor_mode, e);
%s
}
extern "C" void spin(long long* v, const int* scene, const long long* ents, int n_ents, const float* pitch, int channel, Log* log) {
    SpindashPlayer p;
%s
    p.has_linked = v[%d] != 0;
    p.linked_state.callback = (std::uint64_t)v[%d]; p.linked_state.timer = (int)v[%d]; p.linked_state.priority = (unsigned char)v[%d];
    Eng e{log, 0, 0, channel, ents, n_ents, pitch, {}};
    e.selfp = &p;
    e.dust.state.callback = (std::uint64_t)v[%d]; e.dust.state.timer = (int)v[%d]; e.dust.state.priority = (unsigned char)v[%d];
    e.dust.draw_group = (unsigned char)v[%d];
    SpindashScene s; s.zone_220 = scene[0]; s.scene_0 = scene[1]; s.scene_4c33f0 = (unsigned char)scene[2];
    s.sfx_charge = (unsigned short)scene[3]; s.sfx_release = (unsigned short)scene[4];
    s.dust_class = (unsigned short)scene[5]; s.dust_frames = (unsigned short)scene[6];
    state_spindash(p, s, e);
%s
    v[%d] = (long long)p.linked_state.callback; v[%d] = p.linked_state.timer; v[%d] = p.linked_state.priority;
    v[%d] = (long long)e.dust.state.callback; v[%d] = e.dust.state.timer; v[%d] = e.dust.state.priority;
    v[%d] = e.dust.draw_group;
}
''' % (RG, RP, MG, MP, SG, NS, NS + 1, NS + 2, NS + 3, NS + 4, NS + 5, NS + 6, NS + 7, SP,
       NS + 1, NS + 2, NS + 3, NS + 4, NS + 5, NS + 6, NS + 7)


def build_lib(tmp):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(WRAPPER)
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-fwrapv', '-Wall', '-Wextra', '-Werror', '-shared',
                    '-fPIC', f'-I{ROOT}', str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    dll.set_tables((ctypes.c_int * 256)(*SIN))
    ll, ip, lp = ctypes.POINTER(ctypes.c_longlong), ctypes.POINTER(ctypes.c_int), ctypes.POINTER(Log)
    dll.roll.argtypes = [ll, ctypes.c_int, ctypes.c_int, lp]
    dll.move.argtypes = [ll, ctypes.c_int, lp]
    dll.spin.argtypes = [ll, ip, ll, ctypes.c_int, ctypes.POINTER(ctypes.c_float), ctypes.c_int, lp]
    return dll


class RollEmu(AnimEmu):
    def __init__(self, exe, stubs):
        super().__init__(exe)
        mu = self.mu
        data = Path(exe).read_bytes()
        for lo, hi in ((0x1401eb000, 0x1401ed000),):
            mu.mem_map(lo, hi - lo, UC_PROT_ALL)
            mu.mem_write(lo, data[CODE_FILE + lo - CODE_VA:CODE_FILE + hi - CODE_VA])
        mu.mem_map(ENTS, 0x10000, UC_PROT_ALL)
        for va in (0x142787000, 0x140b94000):   # float constants 1.0 (0x142787e58) and 1.5 (0x140b9409c)
            mu.mem_map(va, 0x1000, UC_PROT_ALL)
            off = va - 0x140aa5000 + 0xaa3800   # .shared: VA 0x140aa5000 <-> file offset 0xaa3800
            mu.mem_write(va, data[off:off + 0x1000])
        self.stubs = stubs
        for va in stubs:
            mu.mem_write(va, b'\xc3')
            mu.hook_add(UC_HOOK_CODE, self.on_callee, begin=va, end=va)
        self.foreach, self.process, self.stop, self.attrs = (self.STUBS + 0xe0, self.STUBS + 0xe8,
                                                             self.STUBS + 0xf0, self.STUBS + 0xf8)
        for va, off in ((self.foreach, 0x18), (self.process, 0x3c8), (self.stop, 0x4d8), (self.attrs, 0x4e8)):
            mu.mem_write(self.API + off, struct.pack('<Q', va))
            mu.mem_write(va, b'\xc3')
        mu.hook_add(UC_HOOK_CODE, self.on_api, begin=self.foreach, end=self.attrs)
        mu.hook_add(UC_HOOK_CODE, self.on_play, begin=self.sfx, end=self.sfx)
        self.speed_after = self.on_ground_after = self.channel = 0
        self.ents = []

    def on_callee(self, mu, address, size, _):
        kind = self.stubs[address]
        self.log.append((kind, 0, 0, 0, 0))
        if kind == 11:
            mu.mem_write(self.PLAYER + 0x34, struct.pack('<i', self.speed_after))
            mu.mem_write(self.PLAYER + 0x50, struct.pack('<i', self.on_ground_after))

    def on_play(self, mu, address, size, _):
        mu.reg_write(UC_X86_REG_RAX, self.channel & 0xffffffff)

    def on_api(self, mu, address, size, _):
        if address == self.foreach:
            ptr = mu.reg_read(UC_X86_REG_RDX)
            cur = struct.unpack('<Q', bytes(mu.mem_read(ptr, 8)))[0]
            if cur == 0:
                self.log.append((7, mu.reg_read(UC_X86_REG_RCX) & 0xffff, 0, 0, 0))
                self.it = 0
            if self.it < len(self.ents):
                mu.mem_write(ptr, struct.pack('<Q', ENTS + 0x100 * self.it))
                self.it += 1
                mu.reg_write(UC_X86_REG_RAX, 1)
            else:
                mu.reg_write(UC_X86_REG_RAX, 0)
        elif address == self.process:
            assert mu.reg_read(UC_X86_REG_RCX) == self.PLAYER + 0x138
            self.log.append((6, 0, 0, 0, 0))
        elif address == self.stop:
            self.log.append((8, mu.reg_read(UC_X86_REG_RCX) & 0xffff, 0, 0, 0))
        elif address == self.attrs:
            f = [mu.reg_read(r) & 0xffffffff for r in (UC_X86_REG_XMM1, UC_X86_REG_XMM2, UC_X86_REG_XMM3)]
            self.log.append((9, mu.reg_read(UC_X86_REG_RCX) & 0xff, *f))


def run_emu(emu, entry, layout, v, fm, zone=0, pre=None, post=None):
    fields = {n: (off, fmt) for n, fmt, off in layout}
    ev = {n: (x + BASE if n.endswith('callback') and x else x) for n, x in v.items() if n in fields}
    emu.log = []
    out = emu.run(entry, ev, fm, zone, fields=fields, pre=pre, post=post)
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


def slot_values(r, name, cbs):
    return {name + '.callback': r.choice(cbs), name + '.timer': r.choice([0, 0, 2, -1]),
            name + '.priority': r.choice([0, 0, 0, 1, 0xff])}


def speed(r):
    return r.choice([0, 1, -1, 0x10000, -0x10000, 0xffff, -0xffff, 0x1ffff, -0x1ffff, 0x20000, -0x20000,
                     0x120000, -0x120000, 0x11ffff, r.randint(-0x140000, 0x140000), r.randint(-0x20000, 0x20000)])


def compare(bad, name, v, want, got):
    if got != want:
        bad[name] += 1
        if bad[name] <= 3:
            print(f'MISMATCH {name}:', {n: (v.get(n), want[n], got[n]) for n in want if want[n] != got[n]})


def main(exe, iterations):
    r = random.Random(0x524f4c4c)
    stubbed, plain = RollEmu(exe, ROLL_STUBS), RollEmu(exe, OTHER_STUBS)
    pitch = [struct.unpack('<f', struct.pack('<I', r.randint(0x3f000000, 0x40000000)))[0] for _ in range(40)]
    plain.mu.mem_write(STATIC + 0x1128 - 16, struct.pack('<40f', *pitch))
    pitch_arr = (ctypes.c_float * 40)(*pitch)
    bad = {'state_roll': 0, 'roll_movement': 0, 'state_spindash': 0}
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        for _ in range(iterations):
            # State_Roll
            v = dict(ground_speed=speed(r), on_ground=r.choice([0, 1, 1]), anim_speed=r.randint(0, 0xffff),
                     character_id=r.choice([1, 2, 4]), jump_press=r.choice([0, 1, 2]), apply_jump_cap=r.randint(-1, 2),
                     **slot_values(r, 'state', STATES), **slot_values(r, 'gravity_state', [0, 0x1e31a0, 0x1e31e0]))
            stubbed.speed_after = speed(r) if r.random() < 0.7 else -2**31
            stubbed.on_ground_after = r.choice([0, 1, 1, 1])
            want = run_emu(stubbed, STATE_ROLL, ROLL, v, 0)
            got, _ = run_cxx(dll.roll, ROLL, v, [], stubbed.speed_after, stubbed.on_ground_after)
            compare(bad, 'state_roll', v, want, got)

            # roll movement
            v = dict(y=r.randint(-2**31, 2**31 - 1), angle=r.choice([0, 0x40, 0x80, 0xc0, r.randint(0, 255), r.randint(-300, 600)]),
                     ground_speed=speed(r), flags=r.randint(0, 255), collision_mode=r.choice([0, 0, 2, 1, 3]),
                     frame_id=r.randint(-2, 9), animation=r.choice([0, 15, r.randint(0, 60)]), anim_speed=r.randint(0, 0xffff),
                     ani_frames=r.randint(0, 0xffff), swap_inputs=r.choice([0, 0, 1, 2]),
                     jump_offset=r.choice([0x50000, r.randint(-2**31, 2**31 - 1)]),
                     roll_friction=r.choice([0x600, 0x800, r.randint(0, 0x10000)]),
                     roll_deceleration=r.choice([0x2000, r.randint(0, 0x30000)]),
                     input_left=r.choice([0, 1, 1, 2]), input_right=r.choice([0, 1, 1, 2]), **slot_values(r, 'state', STATES))
            if r.random() < 0.4:   # speed close to zero after braking and friction: the stop condition
                v['ground_speed'] = r.choice([1, -1]) * (r.choice([v['roll_friction'], v['roll_deceleration'],
                                                                   v['roll_friction'] + v['roll_deceleration']]) + r.randint(-3, 3))
            fm = r.choice([0, 0, 1, 2, 3])
            if r.random() < 0.3:   # back-solve the speed so it lands on a boundary after friction and slope
                target = r.choice([0x10000, 0xffff, 0x10001, 0x20000, 0x1ffff, 0x20001]) * r.choice([1, -1])
                eff = ((fm << 6) + v['angle']) & 0xff
                sn = SIN[eff]
                shift = (12 if sn > 0 else 10) if target > 0 else (12 if sn < 0 else 10)
                slope = ((sn * 5) << shift) >> 8
                fr = v['roll_friction'] if target > 0 else -v['roll_friction']
                v.update(ground_speed=target + fr - slope, input_left=0, input_right=0)
                if r.random() < 0.5:
                    v['state.callback'] = 0x1ec680
            want = run_emu(plain, ROLL_MOVE, MOVE, v, fm)
            got, _ = run_cxx(dll.move, MOVE, v, [], fm)
            compare(bad, 'roll_movement', v, want, got)

            # State_Spindash
            v = dict(x=r.randint(-2**31, 2**31 - 1), y=r.randint(-2**31, 2**31 - 1), angle=r.choice([0, 0x1f, 0x20, -1, r.randint(-300, 300)]),
                     ground_speed=speed(r), on_ground=r.choice([0, 1, 1]), flags=r.randint(0, 255), draw_group=r.randint(0, 255),
                     frame_id=r.randint(-2, 9), animation=r.choice([20, 15, r.randint(0, 60)]), anim_speed=r.randint(0, 0xffff),
                     ani_frames=r.randint(0, 0xffff),
                     charge=r.choice([0, 0x20000, 0x70000, 0x70001, 0x90000, r.randint(0, 0xa0000), r.randint(-2**31, 2**31 - 1)]),
                     charge_count=r.choice([0, 11, 12, 13, -1, r.randint(-3, 20)]), camera_lag=r.randint(-3, 30),
                     field_1e0=r.choice([0, 0, 1]), field_1f4=r.choice([0, 2, 1]), input_down=r.choice([0, 1, 1, 2]),
                     jump_press=r.choice([0, 1, 1, 2]), **slot_values(r, 'state', STATES),
                     **slot_values(r, 'air_state', [0, 0x1e63a0, 0x123450]))
            linked = r.random() < 0.6
            link_slot = (r.choice([0, 0x123450]), r.randint(-2, 2), r.choice([0, 0, 1, 0xff]))
            dust = (r.choice([0, 0x123450]), r.randint(-2, 2), r.choice([0, 0, 1, 0xff]), r.randint(0, 255))
            ents = [(r.choice([0x1c77d0, 0x1c77d0, 0x1c7520, 0]), r.choice([1, 0])) for _ in range(r.choice([0, 0, 1, 2, 3]))]
            scene = [r.choice([0, 0, 1]), r.choice([3, 3, 0, 2]), r.choice([0, 8, 0xf7, 0xff]), r.randint(0, 0xffff),
                     r.randint(0, 0xffff), r.randint(0, 0xffff), r.randint(0, 0xffff)]
            plain.channel = r.randint(-2, 300)
            plain.ents = ents

            def pre(mu):
                mu.mem_write(plain.PLAYER + 0x130, struct.pack('<Q', LINK if linked else 0))
                mu.mem_write(LINK + 0x60, struct.pack('<QiBBBB', link_slot[0] + BASE if link_slot[0] else 0, link_slot[1], 0, 0, 0, link_slot[2]))
                mu.mem_write(DUST, bytes(0x100))
                mu.mem_write(DUST + 0x57, bytes([dust[3]]))
                mu.mem_write(DUST + 0x60, struct.pack('<QiBBBB', dust[0] + BASE if dust[0] else 0, dust[1], 0, 0, 0, dust[2]))
                for i, (st, mine) in enumerate(ents):
                    mu.mem_write(ENTS + 0x100 * i + 0x60, struct.pack('<Q', st + BASE if st else 0))
                    mu.mem_write(ENTS + 0x100 * i + 0x78, struct.pack('<Q', plain.PLAYER if mine else DUST))
                mu.mem_write(plain.SCENE, struct.pack('<i', scene[1]))
                mu.mem_write(plain.SCENE + 0x4c33f0, bytes([scene[2]]))
                mu.mem_write(STATIC + 0x1250, struct.pack('<HH', scene[3], scene[4]))
                mu.mem_write(DUST_CLASS, struct.pack('<HHH', scene[5], 0, scene[6]))
            extra = {}

            def post(mu):
                cb, t, _, _, _, pr = struct.unpack('<QiBBBB', bytes(mu.mem_read(LINK + 0x60, 16)))
                extra['link'] = (cb - BASE if cb else 0, t, pr) if linked else link_slot
                cb, t, _, _, _, pr = struct.unpack('<QiBBBB', bytes(mu.mem_read(DUST + 0x60, 16)))
                extra['dust'] = (cb - BASE if cb else 0, t, pr, mu.mem_read(DUST + 0x57, 1)[0])
            want = run_emu(plain, SPINDASH, SPIN, v, 0, scene[0], pre=pre, post=post)
            want['link'], want['dust'] = extra['link'], extra['dust']
            flat = (ctypes.c_longlong * (2 * max(1, len(ents))))(*[x for e in ents for x in e])
            got, arr = run_cxx(dll.spin, SPIN, v, [int(linked), *link_slot, *dust], (ctypes.c_int * 7)(*scene), flat,
                               len(ents), pitch_arr, plain.channel)
            got['link'] = (arr[NS + 1] & ((1 << 64) - 1), arr[NS + 2], arr[NS + 3])
            got['dust'] = (arr[NS + 4] & ((1 << 64) - 1), arr[NS + 5], arr[NS + 6], arr[NS + 7])
            compare(bad, 'state_spindash', v, want, got)
        for name, b in bad.items():
            print(f'routine {name}: {iterations - b}/{iterations} identical')
        return 1 if any(bad.values()) else 0


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 50000))
