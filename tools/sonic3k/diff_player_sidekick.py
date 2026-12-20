#!/usr/bin/env python3
"""Differential test of player_sidekick.hpp against the original sidekick AI.

Runs the delayed leader inputs 0x1e2a80, the AI input states 0x1e3a90, 0x1e3f30, 0x1e4030 and 0x1e4110
and the join check 0x1df700 of your local SonicOrigins.exe (with the original predicate 0x1df450 and
state-slot setter 0x1400ad920) in the Unicorn emulator, with stubs for GetEntity(0) +0x38, Sin256
+0x160 and the collision-checked move 0x1402d61d0. Random sidekicks and leaders (positions near each
other, angles, floor modes, directions, ground speeds, states, animations, inputs, control locks,
collision modes, catch-up timers, input slot priorities), the Player static's input history, position
history and indices, target, jump timer and join flag, and the controller tables are compared field
by field with the core, with the order and arguments of all calls.

    python3 diff_player_sidekick.py /path/to/SonicOrigins.exe [iterations]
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

from diff_player_input import s32

ROOT = Path(__file__).resolve().parent
CODE_VA, CODE_FILE, BASE = 0x140001000, 0x600, 0x140000000
CODE = ((0x1400ad000, 0x1400ae000), (0x1401df000, 0x1401e5000), (0x1402d6000, 0x1402d7000))
MOVE = 0x1402d61d0
ROUTINES = [('update_delayed_inputs', 0x1401e2a80), ('p2_pressed', 0x1401df700), ('input_ai', 0x1401e3a90),
            ('input_ai_spindash1', 0x1401e3f30), ('input_ai_spindash2', 0x1401e4030), ('input_ai_catch_up', 0x1401e4110)]
SIDE, LEAD, API, STUBS, BUTTONS, STICKS, SCENE, PSTATIC = (0x300000000, 0x300001000, 0x310000000, 0x320000000,
                                                         0x330000000, 0x331000000, 0x333000000, 0x334000000)
STACK, DONE = 0x7ff00000, 0x360000000
STATES = [0, 0x1e69b0, 0x1e80b0, 0x1e8540, 0x1e4110, 0x1e3a90, 0x1e3f30, 0x1e4030, 0x1e43f0, 0x1e4590, 0x1e7bf0,
          0x1e7ac0, 0x1e7f80, 0x1ea790, 0x1e89e0, 0x1eb890, 0x1ec280, 0x1e5000]
PL = [('x', 'i', 0x8), ('y', 'i', 0xc), ('vx', 'i', 0x18), ('vy', 'i', 0x1c), ('angle', 'i', 0x28),
      ('ground_vel', 'i', 0x34), ('class_id', 'H', 0x3e), ('on_ground', 'i', 0x50), ('direction', 'B', 0x56),
      ('collision_mode', 'B', 0x5a), ('field_78', 'Q', 0x78), ('state', 'S', 0xf0), ('animation', 'H', 0x144),
      ('field_1ac', 'i', 0x1ac), ('field_1b0', 'i', 0x1b0), ('field_1e0', 'i', 0x1e0), ('input.callback', 'S', 0x290),
      ('input.timer', 'i', 0x298), ('input.priority', 'B', 0x29f), ('controller', 'B', 0x2a0),
      ('control_lock', 'i', 0x2a4), ('up', 'i', 0x2a8), ('down', 'i', 0x2ac), ('left', 'i', 0x2b0), ('right', 'i', 0x2b4),
      ('jump_press', 'i', 0x2b8), ('jump_hold', 'i', 0x2bc), ('apply_jump_cap', 'i', 0x2c0), ('field_2fc', 'B', 0x2fc)]
N_PL = len(PL)
N_ST = 45   # history[6], read, write, pos[32], target x, y, jump timer, no_join, player class
MOVED = (0x1111, 0x2222, 0x3333, 0x4444)   # what the move stub leaves in vx, vy, on_ground, +0x78

WRAPPER = r'''
#include "player_sidekick.hpp"
using namespace s3k_player_input;
struct Log { int n; long long e[16][5]; };
static void add(Log* l, long long a, long long b, long long c, long long d, long long e) {
    if (l->n < 16) { long long* x = l->e[l->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; x[4]=e; }
    ++l->n;
}
static const unsigned long long STATE_LIST[%(ns)d] = {%(states)s};
static int sti(std::uint64_t s) { for (int i = 0; i < %(ns)d; ++i) if (STATE_LIST[i] == s) return i; return -1; }
static SidekickPlayer players[2];
struct Eng {
    Log* log; const int* sintab;
    SidekickPlayer& leader() { add(log, 1, 0, 0, 0, 0); return players[1]; }
    std::int32_t sin256(std::int32_t a) { add(log, 2, a, 0, 0, 0); return sintab[a & 0xff]; }
    void move(SidekickPlayer& p, std::int32_t dx, std::int32_t a7, bool g) {
        add(log, 3, dx, 0, a7, g);
        p.x = (std::int32_t)((std::uint32_t)p.x + (std::uint32_t)dx); p.y = (std::int32_t)((std::uint32_t)p.y + (std::uint32_t)a7);
        p.vx = 0x1111; p.vy = 0x2222; p.on_ground = 0x3333; p.field_78 = 0x4444;
    }
};
static void load(SidekickPlayer& p, const long long* v) {
    p.x = (int)v[0]; p.y = (int)v[1]; p.vx = (int)v[2]; p.vy = (int)v[3]; p.angle = (int)v[4]; p.ground_vel = (int)v[5];
    p.class_id = (std::uint16_t)v[6]; p.on_ground = (int)v[7]; p.direction = (std::uint8_t)v[8]; p.collision_mode = (std::uint8_t)v[9];
    p.field_78 = (std::uint64_t)v[10]; p.state = STATE_LIST[v[11]]; p.animation = (std::uint16_t)v[12]; p.field_1ac = (int)v[13];
    p.field_1b0 = (int)v[14]; p.field_1e0 = (int)v[15]; p.input.callback = STATE_LIST[v[16]]; p.input.timer = (int)v[17];
    p.input.priority = (std::uint8_t)v[18]; p.controller = (std::uint8_t)v[19]; p.control_lock = (int)v[20];
    p.up = (int)v[21]; p.down = (int)v[22]; p.left = (int)v[23]; p.right = (int)v[24]; p.jump_press = (int)v[25];
    p.jump_hold = (int)v[26]; p.apply_jump_cap = (int)v[27]; p.field_2fc = (std::uint8_t)v[28];
}
static void store(const SidekickPlayer& p, long long* v) {
    v[0] = p.x; v[1] = p.y; v[2] = p.vx; v[3] = p.vy; v[4] = p.angle; v[5] = p.ground_vel; v[6] = p.class_id; v[7] = p.on_ground;
    v[8] = p.direction; v[9] = p.collision_mode; v[10] = (long long)p.field_78; v[11] = sti(p.state); v[12] = p.animation;
    v[13] = p.field_1ac; v[14] = p.field_1b0; v[15] = p.field_1e0; v[16] = sti(p.input.callback); v[17] = p.input.timer;
    v[18] = p.input.priority; v[19] = p.controller; v[20] = p.control_lock; v[21] = p.up; v[22] = p.down; v[23] = p.left;
    v[24] = p.right; v[25] = p.jump_press; v[26] = p.jump_hold; v[27] = p.apply_jump_cap; v[28] = p.field_2fc;
}
extern "C" int run(int routine, long long* pv, long long* lv, int* sv, int* cx, const int* buttons, const int* sticks,
                   const int* sintab, Log* log) {
    players[0] = SidekickPlayer(); players[1] = SidekickPlayer();
    load(players[0], pv); load(players[1], lv);
    SidekickStatic st;
    for (int i = 0; i < 6; ++i) st.history[i] = (std::uint16_t)sv[i];
    st.read = sv[6]; st.write = sv[7];
    for (int i = 0; i < 16; ++i) { st.pos[i][0] = sv[8 + 2*i]; st.pos[i][1] = sv[9 + 2*i]; }
    st.target_x = sv[40]; st.target_y = sv[41]; st.jump_timer = sv[42]; st.no_join = sv[43];
    InputContext c;
    c.buttons = reinterpret_cast<const std::int32_t (*)[36]>(buttons);
    c.sticks = reinterpret_cast<const std::int32_t (*)[18]>(sticks);
    c.game_mode = cx[0]; c.floor_mode = (std::uint8_t)cx[1]; c.player_class = (std::uint16_t)sv[44];
    Eng e{log, sintab};
    int r = 0;
    SidekickPlayer& p = players[0];
    switch (routine) {
    case 0: update_delayed_inputs(p, st, c, e); break;
    case 1: r = p2_pressed(p, c, st); break;
    case 2: input_ai(p, st, c, e); break;
    case 3: input_ai_spindash1(p, st, c, e); break;
    case 4: input_ai_spindash2(p, st, c, e); break;
    case 5: input_ai_catch_up(p, st, c, e); break;
    }
    store(players[0], pv); store(players[1], lv);
    for (int i = 0; i < 6; ++i) sv[i] = st.history[i];
    sv[6] = st.read; sv[7] = st.write;
    for (int i = 0; i < 16; ++i) { sv[8 + 2*i] = st.pos[i][0]; sv[9 + 2*i] = st.pos[i][1]; }
    sv[40] = st.target_x; sv[41] = st.target_y; sv[42] = st.jump_timer; sv[43] = st.no_join;
    return r;
}
''' % dict(ns=len(STATES), states=', '.join(hex(s) for s in STATES))


class Log(ctypes.Structure):
    _fields_ = [('n', ctypes.c_int), ('e', (ctypes.c_longlong * 5) * 16)]


def build_lib(tmp):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(WRAPPER)
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-fwrapv', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC',
                    f'-I{ROOT}', str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    ip, lp = ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_longlong)
    dll.run.argtypes = [ctypes.c_int, lp, lp, ip, ip, ip, ip, ip, ctypes.POINTER(Log)]
    dll.run.restype = ctypes.c_int
    return dll


class SidekickEmu:
    def __init__(self, exe):
        data = bytearray(Path(exe).read_bytes())
        mu = self.mu = Uc(UC_ARCH_X86, UC_MODE_64)
        for lo, hi in CODE:
            mu.mem_map(lo, hi - lo, UC_PROT_ALL)
            mu.mem_write(lo, bytes(data[CODE_FILE + lo - CODE_VA:CODE_FILE + hi - CODE_VA]))
        mu.mem_write(MOVE, b'\xc3')
        for va in (0x142e70000, 0x142e8c000, 0x143db5000, 0x144000000):
            mu.mem_map(va, 0x1000, UC_PROT_ALL)
        for va, size in ((SIDE, 0x2000), (API, 0x1000), (STUBS, 0x1000), (BUTTONS, 0x1000), (STICKS, 0x1000),
                         (SCENE, 0x1000), (SCENE + 0x4c3000, 0x1000), (PSTATIC, 0x2000), (DONE, 0x1000),
                         (STACK - 0x10000, 0x20000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        for va, ptr in ((0x142e70150, API), (0x142e70198, BUTTONS), (0x142e701a0, STICKS), (0x144000210, SCENE),
                        (0x143db5958, PSTATIC)):
            mu.mem_write(va, struct.pack('<Q', ptr))
        mu.mem_write(API + 0x38, struct.pack('<Q', STUBS))
        mu.mem_write(API + 0x160, struct.pack('<Q', STUBS + 0x10))
        mu.mem_write(STUBS, b'\xc3' * 0x100)
        mu.mem_write(DONE, b'\xc3')
        mu.hook_add(UC_HOOK_CODE, self.on_stub, begin=STUBS, end=STUBS + 0x100)
        mu.hook_add(UC_HOOK_CODE, self.on_move, begin=MOVE, end=MOVE)

    def rd(self, va, f):
        return struct.unpack('<' + f, bytes(self.mu.mem_read(va, struct.calcsize(f))))[0]

    def on_stub(self, mu, address, size, _):
        rcx = mu.reg_read(UC_X86_REG_RCX)
        if address == STUBS:
            self.log.append((1, rcx & 0xffff, 0, 0, 0))
            mu.reg_write(UC_X86_REG_RAX, LEAD)
        elif address == STUBS + 0x10:
            a = s32(rcx)
            self.log.append((2, a, 0, 0, 0))
            mu.reg_write(UC_X86_REG_RAX, 0x5a5a5a5a00000000 | (self.sintab[a & 0xff] & 0xffffffff))

    def on_move(self, mu, address, size, _):
        sp = mu.reg_read(UC_X86_REG_RSP)
        assert mu.reg_read(UC_X86_REG_RCX) == SIDE and mu.reg_read(UC_X86_REG_RDX) == SIDE + 0x138
        assert mu.reg_read(UC_X86_REG_R8) == self.rd(SIDE + 0x198, 'Q') and mu.reg_read(UC_X86_REG_R9) == self.rd(SIDE + 0x1a0, 'Q')
        assert self.rd(sp + 0x28, 'Q') == SIDE + 0x60 and self.rd(sp + 0x48, 'Q') == 0
        dx, hi, a7, g = self.rd(sp + 0x30, 'i'), self.rd(sp + 0x34, 'i'), self.rd(sp + 0x38, 'i'), self.rd(sp + 0x40, 'B')
        self.log.append((3, dx, hi, a7, g))
        mu.mem_write(SIDE + 8, struct.pack('<ii', s32(self.rd(SIDE + 8, 'i') + dx), s32(self.rd(SIDE + 0xc, 'i') + a7)))
        mu.mem_write(SIDE + 0x18, struct.pack('<ii', *MOVED[:2]))
        mu.mem_write(SIDE + 0x50, struct.pack('<i', MOVED[2]))
        mu.mem_write(SIDE + 0x78, struct.pack('<Q', MOVED[3]))

    def put(self, va, v, junk):
        self.mu.mem_write(va, junk)
        for (n, f, off), x in zip(PL, v):
            if f == 'S':
                self.mu.mem_write(va + off, struct.pack('<Q', BASE + STATES[x] if STATES[x] else 0))
            else:
                self.mu.mem_write(va + off, struct.pack('<' + f, x))

    def get(self, va):
        out = []
        for n, f, off in PL:
            if f == 'S':
                x = self.rd(va + off, 'Q')
                x = STATES.index(x - BASE if x else 0)
            else:
                x = self.rd(va + off, f)
            out.append(x)
        return out

    def run(self, routine, pv, lv, sv, cx, buttons, sticks, sintab, junk):
        mu = self.mu
        self.log, self.sintab = [], sintab
        self.put(SIDE, pv, junk[:0x400])
        self.put(LEAD, lv, junk[0x400:])
        mu.mem_write(PSTATIC, struct.pack('<H', sv[44]))
        mu.mem_write(PSTATIC + 0x1178, struct.pack('<6H', *sv[:6]))
        mu.mem_write(PSTATIC + 0x1184, struct.pack('<34i', *sv[6:40]))
        mu.mem_write(PSTATIC + 0x120c, struct.pack('<3i', *sv[40:43]))
        mu.mem_write(PSTATIC + 0x1220, struct.pack('<i', sv[43]))
        mu.mem_write(BUTTONS, struct.pack('<180i', *buttons))
        mu.mem_write(STICKS, struct.pack('<90i', *sticks))
        mu.mem_write(SCENE, struct.pack('<i', cx[0]))
        mu.mem_write(SCENE + 0x4c34ac, bytes([cx[1]]))
        sp = STACK - 0x100
        mu.mem_write(sp, struct.pack('<Q', DONE) + bytes(0x40))
        mu.reg_write(UC_X86_REG_RSP, sp)
        mu.reg_write(UC_X86_REG_RCX, SIDE)
        mu.reg_write(UC_X86_REG_RAX, 0x1234567812345678)
        mu.emu_start(ROUTINES[routine][1], DONE, count=100000)
        if mu.reg_read(UC_X86_REG_RIP) != DONE:
            raise RuntimeError('emulation did not return')
        svo = list(struct.unpack('<6H', bytes(mu.mem_read(PSTATIC + 0x1178, 12))))
        svo += list(struct.unpack('<34i', bytes(mu.mem_read(PSTATIC + 0x1184, 136))))
        svo += list(struct.unpack('<3i', bytes(mu.mem_read(PSTATIC + 0x120c, 12))))
        svo += [self.rd(PSTATIC + 0x1220, 'i'), self.rd(PSTATIC, 'H')]
        ret = mu.reg_read(UC_X86_REG_RAX) & 0xff if routine == 1 else 0
        return ret, self.get(SIDE), self.get(LEAD), svo, self.log


def inp(r):
    return r.choice([0, 0, 0, 1, 1, 2, -1, r.randint(-2**31, 2**31 - 1)])


def rnd_player(r, near, player_class):
    v = []
    for n, f, off in PL:
        if n in ('x', 'y'):
            x = s32(near + r.choice([0, 1, -1, r.randint(-0x400000, 0x400000), r.randint(-0x3000000, 0x3000000),
                                     r.choice([0x80000, 0x80001, -0x80000, -0x80001, 0x300000, -0x300000, 0x2fffff,
                                               -0x2fffff, 0x200000, 0x200001, 0x500000, 0x2f0000, 0x300000])]))
        elif n in ('vx', 'vy'):
            x = r.choice([0, 0, 1, -1, r.randint(-0x80000, 0x80000)])
        elif n == 'angle':
            x = r.choice([0, 0, 0x40, 0x80, 0xc0, 0x10, 0x0f, 0xf0, 0xef, 0x30, r.randint(0, 0xff), r.randint(-2**31, 2**31 - 1)])
        elif n == 'ground_vel':
            x = r.choice([0, 0, 1, -1, 0x1ffff, 0x20000, -0x1ffff, -0x20000, 0x3fff, 0x4000, -0x3fff, -0x4000, 0x7fff,
                          0x8000, -0x7fff, -0x8000, -2**31, r.randint(-0x100000, 0x100000)])
        elif n == 'class_id':
            x = player_class if r.random() < 0.8 else r.randint(0, 0xffff)
        elif n in ('on_ground', 'field_1e0'):
            x = r.choice([0, 0, 1, 1, 2])
        elif n == 'direction':
            x = r.randint(0, 255)
        elif n == 'collision_mode':
            x = r.choice([0, 0, 0, 1, 2, 3, 0xfd, 0x80])
        elif n == 'field_78':
            x = r.randint(0, 2**64 - 1)
        elif f == 'S':
            x = r.randrange(len(STATES))
        elif n == 'animation':
            x = r.choice([0x15, 0x15, 0x14, 0x14, 0, r.randint(0, 0xffff)])
        elif n in ('field_1ac', 'field_1b0'):
            x = r.choice([0, 0, 1, 2, -1, -15, 15, -2**31, r.randint(-30, 30)])
        elif n == 'input.timer':
            x = r.randint(-5, 5)
        elif n == 'input.priority':
            x = r.choice([0, 0, 0, 1, 0xff])
        elif n == 'controller':
            x = r.choice([0, 1, 2, 2, 3, 4, 5, 255])
        elif n == 'control_lock':
            x = r.choice([0, 0, 1, 30, -1])
        elif n in ('up', 'down', 'left', 'right', 'jump_press', 'jump_hold', 'apply_jump_cap'):
            x = inp(r)
        elif n == 'field_2fc':
            x = r.choice([0, 0, 0, 1])
        else:
            raise AssertionError(n)
        v.append(x)
    return v


def scenario(r):
    near = r.choice([0, r.randint(-0x7000, 0x7000) << 16])
    player_class = r.randint(0, 0xffff)
    pv, lv = rnd_player(r, near, player_class), rnd_player(r, near, player_class)
    if r.random() < 0.3:
        pv[8] = lv[8]
    sv = [r.randint(0, 0xffff) for _ in range(6)] + [r.randrange(16), r.randrange(16)]
    sv += [s32(near + r.randint(-0x600000, 0x600000)) for _ in range(32)]
    tx = s32(near + r.choice([0, r.randint(-0x600000, 0x600000), r.choice([0x300000, -0x300000, 0x2fffff, -0x2fffff,
                                                                               0x500000, -0x500000, 0x100000])]))
    if r.random() < 0.3:
        tx = s32(pv[0] + r.choice([0, 0x200000, -0x200000, 0x300000, -0x300000, 0x500000, -0x500000, 0x100000, 1]))
    ty = s32(pv[1] - r.choice([0, 0x200000, 0x200001, 0x400000, -0x10000, r.randint(-0x600000, 0x600000)]))
    sv += [tx, ty, r.choice([0, 1, 15, 16, 29, 30, 31, 0x3f, 0x40, 0x41, r.randint(-5, 80)]), r.choice([0, 0, 0, 1]),
           player_class]
    if r.random() < 0.4:   # the whole position ring on the 48 px and 32 px thresholds
        off = r.choice([0, 0x300000, -0x300000, 0x2fffff, -0x2fffff, 0x500000, -0x500000, 0x200000, -0x200000, 0x100000])
        dy = r.choice([0x200000, 0x200001, 0x1fffff, 0, 0x400000])
        for i in range(16):
            sv[8 + 2 * i], sv[9 + 2 * i] = s32(pv[0] + off), s32(pv[1] - dy)
    if r.random() < 0.3:   # 8 px from the leader
        lv[0] = s32(pv[0] + r.choice([0x80000, -0x80000, 0x80001, -0x80001, 0x7ffff, -0x7ffff]))
    if r.random() < 0.15:   # waiting in the catch-up state with controls that are not 0 or 1
        pv[16] = STATES.index(0x1e4110)
        pv[23], pv[24] = r.choice([2, -1, 3, 1]), r.choice([2, -1, 3, 1])
        pv[4] = r.choice([0, 0x40, 0x80, 0xc0, 0x20, 0x100])
    cx = [r.choice([0, 0, 1, 2]), r.choice([0, 0, 1, 2, 2, 3])]
    quiet = r.random() < 0.6
    buttons = [0 if quiet or r.random() < 0.8 else inp(r) for _ in range(180)]
    sticks = [0 if quiet or r.random() < 0.8 else inp(r) for _ in range(90)]
    sintab = [r.randint(-256, 256) for _ in range(256)]
    junk = bytes(r.randint(0, 255) for _ in range(0x800))
    return pv, lv, sv, cx, buttons, sticks, sintab, junk


def main(exe, iterations):
    r = random.Random(0x53494b31)
    emu = SidekickEmu(exe)
    rc = 0
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        for routine, (name, _) in enumerate(ROUTINES):
            bad = 0
            for _ in range(iterations):
                pv, lv, sv, cx, buttons, sticks, sintab, junk = scenario(r)
                want = emu.run(routine, pv, lv, sv, cx, buttons, sticks, sintab, junk)
                pc = (ctypes.c_longlong * N_PL)(*pv)
                lc = (ctypes.c_longlong * N_PL)(*lv)
                sc = (ctypes.c_int * N_ST)(*sv)
                cc = (ctypes.c_int * len(cx))(*cx)
                bc = (ctypes.c_int * 180)(*buttons)
                kc = (ctypes.c_int * 90)(*sticks)
                tc = (ctypes.c_int * 256)(*sintab)
                log = Log()
                ret = dll.run(routine, pc, lc, sc, cc, bc, kc, tc, ctypes.byref(log))
                def norm(c):
                    out = list(c)
                    for i, (n, f, off) in enumerate(PL):
                        if f == 'Q':
                            out[i] &= 2**64 - 1
                    return out
                got = (ret, norm(pc), norm(lc), list(sc), [tuple(log.e[i]) for i in range(min(log.n, 16))])
                want = (want[0], want[1], want[2], want[3], want[4][:16])
                if got != want:
                    bad += 1
                    if bad <= 3:
                        for what, a, b in zip(['ret', 'sidekick', 'leader', 'static', 'calls'], want, got):
                            if a != b:
                                print(f'MISMATCH {name} {what} pv={pv} lv={lv} sv[40:]={sv[40:]} cx={cx}:\n  want {a}\n  got  {b}')
            print(f'routine {name}: {iterations - bad}/{iterations} identical')
            rc |= 1 if bad else 0
    return rc


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 100000))
