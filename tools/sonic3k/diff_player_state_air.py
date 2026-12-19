#!/usr/bin/env python3
"""Differential test of player_state_air.hpp against the original State_Air.

Runs RVA 0x1e63a0 (State_Air, with air control 0x1deb50 and the state-slot helpers
0x1400ad920/0x1400ad8f0) of your local SonicOrigins.exe in the Unicorn emulator on random
player states and compares every field, plus the sequence of engine calls
(SetSpriteAnimation through API +0x388 and the jump-ability callback), with the core.
Both sides use the same fake engine. Reuses the emulator setup of diff_player_ground.py.

    python3 diff_player_state_air.py /path/to/SonicOrigins.exe [iterations]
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
from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9,
                               UC_X86_REG_RSP)

from diff_player_ground import BASE, CODE_FILE, CODE_VA, ROOT, Emu

STATE_AIR, STATE_SET = 0x1401e63a0, 0x1400ad920
EXTRA_CODE = ((0x1400ad000, 0x1400ae000), (0x1401e6000, 0x1401e7000))
GROUND, SPINDASH, GRAV_TRUE, GRAV_FALSE = 0x1ea160, 0x1ebb40, 0x1e31e0, 0x1e31a0
ABILITY_ID = 0x1e0000          # core-side id of the ability callback (emulator: a stub)

# (name, C++ member, format, offset)
LAYOUT = [
    ('vx', 'air.vx', 'i', 0x18), ('vy', 'air.vy', 'i', 0x1c), ('rotation', 'air.rotation', 'i', 0x30),
    ('flags', 'air.flags', 'B', 0x56), ('collision_mode', 'air.collision_mode', 'B', 0x5a),
    ('draw_mode', 'air.draw_mode', 'B', 0x151), ('animation', 'air.animation', 'H', 0x144),
    ('look_timer', 'air.look_timer', 'i', 0x1d8), ('top_speed', 'air.top_speed', 'i', 0x220),
    ('air_acceleration', 'air.air_acceleration', 'i', 0x22c), ('gravity', 'air.gravity', 'i', 0x240),
    ('jump_cap', 'air.jump_cap', 'i', 0x24c), ('input_left', 'air.input_left', 'i', 0x2b0),
    ('input_right', 'air.input_right', 'i', 0x2b4), ('jump_hold', 'air.jump_hold', 'i', 0x2bc),
    ('apply_jump_cap', 'air.apply_jump_cap', 'i', 0x2c0),
    ('scene_value', 'scene_value', 'i', 0x48), ('on_ground', 'on_ground', 'i', 0x50),
    ('frame_id', 'frame_id', 'i', 0x140), ('anim_speed', 'anim_speed', 'H', 0x148),
    ('ani_frames', 'ani_frames', 'H', 0x190), ('stored_animation', 'stored_animation', 'H', 0x194),
    ('skid_timer', 'skid_timer', 'i', 0x1d4),
]
for slot, off in (('state', 0xf0), ('next_ground_state', 0x110), ('gravity_state', 0x120), ('ability', 0x2c8)):
    LAYOUT += [(slot + '_cb', slot + '.callback', 'Q', off), (slot + '_timer', slot + '.timer', 'i', off + 8),
               (slot + '_prio', slot + '.priority', 'B', off + 0xf)]
FIELDS = {n: (off, fmt) for n, _, fmt, off in LAYOUT}
NAMES = [n for n, _, _, _ in LAYOUT]
CTYPE = {'i': 'std::int32_t', 'B': 'std::uint8_t', 'H': 'std::uint16_t', 'Q': 'std::uint64_t'}

WRAPPER = '''
#include "player_state_air.hpp"
using namespace s3k_player;
struct Log { int n; long long e[16][5]; };
static void add(Log* l, long long a, long long b, long long c, long long d, long long e) {
    if (l->n < 16) { long long* x = l->e[l->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; x[4]=e; }
    ++l->n;
}
struct Eng {
    Log* log;
    void set_animation(AirStatePlayer& p, std::uint16_t af, std::uint16_t a, bool force, std::int32_t frame) {
        add(log, 1, af, a, force, frame);
        if (p.air.animation != a || force) {
            p.air.animation = a; p.frame_id = frame; p.anim_speed = (std::uint16_t)((a * 37 + 5) & 0xff);
        }
    }
    void run_state(AirStatePlayer&, std::uint64_t cb) { add(log, 2, (long long)cb, 0, 0, 0); }
};
extern "C" void run(long long* v, int scene_value, int floor_mode, Log* log) {
    AirStatePlayer p;
%s
    Eng e{log};
    state_air(p, scene_value, (unsigned char)floor_mode, e);
%s
}
extern "C" int set(unsigned long long* cb, int* timer, unsigned char* prio, unsigned long long fn, int new_prio) {
    StateSlot s; s.callback = *cb; s.timer = *timer; s.priority = *prio;
    const bool ok = state_set(s, fn, (unsigned char)new_prio);
    *cb = s.callback; *timer = s.timer; *prio = s.priority;
    return ok;
}
''' % ('\n'.join(f'    p.{m} = ({CTYPE[f]})v[{i}];' for i, (_, m, f, _) in enumerate(LAYOUT)),
       '\n'.join(f'    v[{i}] = (long long)p.{m};' for i, (_, m, _, _) in enumerate(LAYOUT)))


class Log(ctypes.Structure):
    _fields_ = [('n', ctypes.c_int), ('e', (ctypes.c_longlong * 5) * 16)]


def build_lib(tmp):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(WRAPPER)
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-fwrapv', '-Wall', '-Wextra', '-Werror', '-shared',
                    '-fPIC', f'-I{ROOT}', str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    dll.run.argtypes = [ctypes.POINTER(ctypes.c_longlong), ctypes.c_int, ctypes.c_int, ctypes.POINTER(Log)]
    dll.set.argtypes = [ctypes.POINTER(ctypes.c_ulonglong), ctypes.POINTER(ctypes.c_int),
                        ctypes.POINTER(ctypes.c_ubyte), ctypes.c_ulonglong, ctypes.c_int]
    return dll


class StateAirEmu(Emu):
    def __init__(self, exe):
        super().__init__(exe)
        data = Path(exe).read_bytes()
        mu = self.mu
        for lo, hi in EXTRA_CODE:
            mu.mem_map(lo, hi - lo, UC_PROT_ALL)
            mu.mem_write(lo, data[CODE_FILE + lo - CODE_VA:CODE_FILE + hi - CODE_VA])
        self.set_anim, self.ability = self.STUBS + 0x40, self.STUBS + 0x60
        mu.mem_write(self.API + 0x388, struct.pack('<Q', self.set_anim))
        mu.mem_write(self.set_anim, b'\xc3')
        mu.mem_write(self.ability, b'\xc3')
        mu.hook_add(UC_HOOK_CODE, self.on_stub, begin=self.set_anim, end=self.ability)
        self.log = []

    def on_stub(self, mu, address, size, _):
        if address == self.set_anim:
            af, a = mu.reg_read(UC_X86_REG_RCX) & 0xffff, mu.reg_read(UC_X86_REG_RDX) & 0xffff
            animator, force = mu.reg_read(UC_X86_REG_R8), mu.reg_read(UC_X86_REG_R9) & 0xff
            frame = struct.unpack('<i', bytes(mu.mem_read(mu.reg_read(UC_X86_REG_RSP) + 0x28, 4)))[0]
            self.log.append((1, af, a, force, frame))
            if struct.unpack('<H', bytes(mu.mem_read(animator + 0xc, 2)))[0] != a or force:
                mu.mem_write(animator + 0xc, struct.pack('<H', a))
                mu.mem_write(animator + 8, struct.pack('<i', frame))
                mu.mem_write(animator + 0x10, struct.pack('<H', (a * 37 + 5) & 0xff))
        elif address == self.ability:
            assert mu.reg_read(UC_X86_REG_RCX) == self.PLAYER
            self.log.append((2, ABILITY_ID, 0, 0, 0))

    def state_set(self, cb, timer, prio, fn, new_prio):
        mu, slot, sp = self.mu, self.PLAYER + 0x110, self.STACK - 0x100
        mu.mem_write(slot, struct.pack('<QiBBBB', cb, timer, 0, 0, 0, prio))
        mu.mem_write(sp, struct.pack('<Q', self.RET))
        mu.reg_write(UC_X86_REG_RSP, sp)
        mu.reg_write(UC_X86_REG_RCX, slot)
        mu.reg_write(UC_X86_REG_RDX, fn)
        mu.reg_write(UC_X86_REG_R8, new_prio)
        mu.emu_start(STATE_SET, self.RET, count=100)
        cb, timer, _, _, _, prio = struct.unpack('<QiBBBB', bytes(mu.mem_read(slot, 16)))
        return mu.reg_read(UC_X86_REG_RAX) & 0xff, cb, timer, prio


def to_emu(name, v, emu):
    if name.endswith('_cb') and v:
        return emu.ability if v == ABILITY_ID else BASE + v
    return v


def from_emu(name, v, emu):
    if name.endswith('_cb') and v:
        return ABILITY_ID if v == emu.ability else v - BASE
    return v


def rnd_state(r):
    cap = r.choice([-0x40000, -0x40000, r.randint(-0x80000, -1), r.randint(1, 0x80000)])
    vy = r.choice([0, 1, -1, r.randint(-0x100000, 0x100000), cap, cap - 1, cap + 1, -cap, -cap - 1, -cap + 1])
    v = dict(vx=r.randint(-0x100000, 0x100000), vy=vy, rotation=r.randint(0, 511), flags=r.randint(0, 255),
             collision_mode=r.randint(0, 3), draw_mode=r.choice([0, 5]),
             animation=r.choice([0, 3, 4, 5, 7, 9, 15, 15, 16, 17, 18, 19, 20, 20, 28, 56, r.randint(0, 60), r.randint(0, 0xffff)]),
             look_timer=r.randint(-3, 3), top_speed=r.choice([0x60000, r.randint(0x10000, 0x180000)]),
             air_acceleration=r.choice([0x1800, r.randint(0, 0x4000)]), gravity=r.randint(-0x4000, 0x6000),
             jump_cap=cap, input_left=r.choice([0, 1]), input_right=r.choice([0, 1]),
             jump_hold=r.choice([0, 1]), apply_jump_cap=r.choice([0, 1]),
             scene_value=r.randint(-2**31, 2**31 - 1), on_ground=r.choice([0, 0, 0, 1, 2]),
             frame_id=r.choice([0, 0, 1, r.randint(-5, 30)]), anim_speed=r.choice([0, 0x3f, 0x40, 0x41, r.randint(0, 0xffff)]),
             ani_frames=r.randint(0, 0xffff), stored_animation=r.choice([28, 7, 15, 0, r.randint(0, 0xffff)]),
             skid_timer=r.choice([-1, 0, 1, 2, r.randint(-100, 100)]))
    cbs = [0, GROUND, SPINDASH, GRAV_TRUE, GRAV_FALSE, 0x123450]
    for slot in ('state', 'next_ground_state', 'gravity_state'):
        v[slot + '_cb'] = r.choice(cbs)
        v[slot + '_timer'] = r.choice([0, 0, 1, r.randint(-5, 5)])
        v[slot + '_prio'] = r.choice([0, 0, 0, 1, 2, 0xff])
    v['ability_cb'] = r.choice([0, ABILITY_ID, ABILITY_ID])
    v['ability_timer'] = r.choice([0, 0, 1, 3, -1])
    v['ability_prio'] = r.choice([0, 1, 0xff])
    return v


def main(exe, iterations):
    r = random.Random(0x53544149)
    emu = StateAirEmu(exe)
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        bad = 0
        for _ in range(iterations):
            v = rnd_state(r)
            fm = r.choice([0, 0, 0, 1, 2, 2, 3])
            scene_value = v['scene_value'] ^ r.randint(0, 1)   # input field differs from the scene value

            def pre(mu):
                mu.mem_write(emu.SCENE + 0x4c34a8, struct.pack('<i', scene_value))
            emu.log = []
            want = emu.run(STATE_AIR, {n: to_emu(n, x, emu) for n, x in v.items()}, fm, 0, fields=FIELDS, pre=pre)
            want = {n: from_emu(n, x, emu) for n, x in want.items()}
            want['calls'] = emu.log
            arr = (ctypes.c_longlong * len(NAMES))(*[v[n] for n in NAMES])
            log = Log()
            dll.run(arr, scene_value, fm, ctypes.byref(log))
            got = {n: arr[i] & ((1 << 64) - 1) if FIELDS[n][1] == 'Q' else arr[i] for i, n in enumerate(NAMES)}
            got['calls'] = [tuple(log.e[i]) for i in range(min(log.n, 16))]
            if got != want:
                bad += 1
                if bad <= 3:
                    diff = {n: (v.get(n), want[n], got[n]) for n in want if want[n] != got[n]}
                    print(f'MISMATCH floor_mode={fm} (input, original, cxx): {diff}')
        print(f'routine state_air: {iterations - bad}/{iterations} identical')
        bad_set = 0
        for _ in range(iterations):
            values = (r.randint(0, 1 << 40), r.randint(-9, 9), r.choice([0, 1, 2, 0xfe, 0xff, r.randint(0, 255)]),
                      r.randint(0, 1 << 40), r.choice([0, 1, 2, 0xfe, 0xff, r.randint(0, 255)]))
            want = emu.state_set(*values)
            cb, timer, prio = ctypes.c_ulonglong(values[0]), ctypes.c_int(values[1]), ctypes.c_ubyte(values[2])
            ok = dll.set(ctypes.byref(cb), ctypes.byref(timer), ctypes.byref(prio), values[3], values[4])
            if (ok, cb.value, timer.value, prio.value) != want:
                bad_set += 1
                if bad_set <= 3:
                    print('MISMATCH state_set', values, want, (ok, cb.value, timer.value, prio.value))
        print(f'routine state_set: {iterations - bad_set}/{iterations} identical')
        return 1 if bad or bad_set else 0


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 50000))
