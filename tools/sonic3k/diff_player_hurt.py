#!/usr/bin/env python3
"""Differential test of player_hurt.hpp against the original Player_Hurt and Player_CheckHit.

Runs Player_Hurt 0x1e3360 (random force_kill byte with garbage in the upper register bits), its
wrapper 0x1e36a0 and Player_CheckHit 0x1de910 (with the state-slot setter 0x1400ad920) of your
local SonicOrigins.exe in the Unicorn emulator on random players (state callbacks including
Hurt, Death and Drown, timers, shields including values from 5 up and negative ones, rings,
hyper ring, sidekick, underwater, slot priorities), entity slots and classes, player statics and
scene values, with stubs for the engine calls (GetEntitySlot +0x40, GetEntity +0x38, ResetEntity
+0x60, SetSpriteAnimation +0x388, PlaySfx +0x4d0) and the two ring loss routines (0x1ee8c0,
0x1eea60). Every player field, the "got hit" and cool bonus arrays, the return value and the
order and arguments of the calls are compared with the core.

    python3 diff_player_hurt.py /path/to/SonicOrigins.exe [iterations]
"""
import ctypes
import os
import random
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64, UC_PROT_ALL, Uc
from unicorn.x86_const import (UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RAX,
                               UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_RIP, UC_X86_REG_RSP)

ROOT = Path(__file__).resolve().parent
CODE_VA, CODE_FILE, BASE = 0x140001000, 0x600, 0x140000000
CODE = ((0x1400ad000, 0x1400ae000), (0x1401de000, 0x1401e6000))
HURT, HURT0, CHECK_HIT = 0x1401e3360, 0x1401e36a0, 0x1401de910
LOSE_HYPER, LOSE = 0x1401ee8c0, 0x1401eea60
PLAYER, ENTITY, API, STUBS, STATIC, SCENE, SHIELD_STATIC = (0x300000000, 0x300001000, 0x310000000, 0x320000000,
                                                            0x330000000, 0x340000000, 0x350000000)
STACK, DONE = 0x7ff00000, 0x360000000
STATES = [0, 0x1eaa20, 0x1e7ac0, 0x1e7f80, 0x1ea160, 0x1e63a0]
SLOTS = ['state', 'next_air_state', 'next_ground_state', 'state_input']

LAYOUT = [
    ('x', 'i', 0x8), ('vx', 'i', 0x18), ('vy', 'i', 0x1c), ('tile_collisions', 'i', 0x48), ('on_ground', 'i', 0x50),
    ('field_57', 'B', 0x57), ('field_59', 'B', 0x59), ('rings', 'i', 0xd0), ('ring_extra_life', 'i', 0xdc),
    ('hyper_ring', 'i', 0xe4), ('shield', 'b', 0xe8), ('field_e9', 'B', 0xe9),
] + [x for i, n in enumerate(SLOTS) for x in ((f'{n}.callback', 'Q', 0xf0 + 16 * i), (f'{n}.timer', 'i', 0xf8 + 16 * i),
                                                (f'{n}.priority', 'B', 0xff + 16 * i))] + [
    ('ani_frames', 'H', 0x190), ('player_id', 'H', 0x196), ('invincible_timer', 'i', 0x1c4), ('blink_timer', 'i', 0x1cc),
    ('underwater', 'i', 0x1dc), ('sidekick', 'i', 0x20c), ('death_flag', 'B', 0x2fc),
]
NAMES = [n for n, _, _ in LAYOUT]
CTYPE = {'i': 'std::int32_t', 'b': 'std::int8_t', 'B': 'std::uint8_t', 'H': 'std::uint16_t', 'Q': 'std::uint64_t'}

