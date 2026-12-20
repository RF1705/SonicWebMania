#!/usr/bin/env python3
"""Differential test of player_super.hpp against the original super form handling.

Runs the super form handler 0x1df7d0 of your local SonicOrigins.exe (with the original palette cycles
and slot setter) and the four palette routines 0x1ece50, 0x1ed1d0, 0x1ecc60 and 0x1ecae0 on their own
in both modes in the Unicorn emulator. The shield restore, the physics and the two music routines are
patched to return at once and the engine API (entity iteration, SetSpriteAnimation, SetPaletteEntry)
is stubbed; all are logged with their arguments. Random players (characters, super states, palette
positions and timers on their limits, hyper flag, rings and ring timer, shields, animations, ability
slot priorities), other players for the iteration, settings, music, the two objects and random colour
tables and palette indices are compared field by field with the core, with all calls.

    python3 diff_player_super.py /path/to/SonicOrigins.exe [iterations]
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
from unicorn.x86_const import (UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX,
                               UC_X86_REG_RIP, UC_X86_REG_RSP, UC_X86_REG_XMM0)

ROOT = Path(__file__).resolve().parent
BASE = 0x140000000
CODE = (0x140001000, 0x140400000)
ROUTINES = [('handle_super_form', 0x1401df7d0), ('palette_sonic', 0x1401ece50), ('palette_tails', 0x1401ed1d0),
            ('palette_knuckles', 0x1401ecc60), ('palette_amy', 0x1401ecae0)]
SUBS = {0x1401e3040: 3, 0x1401e5670: 5, 0x1401d5820: 6, 0x1401d4d00: 7}   # shield, physics, music reset, fade
STATES = [0, 0x1dbdc0, 0x1dc370, 0x1dbb80, 0x1db9d0, 0x1e63a0, 0x1ea160]
PLAYER, OTHERS, API, STUBS, SETTINGS, PSTATIC, MUSIC = (0x300000000, 0x300010000, 0x310000000, 0x320000000,
                                                         0x321000000, 0x334000000, 0x336000000)
OBJ1, OBJ2, COLOURS, STACK, DONE = 0x338000000, 0x338001000, 0x339000000, 0x7ff00000, 0x360000000
API_STUBS = {0x18: 'next', 0x278: 'palette', 0x388: 'anim'}
TABLES = [0xbd8, 0xbe0, 0xbe8, 0xbf0, 0xcd0, 0xcd8, 0xe70, 0xe78, 0x1118, 0x1120]   # colour table pointers
INDICES = [0x784, 0x788, 0x78c, 0x79c, 0x7a0, 0x7a4, 0x7a8, 0x7b4, 0x7b8, 0x7bc, 0x7cc, 0x7d0, 0x7d4, 0x7d8, 0x7dc]
PL = [('rings', 'i', 0xd0), ('shield', 'B', 0xe8), ('frame', 'i', 0x140), ('animation', 'H', 0x144),
      ('sprite_set', 'H', 0x190), ('character_id', 'i', 0x1a8), ('invincibility', 'i', 0x1c4),
      ('field_1e8', 'i', 0x1e8), ('super_state', 'i', 0x1f4), ('ring_timer', 'i', 0x1f8),
      ('palette_timer', 'i', 0x204), ('palette_pos', 'b', 0x208), ('ability.callback', 'S', 0x2c8),
      ('ability.timer', 'i', 0x2d0), ('ability.priority', 'B', 0x2d7), ('field_3a4', 'i', 0x3a4), ('hyper', 'i', 0x3a8)]
N_PL = len(PL)
# context: class, sprite sonic, settings 3c, 9120, 9178, music 258, object 1 (0 none, 1 with +0x4d4 clear,
# 2 set), object 2 (0 none, 1 +0x78 clear, 2 set), then the 15 palette index dwords
N_CX = 8 + len(INDICES)
TABLE_INTS = 1024   # each colour table, the pointer in its middle


def _wrapper():
    load, store = [], []
    for i, (name, f, off) in enumerate(PL):
        lhs = 'p.' + name
        if f == 'S':
            load.append(f'{lhs} = STATE_LIST[v[{i}]];')
            store.append(f'v[{i}] = sti({lhs});')
        else:
            ty = {'i': 'std::int32_t', 'H': 'std::uint16_t', 'B': 'std::uint8_t', 'b': 'std::int8_t'}[f]
            load.append(f'{lhs} = ({ty})v[{i}];')
            store.append(f'v[{i}] = (long long){lhs};')
    return r'''
#include "player_super.hpp"
using namespace s3k_player_super;
struct Log { int n; long long e[48][5]; };
static Log* lg;
static void add(long long a, long long b, long long c, long long d, long long e) {
    if (lg->n < 48) { long long* x = lg->e[lg->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; x[4]=e; }
    ++lg->n;
}
static const unsigned long long STATE_LIST[%(ns)d] = {%(states)s};
static int sti(std::uint64_t s) { for (int i = 0; i < %(ns)d; ++i) if (STATE_LIST[i] == s) return i; return -1; }
struct Eng {
    SuperPlayer* self; int n; int others[6]; int self_at;
    template <class F> void for_each_player(std::uint16_t cls, F f) {
        for (int i = 0; i <= n; ++i) {
            add(17, cls, 0, 0, 0);
            if (i == n) break;
            if (i == self_at) f(*self);
            else { SuperPlayer o; o.super_state = others[i]; f(o); }
        }
    }
    void set_palette(int bank, std::uint8_t index, std::int32_t colour) { add(2, bank, index, colour, 0); }
    void set_animation(std::uint16_t set, int anim, SuperPlayer&, bool force, int frame) { add(9, set, anim, force, frame); }
    void restore_shield(SuperPlayer&) { add(3, 0, 0, 0, 0); }
    void update_physics(SuperPlayer&) { add(5, 0, 0, 0, 0); }
    void reset_music_slots() { add(6, 0, 0, 0, 0); }
    void music_fade(float speed) { std::uint32_t b; __builtin_memcpy(&b, &speed, 4); add(7, b, 0, 0, 0); }
};
extern "C" void run(int routine, int apply, long long* v, const int* cx, const int* tables, const int* ex, Log* log) {
    lg = log;
    SuperPlayer p;
    %(load)s
    SuperContext c;
    c.player_class = (std::uint16_t)cx[0]; c.sprite_sonic = (std::uint16_t)cx[1]; c.settings_3c = cx[2];
    c.qword_9120 = (std::uint64_t)cx[3]; c.qword_9178 = (std::uint64_t)cx[4]; c.music_258 = cx[5];
    c.second_bank = cx[6] == 1; c.tails_extra = cx[7] == 2;
    const int* t[10];
    for (int i = 0; i < 10; ++i) t[i] = tables + %(ti)d * i + %(ti)d / 2;
    SuperPalettes& s = c.palettes;
    s.sonic[0] = t[0]; s.sonic[1] = t[1]; s.sonic_hyper[0] = t[2]; s.sonic_hyper[1] = t[3];
    s.tails[0] = t[4]; s.tails[1] = t[5]; s.knuckles[0] = t[6]; s.knuckles[1] = t[7]; s.amy[0] = t[8]; s.amy[1] = t[9];
    const int* ix = cx + 8;
    for (int k = 0; k < 3; ++k) s.sonic_index[k] = (std::uint8_t)ix[k];
    for (int k = 0; k < 4; ++k) s.tails_index[k] = (std::uint8_t)ix[3 + k];
    for (int k = 0; k < 3; ++k) s.knuckles_index[k] = (std::uint8_t)ix[7 + k];
    for (int k = 0; k < 5; ++k) s.amy_index[k] = (std::uint8_t)ix[10 + k];
    Eng e;
    e.self = &p; e.n = ex[0]; e.self_at = ex[7];
    for (int i = 0; i < 6; ++i) e.others[i] = ex[1 + i];
    switch (routine) {
    case 0: handle_super_form(p, c, e); break;
    case 1: palette_sonic(p, c, e, apply != 0); break;
    case 2: palette_tails(p, c, e, apply != 0); break;
    case 3: palette_knuckles(p, c, e, apply != 0); break;
    case 4: palette_amy(p, c, e, apply != 0); break;
    }
    %(store)s
}
''' % dict(ns=len(STATES), states=', '.join(hex(s) for s in STATES), load='\n    '.join(load),
           store='\n    '.join(store), ti=TABLE_INTS)


class Log(ctypes.Structure):
    _fields_ = [('n', ctypes.c_int), ('e', (ctypes.c_longlong * 5) * 48)]


def build_lib(tmp):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(_wrapper())
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-fwrapv', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC',
                    f'-I{ROOT}', str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    ip, lp = ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_longlong)
    dll.run.argtypes = [ctypes.c_int, ctypes.c_int, lp, ip, ip, ip, ctypes.POINTER(Log)]
    return dll


class SuperEmu:
    def __init__(self, exe):
        data = Path(exe).read_bytes()
        mu = self.mu = Uc(UC_ARCH_X86, UC_MODE_64)
        pe = struct.unpack_from('<I', data, 0x3c)[0]
        count, opt = struct.unpack_from('<H', data, pe + 6)[0], struct.unpack_from('<H', data, pe + 20)[0]
        sections = [struct.unpack_from('<IIII', data, pe + 24 + opt + 40 * k + 8) for k in range(count)]
        for lo, hi in (CODE, (0x140ab1000, 0x140ab2000)):   # the code and the fade speed constant
            vsize, sva, rsize, raw = next(s for s in sections if s[1] <= lo - BASE < s[1] + s[0])
            mu.mem_map(lo, hi - lo, UC_PROT_ALL)
            mu.mem_write(lo, data[raw + lo - BASE - sva:raw + hi - BASE - sva])
        for va in SUBS:
            mu.mem_write(va, b'\xc3')
        for va in (0x142e70000, 0x142e8c000, 0x143db5000, 0x143fb8000, 0x143fb9000):
            mu.mem_map(va, 0x1000, UC_PROT_ALL)
        for va, size in ((PLAYER, 0x20000), (API, 0x1000), (STUBS, 0x1000), (SETTINGS, 0x1000), (PSTATIC, 0x2000),
                         (MUSIC, 0x1000), (OBJ1, 0x2000), (COLOURS, 4 * TABLE_INTS * 10), (DONE, 0x1000),
                         (STACK - 0x10000, 0x20000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        for va, ptr in ((0x142e70150, API), (0x142e70188, SETTINGS), (0x143db5958, PSTATIC), (0x143db5848, MUSIC)):
            mu.mem_write(va, struct.pack('<Q', ptr))
        for i, off in enumerate(TABLES):
            mu.mem_write(PSTATIC + off, struct.pack('<Q', COLOURS + 4 * (TABLE_INTS * i + TABLE_INTS // 2)))
        for off in API_STUBS:
            mu.mem_write(API + off, struct.pack('<Q', STUBS + off))
        mu.mem_write(STUBS, b'\xc3' * 0x1000)
        mu.mem_write(DONE, b'\xc3')
        mu.hook_add(UC_HOOK_CODE, self.on_api, begin=STUBS, end=STUBS + 0xfff)
        for va in SUBS:
            mu.hook_add(UC_HOOK_CODE, self.on_sub, begin=va, end=va)

    def rd(self, va, f):
        return struct.unpack('<' + f, bytes(self.mu.mem_read(va, struct.calcsize(f))))[0]

    def on_sub(self, mu, address, size, _):
        k = SUBS[address]
        if k in (3, 5):
            assert mu.reg_read(UC_X86_REG_RCX) == PLAYER
            self.log.append((k, 0, 0, 0, 0))
        elif k == 6:
            self.log.append((6, 0, 0, 0, 0))
        else:
            self.log.append((7, mu.reg_read(UC_X86_REG_XMM0) & 0xffffffff, 0, 0, 0))

    def on_api(self, mu, address, size, _):
        name = API_STUBS.get(address - STUBS)
        if name is None:
            return
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        r8, r9 = mu.reg_read(UC_X86_REG_R8), mu.reg_read(UC_X86_REG_R9)
        ret = 0
        if name == 'next':
            self.log.append((17, rcx & 0xffff, 0, 0, 0))
            cur = self.rd(rdx, 'Q')
            k = 0 if cur == 0 else self.iter_list.index(cur) + 1
            if k < len(self.iter_list):
                mu.mem_write(rdx, struct.pack('<Q', self.iter_list[k]))
                ret = 1
        elif name == 'palette':
            c = r8 & 0xffffffff
            self.log.append((2, rcx & 0xff, rdx & 0xff, c - (1 << 32) if c & 0x80000000 else c, 0))
        elif name == 'anim':
            assert r8 == PLAYER + 0x138
            sp = mu.reg_read(UC_X86_REG_RSP)
            self.log.append((9, rcx & 0xffff, rdx & 0xffffffff, r9 & 0xff, self.rd(sp + 0x28, 'i')))
        mu.reg_write(UC_X86_REG_RAX, ret)

    def run(self, routine, apply, v, cx, tables, ex, junk):
        mu = self.mu
        self.log = []
        mu.mem_write(PLAYER, junk)
        for (name, f, off), x in zip(PL, v):
            if f == 'S':
                mu.mem_write(PLAYER + off, struct.pack('<Q', BASE + STATES[x] if STATES[x] else 0))
            else:
                mu.mem_write(PLAYER + off, struct.pack('<' + f, x))
        mu.mem_write(PSTATIC, struct.pack('<H', cx[0]))
        mu.mem_write(PSTATIC + 0x123c, struct.pack('<H', cx[1]))
        mu.mem_write(SETTINGS + 0x3c, struct.pack('<i', cx[2]))
        mu.mem_write(0x143fb9120, struct.pack('<Q', cx[3]))
        mu.mem_write(0x143fb9178, struct.pack('<Q', cx[4]))
        mu.mem_write(MUSIC + 0x258, struct.pack('<i', cx[5]))
        mu.mem_write(0x143db5258, struct.pack('<Q', OBJ1 if cx[6] else 0))
        mu.mem_write(OBJ1 + 0x4d4, bytes([0 if cx[6] == 1 else 1]))
        mu.mem_write(0x143fb8e68, struct.pack('<Q', OBJ2 if cx[7] else 0))
        mu.mem_write(OBJ2 + 0x78, struct.pack('<i', 7 if cx[7] == 2 else 0))
        for off, x in zip(INDICES, cx[8:]):
            mu.mem_write(PSTATIC + off, struct.pack('<i', x))
        mu.mem_write(COLOURS, struct.pack(f'<{len(tables)}i', *tables))
        self.iter_list = []
        for i in range(ex[0]):
            if i == ex[7]:
                self.iter_list.append(PLAYER)
            else:
                a = OTHERS + 0x1000 * i
                mu.mem_write(a + 0x1f4, struct.pack('<i', ex[1 + i]))
                self.iter_list.append(a)
        sp = STACK - 0x100
        mu.mem_write(sp, struct.pack('<Q', DONE) + bytes(0x80))
        mu.reg_write(UC_X86_REG_RSP, sp)
        mu.reg_write(UC_X86_REG_RCX, PLAYER)
        mu.reg_write(UC_X86_REG_RDX, 0)
        mu.reg_write(UC_X86_REG_R8, apply)
        mu.emu_start(ROUTINES[routine][1], DONE, count=200000)
        if mu.reg_read(UC_X86_REG_RIP) != DONE:
            raise RuntimeError('emulation did not return')
        out = []
        for name, f, off in PL:
            if f == 'S':
                x = self.rd(PLAYER + off, 'Q')
                out.append(STATES.index(x - BASE if x else 0))
            else:
                out.append(self.rd(PLAYER + off, f))
        return out, self.log


def scenario(r):
    cls = 0x40
    v = []
    for name, f, off in PL:
        if f == 'S':
            x = r.randrange(len(STATES))
        elif name == 'ability.priority':
            x = r.choice([0, 0, 0, 1, 0xff])
        elif name == 'character_id':
            x = r.choice([1, 2, 4, 8, 0, 3, 0x20])
        elif name == 'super_state':
            x = r.choice([0, 1, 2, 2, 2, 3, 3, 4, 4, 5, -1])
        elif name in ('ring_timer', 'rings'):
            x = r.choice([0, 1, 1, 2, 60, -1, r.randint(-5, 100)])
        elif name == 'palette_timer':
            x = r.choice([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12, -1, -16, r.randint(-20, 20)])
        elif name == 'palette_pos':
            x = r.choice([0, 1, 2, 3, 5, 6, 9, 0xa, 0xb, 0xf, 0x11, 0x12, 0x13, 0x15, 0x17, 0x18, 0x1b, 0x1d, 0x1e,
                          0x1f, 0x21, 0x32, 0x33, 0x35, 0x36, 0x7d, 0x7f, -1, -3, -0x80, r.randint(-0x80, 0x7f)])
        elif name in ('hyper', 'field_1e8', 'field_3a4'):
            x = r.choice([0, 0, 1, 2, -1])
        elif name == 'shield':
            x = r.choice([0, 0, 1, 3])
        elif name == 'animation':
            x = r.choice([0, 0, 1, 5, r.randint(0, 0xffff)])
        elif f == 'i':
            x = r.choice([0, 1, -1, r.randint(-2**31, 2**31 - 1)])
        elif f == 'H':
            x = r.randint(0, 0xffff)
        else:
            x = r.randint(0, 255)
        v.append(x)
    cx = [cls, r.randint(0, 0xffff), r.choice([0, 1, 1, 1, 2]), r.choice([0, 0, 0, 1]), r.choice([0, 0, 0, 1]),
          r.choice([-1, -1, 0, 1, -2**31]), r.choice([0, 1, 1, 2]), r.choice([0, 1, 2, 2])]
    cx += [r.randint(-2**31, 2**31 - 1) for _ in INDICES]
    names = [n for n, *_ in PL]
    if r.random() < 0.3:   # one step before a cycle's wrap (or end), the timer about to run out
        pos, timer = r.choice([(0x0f, 11), (0x0e, 11), (0x14, 7), (0x15, 7), (0x31, 6), (0x32, 6), (0x1d, 2),
                               (0x1e, 2), (0x1b, 6), (0x33, 4), (0x32, 4), (3, 7), (4, 7), (6, 7), (10, 7), (11, 7),
                               (0x15, 6), (0x16, 6), (3, 3)])
        v[names.index('palette_pos')], v[names.index('palette_timer')] = pos, timer
        v[names.index('super_state')] = r.choice([2, 2, 4, 0])
    n = r.randint(0, 6)
    ex = [n] + [r.choice([0, 2, 2, 4, 3]) for _ in range(6)] + [r.randrange(n) if n and r.random() < 0.8 else -1]
    junk = r.randbytes(0x400)
    return v, cx, ex, junk


def main(exe, iterations):
    r = random.Random(0x53555031)
    emu = SuperEmu(exe)
    rc = 0
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        tc = None
        for routine, (name, _) in enumerate(ROUTINES):
            for apply in ((0,) if routine == 0 else (0, 1)):
                bad = 0
                for it in range(iterations):
                    if it % 50 == 0 or tc is None:   # fresh colour tables now and then
                        cur_tables = list(struct.unpack(f'<{TABLE_INTS * 10}i', r.randbytes(4 * TABLE_INTS * 10)))
                        tc = (ctypes.c_int * len(cur_tables))(*cur_tables)
                    v, cx, ex, junk = scenario(r)
                    want = emu.run(routine, apply, v, cx, cur_tables, ex, junk)
                    vc = (ctypes.c_longlong * N_PL)(*v)
                    log = Log()
                    dll.run(routine, apply, vc, (ctypes.c_int * N_CX)(*cx), tc, (ctypes.c_int * 8)(*ex), ctypes.byref(log))
                    got = (list(vc), [tuple(log.e[i]) for i in range(min(log.n, 48))])
                    want = (want[0], [tuple(e) for e in want[1][:48]])
                    if got != want:
                        bad += 1
                        if bad <= 3:
                            for what, a, b in zip(['player', 'calls'], want, got):
                                if a != b:
                                    if what == 'player':
                                        a = [(PL[i][0], x, y) for i, (x, y) in enumerate(zip(a, b)) if x != y]
                                        b = ''
                                    print(f'MISMATCH {name}/{apply} {what} v={v} cx={cx[:8]} ex={ex}:\n  want {a}\n  got  {b}')
                label = name if routine == 0 else f'{name} ({"apply" if apply else "advance"})'
                print(f'routine {label}: {iterations - bad}/{iterations} identical')
                rc |= 1 if bad else 0
    return rc


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 100000))
