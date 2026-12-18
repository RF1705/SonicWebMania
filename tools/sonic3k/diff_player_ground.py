#!/usr/bin/env python3
"""Differential test of player_ground_logic.hpp against the original routines.

Runs the routines at RVA 0x1dec10 (ground movement), 0x1e5010 (leave ground) and
0x1e5530 (rotation smoothing) of your local SonicOrigins.exe in the Unicorn CPU
emulator on random player states and compares every field with the portable C++
core. Needs `pip install unicorn`. The executable is only read, never copied.

    python3 diff_player_ground.py /path/to/SonicOrigins.exe [iterations]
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

from unicorn import (UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE, UC_PROT_ALL, Uc,
                     UcError)
from unicorn.x86_const import UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RSP

ROOT = Path(__file__).resolve().parent
BASE = 0x140000000
CODE_VA, CODE_FILE = 0x140001000, 0x600   # .didata: VA 0x140001000 <-> file offset 0x600
GROUND_MOVE, LEAVE_GROUND, SMOOTH = 0x1401dec10, 0x1401e5010, 0x1401e5530
CODE_LO, CODE_HI = 0x1401de000, 0x1401e6000

# GroundPlayer offsets in the 960-byte entity
F = dict(vx=(0x18, 'i'), vy=(0x1c, 'i'), angle=(0x28, 'i'), rotation=(0x30, 'i'),
         ground_speed=(0x34, 'i'), on_ground=(0x50, 'i'), flags=(0x56, 'B'),
         collision_mode=(0x5a, 'B'), draw_mode=(0x151, 'B'), turn_timer=(0x1d4, 'i'),
         swap_inputs=(0x1e4, 'i'), top_speed=(0x220, 'i'), acceleration=(0x224, 'i'),
         friction=(0x228, 'i'), deceleration=(0x234, 'i'), control_lock=(0x2a4, 'i'),
         input_left=(0x2b0, 'i'), input_right=(0x2b4, 'i'))
NAMES = list(F)

SIN = [int(math.sin(i * math.pi / 128) * 256) for i in range(256)]
COS = [int(math.cos(i * math.pi / 128) * 256) for i in range(256)]

WRAPPER = r'''
#include "player_ground_logic.hpp"
using namespace s3k_player;
static int S[256], C[256];
static int sn(int a){return S[a&255];}
static int cs(int a){return C[a&255];}
extern "C" {
void set_tables(const int* s, const int* c){for(int i=0;i<256;++i){S[i]=s[i];C[i]=c[i];}}
void run(int which, GroundPlayer* p, int floor_mode, int skid_block){
    GroundContext ctx; ctx.floor_mode=(unsigned char)floor_mode; ctx.zone_skid_block=skid_block;
    Trig t; t.sin256=sn; t.cos256=cs;
    if(which==0) ground_movement(*p,ctx,t);
    else if(which==1) leave_ground(*p,ctx,t);
    else smooth_rotation(*p,ctx);
}}
'''


class Struct(ctypes.Structure):
    _fields_ = [(n, ctypes.c_int32 if F[n][1] == 'i' else ctypes.c_uint8) for n in NAMES]


def build_lib(tmp):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(WRAPPER)
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-fwrapv', '-Wall', '-Wextra', '-Werror', '-shared',
                    '-fPIC', f'-I{ROOT}', str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    arr = ctypes.c_int * 256
    dll.set_tables(arr(*SIN), arr(*COS))
    dll.run.argtypes = [ctypes.c_int, ctypes.POINTER(Struct), ctypes.c_int, ctypes.c_int]
    return dll


class Emu:
    PLAYER, API, STUBS, SCENE, ZONE, RET, STACK = (0x300000000, 0x310000000, 0x320000000,
                                                   0x330000000, 0x340000000, 0x350000000,
                                                   0x7ff00000)

    def __init__(self, exe):
        data = Path(exe).read_bytes()
        mu = Uc(UC_ARCH_X86, UC_MODE_64)
        lo, hi = CODE_LO, CODE_HI
        mu.mem_map(lo, hi - lo, UC_PROT_ALL)
        mu.mem_write(lo, data[CODE_FILE + lo - CODE_VA:CODE_FILE + hi - CODE_VA])
        # globals used by the routines; 0x142e8c000 holds the debug state-name pointer they store
        for va in (0x142e70000, 0x142e8c000, 0x143db5000, 0x144000000):
            mu.mem_map(va, 0x1000, UC_PROT_ALL)
        for va, size in ((self.PLAYER, 0x1000), (self.API, 0x1000), (self.STUBS, 0x1000),
                         (self.SCENE + 0x4c3000, 0x1000), (self.ZONE, 0x1000), (self.RET, 0x1000),
                         (self.STACK - 0x10000, 0x20000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        mu.mem_write(0x142e70150, struct.pack('<Q', self.API))          # engine API table pointer
        mu.mem_write(self.API + 0x158, struct.pack('<Q', self.STUBS))      # Sin256
        mu.mem_write(self.API + 0x160, struct.pack('<Q', self.STUBS + 16))  # Cos256
        mu.mem_write(self.STUBS, b'\xc3' + b'\x90' * 15 + b'\xc3')
        mu.mem_write(0x143db5ce0, struct.pack('<Q', self.ZONE))            # Zone static
        mu.mem_write(0x144000210, struct.pack('<Q', self.SCENE))           # scene block
        mu.mem_write(self.RET, b'\x90')
        mu.hook_add(UC_HOOK_CODE, self.stub, begin=self.STUBS, end=self.STUBS + 32)
        self.mu = mu

    def stub(self, mu, address, size, _):
        a = mu.reg_read(UC_X86_REG_RCX) & 0xff
        table = SIN if address == self.STUBS else COS
        mu.reg_write(UC_X86_REG_RAX, table[a] & 0xffffffff)

    def run(self, entry, values, floor_mode, skid_block, fields=None, pre=None, post=None):
        mu = self.mu
        fields = fields or F
        raw = bytearray(0x400)
        for n, v in values.items():
            off, fmt = fields[n]
            struct.pack_into('<' + fmt, raw, off, v if fmt in 'iI' else v & ((1 << 8 * struct.calcsize(fmt)) - 1))
        mu.mem_write(self.PLAYER, bytes(raw))
        mu.mem_write(self.SCENE + 0x4c34ac, bytes([floor_mode]))
        mu.mem_write(self.ZONE + 0x220, struct.pack('<i', skid_block))
        sp = self.STACK - 0x100
        mu.mem_write(sp, struct.pack('<Q', self.RET))
        mu.reg_write(UC_X86_REG_RSP, sp)
        mu.reg_write(UC_X86_REG_RCX, self.PLAYER)
        if pre:
            pre(mu)
        mu.emu_start(entry, self.RET, count=5000)
        out = bytes(mu.mem_read(self.PLAYER, 0x400))
        if post:
            post(mu)
        return {n: struct.unpack_from('<' + fields[n][1], out, fields[n][0])[0] for n in fields}


def rnd_state(r, kind, gm=0):
    gs_choices = [0, r.randint(-0x80000, 0x80000), r.randint(-0x20000, 0x20000),
                  r.randint(-0xc0000, 0xc0000), r.choice([0x2000, -0x2000, 0x2001, -0x2001, 0x40000,
                  -0x40000, 0x40001, -0x40001, 0x60000, 0x60001, 0xffff, -0xffff, 0x10000, -0x10000])]
    edge = r.choice([0x2000, 0x10000, 0x20000, 0x28000, 0x40000, 0x60000]) * r.choice([1, -1]) + r.randint(-2, 2)
    gs_choices.append(edge)
    v = dict(vx=r.randint(-1 << 20, 1 << 20), vy=r.randint(-1 << 20, 1 << 20),
             angle=r.randint(0, 255), rotation=r.randint(0, 511), ground_speed=r.choice(gs_choices),
             on_ground=1, flags=r.randint(0, 255), collision_mode=r.randint(0, 3),
             draw_mode=r.choice([0, 0, 0, 5]), turn_timer=r.choice([0, 0, 1, 5, 0x18]),
             swap_inputs=r.choice([0, 0, 0, 1]), top_speed=r.choice([0x60000, 0x100000, r.randint(0x20000, 0x180000)]),
             acceleration=r.choice([0xc00, 0x1800, r.randint(0, 0x4000)]), friction=r.choice([0xc00, r.randint(0, 0x4000)]),
             deceleration=r.choice([0x8000, r.randint(0, 0x10000)]), control_lock=r.choice([0, 0, 0, 1, 7, 30]),
             input_left=r.choice([0, 1]), input_right=r.choice([0, 1]))
    if r.random() < 0.5:   # back-solve so an intermediate value lands on a threshold
        eff = ((gm << 6) + v['angle']) & 0xff
        slope = (SIN[eff] << 13) >> 8
        edge = r.choice([0x2000, 0x10000, 0x20000, 0x28000, 0x40000, 0x1ffff, 0x27fff, 0xffff]) * r.choice([1, -1])
        for part in r.sample([v['acceleration'], v['friction'], v['deceleration'], slope], r.randint(0, 3)):
            edge += part * r.choice([1, -1])
        v['ground_speed'] = edge + r.randint(-2, 2)
    if kind == 'move' and r.random() < 0.5:   # directed scenario: slope zone, inputs, thresholds
        zone = r.choice([(0xc1, 0xe3), (0x1d, 0x3f), (0x40, 0xc0), (0x00, 0xff)])
        v['angle'] = (r.randint(*zone) - (gm << 6)) & 0xff
        v['input_left'], v['input_right'] = r.choice([(1, 0), (0, 1), (0, 0), (1, 1)])
        v['swap_inputs'] = r.choice([0, 0, 0, 1])
        v['control_lock'] = 0
        v['top_speed'] = r.choice([0x100000, 0x60000, 0x30000])
        eff = ((gm << 6) + v['angle']) & 0xff
        slope = (SIN[eff] << 13) >> 8
        target = r.choice([0x2000, 0xffff, 0x10000, 0x1ffff, 0x20000, 0x27fff, 0x28000, 0x3ffff]) * r.choice([1, -1])
        for part in (v['acceleration'], v['friction'], v['deceleration'], slope):
            if r.random() < 0.5:
                target += part * r.choice([1, -1])
        v['ground_speed'] = target + r.randint(-2, 2)
    if r.random() < 0.2:   # exactly at, or one off, the top speed and the braking value
        v['ground_speed'] = r.choice([v['top_speed'], -v['top_speed'], v['deceleration'], -v['deceleration']]) + r.randint(-2, 2)
    if kind == 'rot':
        v['angle'] = r.choice([r.randint(0, 255), r.randint(0, 255), r.randint(-40, 600)])
    if kind == 'move' and r.random() < 0.15:
        v['input_left'] = r.choice([0, 1, 2])
        v['input_right'] = r.choice([0, 1, 2])
    return v


def main(exe, iterations):
    r = random.Random(0x53334b)
    emu = Emu(exe)
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        total = 0
        for which, entry, kind in ((0, GROUND_MOVE, 'move'), (1, LEAVE_GROUND, 'leave'), (2, SMOOTH, 'rot')):
            bad = 0
            for _ in range(iterations):
                gm, sb = r.choice([0, 0, 0, 1, 2, 3]), r.choice([0, 0, 1])
                v = rnd_state(r, kind, gm)
                try:
                    want = emu.run(entry, v, gm, sb)
                except UcError as e:
                    print('emulation error', e, v)
                    return 1
                s = Struct(**{n: v[n] for n in NAMES})
                dll.run(which, ctypes.byref(s), gm, sb)
                got = {n: getattr(s, n) for n in NAMES}
                if got != want:
                    bad += 1
                    if bad <= 3:
                        diff = {n: (v[n], want[n], got[n]) for n in NAMES if want[n] != got[n]}
                        print(f'MISMATCH routine {which} floor_mode={gm} skid_block={sb} (input, original, cxx): {diff}')
            print(f'routine {["ground_movement","leave_ground","smooth_rotation"][which]}: '
                  f'{iterations - bad}/{iterations} identical')
            total += bad
        return 1 if total else 0


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000))
