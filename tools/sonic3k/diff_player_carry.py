#!/usr/bin/env python3
"""Differential test of player_carry.hpp against the original routines.

The carry routine (RVA 0x1db2d0, Tails and the leader) and State_Carried (0x1e69b0, the carried
player; Tails is entity slot 1) run in the Unicorn emulator with the original slot setter, on two
player entities. Engine stubs stand in for GetHitbox (+0x3b0, the test's hitboxes or null),
GetTileLayer (+0x3d8, a test layer), ProcessObjectMovement (+0x440) and the alternative movement
0x2c07f0 (both log the entity and hitboxes, move it by its velocity plus a chosen amount, which
also becomes the new velocity, and write a chosen on-ground flag and collision mode), GetEntity (+0x38), SetSpriteAnimation (+0x388) and PlaySfx (+0x4d0).

    python3 diff_player_carry.py /path/to/SonicOrigins.exe [iterations]
"""
import ctypes
import os
import random
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from unicorn import UC_HOOK_CODE, UC_PROT_ALL
from unicorn.unicorn import UcError
from unicorn.x86_const import UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_RSP

from diff_player_ground import BASE, CODE_FILE, CODE_VA, ROOT
from diff_player_glide import GlideEmu
from diff_player_jump import STATIC
from diff_player_roll_spindash import compare, run_emu, slot
from diff_player_state_air import Log

ROUTINES = {'carry': 0x1401db2d0, 'carried': 0x1401e69b0}
ALT = 0x1402c07f0
FLAG = 0x14285ab3c
DEFAULT_HB = 0x144000218
OTHER, HB, LAYER = 0x3e0000000, 0x3d0000000, 0x3f0000000
NULL = 2**62 + 1
STATES = [0x1ea160, 0x1e63a0, 0x1e74e0, 0x1eb2f0, 0x1eba50, 0x1e69b0, 0x1e69b0, 0x1e80b0, 0x1e8540, 0x1ebb40, 0]
CTYPE = {'i': 'std::int32_t', 'B': 'std::uint8_t', 'H': 'std::uint16_t', 'Q': 'std::uint64_t'}
LAYOUT = [('x', 'i', 0x8), ('y', 'i', 0xc), ('vx', 'i', 0x18), ('vy', 'i', 0x1c), ('on_ground', 'i', 0x50),
          ('flags', 'B', 0x56), ('collision_layers', 'B', 0x58), ('collision_plane', 'B', 0x59),
          ('collision_mode', 'B', 0x5a), *slot('state', 0xf0), *slot('slot_100', 0x100), *slot('slot_110', 0x110),
          ('frame_id', 'i', 0x140), ('animation', 'H', 0x144), ('anim_speed', 'H', 0x148), ('ani_frames', 'H', 0x190),
          ('field_1ac', 'i', 0x1ac), ('field_1b0', 'i', 0x1b0), ('underwater', 'i', 0x1dc), ('jumping', 'i', 0x1f0),
          ('jump_offset', 'i', 0x214), ('field_21c', 'i', 0x21c), ('field_26c', 'i', 0x26c), ('field_270', 'i', 0x270),
          ('input_down', 'i', 0x2ac), ('jump_press', 'i', 0x2b8), ('ability_timer', 'i', 0x2c4),
          ('carry_cooldown', 'i', 0x2e8), ('carry_x', 'i', 0x2ec), ('carry_y', 'i', 0x2f0), ('field_2f4', 'i', 0x2f4)]
N = len(LAYOUT)


def io(var, base):
    get = '\n'.join(f'    {var}.{n} = ({CTYPE[f]})v[{base + i}];' for i, (n, f, _) in enumerate(LAYOUT))
    put = '\n'.join(f'    v[{base + i}] = (long long){var}.{n};' for i, (n, _, _) in enumerate(LAYOUT))
    return get, put


