#!/usr/bin/env python3
"""Differential test of collision_sensors.hpp against the engine's eight tile sensors.

The original routines (0x0e1a10, 0x0e1c80, 0x0e1e90, 0x0e20a0 finding the path position and
0x0e22e0, 0x0e2500, 0x0e2700, 0x0e2900 for air collision) run in the Unicorn emulator on random tile layers
(sizes, width shifts, positions, padded layouts), collision masks, tile info, collision entity and
tolerances in test memory; the core runs on the same data. Every sensor field is compared.

    python3 diff_collision_sensors.py /path/to/SonicOrigins.exe [iterations]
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
from unicorn.x86_const import UC_X86_REG_RCX, UC_X86_REG_RSP

ROOT = Path(__file__).resolve().parent
CODE_VA, CODE_FILE = 0x140001000, 0x600
ROUTINES = {'find_floor_position': 0x1400e1a10, 'find_lwall_position': 0x1400e1c80, 'find_rwall_position': 0x1400e1e90,
            'find_roof_position': 0x1400e20a0, 'floor_collision': 0x1400e22e0, 'lwall_collision': 0x1400e2500,
            'rwall_collision': 0x1400e2700, 'roof_collision': 0x1400e2900}
LAYERS, LAYER_SIZE = 0x143d97160, 0x3458
MASKS, INFO, ENTITY_PTR, TOLERANCE = 0x1432d3150, 0x143353150, 0x143363150, 0x14336316c
MIN_DISTANCE, ANGLE_TOLERANCES = 0x14285656c, 0x142856578
TEST, SENSOR, ENTITY, LAYOUT, STACK, DONE = 0x3f0000000, 0x3f0000000, 0x3f0000100, 0x3f0001000, 0x3f0040000, 0x3f003f000
TILES = list(range(24)) + [0x7ff, 0xfff]
STACKED = (24, 25)   # fixed tiles: a low surface above a high one (a second hit after the first)
ANGLES = [0, 0x10, 0x30, 0x40, 0x80, 0xc0, 0xd0, 0xf0]

WRAPPER = r'''
#include "collision_sensors.hpp"
using namespace s3k_collision;
extern "C" void step(int which, long long* v, const int* lp, const unsigned short* layouts, const long long* offs,
                     const unsigned char* masks, const unsigned char* info, const int* g) {
    CollisionWorld w;
    for (int l = 0; l < 8; ++l) {
        TileLayer& L = w.layers[l];
        L.width_shift = (unsigned char)lp[l * 5]; L.xsize = (unsigned short)lp[l * 5 + 1];
        L.ysize = (unsigned short)lp[l * 5 + 2]; L.x = lp[l * 5 + 3]; L.y = lp[l * 5 + 4];
        L.layout = layouts + offs[l];
    }
    CollisionEntity e;
    e.tile_collisions = g[0]; e.collision_layers = (unsigned char)g[1]; e.collision_plane = (unsigned char)g[2];
    w.entity = &e;
    w.masks = reinterpret_cast<const CollisionMask*>(masks);
    w.info = reinterpret_cast<const TileInfo*>(info);
    w.tolerance = g[3]; w.minimum_distance = g[4];
    w.floor_angle_tolerance = (unsigned char)g[5]; w.wall_angle_tolerance = (unsigned char)g[6];
    w.roof_angle_tolerance = (unsigned char)g[7];
    CollisionSensor s;
    s.x = (int)v[0]; s.y = (int)v[1]; s.collided = (int)v[2]; s.angle = (unsigned char)v[3];
    switch (which) {
    case 0: find_floor_position(w, s); break;
    case 1: find_lwall_position(w, s); break;
    case 2: find_rwall_position(w, s); break;
    case 3: find_roof_position(w, s); break;
    case 4: floor_collision(w, s); break;
    case 5: lwall_collision(w, s); break;
    case 6: rwall_collision(w, s); break;
    default: roof_collision(w, s); break;
    }
    v[0] = s.x; v[1] = s.y; v[2] = s.collided; v[3] = s.angle;
}
'''


def build_lib(tmp):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(WRAPPER)
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', f'-I{ROOT}',
                    str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    dll.step.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.c_longlong), ctypes.POINTER(ctypes.c_int),
                         ctypes.POINTER(ctypes.c_ushort), ctypes.POINTER(ctypes.c_longlong), ctypes.c_char_p,
                         ctypes.c_char_p, ctypes.POINTER(ctypes.c_int)]
    return dll


class SensorEmu:
    def __init__(self, exe):
        data = Path(exe).read_bytes()
        mu = self.mu = Uc(UC_ARCH_X86, UC_MODE_64)
        mu.mem_map(0x1400e1000, 0x2000, UC_PROT_ALL)
        mu.mem_write(0x1400e1000, data[CODE_FILE + 0x1400e1000 - CODE_VA:CODE_FILE + 0x1400e3000 - CODE_VA])
        mu.mem_map(0x142856000, 0x1000, UC_PROT_ALL)
        mu.mem_map(0x1432d3000, 0x91000, UC_PROT_ALL)
        mu.mem_map(0x143d97000, 0x1c000, UC_PROT_ALL)
        mu.mem_map(TEST, 0x40000, UC_PROT_ALL)
        mu.mem_write(ENTITY_PTR, struct.pack('<Q', ENTITY))
        mu.mem_write(DONE, b'\xc3')

    def run(self, entry, sensor):
        mu = self.mu
        mu.mem_write(SENSOR, struct.pack('<iiiB', *sensor))
        mu.reg_write(UC_X86_REG_RSP, STACK - 0x100)
        mu.mem_write(STACK - 0x100, struct.pack('<Q', DONE))
        mu.reg_write(UC_X86_REG_RCX, SENSOR)
        mu.emu_start(entry, DONE, count=200000)
        x, y, c, a = struct.unpack('<iiiB', bytes(mu.mem_read(SENSOR, 13)))
        return [x, y, c, a]


def random_tables(r, masks, info):
    for plane in (0, 1):
        for t in TILES:
            k = plane * 0x1000 + t
            if 12 <= t < 24:   # same masks as tile t - 12, other angles: equal surfaces on two layers
                masks[k * 64:k * 64 + 64] = masks[(k - 12) * 64:(k - 12) * 64 + 64]
            else:
                masks[k * 64:k * 64 + 64] = bytes(r.choice([0xff, 0xff, r.randint(0, 15), r.randint(0, 15), r.randint(0, 15),
                                                            r.randint(0, 0x30), r.randint(0, 0xfe)]) for _ in range(64))
            info[k * 8:k * 8 + 8] = bytes(r.choice(ANGLES + [r.randint(0, 255)]) for _ in range(8))
        for t, m in zip(STACKED, (0x28, 2)):
            k = plane * 0x1000 + t
            masks[k * 64:k * 64 + 64] = bytes([m]) * 64
            info[k * 8:k * 8 + 8] = bytes(8)


def scenario(r):
    layers, words, offs = [], [], []
    for _ in range(8):
        xs, ys = r.choice([0, 1, 2, 3, 4, 6]), r.choice([0, 1, 2, 3, 5])
        need = max(0, (xs - 1).bit_length())
        shift = need + r.choice([0, 0, 1])
        x, y = r.choice([0, 0, r.randint(-40, 40)]), r.choice([0, 0, r.randint(-40, 40)])
        width = 1 << shift
        region = [r.choice([0xffff, 0xffff, r.choice(TILES) | r.randint(0, 15) << 12, r.choice(TILES) | r.randint(1, 15) << 12])
                  for _ in range(width * (ys + 4) + 2)]
        offs.append(len(words) + 1 + 2 * width)
        words += region
        layers.append((shift, xs, ys, x, y))
    if r.random() < 0.3:   # layer 1 repeats layer 0 with the partner tiles (same masks, other angles)
        layers[1] = layers[0]
        width = 1 << layers[0][0]
        n = width * (layers[0][2] + 4) + 2
        partner = [w if w == 0xffff or (w & 0xfff) >= 12 else w + 12 for w in words[:n]]
        offs = [offs[0], len(words) + offs[0]] + offs[2:]
        words += partner
    if r.random() < 0.03:
        layers[0] = (0, 1, 3, 0, 0)
        offs[0] = len(words) + 3
        words += [0xffff] * 3 + [0xffff, STACKED[0] | 0xf000, STACKED[1] | 0xf000] + [0xffff] * 3
        sensor = [(r.randint(0, 15) << 16 | r.randint(0, 0xffff)), (40 << 16 | r.randint(0, 0xffff)), 0, 0]
        g = [r.choice([0, 1]), 1, r.choice([0, 1]), 20, 0xe0000, 0x20, 0x20, 0x20]
        return layers, words, offs, sensor, g
    if r.random() < 0.06:   # two equal one-column layers with partner tiles: ties between layers
        column = [r.choice([0xffff, r.randint(0, 11) | 0xf000]) for _ in range(3)]
        column[1] = r.randint(0, 11) | 0xf000
        for l, tiles in ((0, column), (1, [w if w == 0xffff else w + 12 for w in column])):
            layers[l] = (0, 1, 3, 0, 0)
            offs[l] = len(words) + 3
            words += [r.choice(TILES) | 0xf000 for _ in range(3)] + tiles + [r.choice(TILES) | 0xf000 for _ in range(3)]
        sensor = [r.randint(0, 15) << 16 | r.randint(0, 0xffff), (16 + r.randint(-8, 40)) << 16 | r.randint(0, 0xffff),
                  r.choice([0, 1]), r.choice(ANGLES)]
        g = [r.choice([0, 1]), 3, r.choice([0, 1]), r.choice([14, 0x7fffffff]), r.choice([0xe0000, 0x7fffffff]),
             r.choice([0x20, 0xff]), r.choice([0x20, 0xff]), r.choice([0x20, 0xff])]
        return layers, words, offs, sensor, g
    enabled = r.choice([0xff, r.randint(0, 255), 1 << r.randint(0, 7), r.randint(0, 255) | 1, 3, 3])
    target = layers[r.choice([l for l in range(8) if enabled >> l & 1] or [0])]
    _, xs, ys, lx, ly = target
    px = lx + r.randint(-20, xs * 16 + 20)
    py = ly + r.randint(-20, ys * 16 + 20)
    if r.random() < 0.02:
        px, py = r.randint(-0x8000, 0x7fff), r.randint(-0x8000, 0x7fff)
    sensor = [(px << 16 | r.choice([0, 0x8000, r.randint(0, 0xffff)])) - (1 << 32 if px < 0 else 0),
              (py << 16 | r.choice([0, 0xffff, r.randint(0, 0xffff)])) - (1 << 32 if py < 0 else 0),
              r.choice([0, 0, 1, 1, 2, -1]), r.choice([r.choice(ANGLES), r.choice(ANGLES), r.choice([a + d for a in ANGLES for d in (0, 0x20, 0x30)]), r.randint(0, 255)]) & 0xff]
    sensor[0] = (sensor[0] + 2**31) % 2**32 - 2**31
    sensor[1] = (sensor[1] + 2**31) % 2**32 - 2**31
    g = [r.choice([0, 1, 1, 2]), enabled, r.choice([0, 1]), r.choice([14, 14, 8, 0, 20, -1, 0x7fffffff, r.randint(0, 40)]),
         r.choice([0, 0x10000, 0xe0000, 0xe0000, 0x7fffffff, r.randint(0, 0x200000)]),
         r.choice([0x20, 0x20, 0, 0x40, 0xff, r.randint(0, 255)]), r.choice([0x20, 0x20, 0, 0x80, 0xff, r.randint(0, 255)]),
         r.choice([0x20, 0x20, 0, 0x80, 0xff, r.randint(0, 255)])]
    return layers, words, offs, sensor, g


def main(exe, iterations):
    r = random.Random(0x53454e53)
    emu = SensorEmu(exe)
    masks, info = bytearray(2 * 0x1000 * 64), bytearray(2 * 0x1000 * 8)
    names = list(ROUTINES)
    bad = {n: 0 for n in names}
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        for it in range(iterations):
            if it % 200 == 0:
                random_tables(r, masks, info)
                emu.mu.mem_write(MASKS, bytes(masks))
                emu.mu.mem_write(INFO, bytes(info))
                cmask, cinfo = bytes(masks), bytes(info)
            layers, words, offs, sensor, g = scenario(r)
            mu = emu.mu
            mu.mem_write(LAYOUT, struct.pack(f'<{len(words)}H', *words))
            for l, (shift, xs, ys, x, y) in enumerate(layers):
                base = LAYERS + l * LAYER_SIZE
                mu.mem_write(base + 5, bytes([shift]))
                mu.mem_write(base + 8, struct.pack('<HHii', xs, ys, x, y))
                mu.mem_write(base + 0x3448, struct.pack('<Q', LAYOUT + 2 * offs[l]))
            mu.mem_write(ENTITY + 0x48, struct.pack('<i', g[0]))
            mu.mem_write(ENTITY + 0x58, bytes([g[1], g[2]]))
            mu.mem_write(TOLERANCE, struct.pack('<i', g[3]))
            mu.mem_write(MIN_DISTANCE, struct.pack('<i', g[4]))
            mu.mem_write(ANGLE_TOLERANCES, bytes(g[5:8]))
            lp = (ctypes.c_int * 40)(*[v for layer in layers for v in layer])
            cw = (ctypes.c_ushort * len(words))(*words)
            co = (ctypes.c_longlong * 8)(*offs)
            cg = (ctypes.c_int * 8)(*g)
            for which, name in enumerate(names):
                want = emu.run(ROUTINES[name], sensor)
                arr = (ctypes.c_longlong * 4)(*sensor)
                dll.step(which, arr, lp, cw, co, cmask, cinfo, cg)
                got = list(arr)
                if got != want:
                    bad[name] += 1
                    if bad[name] <= 3:
                        print(f'MISMATCH {name}: sensor {sensor} layers {layers} g {g}: want {want} got {got}')
        for name in names:
            print(f'routine {name}: {iterations - bad[name]}/{iterations} identical')
        return 1 if any(bad.values()) else 0


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 30000))
