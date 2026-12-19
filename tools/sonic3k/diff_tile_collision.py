#!/usr/bin/env python3
"""Differential test of tile_collision.hpp against the engine's ObjectTileCollision and ObjectTileGrip.

The original routines (0x0e39a0, 0x0e3360) run in the Unicorn emulator on the random tile layers,
collision masks and tile info of diff_collision_sensors.py, with random layer masks, modes, planes,
offsets, set-position flags and tolerances; the core runs on the same data. The return value and
the entity position are compared.

    python3 diff_tile_collision.py /path/to/SonicOrigins.exe [iterations]
"""
import ctypes
import os
import random
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from unicorn import UC_ARCH_X86, UC_MODE_64, UC_PROT_ALL, Uc
from unicorn.x86_const import (UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX,
                               UC_X86_REG_RIP, UC_X86_REG_RSP)

import diff_collision_sensors as sensors

ROOT = Path(__file__).resolve().parent
CODE_VA, CODE_FILE = 0x140001000, 0x600
ROUTINES = {'object_tile_collision': 0x1400e39a0, 'object_tile_grip': 0x1400e3360}
LAYERS, LAYER_SIZE, MASKS, INFO = sensors.LAYERS, sensors.LAYER_SIZE, sensors.MASKS, sensors.INFO
TEST, ENTITY, LAYOUT, STACK, DONE = 0x3f0000000, 0x3f0000000, 0x3f0001000, 0x3f0040000, 0x3f003f000

WRAPPER = r'''
#include "tile_collision.hpp"
using namespace s3k_tile_collision;
extern "C" int step(int which, int* pos, const int* args, const int* lp, const unsigned short* layouts,
                    const long long* offs, const unsigned char* masks) {
    CollisionWorld w;
    for (int l = 0; l < 8; ++l) {
        s3k_collision::TileLayer& L = w.layers[l];
        L.width_shift = (unsigned char)lp[l * 5]; L.xsize = (unsigned short)lp[l * 5 + 1];
        L.ysize = (unsigned short)lp[l * 5 + 2]; L.x = lp[l * 5 + 3]; L.y = lp[l * 5 + 4];
        L.layout = layouts + offs[l];
    }
    w.masks = reinterpret_cast<const s3k_collision::CollisionMask*>(masks);
    bool r;
    if (which == 0)
        r = object_tile_collision(w, pos[0], pos[1], (unsigned short)args[0], (unsigned char)args[1],
                                  (unsigned char)args[2], args[3], args[4], args[5]);
    else
        r = object_tile_grip(w, pos[0], pos[1], (unsigned short)args[0], (unsigned char)args[1],
                             (unsigned char)args[2], args[3], args[4], args[5]);
    return r ? 1 : 0;
}
'''


def build_lib(tmp):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(WRAPPER)
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', f'-I{ROOT}',
                    str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    ip = ctypes.POINTER(ctypes.c_int)
    dll.step.argtypes = [ctypes.c_int, ip, ip, ip, ctypes.POINTER(ctypes.c_ushort), ctypes.POINTER(ctypes.c_longlong),
                         ctypes.c_char_p]
    dll.step.restype = ctypes.c_int
    return dll