PG, PP = io('p', 0)
OG, OP = io('o', N)
WRAPPER = r'''
#include "player_carry.hpp"
using namespace s3k_player;
struct Log { int n; long long e[16][5]; };
static void add(Log* l, long long a, long long b, long long c, long long d, long long e) {
    if (l->n < 16) { long long* x = l->e[l->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; x[4]=e; }
    ++l->n;
}
static long long pack(const Hitbox* h) {
    if (!h) return (1LL << 62) + 1;
    return (long long)((unsigned long long)(std::uint16_t)h->left | (unsigned long long)(std::uint16_t)h->top << 16 |
                       (unsigned long long)(std::uint16_t)h->right << 32 | (unsigned long long)(std::uint16_t)h->bottom << 48);
}
static std::int32_t wrap(long long v) { return (std::int32_t)(std::uint32_t)(unsigned long long)v; }
struct Eng {
    Log* log; const int* sc; CarryPlayer* ents[2]; Hitbox hb[5]; TileLayer layer; int moves;
    int id(const CarryPlayer& p) { return &p == ents[0] ? 0 : 1; }
    void set_animation(CarryPlayer& p, std::uint16_t af, std::uint16_t a, bool force, std::int32_t frame) {
        add(log, 1, af, a, force, frame);
        if (p.animation != a || force) {
            p.animation = a; p.frame_id = frame; p.anim_speed = (std::uint16_t)((a * 37 + 5) & 0xff);
        }
    }
    std::int32_t play_sfx(std::uint16_t sfx) { add(log, 3, sfx, 0, 0xff, 0); return 0; }
    const Hitbox* get_hitbox(CarryPlayer& p, std::uint8_t i) {
        const int k = 2 * id(p) + i;
        add(log, 30, id(p), i, 0, 0);
        return sc[10 + k] ? nullptr : &hb[k];
    }
    const Hitbox* default_hitbox() { return &hb[4]; }
    TileLayer& tile_layer(std::uint16_t i) { add(log, 37, i, 0, 0, 0); return layer; }
    void moved(CarryPlayer& p) {
        const int* m = sc + 14 + 4 * (moves++ & 1);
        p.x = wrap((long long)p.x + p.vx + m[0]); p.y = wrap((long long)p.y + p.vy + m[1]);
        p.vx = m[0]; p.vy = m[1];
        p.on_ground = m[2]; p.collision_mode = (std::uint8_t)m[3];
    }
    void process_object_movement(CarryPlayer& p, const Hitbox* o, const Hitbox* i) {
        add(log, 35, id(p), pack(o), pack(i), 0); moved(p);
    }
    void process_object_movement_alt(CarryPlayer& p, CarryPlayer& owner, const Hitbox* o, const Hitbox* i) {
        add(log, 36, id(p) * 2 + id(owner), pack(o), pack(i), 0); moved(p);
    }
    CarryPlayer& player_entity(std::uint16_t s) { add(log, 32, s, 0, 0, 0); return *ents[1]; }
};
extern "C" void step(int which, long long* v, const int* sc, const short* hbs, Log* log) {
    CarryPlayer p, o;
%s
%s
    Eng e{log, sc, {&p, &o}, {}, {}, 0};
    for (int k = 0; k < 5; ++k) { e.hb[k].left = hbs[4*k]; e.hb[k].top = hbs[4*k+1]; e.hb[k].right = hbs[4*k+2]; e.hb[k].bottom = hbs[4*k+3]; }
    e.layer.offset_x = sc[22]; e.layer.offset_y = sc[23];
    CarryScene s;
    s.floor_mode = (unsigned char)sc[0]; s.zone_254 = (unsigned)sc[1]; s.zone_246 = (unsigned short)sc[2];
    s.alt_movement = sc[3] != 0; s.sfx_jump = (unsigned short)sc[4]; s.sfx_grab = (unsigned short)sc[5];
    if (which == 0) tails_carry(p, o, s, e);
    else state_carried(p, s, e);
%s
%s
    v[2 * %d] = e.layer.offset_x; v[2 * %d + 1] = e.layer.offset_y;
}
''' % (PG, OG, PP, OP, N, N)


