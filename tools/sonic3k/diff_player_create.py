#!/usr/bin/env python3
"""Differential test of player_create.hpp against the original Player_Create.

Runs 0x1e0730 of your local SonicOrigins.exe in the Unicorn emulator with the original state slot
setter (0x1400ad920); the physics 0x1e5670 and the shield restore 0x1e3040 are patched to return at
once, and the engine API (GetEntitySlot, SetSpriteAnimation, GetFrame, the input device assignment) is
stubbed. Random players (characters, slots, slot priorities, y), settings, game modes, scene flags,
Player static values (rings, lives, score, the shield flags around their bits) and zone values are
compared field by field with the core, with the order and arguments of all calls and the frame copies.

    python3 diff_player_create.py /path/to/SonicOrigins.exe [iterations]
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
from unicorn.x86_const import UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_RIP, UC_X86_REG_RSP

ROOT = Path(__file__).resolve().parent
BASE = 0x140000000
CODE = (0x140001000, 0x140400000)
CREATE = 0x1401e0730
SUBS = {0x1401e5670: 5, 0x1401e3040: 3}   # physics, shield restore
STATES = [0, 0x1ea160, 0x1e42a0, 0x1e4110, 0x1ebec0, 0x1dbdc0, 0x1dc370, 0x1dbb80, 0x1db9d0, 0x1dddb0, 0x1e63a0,
          0x1e3a90]
PLAYER, API, STUBS, SETTINGS, STICKS, PSTATIC, ZONE, SCENE = (0x300000000, 0x310000000, 0x320000000, 0x321000000,
                                                              0x331000000, 0x334000000, 0x335000000, 0x337000000)
FRAMES, STACK, DONE = 0x338000000, 0x7ff00000, 0x360000000
API_STUBS = {0x40: 'slot', 0x388: 'anim', 0x3a8: 'frame', 0x580: 'assign'}
PL = [('y', 'i', 0xc), ('scale_x', 'i', 0x10), ('scale_y', 'i', 0x14), ('scene_value', 'i', 0x48),
      ('field_54', 'B', 0x54), ('draw_group', 'B', 0x57), ('collision_layers', 'B', 0x58), ('field_5b', 'B', 0x5b),
      ('visible', 'B', 0x5d), ('field_cc', 'i', 0xcc), ('rings', 'i', 0xd0), ('lives', 'i', 0xd4), ('score', 'i', 0xd8),
      ('field_dc', 'i', 0xdc), ('next_life_score', 'i', 0xe0), ('field_e4', 'i', 0xe4), ('shield', 'B', 0xe8),
      ('field_178', 'i', 0x178), ('field_17c', 'i', 0x17c), ('field_180', 'i', 0x180), ('sprite_set', 'H', 0x190),
      ('tail_sprite_set', 'H', 0x192), ('slot', 'H', 0x196), ('character_id', 'i', 0x1a8), ('sidekick', 'i', 0x20c),
      ('field_214', 'i', 0x214), ('field_254', 'i', 0x254), ('field_258', 'i', 0x258), ('field_25c', 'i', 0x25c),
      ('field_260', 'i', 0x260), ('field_264', 'i', 0x264), ('field_268', 'i', 0x268), ('controller', 'B', 0x2a0),
      ('field_36c', 'i', 0x36c)]
for name, off in (('state', 0xf0), ('input', 0x290), ('ability', 0x2c8), ('slot_2d8', 0x2d8), ('saved_input', 0x378)):
    PL += [(name + '.callback', 'S', off), (name + '.timer', 'i', off + 8), (name + '.priority', 'B', off + 0xf)]
N_PL = len(PL)
# context: settings 2c, 26, game mode, flags, c2cb4, 4c34a8, 4c3410, 8c92, 9178 (0/1), zone 240, 260,
# sprites sonic, tails, tail, knuckles, amy, rings, 1228, flags, lives, score, next life, slot result
N_CX = 23


def _wrapper():
    load, store = [], []
    for i, (name, f, off) in enumerate(PL):
        lhs = 'p.' + name
        if f == 'S':
            load.append(f'{lhs} = STATE_LIST[v[{i}]];')
            store.append(f'v[{i}] = sti({lhs});')
        else:
            ty = {'i': 'std::int32_t', 'H': 'std::uint16_t', 'B': 'std::uint8_t'}[f]
            load.append(f'{lhs} = ({ty})v[{i}];')
            store.append(f'v[{i}] = (long long){lhs};')
    return r'''
#include "player_create.hpp"
using namespace s3k_player_create;
struct Log { int n; long long e[32][6]; };
static Log* lg;
static void add(long long a, long long b, long long c, long long d, long long e, long long f) {
    if (lg->n < 32) { long long* x = lg->e[lg->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; x[4]=e; x[5]=f; }
    ++lg->n;
}
static const unsigned long long STATE_LIST[%(ns)d] = {%(states)s};
static int sti(std::uint64_t s) { for (int i = 0; i < %(ns)d; ++i) if (STATE_LIST[i] == s) return i; return -1; }
struct Eng {
    int slot;
    std::uint16_t entity_slot(CreatePlayer&) { add(1, 0, 0, 0, 0, 0); return (std::uint16_t)slot; }
    void set_animation(std::uint16_t set, int anim, CreatePlayer&, bool force, int frame) { add(2, set, anim, force, frame, 0); }
    void copy_frame(std::uint16_t set, int da, int df, int sa, int sf) { add(4, set, da, df, 1, 0); add(4, set, sa, sf, 0, 1); }
    void assign_input(int ctrl, int dev) { add(6, ctrl, dev, 0, 0, 0); }
    void restore_shield(CreatePlayer& p) { add(3, p.shield, 0, 0, 0, 0); }
    void update_physics(CreatePlayer&) { add(5, 0, 0, 0, 0, 0); }
};
extern "C" void run(long long* v, int* cx, int* sticks, Log* log) {
    lg = log;
    CreatePlayer p;
    %(load)s
    CreateContext c;
    c.settings_2c = cx[0]; c.settings_26 = (std::uint16_t)cx[1]; c.game_mode = cx[2]; c.scene_flags = (std::uint8_t)cx[3];
    c.scene_c2cb4 = (std::uint8_t)cx[4]; c.scene_4c34a8 = cx[5]; c.scene_4c3410 = cx[6]; c.byte_8c92 = (std::uint8_t)cx[7];
    c.qword_9178 = (std::uint64_t)cx[8]; c.zone_240 = (std::uint8_t)cx[9]; c.zone_260 = (std::uint8_t)cx[10];
    c.sprite_sonic = (std::uint16_t)cx[11]; c.sprite_tails = (std::uint16_t)cx[12]; c.sprite_tails_tail = (std::uint16_t)cx[13];
    c.sprite_knuckles = (std::uint16_t)cx[14]; c.sprite_amy = (std::uint16_t)cx[15];
    c.saved_rings = cx[16]; c.saved_1228 = cx[17]; c.saved_flags = cx[18]; c.saved_lives = cx[19]; c.saved_score = cx[20];
    c.saved_next_life = cx[21];
    c.sticks = reinterpret_cast<std::int32_t (*)[18]>(sticks);
    Eng e{cx[22]};
    create(p, c, e);
    %(store)s
    cx[16] = c.saved_rings; cx[17] = c.saved_1228; cx[18] = c.saved_flags;
}
''' % dict(ns=len(STATES), states=', '.join(hex(s) for s in STATES), load='\n    '.join(load),
           store='\n    '.join(store))


class Log(ctypes.Structure):
    _fields_ = [('n', ctypes.c_int), ('e', (ctypes.c_longlong * 6) * 32)]


def build_lib(tmp):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(_wrapper())
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-fwrapv', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC',
                    f'-I{ROOT}', str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    ip, lp = ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_longlong)
    dll.run.argtypes = [lp, ip, ip, ctypes.POINTER(Log)]
    return dll


class CreateEmu:
    def __init__(self, exe):
        data = Path(exe).read_bytes()
        mu = self.mu = Uc(UC_ARCH_X86, UC_MODE_64)
        pe = struct.unpack_from('<I', data, 0x3c)[0]
        count, opt = struct.unpack_from('<H', data, pe + 6)[0], struct.unpack_from('<H', data, pe + 20)[0]
        sections = [struct.unpack_from('<IIII', data, pe + 24 + opt + 40 * k + 8) for k in range(count)]
        lo, hi = CODE
        vsize, sva, rsize, raw = next(s for s in sections if s[1] <= lo - BASE < s[1] + s[0])
        mu.mem_map(lo, hi - lo, UC_PROT_ALL)
        mu.mem_write(lo, data[raw + lo - BASE - sva:raw + hi - BASE - sva])
        for va in SUBS:
            mu.mem_write(va, b'\xc3')
        for va in (0x142e70000, 0x142e8c000, 0x143db5000, 0x143db8000, 0x144000000, 0x143fb9000):
            mu.mem_map(va, 0x1000, UC_PROT_ALL)
        for va, size in ((PLAYER, 0x1000), (API, 0x1000), (STUBS, 0x1000), (SETTINGS, 0x1000), (STICKS, 0x5000),
                         (PSTATIC, 0x2000), (ZONE, 0x1000), (SCENE, 0x1000), (SCENE + 0xc2000, 0x1000),
                         (SCENE + 0x4c3000, 0x1000), (FRAMES, 0x10000), (DONE, 0x1000), (STACK - 0x10000, 0x20000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        for va, ptr in ((0x142e70150, API), (0x142e70188, SETTINGS), (0x142e701a0, STICKS), (0x143db5958, PSTATIC),
                        (0x143db5ce0, ZONE), (0x144000210, SCENE)):
            mu.mem_write(va, struct.pack('<Q', ptr))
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
        assert mu.reg_read(UC_X86_REG_RCX) == PLAYER
        self.log.append((SUBS[address], self.rd(PLAYER + 0xe8, 'B') if SUBS[address] == 3 else 0, 0, 0, 0, 0))

    def on_api(self, mu, address, size, _):
        name = API_STUBS.get(address - STUBS)
        if name is None:
            return
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        r8, r9 = mu.reg_read(UC_X86_REG_R8), mu.reg_read(UC_X86_REG_R9)
        ret = 0
        if name == 'slot':
            assert rcx == PLAYER
            self.log.append((1, 0, 0, 0, 0, 0))
            ret = 0x5a5a0000 | self.cx[22]
        elif name == 'anim':
            assert r8 == PLAYER + 0x138
            sp = mu.reg_read(UC_X86_REG_RSP)
            self.log.append((2, rcx & 0xffff, rdx & 0xffffffff, r9 & 0xff, self.rd(sp + 0x28, 'i'), 0))
        elif name == 'frame':
            anim, frame = rdx & 0xffff, r8 & 0xffff
            dst = anim in (0xd, 0xe)
            self.log.append((4, rcx & 0xffff, anim, frame, 1 if dst else 0, 0 if dst else 1))
            ret = FRAMES + (anim * 8 + frame) * 0x60
            self.frames.append(ret)
        elif name == 'assign':
            self.log.append((6, rcx & 0xff, rdx & 0xffffffff if rdx & 0x80000000 == 0 else (rdx & 0xffffffff) - (1 << 32), 0, 0, 0))
        mu.reg_write(UC_X86_REG_RAX, ret)

    def run(self, v, cx, sticks, junk, frames):
        mu = self.mu
        self.log, self.cx, self.frames = [], cx, []
        mu.mem_write(PLAYER, junk)
        for (name, f, off), x in zip(PL, v):
            if f == 'S':
                mu.mem_write(PLAYER + off, struct.pack('<Q', BASE + STATES[x] if STATES[x] else 0))
            else:
                mu.mem_write(PLAYER + off, struct.pack('<' + f, x))
        mu.mem_write(SETTINGS + 0x26, struct.pack('<H', cx[1]))
        mu.mem_write(SETTINGS + 0x2c, struct.pack('<i', cx[0]))
        mu.mem_write(SCENE, struct.pack('<i', cx[2]))
        mu.mem_write(SCENE + 0x4c33f0, bytes([cx[3]]))
        mu.mem_write(SCENE + 0xc2cb4, bytes([cx[4]]))
        mu.mem_write(SCENE + 0x4c34a8, struct.pack('<i', cx[5]))
        mu.mem_write(SCENE + 0x4c3410, struct.pack('<i', cx[6]))
        mu.mem_write(0x143db8c92, bytes([cx[7]]))
        mu.mem_write(0x143fb9178, struct.pack('<Q', cx[8]))
        mu.mem_write(ZONE + 0x240, bytes([cx[9]]))
        mu.mem_write(ZONE + 0x260, bytes([cx[10]]))
        for off, x in zip((0x123c, 0x1240, 0x1242, 0x1244, 0x1246), cx[11:16]):
            mu.mem_write(PSTATIC + off, struct.pack('<H', x))
        mu.mem_write(PSTATIC + 0x1224, struct.pack('<6i', *cx[16:22]))
        mu.mem_write(STICKS, struct.pack('<4608i', *sticks))
        mu.mem_write(FRAMES, frames)
        sp = STACK - 0x100
        mu.mem_write(sp, struct.pack('<Q', DONE) + bytes(0x80))
        mu.reg_write(UC_X86_REG_RSP, sp)
        mu.reg_write(UC_X86_REG_RCX, PLAYER)
        mu.emu_start(CREATE, DONE, count=200000)
        if mu.reg_read(UC_X86_REG_RIP) != DONE:
            raise RuntimeError('emulation did not return')
        for dst, src in zip(self.frames[0::2], self.frames[1::2]):   # each copy: GetFrame(dst), GetFrame(src)
            assert bytes(mu.mem_read(dst, 0x52)) == frames[src - FRAMES:src - FRAMES + 0x52]
        out = []
        for name, f, off in PL:
            if f == 'S':
                x = self.rd(PLAYER + off, 'Q')
                out.append(STATES.index(x - BASE if x else 0))
            else:
                out.append(self.rd(PLAYER + off, f))
        cxo = list(cx)
        cxo[16], cxo[17], cxo[18] = self.rd(PSTATIC + 0x1224, 'i'), self.rd(PSTATIC + 0x1228, 'i'), self.rd(PSTATIC + 0x122c, 'i')
        return out, cxo, list(struct.unpack('<4608i', bytes(mu.mem_read(STICKS, 4608 * 4)))), self.log


def scenario(r):
    v = []
    for name, f, off in PL:
        if f == 'S':
            x = r.randrange(len(STATES))
        elif name.endswith('.priority'):
            x = r.choice([0, 0, 0, 1, 0xff])
        elif name == 'character_id':
            x = r.choice([1, 2, 4, 8, 0, 3, 0x20])
        elif name == 'field_36c':
            x = r.choice([0, 0, 1, -1])
        elif f == 'i':
            x = r.choice([0, 1, -1, r.randint(-2**31, 2**31 - 1)])
        elif f == 'H':
            x = r.randint(0, 0xffff)
        else:
            x = r.randint(0, 255)
        v.append(x)
    gm = r.choice([0, 1, 2, 3, 3])
    score = r.choice([0, 49999, 50000, 50001, 120000, r.randint(-1000000, 10000000)])
    cx = [r.choice([0, 0, 0, 1, 2]), r.choice([0, 0, 1, 2, 0x101]), gm, r.choice([0, 8, 0xff, 0xf7]),
          r.choice([0, 4, 0xff, 0xfb]), r.randint(-2**31, 2**31 - 1), r.choice([0, 2, 2, 1]), r.randint(0, 255),
          r.choice([0, 1]), r.randint(0, 255), r.randint(0, 255)] + [r.randint(0, 0xffff) for _ in range(5)]
    cx += [r.randint(-9, 300), r.randint(-9, 300),
           r.choice([0, 1, 4, 5, 6, 9, 0x40, 0x41, 0x44, 0x7f, 0x80, 0x81, 0xc3, 0xff, 0x100, 0x13f, -1,
                     r.randint(-2**31, 2**31 - 1)]),
           r.randint(-3, 99), score, r.choice([0, 50000, 100000, score, score + 1, score - 50000, r.randint(-10**7, 10**7)]),
           r.choice([0, 1, 2, 3, 0xff, 0x103])]
    sticks = [r.randint(-5, 5) for _ in range(90)] + [0] * (4608 - 90)   # room for any byte controller
    junk = r.randbytes(0x1000)
    frames = r.randbytes(0x10000)
    return v, cx, sticks, junk, frames


def main(exe, iterations):
    r = random.Random(0x43524531)
    emu = CreateEmu(exe)
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        bad = 0
        for _ in range(iterations):
            v, cx, sticks, junk, frames = scenario(r)
            want = emu.run(v, cx, sticks, junk, frames)
            vc = (ctypes.c_longlong * N_PL)(*v)
            cc = (ctypes.c_int * N_CX)(*cx)
            sc = (ctypes.c_int * 4608)(*sticks)
            log = Log()
            dll.run(vc, cc, sc, ctypes.byref(log))
            got = (list(vc), list(cc), list(sc), [tuple(log.e[i]) for i in range(min(log.n, 32))])
            want = (want[0], want[1], want[2], [tuple(e) for e in want[3][:32]])
            if got != want:
                bad += 1
                if bad <= 3:
                    for what, a, b in zip(['player', 'context', 'sticks', 'calls'], want, got):
                        if a != b:
                            if what == 'player':
                                a = [(PL[i][0], x, y) for i, (x, y) in enumerate(zip(a, b)) if x != y]
                                b = ''
                            print(f'MISMATCH {what} cx={cx}:\n  want {a}\n  got  {b}')
        print(f'routine create: {iterations - bad}/{iterations} identical')
    return 1 if bad else 0


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 100000))