WRAPPER = '''
#include "player_hurt.hpp"
using namespace s3k_player_hurt;
struct Log { int n; long long e[16][5]; };
static void add(Log* l, long long a, long long b, long long c, long long d, long long e) {
    if (l->n < 16) { long long* x = l->e[l->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; x[4]=e; }
    ++l->n;
}
struct Eng {
    Log* log; int slot; int cls;
    std::uint16_t entity_slot() { add(log, 1, 0, 0, 0, 0); return (std::uint16_t)slot; }
    std::uint16_t entity_class(std::uint16_t s) { add(log, 2, s, 0, 0, 0); return (std::uint16_t)cls; }
    void reset_entity(std::uint16_t s) { add(log, 3, s, 0, 0, 0); }
    void set_animation(std::uint16_t af, std::uint16_t a, bool force, std::int32_t frame) { add(log, 4, af, a, force, frame); }
    void lose_rings(bool hyper, std::int32_t rings, std::uint8_t f59, std::uint8_t f57) { add(log, hyper ? 6 : 5, rings, f59, f57, 0); }
    void play_sfx(std::uint16_t sfx) { add(log, 7, sfx, 0, 0xff, 0); }
};
// g: player_count, shield_class, sfx_lose_rings, sfx_hurt, game_mode, air_tile_collisions, floor_mode,
//    slot, class, entity_x, got_hit[4], cool_bonus[4]
extern "C" int run(int which, long long* v, int* g, int force_kill, Log* log) {
    Player p;
%s
    Context c;
    c.player_count = (std::uint16_t)g[0]; c.shield_class = (std::uint16_t)g[1]; c.sfx_lose_rings = (std::uint16_t)g[2];
    c.sfx_hurt = (std::uint16_t)g[3]; c.game_mode = g[4]; c.air_tile_collisions = g[5]; c.floor_mode = (std::uint8_t)g[6];
    c.got_hit = g + 10; c.cool_bonus = g + 14;
    Eng e{log, g[7], g[8]};
    int r = 0;
    if (which == 0) hurt(p, force_kill != 0, c, e);
    else if (which == 1) hurt(p, c, e);
    else r = check_hit(p, g[9], c, e) ? 1 : 0;
%s
    return r;
}
''' % ('\n'.join(f'    p.{n} = ({CTYPE[f]})v[{i}];' for i, (n, f, _) in enumerate(LAYOUT)),
       '\n'.join(f'    v[{i}] = (long long)p.{n};' for i, (n, _, _) in enumerate(LAYOUT)))


class Log(ctypes.Structure):
    _fields_ = [('n', ctypes.c_int), ('e', (ctypes.c_longlong * 5) * 16)]


def build_lib(tmp):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(WRAPPER)
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-fwrapv', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC',
                    f'-I{ROOT}', str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    dll.run.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.c_longlong), ctypes.POINTER(ctypes.c_int), ctypes.c_int,
                        ctypes.POINTER(Log)]
    dll.run.restype = ctypes.c_int
    return dll