def build_lib(tmp):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(WRAPPER)
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-fwrapv', '-Wall', '-Wextra', '-Werror', '-shared',
                    '-fPIC', f'-I{ROOT}', str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    dll.step.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.c_longlong), ctypes.POINTER(ctypes.c_int),
                         ctypes.POINTER(ctypes.c_short), ctypes.POINTER(Log)]
    return dll


def s32(v):
    return (v + 2**31) % 2**32 - 2**31


def pack(h):
    u = (h[0] & 0xffff) | (h[1] & 0xffff) << 16 | (h[2] & 0xffff) << 32 | (h[3] & 0xffff) << 48
    return u - 2**64 if u >= 2**63 else u


class CarryEmu(GlideEmu):
    def __init__(self, exe):
        super().__init__(exe)
        mu = self.mu
        data = Path(exe).read_bytes()
        for lo in (0x1401db000, 0x1401e6000, 0x1402c0000):
            try:
                mu.mem_map(lo, 0x1000, UC_PROT_ALL)
                mu.mem_write(lo, data[CODE_FILE + lo - CODE_VA:CODE_FILE + lo + 0x1000 - CODE_VA])
            except UcError:
                pass   # already mapped by a base class
        try:
            mu.mem_map(FLAG & ~0xfff, 0x1000, UC_PROT_ALL)
        except UcError:
            pass
        for va in (OTHER, HB, LAYER):
            mu.mem_map(va, 0x1000, UC_PROT_ALL)
        mu.mem_write(ALT, b'\xc3')
        mu.hook_add(UC_HOOK_CODE, self.on_alt, begin=ALT, end=ALT)
        self.hb, self.layer, self.move, self.entity = (self.STUBS + 0x140, self.STUBS + 0x148,
                                                       self.STUBS + 0x150, self.STUBS + 0x158)
        for va, off in ((self.hb, 0x3b0), (self.layer, 0x3d8), (self.move, 0x440), (self.entity, 0x38)):
            mu.mem_write(self.API + off, struct.pack('<Q', va))
            mu.mem_write(va, b'\xc3')
        mu.hook_add(UC_HOOK_CODE, self.on_carry_api, begin=self.hb, end=self.entity)
        self.sc, self.moves = [0] * 24, 0

    def ent(self, addr):
        assert addr in (self.PLAYER, OTHER), hex(addr)
        return 0 if addr == self.PLAYER else 1

    def hbox(self, addr):
        return NULL if addr == 0 else pack(struct.unpack('<hhhh', bytes(self.mu.mem_read(addr, 8))))

    def moved(self, mu, addr):
        m = self.sc[14 + 4 * (self.moves & 1):18 + 4 * (self.moves & 1)]
        self.moves += 1
        x, y = struct.unpack('<ii', bytes(mu.mem_read(addr + 8, 8)))
        vx, vy = struct.unpack('<ii', bytes(mu.mem_read(addr + 0x18, 8)))
        mu.mem_write(addr + 8, struct.pack('<ii', s32(x + vx + m[0]), s32(y + vy + m[1])))
        mu.mem_write(addr + 0x18, struct.pack('<ii', m[0], m[1]))
        mu.mem_write(addr + 0x50, struct.pack('<i', m[2]))
        mu.mem_write(addr + 0x5a, bytes([m[3] & 0xff]))

    def on_carry_api(self, mu, address, size, _):
        rcx = mu.reg_read(UC_X86_REG_RCX)
        if address == self.hb:
            e, i = self.ent(rcx - 0x138), mu.reg_read(UC_X86_REG_RDX) & 0xff
            self.log.append((30, e, i, 0, 0))
            mu.reg_write(UC_X86_REG_RAX, 0 if self.sc[10 + 2 * e + i] else HB + 8 * (2 * e + i))
        elif address == self.layer:
            self.log.append((37, rcx & 0xffff, 0, 0, 0))
            mu.reg_write(UC_X86_REG_RAX, LAYER)
        elif address == self.move:
            self.log.append((35, self.ent(rcx), self.hbox(mu.reg_read(UC_X86_REG_RDX)), self.hbox(mu.reg_read(UC_X86_REG_R8)), 0))
            self.moved(mu, rcx)
        else:
            self.log.append((32, rcx & 0xffff, 0, 0, 0))
            mu.reg_write(UC_X86_REG_RAX, OTHER)

    def on_alt(self, mu, address, size, _):
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        owner = self.ent(rdx - 0x138)
        sp = mu.reg_read(UC_X86_REG_RSP)
        assert struct.unpack('<Q', bytes(mu.mem_read(sp + 0x28, 8)))[0] == rdx - 0x138 + 0x60
        self.log.append((36, self.ent(rcx) * 2 + owner, self.hbox(mu.reg_read(UC_X86_REG_R8)),
                         self.hbox(mu.reg_read(UC_X86_REG_R9)), 0))
        self.moved(mu, rcx)


