#!/usr/bin/env python3
"""Differential test of player_input.hpp against the original player input routines.

Runs the input routines of your local SonicOrigins.exe (disable 0x1e4250, restore 0x1e46c0, player 1
0x1e42a0, player 2 0x1e43f0, the parked state 0x1e4590 and the predicate 0x1df450, with the original
state-slot setter 0x1400ad920) in the Unicorn emulator, with stubs for the engine calls (controller
connected +0x588, controller assignment +0x580, PlaySfx +0x4d0, SetSpriteAnimation +0x388, +0xb0).
Random players (controller ids including invalid ones, states, input and saved slots with their
priorities), controller and stick tables, scene and settings values and statics are compared field by
field with the core, with the order and arguments of all engine calls.

    python3 diff_player_input.py /path/to/SonicOrigins.exe [iterations]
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
                               UC_X86_REG_RIP, UC_X86_REG_RSP)

ROOT = Path(__file__).resolve().parent
CODE_VA, CODE_FILE, BASE = 0x140001000, 0x600, 0x140000000
CODE = ((0x1400ad000, 0x1400ae000), (0x1401df000, 0x1401e5000))
ROUTINES = [('can_act', 0x1401df450), ('disable_inputs', 0x1401e4250), ('restore_inputs', 0x1401e46c0),
            ('input_parked', 0x1401e4590), ('input_p1', 0x1401e42a0), ('input_p2', 0x1401e43f0)]
OBJ, API, STUBS, BUTTONS, STICKS, SETTINGS, SCENE, PSTATIC, DEBUG, ZONE, S688 = (
    0x300000000, 0x310000000, 0x320000000, 0x330000000, 0x331000000, 0x332000000, 0x333000000, 0x334000000,
    0x335000000, 0x336000000, 0x337000000)
STACK, DONE = 0x7ff00000, 0x360000000
STATES = [0, 0x1e4590, 0x1e3a90, 0x1e3f30, 0x1e4030, 0x1e4110, 0x1ec280, 0x1e7bf0, 0x1e7ac0, 0x1e7f80,
          0x1ea790, 0x1e89e0, 0x1eb890, 0x1e5000, 0x1e4591]
# (name, struct format, offset); 'S' marks a state index
PL = [('vx', 'i', 0x18), ('vy', 'i', 0x1c), ('ground_vel', 'i', 0x34), ('class_id', 'H', 0x3e), ('field_54', 'B', 0x54),
      ('draw_group', 'B', 0x57), ('field_5d', 'B', 0x5d), ('state', 'S', 0xf0), ('ani_frames', 'H', 0x190),
      ('player_id', 'H', 0x196), ('field_1ac', 'i', 0x1ac), ('input.callback', 'S', 0x290), ('input.timer', 'i', 0x298),
      ('input.priority', 'B', 0x29f), ('controller', 'B', 0x2a0), ('up', 'i', 0x2a8), ('down', 'i', 0x2ac),
      ('left', 'i', 0x2b0), ('right', 'i', 0x2b4), ('jump_press', 'i', 0x2b8), ('jump_hold', 'i', 0x2bc),
      ('field_2fc', 'B', 0x2fc), ('saved_input.callback', 'S', 0x378), ('saved_input.timer', 'i', 0x380),
      ('saved_input.priority', 'B', 0x387)]
N_PL = len(PL)
CTX = ['game_mode', 'debug_setting', 'flag_688_20', 'player_class', 'sfx_127e', 'idle', 'flag_12cc', 'debug_class',
       'debug_flag', 'debug_draw_group', 'arg', 'connected']

WRAPPER = r'''
#include "player_input.hpp"
using namespace s3k_player_input;
struct Log { int n; long long e[16][5]; };
static void add(Log* l, long long a, long long b, long long c, long long d, long long e) {
    if (l->n < 16) { long long* x = l->e[l->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; x[4]=e; }
    ++l->n;
}
static const unsigned long long STATE_LIST[%(ns)d] = {%(states)s};
static std::uint64_t st(int i) { return STATE_LIST[i]; }
static int sti(std::uint64_t s) { for (int i = 0; i < %(ns)d; ++i) if (STATE_LIST[i] == s) return i; return -1; }
struct Eng {
    Log* log; int connected;
    bool controller_connected(std::uint8_t id) { add(log, 1, id, 0, 0, 0); return connected != 0; }
    void assign_controller(std::uint8_t id, std::int32_t d) { add(log, 2, id, d, 0, 0); }
    void play_sfx(std::uint16_t s) { add(log, 3, s, 0, 0xff, 0); }
    void set_animation(InputPlayer&, std::uint16_t f, std::uint16_t a) { add(log, 4, f, a, 1, 0); }
    void api_b0(bool b) { add(log, 5, b, 0, 0, 0); }
};
extern "C" int run(int routine, int* v, int* cx, const int* buttons, const int* sticks, Log* log) {
    InputPlayer p;
    p.vx = v[0]; p.vy = v[1]; p.ground_vel = v[2]; p.class_id = (std::uint16_t)v[3]; p.field_54 = (std::uint8_t)v[4];
    p.draw_group = (std::uint8_t)v[5]; p.field_5d = (std::uint8_t)v[6]; p.state = st(v[7]); p.ani_frames = (std::uint16_t)v[8];
    p.player_id = (std::uint16_t)v[9]; p.field_1ac = v[10];
    p.input.callback = st(v[11]); p.input.timer = v[12]; p.input.priority = (std::uint8_t)v[13];
    p.controller = (std::uint8_t)v[14]; p.up = v[15]; p.down = v[16]; p.left = v[17]; p.right = v[18];
    p.jump_press = v[19]; p.jump_hold = v[20]; p.field_2fc = (std::uint8_t)v[21];
    p.saved_input.callback = st(v[22]); p.saved_input.timer = v[23]; p.saved_input.priority = (std::uint8_t)v[24];
    std::uint8_t debug_flag = (std::uint8_t)cx[8];
    InputContext c;
    c.buttons = reinterpret_cast<const std::int32_t (*)[36]>(buttons);
    c.sticks = reinterpret_cast<const std::int32_t (*)[18]>(sticks);
    c.game_mode = cx[0]; c.debug_setting = cx[1]; c.flag_688_20 = cx[2]; c.player_class = (std::uint16_t)cx[3];
    c.sfx_127e = (std::uint16_t)cx[4]; c.idle_timer = &cx[5]; c.flag_12cc = &cx[6]; c.debug_class = (std::uint16_t)cx[7];
    c.debug_flag = &debug_flag; c.debug_draw_group = (std::uint8_t)cx[9];
    Eng e{log, cx[11]};
    int r = 0;
    switch (routine) {
    case 0: r = can_act(p, c); break;
    case 1: disable_inputs(p, cx[10] != 0); break;
    case 2: restore_inputs(p); break;
    case 3: input_parked(p, c, e); break;
    case 4: input_p1(p, c, e); break;
    case 5: input_p2(p, c, e); break;
    }
    cx[8] = debug_flag;
    v[0] = p.vx; v[1] = p.vy; v[2] = p.ground_vel; v[3] = p.class_id; v[4] = p.field_54; v[5] = p.draw_group; v[6] = p.field_5d;
    v[7] = sti(p.state); v[8] = p.ani_frames; v[9] = p.player_id; v[10] = p.field_1ac;
    v[11] = sti(p.input.callback); v[12] = p.input.timer; v[13] = p.input.priority; v[14] = p.controller;
    v[15] = p.up; v[16] = p.down; v[17] = p.left; v[18] = p.right; v[19] = p.jump_press; v[20] = p.jump_hold;
    v[21] = p.field_2fc; v[22] = sti(p.saved_input.callback); v[23] = p.saved_input.timer; v[24] = p.saved_input.priority;
    return r;
}
''' % dict(ns=len(STATES), states=', '.join(hex(s) for s in STATES))


class Log(ctypes.Structure):
    _fields_ = [('n', ctypes.c_int), ('e', (ctypes.c_longlong * 5) * 16)]


def s32(x):
    x &= 0xffffffff
    return x - (1 << 32) if x & 0x80000000 else x


def build_lib(tmp):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(WRAPPER)
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-fwrapv', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC',
                    f'-I{ROOT}', str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    ip = ctypes.POINTER(ctypes.c_int)
    dll.run.argtypes = [ctypes.c_int, ip, ip, ip, ip, ctypes.POINTER(Log)]
    dll.run.restype = ctypes.c_int
    return dll


class InputEmu:
    NAMES = ['connected', 'assign', 'sfx', 'anim', 'b0']
    OFFS = [0x588, 0x580, 0x4d0, 0x388, 0xb0]

    def __init__(self, exe):
        data = bytearray(Path(exe).read_bytes())
        mu = self.mu = Uc(UC_ARCH_X86, UC_MODE_64)
        for lo, hi in CODE:
            mu.mem_map(lo, hi - lo, UC_PROT_ALL)
            mu.mem_write(lo, bytes(data[CODE_FILE + lo - CODE_VA:CODE_FILE + hi - CODE_VA]))
        for va in (0x142e70000, 0x142e8c000, 0x143db5000, 0x144000000):
            mu.mem_map(va, 0x1000, UC_PROT_ALL)
        for va, size in ((OBJ, 0x1000), (API, 0x1000), (STUBS, 0x1000), (BUTTONS, 0x1000), (STICKS, 0x1000),
                         (SETTINGS, 0x1000), (SCENE, 0x1000), (PSTATIC, 0x2000), (DEBUG, 0x3000), (ZONE, 0x1000),
                         (S688, 0x1000), (DONE, 0x1000), (STACK - 0x10000, 0x20000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        for va, ptr in ((0x142e70150, API), (0x142e70188, SETTINGS), (0x142e70198, BUTTONS), (0x142e701a0, STICKS),
                        (0x144000210, SCENE), (0x143db5958, PSTATIC), (0x143db54c8, DEBUG), (0x143db5ce0, ZONE),
                        (0x143db5688, S688)):
            mu.mem_write(va, struct.pack('<Q', ptr))
        self.stub = {}
        for k, (name, off) in enumerate(zip(self.NAMES, self.OFFS)):
            self.stub[STUBS + 0x10 * k] = name
            mu.mem_write(API + off, struct.pack('<Q', STUBS + 0x10 * k))
        mu.mem_write(STUBS, b'\xc3' * 0x100)
        mu.mem_write(DONE, b'\xc3')
        mu.hook_add(UC_HOOK_CODE, self.on_stub, begin=STUBS, end=STUBS + 0x100)

    def on_stub(self, mu, address, size, _):
        name = self.stub.get(address)
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        if name == 'connected':
            self.log.append((1, rcx, 0, 0, 0))
            mu.reg_write(UC_X86_REG_RAX, 0x5a5a5a5a00000000 | (self.connected & 0xffffffff))
        elif name == 'assign':
            self.log.append((2, rcx, s32(rdx), 0, 0))
        elif name == 'sfx':
            self.log.append((3, rcx & 0xffff, rdx & 0xffffffff, mu.reg_read(UC_X86_REG_R8) & 0xff, 0))
        elif name == 'anim':
            assert mu.reg_read(UC_X86_REG_R8) == OBJ + 0x138
            frame = struct.unpack('<i', bytes(mu.mem_read(mu.reg_read(UC_X86_REG_RSP) + 0x28, 4)))[0]
            self.log.append((4, rcx & 0xffff, rdx & 0xffffffff, mu.reg_read(UC_X86_REG_R9) & 0xff, frame))
        elif name == 'b0':
            self.log.append((5, rcx & 0xff, 0, 0, 0))

    def run(self, routine, v, cx, buttons, sticks, junk):
        mu = self.mu
        self.log, self.connected = [], cx[11]
        mu.mem_write(OBJ, junk)
        for (n, f, off), x in zip(PL, v):
            if f == 'S':
                mu.mem_write(OBJ + off, struct.pack('<Q', BASE + STATES[x] if STATES[x] else 0))
            else:
                mu.mem_write(OBJ + off, struct.pack('<' + f, x))
        mu.mem_write(BUTTONS, struct.pack('<180i', *buttons))
        mu.mem_write(STICKS, struct.pack('<90i', *sticks))
        mu.mem_write(SCENE, struct.pack('<i', cx[0]))
        mu.mem_write(SETTINGS + 0x34, struct.pack('<i', cx[1]))
        mu.mem_write(S688 + 0x20, struct.pack('<i', cx[2]))
        mu.mem_write(PSTATIC, struct.pack('<H', cx[3]))
        mu.mem_write(PSTATIC + 0x127e, struct.pack('<H', cx[4]))
        mu.mem_write(PSTATIC + 0x121c, struct.pack('<i', cx[5]))
        mu.mem_write(PSTATIC + 0x12cc, struct.pack('<i', cx[6]))
        mu.mem_write(DEBUG, struct.pack('<H', cx[7]))
        mu.mem_write(DEBUG + 0x2230, bytes([cx[8]]))
        mu.mem_write(ZONE + 0x261, bytes([cx[9]]))
        sp = STACK - 0x100
        mu.mem_write(sp, struct.pack('<Q', DONE) + bytes(0x40))
        mu.reg_write(UC_X86_REG_RSP, sp)
        mu.reg_write(UC_X86_REG_RCX, OBJ)
        mu.reg_write(UC_X86_REG_RDX, 0x5a5a5a5a00000000 | cx[10])
        mu.reg_write(UC_X86_REG_RAX, 0x1234567812345678)
        mu.emu_start(ROUTINES[routine][1], DONE, count=100000)
        if mu.reg_read(UC_X86_REG_RIP) != DONE:
            raise RuntimeError('emulation did not return')
        out = []
        for n, f, off in PL:
            if f == 'S':
                x = struct.unpack('<Q', bytes(mu.mem_read(OBJ + off, 8)))[0]
                x = STATES.index(x - BASE if x else 0)
            else:
                x = struct.unpack('<' + f, bytes(mu.mem_read(OBJ + off, struct.calcsize(f))))[0]
            out.append(x)
        cout = list(cx)
        cout[5] = struct.unpack('<i', bytes(mu.mem_read(PSTATIC + 0x121c, 4)))[0]
        cout[6] = struct.unpack('<i', bytes(mu.mem_read(PSTATIC + 0x12cc, 4)))[0]
        cout[8] = mu.mem_read(DEBUG + 0x2230, 1)[0]
        ret = mu.reg_read(UC_X86_REG_RAX) & 0xff if routine == 0 else 0
        return ret, out, cout, self.log


def rnd_val(r):
    return r.choice([0, 0, 0, 0, 1, 1, 1, 2, -1, r.randint(-2**31, 2**31 - 1)])


def scenario(r):
    v = []
    for n, f, off in PL:
        if f == 'S':
            x = r.randrange(len(STATES))
        elif n == 'controller':
            x = r.choice([0, 1, 1, 1, 2, 3, 4, 5, 255])
        elif n.endswith('priority'):
            x = r.choice([0, 0, 0, 1, 2, 0xff])
        elif n == 'field_2fc':
            x = r.choice([0, 0, 0, 1])
        elif n == 'player_id':
            x = r.choice([0, 0, 1, 2])
        elif f == 'B':
            x = r.randint(0, 255)
        elif f == 'H':
            x = r.randint(0, 0xffff)
        else:
            x = r.randint(-2**31, 2**31 - 1)
        v.append(x)
    player_class = r.randint(0, 0xffff)
    if r.random() < 0.7:
        v[3] = player_class
    quiet = r.random() < 0.3   # no input at all
    buttons = [0 if quiet else rnd_val(r) for _ in range(180)]
    sticks = [0 if quiet or r.random() < 0.6 else rnd_val(r) for _ in range(90)]
    if r.random() < 0.3:   # left and right exactly 1
        c = v[14] if v[14] <= 4 else 0
        buttons[c * 36 + 6], buttons[c * 36 + 9] = r.choice([(1, 1), (1, 0), (0, 1)])
        sticks[c * 18 + 6], sticks[c * 18 + 9] = r.choice([(0, 0), (1, 0), (0, 1), (1, 1)])
    idle = r.choice([0, 1, 598, 599, 600, 601, r.randint(-5, 700)])
    cx = [r.choice([0, 1, 1, 2, 3]), r.choice([0, 1, 1, 2]), r.choice([0, 0, 1]), player_class, r.randint(0, 0xffff), idle,
          r.randint(-2, 2), r.randint(0, 0xffff), r.randint(0, 255), r.randint(0, 255), r.choice([0, 1, 2]),
          r.choice([0, 1, 1, 1, 2])]
    junk = bytes(r.randint(0, 255) for _ in range(0x400))
    return v, cx, buttons, sticks, junk


def main(exe, iterations):
    r = random.Random(0x494e5031)
    emu = InputEmu(exe)
    rc = 0
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        for routine, (name, _) in enumerate(ROUTINES):
            bad = 0
            for _ in range(iterations):
                v, cx, buttons, sticks, junk = scenario(r)
                want = emu.run(routine, v, cx, buttons, sticks, junk)
                vc = (ctypes.c_int * N_PL)(*[s32(x) for x in v])
                cc = (ctypes.c_int * len(cx))(*cx)
                bc = (ctypes.c_int * 180)(*[s32(x) for x in buttons])
                sc = (ctypes.c_int * 90)(*[s32(x) for x in sticks])
                log = Log()
                ret = dll.run(routine, vc, cc, bc, sc, ctypes.byref(log))
                out = list(vc)
                for i, (n, f, off) in enumerate(PL):
                    if f == 'B':
                        out[i] &= 0xff
                    elif f == 'H':
                        out[i] &= 0xffff
                cout = list(cc)
                got = (ret, out, cout, [tuple(log.e[i]) for i in range(min(log.n, 16))])
                want = (want[0], want[1], want[2], want[3][:16])
                if got != want:
                    bad += 1
                    if bad <= 3:
                        for what, a, b in zip(['ret', 'player', 'context', 'calls'], want, got):
                            if a != b:
                                print(f'MISMATCH {name} {what} v={v} cx={cx}:\n  want {a}\n  got  {b}')
            print(f'routine {name}: {iterations - bad}/{iterations} identical')
            rc |= 1 if bad else 0
    return rc


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 100000))
