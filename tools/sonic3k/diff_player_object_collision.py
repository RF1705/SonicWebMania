#!/usr/bin/env python3
"""Differential test of player_object_collision.hpp against the player's object collision wrappers.

The original game functions (Player_CheckCollisionTouch 0x1dff50, the default-hitbox touch 0x1dfa70,
the touch with a hitbox id 0x1dfee0, Player_CheckCollisionBox 0x1dfe20 with 0x1dfcb0,
Player_CheckCollisionPlatform 0x1dfab0 and the side handler 0x1e1ca0) run in the Unicorn emulator
together with the original engine checks they call through the API table (Touch +0x410, Box +0x420,
Platform +0x428); GetHitbox (+0x3b0) is a stub that returns the animator hitbox or null. Players and
objects are random (positions near each other, velocities, ground and tile collision state,
directions, probes, the hitbox override, ghost and box flags, the floor mode, missing objects or
object hitboxes); the core runs on the same data. The return value, the player and object fields and
all four hitboxes are compared.

    python3 diff_player_object_collision.py /path/to/SonicOrigins.exe [iterations]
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
from unicorn.x86_const import (UC_X86_REG_EDX, UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RAX, UC_X86_REG_RCX,
                               UC_X86_REG_RDX, UC_X86_REG_RIP, UC_X86_REG_RSP)

from diff_object_collision import FIELDS, entity, hitbox, s32

ROOT = Path(__file__).resolve().parent
CODE_VA, CODE_FILE = 0x140001000, 0x600
ROUTINES = {'touch': 0x1401dff50, 'touch_default': 0x1401dfa70, 'touch_hitbox': 0x1401dfee0,
            'box': 0x1401dfe20, 'box_with': 0x1401dfcb0, 'platform': 0x1401dfab0, 'land': 0x1401e1ca0}
API_PTR, SCENE_PTR, DEF_HB = 0x142e70150, 0x144000210, 0x144000218
TEST = 0x3f0000000
PLAYER, ENT, TABLE, STUB = TEST, TEST + 0x400, TEST + 0x800, TEST + 0x1000
ENT_HB, OVR_HB, ANI_HB = TEST + 0x1100, TEST + 0x1108, TEST + 0x1110
STACK, DONE = TEST + 0x40000, TEST + 0x3f000
SCENE = 0x3e0000000
FLOOR_MODE = SCENE + 0x4c34ac
SENTINEL = TEST + 0x2000   # an earlier object in the side slots
EXTRA = [(0x21c, 'i'), (0x250, 'i'), (0x254, 'i'), (0x258, 'i'), (0x25c, 'i'), (0x260, 'i'), (0x264, 'i'),
         (0x2a4, 'i'), (0x2fc, 'B'), (0x304, 'i')]
SLOTS = [0x98, 0xa0, 0xa8, 0xb0]

WRAPPER = r'''
#include "player_object_collision.hpp"
using namespace s3k_player_collision;
static void load(ObjectEntity& e, const int* v) {
    e.x = v[0]; e.y = v[1]; e.vx = v[2]; e.vy = v[3]; e.angle = v[4]; e.ground_vel = v[5];
    e.tile_collisions = v[6]; e.on_ground = v[7]; e.direction = (unsigned char)v[8]; e.collision_mode = (unsigned char)v[9];
}
static void store(const ObjectEntity& e, int* v) {
    v[0] = e.x; v[1] = e.y; v[2] = e.vx; v[3] = e.vy; v[4] = e.angle; v[5] = e.ground_vel;
    v[6] = e.tile_collisions; v[7] = e.on_ground; v[8] = e.direction; v[9] = e.collision_mode;
}
static ObjectEntity earlier;
static const ObjectEntity* slot(int v, const ObjectEntity* e) { return v==1 ? e : v==2 ? &earlier : nullptr; }
static int unslot(const ObjectEntity* p, const ObjectEntity* e) { return p==e ? 1 : p==&earlier ? 2 : p ? 3 : 0; }
// pl: 10 entity fields, 21c, 250, 5 probes, 2a4, 2fc, 304, 4 slots; hb: object, override, animator, default
// flags: bit 0 no object, bit 1 no object hitbox, bit 2 override set, bit 3 no animator hitbox
extern "C" int step(int which, int* pl, int* en, short* hb, int flags, int side, int floor_mode) {
    Player p;
    ObjectEntity e;
    load(p.body, pl); load(e, en);
    p.field_21c = pl[10]; p.balance_mask = pl[11];
    for (int i = 0; i < 5; ++i) p.sensor[i] = pl[12 + i];
    p.control_lock = pl[17]; p.box_off = (unsigned char)pl[18]; p.is_ghost = pl[19];
    p.side_right = slot(pl[20], &e); p.side_left = slot(pl[21], &e); p.side_bottom = slot(pl[22], &e); p.side_top = slot(pl[23], &e);
    Hitbox boxes[4];
    for (int i = 0; i < 4; ++i) boxes[i] = {hb[i * 4], hb[i * 4 + 1], hb[i * 4 + 2], hb[i * 4 + 3]};
    if (flags & 4) p.hitbox_override = &boxes[1];
    Context c;
    c.animator_hitbox = (flags & 8) ? nullptr : &boxes[2];
    c.default_hitbox = &boxes[3];
    c.floor_mode = (unsigned char)floor_mode;
    const ObjectEntity* ep = (flags & 1) ? nullptr : &e;
    Hitbox* eh = (flags & 2) ? nullptr : &boxes[0];
    int r = 0;
    switch (which) {
    case 0: r = check_touch(p, ep, eh, c); break;
    case 1: r = check_touch_default(p, ep, eh, c); break;
    case 2: r = check_touch_hitbox(p, c.animator_hitbox, ep, eh, c); break;
    case 3: r = check_box(p, ep, eh, c); break;
    case 4: r = check_box_with(p, &boxes[1], ep, eh, c); break;
    case 5: r = check_platform(p, ep, eh, c); break;
    default: r = land_on_object(p, e, boxes[0], side, c); break;
    }
    store(p.body, pl); store(e, en);
    pl[10] = p.field_21c; pl[11] = p.balance_mask;
    for (int i = 0; i < 5; ++i) pl[12 + i] = p.sensor[i];
    pl[17] = p.control_lock; pl[18] = p.box_off; pl[19] = p.is_ghost;
    pl[20] = unslot(p.side_right, &e); pl[21] = unslot(p.side_left, &e); pl[22] = unslot(p.side_bottom, &e); pl[23] = unslot(p.side_top, &e);
    for (int i = 0; i < 4; ++i) {
        hb[i * 4] = boxes[i].left; hb[i * 4 + 1] = boxes[i].top; hb[i * 4 + 2] = boxes[i].right; hb[i * 4 + 3] = boxes[i].bottom;
    }
    return r;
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
    dll.step.argtypes = [ctypes.c_int, ip, ip, ctypes.POINTER(ctypes.c_short), ctypes.c_int, ctypes.c_int, ctypes.c_int]
    dll.step.restype = ctypes.c_int
    return dll


class PlayerCollisionEmu:
    def __init__(self, exe):
        data = Path(exe).read_bytes()
        mu = self.mu = Uc(UC_ARCH_X86, UC_MODE_64)
        for lo, hi in ((0x1400e1000, 0x1400e5000), (0x1401df000, 0x1401e3000)):
            mu.mem_map(lo, hi - lo, UC_PROT_ALL)
            mu.mem_write(lo, data[CODE_FILE + lo - CODE_VA:CODE_FILE + hi - CODE_VA])
        mu.mem_map(API_PTR & ~0xfff, 0x1000, UC_PROT_ALL)
        mu.mem_map(SCENE_PTR & ~0xfff, 0x1000, UC_PROT_ALL)
        mu.mem_map(FLOOR_MODE & ~0xfff, 0x1000, UC_PROT_ALL)
        mu.mem_map(TEST, 0x40000, UC_PROT_ALL)
        mu.mem_write(API_PTR, struct.pack('<Q', TABLE))
        mu.mem_write(SCENE_PTR, struct.pack('<Q', SCENE))
        for off, va in ((0x410, 0x1400e3f90), (0x420, 0x1400e2f90), (0x428, 0x1400e15d0), (0x3b0, STUB)):
            mu.mem_write(TABLE + off, struct.pack('<Q', va))
        mu.mem_write(STUB, b'\xc3')
        mu.mem_write(DONE, b'\xc3')
        mu.hook_add(UC_HOOK_CODE, self.on_get_hitbox, begin=STUB, end=STUB)
        self.animator = ANI_HB
        self.hitbox_id = 0
        self.hitbox_calls = 0

    def on_get_hitbox(self, mu, *_):
        assert mu.reg_read(UC_X86_REG_RCX) == PLAYER + 0x138 and mu.reg_read(UC_X86_REG_EDX) == self.hitbox_id
        mu.reg_write(UC_X86_REG_RAX, self.animator)
        self.hitbox_calls += 1

    def put_entity(self, base, v):
        for (off, f), x in zip(FIELDS, v):
            self.mu.mem_write(base + off, struct.pack('<' + f, x))

    def get(self, base, fields):
        return [struct.unpack('<' + f, bytes(self.mu.mem_read(base + off, struct.calcsize(f))))[0] for off, f in fields]

    def run(self, which, pl, en, hb, flags, side, floor_mode):
        mu = self.mu
        mu.mem_write(PLAYER, bytes(0x400))
        mu.mem_write(ENT, bytes(0x60))
        self.put_entity(PLAYER, pl[:10])
        self.put_entity(ENT, en)
        for (off, f), x in zip(EXTRA, pl[10:20]):
            mu.mem_write(PLAYER + off, struct.pack('<' + f, x))
        for off, v in zip(SLOTS, pl[20:24]):
            mu.mem_write(PLAYER + off, struct.pack('<Q', [0, ENT, SENTINEL][v]))
        mu.mem_write(PLAYER + 0x198, struct.pack('<Q', OVR_HB if flags & 4 else 0))
        self.animator = 0 if flags & 8 else ANI_HB
        mu.mem_write(ENT_HB, struct.pack('<12h', *hb[:12]))
        mu.mem_write(DEF_HB, struct.pack('<4h', *hb[12:]))
        mu.mem_write(FLOOR_MODE, bytes([floor_mode]))
        ep = 0 if flags & 1 else ENT
        eh = 0 if flags & 2 else ENT_HB
        rsp = STACK - 0x100
        mu.mem_write(rsp, struct.pack('<Q', DONE) + bytes(0x40))
        mu.reg_write(UC_X86_REG_RSP, rsp)
        mu.reg_write(UC_X86_REG_RCX, PLAYER)
        name = list(ROUTINES)[which]
        garbage = 0x5a5a5a5a5a5a5a5a
        self.hitbox_id = 0
        if name == 'touch_hitbox':
            self.hitbox_id = side & 0xff
            regs = (0x5a5a5a5a00000000 | self.hitbox_id, ep, eh)
        elif name == 'box_with':
            regs = (OVR_HB, ep, eh)
        elif name == 'land':
            regs = (ENT, ENT_HB, 0xa5a5a5a500000000 | (side & 0xffffffff))
        else:
            regs = (ep, eh, garbage)
        for reg, v in zip((UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9), regs):
            mu.reg_write(reg, v)
        mu.emu_start(ROUTINES[name], DONE, count=100000)
        if mu.reg_read(UC_X86_REG_RIP) != DONE:
            raise RuntimeError('emulation did not return')
        slots = [struct.unpack('<Q', bytes(mu.mem_read(PLAYER + off, 8)))[0] for off in SLOTS]
        slots = [{0: 0, ENT: 1, SENTINEL: 2}.get(v, 3) for v in slots]
        player = [v & 0xff if i in (8, 9) else v for i, v in enumerate(self.get(PLAYER, FIELDS))]
        player += self.get(PLAYER, EXTRA) + slots
        boxes = list(struct.unpack('<12h', bytes(mu.mem_read(ENT_HB, 24)))) + \
            list(struct.unpack('<4h', bytes(mu.mem_read(DEF_HB, 8))))
        return mu.reg_read(UC_X86_REG_RAX) & 0xffffffff, player, self.get(ENT, FIELDS), boxes


def player_extra(r, base_x):
    probes = [r.choice([-0x80000, -0x40000, 0, 0x40000, 0x80000, r.randint(-0x200000, 0x200000)]) for _ in range(5)]
    return ([r.choice([0, 0, 1, 2, 3, r.getrandbits(31)]), r.choice([0, 0, 0, 5, -1, r.getrandbits(31)])] + probes +
            [r.choice([0, 0, 16, 30]), r.choice([0] * 6 + [1, 0x80]), r.choice([0] * 8 + [1, 2])] +
            [r.choice([0, 0, 1, 2]) for _ in SLOTS])


def main(exe, iterations):
    r = random.Random(0x504c4f43)
    emu = PlayerCollisionEmu(exe)
    names = list(ROUTINES)
    bad = {n: 0 for n in names}
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        for it in range(iterations):
            base = [r.choice([0, r.randint(-0x7000, 0x7000)]) << 16, r.choice([0, r.randint(-0x7000, 0x7000)]) << 16]
            if r.random() < 0.02:
                base = [r.randint(-2**31, 2**31 - 1), r.randint(-2**31, 2**31 - 1)]
            for which, name in enumerate(names):
                # the engine's hitbox helper leaves its result unwritten for directions above 3
                dmax = 255 if name == 'platform' else 3
                en = entity(r, base, dmax)
                pl = entity(r, base, dmax) + player_extra(r, base[0])
                hb = hitbox(r) + hitbox(r) + hitbox(r) + hitbox(r)
                if name == 'platform' and r.random() < 0.5:   # just across the surface
                    ph = hb[4:8] if r.random() < 0.5 else hb[8:12]
                    pl[1] = s32(en[1] + ((hb[1] - ph[3]) << 16) + r.randint(-3, 3) * 0x10000 + r.randint(-0xffff, 0xffff))
                    pl[3] = r.choice([0, 0x10000, 0x40000, -0x40000, 0x80000])
                    pl[6] = r.choice([1, 1, 2])
                if r.random() < 0.3:   # probes inside the object's x range
                    for i in range(5):
                        pl[12 + i] = s32(en[0] - pl[0] + (r.randint(min(hb[0], hb[2]) - 2, max(hb[0], hb[2]) + 2) << 16)
                                         + r.choice([0, 0, -1, 1]))
                flags = r.choice([0] * 20 + [1, 2]) | r.choice([0, 4]) | r.choice([0, 0, 0, 8])
                if name in ('land', 'box_with'):
                    flags &= ~3
                side = r.choice([0, 1, 1, 2, 3, 4, 5, -1, r.getrandbits(31)])
                floor_mode = r.choice([0, 0, 0, 2, 2, 1, 3, r.randint(0, 255)])
                emu.hitbox_calls = 0
                want = emu.run(which, pl, en, hb, flags, side, floor_mode)
                cp, ce, ch = (ctypes.c_int * 24)(*pl), (ctypes.c_int * 10)(*en), (ctypes.c_short * 16)(*hb)
                ret = dll.step(which, cp, ce, ch, flags, side, floor_mode)
                got = (ret & 0xffffffff, [v & 0xff if i in (8, 9, 18) else v for i, v in enumerate(cp)],
                       [v & 0xff if i >= 8 else v for i, v in enumerate(ce)], list(ch))
                if got != want:
                    bad[name] += 1
                    if bad[name] <= 3:
                        print(f'MISMATCH {name}: player {pl} object {en} hb {hb} flags {flags} side {side} '
                              f'floor {floor_mode}\n  want {want}\n  got  {got}')
        for name in names:
            print(f'routine {name}: {iterations - bad[name]}/{iterations} identical')
        return 1 if any(bad.values()) else 0


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 100000))