def pack_entity(v):
    raw = bytearray(0x400)
    for n, f, off in LAYOUT:
        x = v[n]
        if n.endswith('callback') and x:
            x += BASE
        struct.pack_into('<' + f, raw, off, x if f == 'i' else x & ((1 << 8 * struct.calcsize(f)) - 1))
    return bytes(raw)


def unpack_entity(raw):
    out = {}
    for n, f, off in LAYOUT:
        x = struct.unpack_from('<' + f, raw, off)[0]
        out[n] = x - BASE if n.endswith('callback') and x else x
    return out


def rnd_entity(r, near=None):
    v = dict(x=r.randint(-2**31, 2**31 - 1), y=r.randint(-2**31, 2**31 - 1),
             vx=r.randint(-0x100000, 0x100000), vy=r.choice([0, 0, 1, -1, r.randint(-0x100000, 0x100000)]),
             on_ground=r.choice([0, 0, 1, 2]), flags=r.randint(0, 255), collision_layers=r.randint(0, 255),
             collision_plane=r.randint(0, 255), collision_mode=r.choice([0, 0, 1, 2, 2, 3]),
             frame_id=r.randint(-2, 9), animation=r.choice([0x23, 15, 15, 0x1e, 0, r.randint(0, 0x60)]),
             anim_speed=r.randint(0, 0xffff), ani_frames=r.randint(0, 0xffff), field_1ac=r.randint(-5, 500),
             field_1b0=r.randint(-5, 5), underwater=r.choice([0, 0, 1, 2]), jumping=r.randint(-1, 2),
             jump_offset=r.choice([0, 0x50000, -0x50000, r.randint(-0x100000, 0x100000)]), field_21c=r.randint(0, 15),
             field_26c=r.randint(-2**31, 2**31 - 1), field_270=r.randint(-2**31, 2**31 - 1),
             input_down=r.choice([0, 0, 1, 2]), jump_press=r.choice([0, 1, 1, 2]), ability_timer=r.randint(-2, 3),
             carry_cooldown=r.choice([0, 0, 1, 2, -1, 30, 60]), carry_x=r.randint(-3, 3), carry_y=r.randint(-9, 9),
             field_2f4=r.randint(-3, 3))
    for name in ('state', 'slot_100', 'slot_110'):
        v.update({name + '.callback': r.choice(STATES), name + '.timer': r.choice([0, 2, -1]),
                  name + '.priority': r.choice([0, 0, 0, 1, 0xff])})
    if near is not None:   # place the leader within reach of Tails' hand
        hang = r.choice([0x1c0000, -0x1c0000, 0x1c0000 + near['jump_offset'], -0x1c0000 - near['jump_offset'], 0])
        v['x'] = s32(near['x'] + r.choice([0, 0xbffff, -0xbffff, 0xc0000, -0xc0000, r.randint(-0xd0000, 0xd0000)]))
        v['y'] = s32(near['y'] + hang + r.choice([0, 0xbffff, -0xbffff, 0xc0000, -0xc0000, r.randint(-0xd0000, 0xd0000)]))
        if r.random() < 0.6:
            v.update(on_ground=0, input_down=0, **{'state.callback': r.choice(STATES[:6]), 'state.priority': 0})
    return v


