#!/usr/bin/env python3
"""Differential test of object_movement.hpp against the engine's ProcessObjectMovement.

The original routine (0x0dfcc0, with the path-grip pass 0x0de180, SetPathGripSensors 0x0e2c70, the
air passes 0x0ded90 / 0x0df510 and the eight tile sensors) runs in the Unicorn emulator on random
tile layers, collision masks, tile info, cosine and sine tables, hitboxes, tolerances and entities
in test memory; the core runs on the same data. Every entity field and the engine state the
routine leaves behind (hitboxes, tolerance, air step shift, sensor offset, entity pointer) are
compared.

    python3 diff_object_movement.py /path/to/SonicOrigins.exe [iterations]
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

from unicorn import UC_ARCH_X86, UC_MODE_64, UC_PROT_ALL, Uc
from unicorn.x86_const import UC_X86_REG_R8, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_RIP, UC_X86_REG_RSP

import diff_collision_sensors as sensors

ROOT = Path(__file__).resolve().parent
CODE_VA, CODE_FILE = 0x140001000, 0x600
ENTRY = 0x1400dfcc0
LAYERS, LAYER_SIZE = sensors.LAYERS, sensors.LAYER_SIZE
MASKS, INFO = sensors.MASKS, sensors.INFO
ENTITY_PTR, OUTER, INNER, AIR_SHIFT, TOLERANCE, OFFSET = (0x143363150, 0x143363158, 0x143363160, 0x143363168,
                                                          0x14336316c, 0x143363170)
MIN_DISTANCE, LOW_HIGH, ANGLE_TOLERANCES = 0x14285656c, 0x142856570, 0x142856578
COS, SIN = 0x143c77450, 0x143c77050
TEST, ENTITY, HB_OUTER, HB_INNER, LAYOUT, STACK, DONE = (0x3f0000000, 0x3f0000000, 0x3f0000100, 0x3f0000108,
                                                         0x3f0001000, 0x3f0040000, 0x3f003f000)
GLOBAL_STATE = 0x28   # 0x143363150 .. 0x143363178

WRAPPER = r'''
#include "object_movement.hpp"
using namespace s3k_movement;
extern "C" void step(int* v, const short* hb, int nulls, const int* lp, const unsigned short* layouts,
                     const long long* offs, const unsigned char* masks, const unsigned char* info, const int* g,
                     const int* tables, int* state) {
    MovementWorld w;
    for (int l = 0; l < 8; ++l) {
        s3k_collision::TileLayer& L = w.collision.layers[l];
        L.width_shift = (unsigned char)lp[l * 5]; L.xsize = (unsigned short)lp[l * 5 + 1];
        L.ysize = (unsigned short)lp[l * 5 + 2]; L.x = lp[l * 5 + 3]; L.y = lp[l * 5 + 4];
        L.layout = layouts + offs[l];
    }
    w.collision.masks = reinterpret_cast<const s3k_collision::CollisionMask*>(masks);
    w.collision.info = reinterpret_cast<const s3k_collision::TileInfo*>(info);
    w.collision.minimum_distance = g[0];
    w.low_tolerance = g[1]; w.high_tolerance = g[2];
    w.collision.floor_angle_tolerance = (unsigned char)g[3]; w.collision.wall_angle_tolerance = (unsigned char)g[4];
    w.collision.roof_angle_tolerance = (unsigned char)g[5];
    w.cos256 = tables; w.sin256 = tables + 256;
    w.outer = {(short)state[0], (short)state[1], (short)state[2], (short)state[3]};
    w.inner = {(short)state[4], (short)state[5], (short)state[6], (short)state[7]};
    w.air_shift = state[8]; w.collision.tolerance = state[9]; w.offset = state[10];
    MovementEntity e;
    e.x = v[0]; e.y = v[1]; e.vx = v[2]; e.vy = v[3]; e.angle = v[4]; e.ground_vel = v[5];
    e.tile_collisions = v[6]; e.on_ground = v[7]; e.collision_layers = (unsigned char)v[8];
    e.collision_plane = (unsigned char)v[9]; e.collision_mode = (unsigned char)v[10];
    Hitbox outer{hb[0], hb[1], hb[2], hb[3]}, inner{hb[4], hb[5], hb[6], hb[7]};
    process_object_movement(w, e, (nulls & 1) ? nullptr : &outer, (nulls & 2) ? nullptr : &inner);
    v[0] = e.x; v[1] = e.y; v[2] = e.vx; v[3] = e.vy; v[4] = e.angle; v[5] = e.ground_vel;
    v[6] = e.tile_collisions; v[7] = e.on_ground; v[8] = e.collision_layers; v[9] = e.collision_plane;
    v[10] = e.collision_mode;
    state[0] = w.outer.left; state[1] = w.outer.top; state[2] = w.outer.right; state[3] = w.outer.bottom;
    state[4] = w.inner.left; state[5] = w.inner.top; state[6] = w.inner.right; state[7] = w.inner.bottom;
    state[8] = w.air_shift; state[9] = w.collision.tolerance; state[10] = w.offset;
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
    dll.step.argtypes = [ip, ctypes.POINTER(ctypes.c_short), ctypes.c_int, ip, ctypes.POINTER(ctypes.c_ushort),
                         ctypes.POINTER(ctypes.c_longlong), ctypes.c_char_p, ctypes.c_char_p, ip, ip, ip]
    return dll


class MovementEmu:
    def __init__(self, exe):
        data = Path(exe).read_bytes()
        mu = self.mu = Uc(UC_ARCH_X86, UC_MODE_64)
        for base, size in ((0x1400de000, 0x5000), (0x1400f4000, 0x2000)):
            mu.mem_map(base, size, UC_PROT_ALL)
            mu.mem_write(base, data[CODE_FILE + base - CODE_VA:CODE_FILE + base + size - CODE_VA])
        mu.mem_map(0x142856000, 0x1000, UC_PROT_ALL)
        mu.mem_map(0x1432d3000, 0x91000, UC_PROT_ALL)
        mu.mem_map(0x143c77000, 0x1000, UC_PROT_ALL)
        mu.mem_map(0x143d97000, 0x1c000, UC_PROT_ALL)
        mu.mem_map(TEST, 0x40000, UC_PROT_ALL)
        mu.mem_write(DONE, b'\xc3')

    def run(self, v, hb, nulls):
        mu = self.mu
        mu.mem_write(ENTITY, bytes(0x60))
        mu.mem_write(ENTITY + 0x8, struct.pack('<ii', v[0], v[1]))
        mu.mem_write(ENTITY + 0x18, struct.pack('<ii', v[2], v[3]))
        mu.mem_write(ENTITY + 0x28, struct.pack('<i', v[4]))
        mu.mem_write(ENTITY + 0x34, struct.pack('<i', v[5]))
        mu.mem_write(ENTITY + 0x48, struct.pack('<i', v[6]))
        mu.mem_write(ENTITY + 0x50, struct.pack('<i', v[7]))
        mu.mem_write(ENTITY + 0x58, bytes(v[8:11]))
        mu.mem_write(HB_OUTER, struct.pack('<8h', *hb))
        mu.reg_write(UC_X86_REG_RSP, STACK - 0x100)
        mu.mem_write(STACK - 0x100, struct.pack('<Q', DONE))
        mu.reg_write(UC_X86_REG_RCX, ENTITY)
        mu.reg_write(UC_X86_REG_RDX, 0 if nulls & 1 else HB_OUTER)
        mu.reg_write(UC_X86_REG_R8, 0 if nulls & 2 else HB_INNER)
        mu.emu_start(ENTRY, DONE, count=5000000)
        if mu.reg_read(UC_X86_REG_RIP) != DONE:
            raise RuntimeError('emulation did not return')
        x, y, vx, vy = struct.unpack('<iiii', bytes(mu.mem_read(ENTITY + 0x8, 8)) + bytes(mu.mem_read(ENTITY + 0x18, 8)))
        angle, = struct.unpack('<i', bytes(mu.mem_read(ENTITY + 0x28, 4)))
        gv, = struct.unpack('<i', bytes(mu.mem_read(ENTITY + 0x34, 4)))
        tc, ground = struct.unpack('<ii', bytes(mu.mem_read(ENTITY + 0x48, 4)) + bytes(mu.mem_read(ENTITY + 0x50, 4)))
        rest = list(bytes(mu.mem_read(ENTITY + 0x58, 3)))
        return [x, y, vx, vy, angle, gv, tc, ground] + rest

    def state(self):
        raw = bytes(self.mu.mem_read(ENTITY_PTR, GLOBAL_STATE))
        ptr, = struct.unpack('<Q', raw[:8])
        hb = list(struct.unpack('<8h', raw[8:24]))
        return ptr, hb + list(struct.unpack('<iii', raw[24:36]))

    def set_state(self, state):
        self.mu.mem_write(ENTITY_PTR, struct.pack('<Q', 0) + struct.pack('<8h', *state[:8]) +
                          struct.pack('<iii', *state[8:11]))


EDGE_ANGLES = [0x00, 0x07, 0x08, 0x0f, 0x10, 0x11, 0x1d, 0x1e, 0x1f, 0x20, 0x21, 0x22, 0x23, 0x24, 0x3f, 0x40, 0x41,
               0x5c, 0x5d, 0x5e, 0x5f, 0x60, 0x61, 0x62, 0x63, 0x6f, 0x70, 0x71, 0x7e, 0x7f, 0x80, 0x81, 0x8f, 0x90,
               0x91, 0x9d, 0x9e, 0x9f, 0xa0, 0xa1, 0xa2, 0xa3, 0xa4, 0xbf, 0xc0, 0xc1, 0xdc, 0xdd, 0xde, 0xdf, 0xe0,
               0xe1, 0xe2, 0xe3, 0xef, 0xf0, 0xf1, 0xf8, 0xf9]
BLOCKS = range(26, 34)   # uniform tiles: the same faces, other angles (equal surfaces, ties)


def edge_angles(r, info):
    # the landing thresholds of the air passes, on a part of the tiles
    for k in range(0, len(info), 8):
        if info[k] or info[k + 1] or r.random() < 0.3:
            for i in range(4):
                if r.random() < 0.4:
                    info[k + i] = r.choice(EDGE_ANGLES)


def block_tiles(r, masks, info):
    faces = [r.randint(0, 15) for _ in range(4)]
    for plane in (0, 1):
        for b in BLOCKS:
            k = plane * 0x1000 + b
            masks[k * 64:k * 64 + 64] = b''.join(bytes([f]) * 16 for f in faces)
            angles = [r.choice(EDGE_ANGLES) for _ in range(4)]
            if r.random() < 0.5:   # the landing speed thresholds
                angles[0] = r.choice([0x0f, 0x10, 0x1f, 0x20, 0x21, 0xdd, 0xde, 0xdf, 0xe0, 0xe1, 0xef, 0xf0, 0xf1])
                angles[3] = r.choice([0x5f, 0x60, 0x61, 0x6f, 0x70, 0x71, 0x8f, 0x90, 0x91, 0x9f, 0xa0, 0xa1])
            info[k * 8:k * 8 + 8] = bytes(angles) + bytes(4)
    return faces


def block_scenario(r, faces):
    """A block of uniform tiles (rows 4..7, columns 4..11, some holes) and an entity at one of its faces."""
    words = [0xffff] * (16 * 16)
    for row in range(4, 8):
        for col in range(4, 12):
            if r.random() > 0.08:
                words[(row + 2) * 16 + col] = r.choice(BLOCKS) | 0xf000
    layers = [(4, 16, 12, 0, 0)] + [(0, 0, 0, 0, 0)] * 7
    offs = [2 * 16] + [0] * 7
    fh, lw, rw, rh = faces
    hb = hitboxes(r)
    bottom, top = hb[3], hb[1]
    on_ground = r.random() < 0.6
    side = r.randint(0, 3)
    tc = r.choice([1, 1, 2, 3])
    along = r.randint(60, 132)
    jitter = r.choice([0, 0, r.randint(-0xffff, 0xffff), r.randint(-3, 3) << 16])
    if on_ground:
        mode = side
        x, y = {0: (along, 64 + fh - bottom), 1: (64 + lw - bottom, along), 2: (along, 112 + rh + bottom + 1),
                3: (176 + rw + bottom + 1, along)}[side]
    else:
        mode = r.choice([0, side, r.randint(0, 3)])
        x, y = {0: (along, 64 + fh - bottom - r.randint(0, 6)), 1: (64 + lw - hb[2] - r.randint(0, 6), along),
                2: (along, 112 + rh - top + 1 + r.randint(0, 6)), 3: (176 + rw - hb[0] + 1 + r.randint(0, 6), along)}[side]
    x, y = (x << 16) + jitter, (y << 16) + (jitter if r.random() < 0.5 else 0)
    vy = r.choice([0, 0x10000, 0x20000, 0x40000, 0x60000, 0x80000, r.randint(0, 0x100000)])
    vx = r.choice([vy, vy >> 1, (vy >> 1) + 1, (vy >> 1) - 1, vy + 1, vy - 1, r.randint(0, 0x100000), 0x10000, 0x10001])
    vx, vy = vx * r.choice([1, -1]), vy * r.choice([1, -1])
    if not on_ground and side == 0 and r.random() < 0.7:
        vy = abs(vy)
    if not on_ground and side == 2 and r.random() < 0.7:
        vy = -abs(vy)
    angle = r.choice([0, 0x40, 0x80, 0xc0][side:side + 1] + EDGE_ANGLES)
    gv = r.choice([0, r.randint(-0x100000, 0x100000), r.choice([1, -1]) * r.choice([0x10000, 0x40000, 0x40001, 0x60000])])
    v = [x, y, vx, vy, angle, gv, tc, 1 if on_ground else 0, 1, 0, mode]
    tol = r.choice([0x20, 0xff, 0xff])
    g = [r.choice([0xe0000, 0x7fffffff]), r.choice([8, 14, 0x7fffffff]), r.choice([14, 0x7fffffff]), tol, tol, tol]
    return layers, words, offs, v, hb, g


def tables(r):
    cos = [int(math.cos(i / 128.0 * math.pi) * 256.0) for i in range(256)]
    sin = [int(math.sin(i / 128.0 * math.pi) * 256.0) for i in range(256)]
    if r.random() < 0.2:   # other tables: rounding, other scales, noise
        cos = [c + r.choice([0, 0, 1, -1, r.randint(-300, 300)]) for c in cos]
        sin = [s + r.choice([0, 0, 1, -1, r.randint(-300, 300)]) for s in sin]
    return cos, sin


SPEEDS = [0, 0x8000, 0x10000, 0x10001, 0x20000, 0x40000, 0x5ffff, 0x60000, 0x80000, 0xc0000, 0x100000, 0x180000,
          0x200000]


def speed(r):
    v = r.choice([r.choice(SPEEDS), r.randint(0, 0x180000), r.randint(0, 0x60000), r.randint(0, 0x1000000)])
    if r.random() < 0.01:
        v = r.randint(0, 0x4000000)   # longer sweeps only take longer
    return -v if r.random() < 0.5 else v


def entity(r, sensor, enabled):
    angle = r.choice([0, 0, 0x80, r.choice(sensors.ANGLES), r.randint(0, 255),
                      r.choice([0x1e, 0x1f, 0x20, 0x21, 0x23, 0x40, 0x5d, 0x5e, 0x5f, 0x60, 0x61, 0x62, 0x70, 0x71,
                                0x7f, 0x81, 0x90, 0x9e, 0x9f, 0xa0, 0xa1, 0xa2, 0xa3, 0xc0, 0xdd, 0xdf, 0xe0, 0xe1,
                                0xe2, 0xe3, 0xf0, 0xf1])])
    if r.random() < 0.05:
        angle = r.randint(-0x8000, 0x7fff)
    gv = speed(r)
    if gv == -2**31:
        gv = 0
    return [sensor[0], sensor[1], speed(r), speed(r), angle, gv, r.choice([0, 1, 1, 1, 2, 2, 3]),
            r.choice([0, 0, 1, 1, 1, 2]), enabled, r.choice([0, 1]), r.choice([0, 0, 1, 2, 3, 3, 4])]


def hitboxes(r):
    outer = r.choice([[-10, -20, 10, 20], [-10, -20, 10, 20], [-9, -15, 9, 15], [-8, -8, 8, 8], [-10, -13, 10, 13],
                      [-10, -14, 10, 14], [-r.randint(0, 24), -r.randint(0, 24), r.randint(0, 24), r.randint(0, 24)],
                      [r.randint(-40, 40) for _ in range(4)]])
    inner = r.choice([[-9, -20, 9, 20], [-9, -15, 9, 15], [-8, -8, 8, 8], [-r.randint(0, 12), -r.randint(0, 24),
                      r.randint(0, 12), r.randint(0, 24)], [r.randint(-40, 40) for _ in range(4)]])
    return outer + inner


def main(exe, iterations):
    r = random.Random(0x504f4d31)
    emu = MovementEmu(exe)
    masks, info = bytearray(2 * 0x1000 * 64), bytearray(2 * 0x1000 * 8)
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        for it in range(iterations):
            if it % 200 == 0:
                sensors.random_tables(r, masks, info)
                edge_angles(r, info)
                faces = block_tiles(r, masks, info)
                emu.mu.mem_write(MASKS, bytes(masks))
                emu.mu.mem_write(INFO, bytes(info))
                cmask, cinfo = bytes(masks), bytes(info)
                cos, sin = tables(r)
                emu.mu.mem_write(COS, struct.pack('<256i', *cos))
                emu.mu.mem_write(SIN, struct.pack('<256i', *sin))
                ctab = (ctypes.c_int * 512)(*(cos + sin))
            if r.random() < 0.5:
                layers, words, offs, v, hb, g = block_scenario(r, faces)
            else:
                layers, words, offs, sensor, sg = sensors.scenario(r)
                g = [r.choice([0xe0000, 0xe0000, sg[4]]), r.choice([8, 8, 14, sg[3]]), r.choice([14, 14, 8, sg[3]]),
                     sg[5], sg[6], sg[7]]
                v = entity(r, sensor, sg[1])
                hb = hitboxes(r)
            mu = emu.mu
            mu.mem_write(LAYOUT, struct.pack(f'<{len(words)}H', *words))
            for l, (shift, xs, ys, x, y) in enumerate(layers):
                base = LAYERS + l * LAYER_SIZE
                mu.mem_write(base + 5, bytes([shift]))
                mu.mem_write(base + 8, struct.pack('<HHii', xs, ys, x, y))
                mu.mem_write(base + 0x3448, struct.pack('<Q', LAYOUT + 2 * offs[l]))
            mu.mem_write(MIN_DISTANCE, struct.pack('<iii', g[0], g[1], g[2]))
            mu.mem_write(ANGLE_TOLERANCES, bytes(g[3:6]))
            nulls = r.choice([0] * 60 + [1, 2, 3])
            state = [r.randint(-100, 100) for _ in range(8)] + [r.randint(0, 40), r.randint(0, 40), r.randint(0, 0x100000)]
            emu.set_state(state)
            want = emu.run(v, hb, nulls)
            ptr, want_state = emu.state()
            arr = (ctypes.c_int * 11)(*v)
            cst = (ctypes.c_int * 11)(*state)
            dll.step(arr, (ctypes.c_short * 8)(*hb), nulls, (ctypes.c_int * 40)(*[x for layer in layers for x in layer]),
                     (ctypes.c_ushort * len(words))(*words), (ctypes.c_longlong * 8)(*offs), cmask, cinfo,
                     (ctypes.c_int * 6)(*g), ctab, cst)
            got = [x & 0xff if i >= 8 else x for i, x in enumerate(arr)]
            got_state = list(cst)
            want_ptr = 0 if (nulls or v[6] == 0) else ENTITY
            if got != want or got_state != want_state or ptr != want_ptr:
                bad += 1
                if bad <= 5:
                    print(f'MISMATCH it {it}: entity {v} hb {hb} nulls {nulls} g {g} layers {layers}\n'
                          f'  want {want} {want_state} ptr {ptr:#x}\n  got  {got} {got_state}')
        print(f'ProcessObjectMovement: {iterations - bad}/{iterations} identical')
        return 1 if bad else 0


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 30000))