class TileEmu:
    def __init__(self, exe):
        data = Path(exe).read_bytes()
        mu = self.mu = Uc(UC_ARCH_X86, UC_MODE_64)
        mu.mem_map(0x1400e3000, 0x2000, UC_PROT_ALL)
        mu.mem_write(0x1400e3000, data[CODE_FILE + 0x1400e3000 - CODE_VA:CODE_FILE + 0x1400e5000 - CODE_VA])
        mu.mem_map(0x1432d3000, 0x91000, UC_PROT_ALL)
        mu.mem_map(0x143d97000, 0x1c000, UC_PROT_ALL)
        mu.mem_map(TEST, 0x40000, UC_PROT_ALL)
        mu.mem_write(DONE, b'\xc3')

    def run(self, entry, pos, args):
        mu = self.mu
        mu.mem_write(ENTITY, bytes(0x10))
        mu.mem_write(ENTITY + 8, struct.pack('<ii', *pos))
        sp = STACK - 0x100
        mu.mem_write(sp, struct.pack('<Q', DONE) + bytes(0x20) + struct.pack('<qqq', args[3], args[4], args[5]))
        # stack arguments are 32-bit values in 64-bit slots: give the upper halves garbage
        mu.mem_write(sp + 0x2c, b'\x5a\x5a\x5a\x5a')
        mu.mem_write(sp + 0x34, b'\xa5\xa5\xa5\xa5')
        mu.mem_write(sp + 0x3c, b'\x77\x77\x77\x77')
        mu.reg_write(UC_X86_REG_RSP, sp)
        mu.reg_write(UC_X86_REG_RCX, ENTITY)
        mu.reg_write(UC_X86_REG_RDX, 0x5a5a0000 | args[0])
        mu.reg_write(UC_X86_REG_R8, 0x1234500 | args[1])
        mu.reg_write(UC_X86_REG_R9, 0x6789a00 | args[2])
        mu.emu_start(entry, DONE, count=200000)
        if mu.reg_read(UC_X86_REG_RIP) != DONE:
            raise RuntimeError('emulation did not return')
        x, y = struct.unpack('<ii', bytes(mu.mem_read(ENTITY + 8, 8)))
        return [x, y, mu.reg_read(UC_X86_REG_RAX) & 0xffffffff]


def main(exe, iterations):
    r = random.Random(0x54494c45)
    emu = TileEmu(exe)
    masks, info = bytearray(2 * 0x1000 * 64), bytearray(2 * 0x1000 * 8)
    names = list(ROUTINES)
    bad = {n: 0 for n in names}
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        for it in range(iterations):
            if it % 200 == 0:
                sensors.random_tables(r, masks, info)
                emu.mu.mem_write(MASKS, bytes(masks))
                emu.mu.mem_write(INFO, bytes(info))
                cmask = bytes(masks)
            layers, words, offs, sensor, g = sensors.scenario(r)
            mu = emu.mu
            mu.mem_write(LAYOUT, struct.pack(f'<{len(words)}H', *words))
            for l, (shift, xs, ys, x, y) in enumerate(layers):
                base = LAYERS + l * LAYER_SIZE
                mu.mem_write(base + 5, bytes([shift]))
                mu.mem_write(base + 8, struct.pack('<HHii', xs, ys, x, y))
                mu.mem_write(base + 0x3448, struct.pack('<Q', LAYOUT + 2 * offs[l]))
            mode = r.choice([0, 1, 2, 3, 0, 1, 2, 3, 4, 0xff])
            xoff = r.choice([0, 0, r.randint(-20, 20) << 16, r.randint(-0x200000, 0x200000)])
            yoff = r.choice([0, 0, r.randint(-20, 20) << 16, r.randint(-0x200000, 0x200000)])
            pos = [(sensor[0] - xoff + 2**31) % 2**32 - 2**31, (sensor[1] - yoff + 2**31) % 2**32 - 2**31]
            layer_bits = r.choice([g[1], g[1], r.randint(0, 0xffff), 0xffff])
            plane = r.choice([0, 1, 1, 2, 0xff])
            last = [r.choice([1, 1, 0, 2, -1]),
                    r.choice([14, 8, 0, 4, 16, 20, r.randint(0, 40), -1, 0x7fffffff])]
            lp = (ctypes.c_int * 40)(*[v for layer in layers for v in layer])
            cw = (ctypes.c_ushort * len(words))(*words)
            co = (ctypes.c_longlong * 8)(*offs)
            for which, name in enumerate(names):
                args = [layer_bits, mode, plane, xoff, yoff, last[which]]
                want = emu.run(ROUTINES[name], pos, args)
                cpos = (ctypes.c_int * 2)(*pos)
                ret = dll.step(which, cpos, (ctypes.c_int * 6)(*args), lp, cw, co, cmask)
                got = [cpos[0], cpos[1], ret]
                if got != want:
                    bad[name] += 1
                    if bad[name] <= 3:
                        print(f'MISMATCH {name}: pos {pos} args {args} layers {layers}: want {want} got {got}')
        for name in names:
            print(f'routine {name}: {iterations - bad[name]}/{iterations} identical')
        return 1 if any(bad.values()) else 0


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 30000))