def main(exe, iterations):
    r = random.Random(0x43415252)
    emu = CarryEmu(exe)
    names = list(ROUTINES)
    bad = {n: 0 for n in names}
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        for it in range(2 * iterations):
            which = it % 2
            p = rnd_entity(r)
            if which == 0 and r.random() < 0.7:
                p['carry_cooldown'] = r.choice([0, 1])
            o = rnd_entity(r, p if which == 0 else None)
            if which == 1 and r.random() < 0.6:
                p['state.callback'], p['state.priority'] = 0x1e69b0, 0
                p['field_2f4'] = p['carry_x']
            fm = r.choice([0, 0, 1, 2, 2, 3])
            sc = [fm, r.choice([0, 0, r.randint(0, 255)]), r.randint(0, 0xffff), r.choice([0, 0, 1]),
                  r.randint(0, 0xffff), r.randint(0, 0xffff), 0, 0, 0, 0,
                  *[int(r.random() < 0.15) for _ in range(4)],
                  *[r.choice([0, r.randint(-0x80000, 0x80000)]), r.choice([0, r.randint(-0x80000, 0x80000)]),
                    r.choice([0, 1, 1, 2]), r.choice([0, 0, 2, 1, 3])] * 1,
                  *[r.choice([0, r.randint(-0x80000, 0x80000)]), r.choice([0, r.randint(-0x80000, 0x80000)]),
                    r.choice([0, 1, 1, 2]), r.choice([0, 0, 2, 1, 3])],
                  r.randint(-99, 99), r.randint(-99, 99)]
            hbs = [r.randint(-0x8000, 0x7fff) for _ in range(20)]
            emu.sc, emu.moves = sc, 0

            def pre(mu):
                mu.reg_write(UC_X86_REG_RDX, OTHER)
                mu.mem_write(OTHER, pack_entity(o))
                mu.mem_write(HB, struct.pack('<16h', *hbs[:16]))
                mu.mem_write(DEFAULT_HB, struct.pack('<4h', *hbs[16:]))
                mu.mem_write(LAYER + 0xc, struct.pack('<ii', sc[22], sc[23]))
                mu.mem_write(FLAG, bytes([sc[3]]))
                mu.mem_write(emu.ZONE + 0x246, struct.pack('<H', sc[2]))
                mu.mem_write(emu.ZONE + 0x254, struct.pack('<I', sc[1]))
                mu.mem_write(STATIC + 0x124c, struct.pack('<H', sc[4]))
                mu.mem_write(STATIC + 0x1262, struct.pack('<H', sc[5]))
            extra = {}

            def post(mu):
                extra['other'] = unpack_entity(bytes(mu.mem_read(OTHER, 0x400)))
                extra['layer'] = struct.unpack('<ii', bytes(mu.mem_read(LAYER + 0xc, 8)))
            want = run_emu(emu, ROUTINES[names[which]], LAYOUT, p, fm, 0, pre=pre, post=post)
            want.update(other=extra['other'], layer=extra['layer'])
            log = Log()
            arr = (ctypes.c_longlong * (2 * N + 2))(*[p[n] for n, _, _ in LAYOUT], *[o[n] for n, _, _ in LAYOUT], 0, 0)
            dll.step(which, arr, (ctypes.c_int * len(sc))(*sc), (ctypes.c_short * 20)(*hbs), ctypes.byref(log))
            mask = lambda k, f: arr[k] & ((1 << 64) - 1) if f == 'Q' else arr[k]
            got = {n: mask(k, f) for k, (n, f, _) in enumerate(LAYOUT)}
            got['calls'] = [tuple(log.e[k]) for k in range(min(log.n, 16))]
            got['other'] = {n: mask(N + k, f) for k, (n, f, _) in enumerate(LAYOUT)}
            got['layer'] = (arr[2 * N], arr[2 * N + 1])
            compare(bad, names[which], p, want, got)
        for name, b in bad.items():
            print(f'routine {name}: {iterations - b}/{iterations} identical')
        return 1 if any(bad.values()) else 0


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 50000))