class HurtEmu:
    STUB = {'slot': STUBS, 'entity': STUBS + 0x10, 'reset': STUBS + 0x20, 'anim': STUBS + 0x30, 'sfx': STUBS + 0x40}

    def __init__(self, exe):
        data = Path(exe).read_bytes()
        mu = self.mu = Uc(UC_ARCH_X86, UC_MODE_64)
        for lo, hi in CODE:
            mu.mem_map(lo, hi - lo, UC_PROT_ALL)
            mu.mem_write(lo, data[CODE_FILE + lo - CODE_VA:CODE_FILE + hi - CODE_VA])
        mu.mem_map(0x1401ee000, 0x1000, UC_PROT_ALL)
        mu.mem_write(0x1401ee000, b'\xcc' * 0x1000)
        for va in (LOSE_HYPER, LOSE):
            mu.mem_write(va, b'\xc3')
        for va in (0x142e70000, 0x142e8c000, 0x143db5000, 0x143fba000, 0x144000000):
            mu.mem_map(va, 0x1000, UC_PROT_ALL)
        for va, size in ((PLAYER, 0x2000), (API, 0x1000), (STUBS, 0x1000), (STATIC, 0x2000), (SCENE, 0x1000),
                         (SCENE + 0xc3000, 0x1000), (SCENE + 0x4c3000, 0x1000), (SHIELD_STATIC, 0x1000),
                         (DONE, 0x1000), (STACK - 0x10000, 0x20000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        mu.mem_write(0x142e70150, struct.pack('<Q', API))
        mu.mem_write(0x143db5958, struct.pack('<Q', STATIC))
        mu.mem_write(0x143db5a70, struct.pack('<Q', SHIELD_STATIC))
        mu.mem_write(0x144000210, struct.pack('<Q', SCENE))
        for off, name in ((0x40, 'slot'), (0x38, 'entity'), (0x60, 'reset'), (0x388, 'anim'), (0x4d0, 'sfx')):
            mu.mem_write(API + off, struct.pack('<Q', self.STUB[name]))
        mu.mem_write(STUBS, b'\xc3' * 0x50)
        mu.mem_write(DONE, b'\xc3')
        mu.hook_add(UC_HOOK_CODE, self.on_stub, begin=STUBS, end=STUBS + 0x50)
        mu.hook_add(UC_HOOK_CODE, self.on_lose, begin=LOSE_HYPER, end=LOSE_HYPER)
        mu.hook_add(UC_HOOK_CODE, self.on_lose, begin=LOSE, end=LOSE)
        self.log, self.slot, self.cls = [], 0, 0

    def on_stub(self, mu, address, size, _):
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        if address == self.STUB['slot']:
            assert rcx == PLAYER
            self.log.append((1, 0, 0, 0, 0))
            mu.reg_write(UC_X86_REG_RAX, 0xdead0000 | self.slot)
        elif address == self.STUB['entity']:
            self.log.append((2, rcx & 0xffff, 0, 0, 0))
            mu.mem_write(ENTITY + 0x3e, struct.pack('<H', self.cls))
            mu.reg_write(UC_X86_REG_RAX, ENTITY)
        elif address == self.STUB['reset']:
            assert rcx == ENTITY and rdx & 0xffff == 0 and mu.reg_read(UC_X86_REG_R8) == 0
            self.log.append((3, self.last_slot(), 0, 0, 0))
        elif address == self.STUB['anim']:
            assert mu.reg_read(UC_X86_REG_R8) == PLAYER + 0x138
            frame = struct.unpack('<i', bytes(mu.mem_read(mu.reg_read(UC_X86_REG_RSP) + 0x28, 4)))[0]
            self.log.append((4, rcx & 0xffff, rdx & 0xffff, mu.reg_read(UC_X86_REG_R9) & 0xff, frame))
        else:
            self.log.append((7, rcx & 0xffff, rdx & 0xffffffff, mu.reg_read(UC_X86_REG_R8) & 0xff, 0))

    def last_slot(self):
        return [e for e in self.log if e[0] == 2][-1][1]

    def on_lose(self, mu, address, size, _):
        assert mu.reg_read(UC_X86_REG_RCX) == PLAYER + 8
        self.log.append((6 if address == LOSE_HYPER else 5, struct.unpack('<i', struct.pack('<I', mu.reg_read(UC_X86_REG_EDX)))[0],
                         mu.reg_read(UC_X86_REG_R8) & 0xffffffff, mu.reg_read(UC_X86_REG_R9) & 0xffffffff, 0))

    def run(self, which, v, g, force_kill, entity_x):
        mu = self.mu
        raw = bytearray(0x400)
        for n, f, off in LAYOUT:
            x = v[n]
            if f == 'Q' and x:
                x += BASE
            struct.pack_into('<' + f, raw, off, x)
        mu.mem_write(PLAYER, bytes(raw))
        mu.mem_write(ENTITY, bytes(0x60))
        mu.mem_write(ENTITY + 8, struct.pack('<i', entity_x))
        mu.mem_write(STATIC + 0x1174, struct.pack('<H', g[0]))
        mu.mem_write(SHIELD_STATIC, struct.pack('<H', g[1]))
        mu.mem_write(STATIC + 0x125a, struct.pack('<HH', g[2], g[3]))
        mu.mem_write(SCENE, struct.pack('<i', g[4]))
        mu.mem_write(SCENE + 0x4c34a8, struct.pack('<iB', g[5], g[6]))
        mu.mem_write(STATIC + 0x1298, struct.pack('<4i', *g[10:14]))
        mu.mem_write(SCENE + 0xc33c4, struct.pack('<4i', *g[14:18]))
        self.slot, self.cls, self.log = g[7], g[8], []
        sp = STACK - 0x100
        mu.mem_write(sp, struct.pack('<Q', DONE) + bytes(0x40))
        mu.reg_write(UC_X86_REG_RSP, sp)
        mu.reg_write(UC_X86_REG_RCX, PLAYER)
        if which == 0:
            mu.reg_write(UC_X86_REG_RDX, 0x5a5a5a5a5a5a5a00 | force_kill)
            entry = HURT
        elif which == 1:
            mu.reg_write(UC_X86_REG_RDX, 0x5a5a5a5a5a5a5a5a)
            entry = HURT0
        else:
            mu.reg_write(UC_X86_REG_RDX, ENTITY)
            entry = CHECK_HIT
        mu.emu_start(entry, DONE, count=10000)
        if mu.reg_read(UC_X86_REG_RIP) != DONE:
            raise RuntimeError('emulation did not return')
        out = bytes(mu.mem_read(PLAYER, 0x400))
        res = {}
        for n, f, off in LAYOUT:
            x = struct.unpack_from('<' + f, out, off)[0]
            if f == 'Q' and x:
                x -= BASE
            res[n] = x
        res['got_hit'] = list(struct.unpack('<4i', bytes(mu.mem_read(STATIC + 0x1298, 16))))
        res['cool_bonus'] = list(struct.unpack('<4i', bytes(mu.mem_read(SCENE + 0xc33c4, 16))))
        res['ret'] = mu.reg_read(UC_X86_REG_RAX) & 0xff if which == 2 else 0
        res['calls'] = self.log
        return res


def rnd(r):
    v = dict(x=r.randint(-2**31, 2**31 - 1), vx=r.choice([0, r.randint(-0x80000, 0x80000), r.randint(-2**31, 2**31 - 1)]),
             vy=r.choice([0, r.randint(-0x80000, 0x80000), -1, 1]), tile_collisions=r.randint(0, 3),
             on_ground=r.choice([0, 1]), field_57=r.randint(0, 255), field_59=r.randint(0, 255),
             rings=r.choice([0, 0, 1, 5, 100, -1, r.randint(-1000, 1000)]), ring_extra_life=r.randint(0, 300),
             hyper_ring=r.choice([0, 0, 1, 7]), shield=r.choice([0, 0, 1, 2, 3, 4, 5, 6, 9, 10, 14, 127, -1, -6, -128]),
             field_e9=r.randint(0, 255), ani_frames=r.randint(0, 0xffff), player_id=r.randint(0, 3),
             invincible_timer=r.choice([0, 0, 0, 1, 30]), blink_timer=r.choice([0, 0, 0, 1, 120]),
             underwater=r.choice([0, 0, 1, 2]), sidekick=r.choice([0, 0, 0, 1]), death_flag=r.choice([0, 0, 1]))
    for n in SLOTS:
        v[f'{n}.callback'] = r.choice(STATES)
        v[f'{n}.timer'] = r.randint(-3, 30)
        v[f'{n}.priority'] = r.choice([0, 0, 0, 1, 0xff])
    return v


def main(exe, iterations):
    r = random.Random(0x48555254)
    emu = HurtEmu(exe)
    names = ['hurt', 'hurt0', 'check_hit']
    bad = {n: 0 for n in names}
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        for _ in range(iterations):
            for which, name in enumerate(names):
                v = rnd(r)
                shield_class = r.randint(1, 0xffff)
                g = [r.choice([1, 2, 4, r.randint(0, 0xffff)]), shield_class, r.randint(0, 0xffff), r.randint(0, 0xffff),
                     r.choice([0, 1, 2, 3, 3, 4]), r.randint(0, 3), r.choice([0, 0, 0, 2, 2, 1, 3, 255]),
                     r.choice([0, 1, 3, r.randint(0, 0xffff)]),
                     r.choice([shield_class, shield_class, 0, r.randint(0, 0xffff)]),
                     s32(v['x'] + r.choice([0, 0, 1, -1, r.randint(-0x400000, 0x400000)]))]
                g += [r.choice([0, 0, 1, 5]) for _ in range(4)]
                g += [r.choice([0, 0, 1, 1000, 1001, 999, -5, 25000]) for _ in range(4)]
                force_kill = r.choice([0, 0, 0, 1, 2, 0x80])
                want = emu.run(which, v, g, force_kill, g[9])
                arr = (ctypes.c_longlong * len(NAMES))(*[v[n] for n in NAMES])
                garr = (ctypes.c_int * 18)(*g)
                log = Log()
                ret = dll.run(which, arr, garr, force_kill, ctypes.byref(log))
                got = {n: (arr[i] & ((1 << 64) - 1) if f == 'Q' else arr[i]) for i, (n, f, _) in enumerate(LAYOUT)}
                got['got_hit'] = list(garr[10:14])
                got['cool_bonus'] = list(garr[14:18])
                got['ret'] = ret
                got['calls'] = [tuple(log.e[i]) for i in range(min(log.n, 16))]
                if got != want:
                    bad[name] += 1
                    if bad[name] <= 3:
                        diff = {k: (v.get(k), want[k], got[k]) for k in want if want[k] != got[k]}
                        print(f'MISMATCH {name} g={g} force={force_kill} (input, original, cxx): {diff}')
        for name in names:
            print(f'routine {name}: {iterations - bad[name]}/{iterations} identical')
        return 1 if any(bad.values()) else 0


def s32(v):
    return (v + 2**31) % 2**32 - 2**31


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 100000))
