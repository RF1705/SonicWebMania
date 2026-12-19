#!/usr/bin/env python3
"""Differential test of player_badnik.hpp against the original Player_CheckBadnikTouch.

Runs Player_CheckBadnikTouch 0x1dffe0 (and through it the hammer check 0x09d600) of your local
SonicOrigins.exe in the Unicorn emulator together with the original engine Touch check
(+0x410), with stubs for the other engine calls (on-screen test +0x88, the active-entity
iterator +0x18 and its break +0x28, GetHitbox +0x3b0, GetEntitySlot +0x40, GetEntity +0x38).
Random players (Amy and others, hammer animations, ghost, hitbox override, the super forms),
badniks, Shield entities (insta-shield or not), Amy's hammer objects with hit lists, super
flickies, the Zone's class list and its 128 super flicky targets are compared field by field
with the core, together with the return value and the order and arguments of the engine calls.

    python3 diff_player_badnik.py /path/to/SonicOrigins.exe [iterations]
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
from unicorn.x86_const import (UC_X86_REG_R8, UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_RIP,
                               UC_X86_REG_RSP)

from diff_object_collision import FIELDS, entity, hitbox, s32

ROOT = Path(__file__).resolve().parent
CODE_VA, CODE_FILE, BASE = 0x140001000, 0x600, 0x140000000
CODE = ((0x14009d000, 0x14009e000), (0x1400e1000, 0x1400e5000), (0x1401df000, 0x1401e1000))
ENTRY = 0x1401dffe0
INSTA, FLICKY_ATTACK = BASE + 0x1f3ac0, BASE + 0x317bf0
OBJ = 0x300000000               # entities, 0x1000 apart
API, STUBS, STATIC, SHIELD_ST, HAMMER_ST, FLICKY_ST, ZONE, HB = (0x310000000, 0x320000000, 0x330000000, 0x331000000,
                                                                 0x332000000, 0x333000000, 0x340000000, 0x350000000)
DEF_HB = 0x144000218
STACK, DONE = 0x7ff00000, 0x360000000
N_HAMMER, N_FLICKY, N_GENERIC = 3, 4, 4
PLAYER, BADNIK, SHIELD = 0, 1, 2
HAMMER0, FLICKY0, GENERIC0 = 3, 3 + N_HAMMER, 3 + N_HAMMER + N_FLICKY
N_OBJ = GENERIC0 + N_GENERIC
OBJ_INTS = 49
# hitboxes: 0 badnik, 1 override, 2 player id 0, 3 player id 2, 4 default, 5 insta, 6 flicky, 7.. hammers
N_HB = 7 + N_HAMMER

WRAPPER = r'''
#include "player_badnik.hpp"
using namespace s3k_player_badnik;
struct Log { int n; long long e[64][3]; };
static void add(Log* l, long long a, long long b, long long c) {
    if (l->n < 64) { long long* x = l->e[l->n]; x[0]=a; x[1]=b; x[2]=c; }
    ++l->n;
}
enum { N_HAMMER = %d, N_FLICKY = %d, N_GENERIC = %d, HAMMER0 = 3, FLICKY0 = 3 + N_HAMMER, GENERIC0 = FLICKY0 + N_FLICKY,
       N_OBJ = GENERIC0 + N_GENERIC, N_HB = 7 + N_HAMMER };
static Entity objs[N_OBJ];
static Hitbox boxes[N_HB];
static bool hb_null[N_HB];
static const Entity* player_e = nullptr;
static int obj_index(const Entity* e) { return e == player_e ? 0 : (int)(e - objs); }
struct Eng {
    Log* log; const int* g;
    // g: 0 on screen, 1 badnik slot, 2 hammer class, 3 flicky class, 4.. generic slots (N_GENERIC), then shield slot
    bool on_screen(const Entity& e) { add(log, 1, obj_index(&e), 0); return g[0] != 0; }
    bool next(std::uint16_t cls, Entity*& cur) {
        add(log, 2, cls, cur ? obj_index(cur) : -1);
        int lo = 0, n = 0;
        if (cls == (std::uint16_t)g[2]) { lo = HAMMER0; n = N_HAMMER; }
        else if (cls == (std::uint16_t)g[3]) { lo = FLICKY0; n = N_FLICKY; }
        int i = cur ? obj_index(cur) - lo + 1 : 0;
        if (i >= n) return false;
        cur = &objs[lo + i];
        return true;
    }
    void break_loop() { add(log, 3, 0, 0); }
    Hitbox* get_hitbox(const Entity& e, std::uint8_t id) {
        int o = obj_index(&e);
        add(log, 4, o, id);
        int k = o == 0 ? (id == 2 ? 3 : 2) : 7 + (o - HAMMER0);
        return hb_null[k] ? nullptr : &boxes[k];
    }
    std::uint16_t entity_slot(const Entity& e) { add(log, 5, obj_index(&e), 0); return (std::uint16_t)g[1]; }
    Entity* get_entity(std::uint16_t slot) {
        add(log, 6, slot, 0);
        if (slot == (std::uint16_t)g[4 + N_GENERIC]) return &objs[2];
        for (int i = 0; i < N_GENERIC; ++i) if (slot == (std::uint16_t)g[4 + i]) return &objs[GENERIC0 + i];
        return &objs[GENERIC0 + N_GENERIC - 1];
    }
};
static void load(Entity& e, const int* v) {
    ObjectEntity& b = e.body;
    b.x = v[0]; b.y = v[1]; b.vx = v[2]; b.vy = v[3]; b.angle = v[4]; b.ground_vel = v[5];
    b.tile_collisions = v[6]; b.on_ground = v[7]; b.direction = (unsigned char)v[8]; b.collision_mode = (unsigned char)v[9];
    e.class_id = (std::uint16_t)v[10];
    e.state_60 = v[11] == 1 ? STATE_FLICKY_ATTACK : v[11] ? 0x123456 : 0;
    e.state_68 = v[12] == 1 ? STATE_INSTA_SHIELD : v[12] ? 0x123456 : 0;
    e.hit_count = v[13];
    for (int i = 0; i < 32; ++i) e.hit_list[i] = (std::uint16_t)v[14 + i];
    e.flicky_timer = v[46]; e.flicky_target = v[47]; e.flicky_c8 = v[48];
}
static void store(const Entity& e, int* v) {
    const ObjectEntity& b = e.body;
    v[0] = b.x; v[1] = b.y; v[2] = b.vx; v[3] = b.vy; v[4] = b.angle; v[5] = b.ground_vel;
    v[6] = b.tile_collisions; v[7] = b.on_ground; v[8] = b.direction; v[9] = b.collision_mode;
    v[10] = e.class_id; v[13] = e.hit_count;
    for (int i = 0; i < 32; ++i) v[14 + i] = e.hit_list[i];
    v[46] = e.flicky_timer; v[47] = e.flicky_target; v[48] = e.flicky_c8;
}
// pl: animation, player id, override set, character, halve, hyper, ghost
// ctx: player count, shield class, has hammer, has flicky, class count, classes (8 x 4)
// tg: 128 x 10 (slot, class, active, hitbox 4, x, y, field_1c)
extern "C" int run(int* ov, short* hb, int* hbn, int* pl, int* ctx, int* tg, int* g, Log* log) {
    for (int i = 0; i < N_OBJ; ++i) objs[i] = Entity(), load(objs[i], ov + i * %d);
    for (int i = 0; i < N_HB; ++i) { boxes[i] = {hb[i*4], hb[i*4+1], hb[i*4+2], hb[i*4+3]}; hb_null[i] = hbn[i] != 0; }
    Player p;
    p.e = objs[0];
    player_e = &p.e;
    p.animation = (std::uint16_t)pl[0]; p.player_id = (std::uint16_t)pl[1]; p.hitbox_override = pl[2] ? &boxes[1] : nullptr;
    p.character_id = pl[3]; p.halve_insta = pl[4]; p.hyper = pl[5]; p.is_ghost = pl[6];
    static BadnikClass classes[8];
    static Target targets[128];
    for (int i = 0; i < 8; ++i) classes[i] = {(std::uint16_t)ctx[5 + i*4], ctx[6 + i*4], ctx[7 + i*4], ctx[8 + i*4]};
    for (int i = 0; i < 128; ++i) {
        const int* t = tg + i * 10;
        targets[i].slot = t[0]; targets[i].class_id = (std::uint16_t)t[1]; targets[i].active = t[2];
        targets[i].hitbox = {(short)t[3], (short)t[4], (short)t[5], (short)t[6]};
        targets[i].x = t[7]; targets[i].y = t[8]; targets[i].field_1c = (std::uint16_t)t[9];
    }
    Context c;
    c.player_count = (std::uint16_t)ctx[0]; c.shield_class = (std::uint16_t)ctx[1];
    c.insta_hitbox = boxes[5]; c.default_hitbox = &boxes[4];
    c.has_hammer_class = ctx[2] != 0; c.hammer_class = (std::uint16_t)g[2];
    c.has_flicky_class = ctx[3] != 0; c.flicky_class = (std::uint16_t)g[3]; c.flicky_hitbox = &boxes[6];
    c.class_count = (std::int16_t)ctx[4]; c.classes = classes; c.targets = targets;
    Eng e{log, g};
    const int r = check_badnik_touch(p, objs[1], hbn[0] ? nullptr : &boxes[0], c, e) ? 1 : 0;
    objs[0] = p.e;
    for (int i = 0; i < N_OBJ; ++i) store(objs[i], ov + i * %d);
    for (int i = 0; i < N_HB; ++i) { hb[i*4] = boxes[i].left; hb[i*4+1] = boxes[i].top; hb[i*4+2] = boxes[i].right; hb[i*4+3] = boxes[i].bottom; }
    for (int i = 0; i < 128; ++i) {
        int* t = tg + i * 10;
        t[0] = targets[i].slot; t[1] = targets[i].class_id; t[2] = targets[i].active;
        t[3] = targets[i].hitbox.left; t[4] = targets[i].hitbox.top; t[5] = targets[i].hitbox.right; t[6] = targets[i].hitbox.bottom;
        t[7] = targets[i].x; t[8] = targets[i].y; t[9] = targets[i].field_1c;
    }
    return r;
}
''' % (N_HAMMER, N_FLICKY, N_GENERIC, OBJ_INTS, OBJ_INTS)


class Log(ctypes.Structure):
    _fields_ = [('n', ctypes.c_int), ('e', (ctypes.c_longlong * 3) * 64)]


def build_lib(tmp):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(WRAPPER)
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-fwrapv', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC',
                    f'-I{ROOT}', str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    ip = ctypes.POINTER(ctypes.c_int)
    dll.run.argtypes = [ip, ctypes.POINTER(ctypes.c_short), ip, ip, ip, ip, ip, ctypes.POINTER(Log)]
    dll.run.restype = ctypes.c_int
    return dll


def obj_va(i):
    return OBJ + i * 0x1000


def kind_of(i):
    if HAMMER0 <= i < FLICKY0:
        return 'hammer'
    if FLICKY0 <= i < GENERIC0:
        return 'flicky'
    return 'plain'


class BadnikEmu:
    STUB = dict(screen=STUBS, next=STUBS + 0x10, brk=STUBS + 0x20, hitbox=STUBS + 0x30, slot=STUBS + 0x40,
                entity=STUBS + 0x50)

    def __init__(self, exe):
        data = Path(exe).read_bytes()
        mu = self.mu = Uc(UC_ARCH_X86, UC_MODE_64)
        for lo, hi in CODE:
            mu.mem_map(lo, hi - lo, UC_PROT_ALL)
            mu.mem_write(lo, data[CODE_FILE + lo - CODE_VA:CODE_FILE + hi - CODE_VA])
        for va in (0x1428bd000, 0x142e70000, 0x143db5000, 0x143fba000, 0x144000000):
            mu.mem_map(va, 0x1000, UC_PROT_ALL)
        mu.mem_map(OBJ, 0x1000 * N_OBJ, UC_PROT_ALL)
        for va, size in ((API, 0x1000), (STUBS, 0x1000), (STATIC, 0x2000), (SHIELD_ST, 0x1000), (HAMMER_ST, 0x1000),
                         (FLICKY_ST, 0x1000), (ZONE, 0x3000), (HB, 0x1000), (DONE, 0x1000), (STACK - 0x10000, 0x20000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        mu.mem_write(0x142e70150, struct.pack('<Q', API))
        mu.mem_write(0x143db5958, struct.pack('<Q', STATIC))
        mu.mem_write(0x143db5a70, struct.pack('<Q', SHIELD_ST))
        mu.mem_write(0x143db5ce0, struct.pack('<Q', ZONE))
        for off, name in ((0x88, 'screen'), (0x18, 'next'), (0x28, 'brk'), (0x3b0, 'hitbox'), (0x40, 'slot'),
                          (0x38, 'entity')):
            mu.mem_write(API + off, struct.pack('<Q', self.STUB[name]))
        mu.mem_write(API + 0x410, struct.pack('<Q', 0x1400e3f90))
        mu.mem_write(STUBS, b'\xc3' * 0x60)
        mu.mem_write(DONE, b'\xc3')
        mu.hook_add(UC_HOOK_CODE, self.on_stub, begin=STUBS, end=STUBS + 0x60)

    def hb_va(self, k):
        return HB + k * 8

    def on_stub(self, mu, address, size, _):
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        g = self.g
        idx = lambda va: (va - OBJ) // 0x1000
        if address == self.STUB['screen']:
            assert (rcx - OBJ) % 0x1000 == 8 and struct.unpack('<Q', bytes(mu.mem_read(rdx, 8)))[0] == 0
            self.log.append((1, idx(rcx), 0))
            mu.reg_write(UC_X86_REG_RAX, 1 if g[0] else 0)
        elif address == self.STUB['next']:
            cls = rcx & 0xffff
            cur = struct.unpack('<Q', bytes(mu.mem_read(rdx, 8)))[0]
            self.log.append((2, cls, idx(cur) if cur else -1))
            lo, n = 0, 0
            if cls == g[2] & 0xffff:
                lo, n = HAMMER0, N_HAMMER
            elif cls == g[3] & 0xffff:
                lo, n = FLICKY0, N_FLICKY
            i = idx(cur) - lo + 1 if cur else 0
            if i >= n:
                mu.reg_write(UC_X86_REG_RAX, 0)
            else:
                mu.mem_write(rdx, struct.pack('<Q', obj_va(lo + i)))
                mu.reg_write(UC_X86_REG_RAX, 1)
        elif address == self.STUB['brk']:
            self.log.append((3, 0, 0))
        elif address == self.STUB['hitbox']:
            o = idx(rcx)
            off = rcx - obj_va(o)
            ident = rdx & 0xff
            assert off == (0x138 if o == 0 else 0x70)
            self.log.append((4, o, ident))
            k = (3 if ident == 2 else 2) if o == 0 else 7 + o - HAMMER0
            mu.reg_write(UC_X86_REG_RAX, 0 if self.hbn[k] else self.hb_va(k))
        elif address == self.STUB['slot']:
            assert (rcx - OBJ) % 0x1000 == 0
            self.log.append((5, idx(rcx), 0))
            mu.reg_write(UC_X86_REG_RAX, 0xbeef0000 | (g[1] & 0xffff))
        else:
            slot = rcx & 0xffff
            self.log.append((6, slot, 0))
            o = GENERIC0 + N_GENERIC - 1
            if slot == g[4 + N_GENERIC] & 0xffff:
                o = SHIELD
            else:
                for i in range(N_GENERIC):
                    if slot == g[4 + i] & 0xffff:
                        o = GENERIC0 + i
                        break
            mu.reg_write(UC_X86_REG_RAX, obj_va(o))

    def put_obj(self, i, v):
        mu, va = self.mu, obj_va(i)
        mu.mem_write(va, bytes(0x400))
        for (off, f), x in zip(FIELDS, v[:10]):
            mu.mem_write(va + off, struct.pack('<' + f, x))
        mu.mem_write(va + 0x3e, struct.pack('<H', v[10]))
        k = kind_of(i)
        if k == 'flicky':
            mu.mem_write(va + 0x60, struct.pack('<Q', [0, FLICKY_ATTACK, 0x123456][v[11]]))
            mu.mem_write(va + 0xc0, struct.pack('<iii', v[46], v[47], v[48]))
        elif k == 'hammer':
            mu.mem_write(va + 0x98, struct.pack('<32H', *v[14:46]))
            mu.mem_write(va + 0xd8, struct.pack('<i', v[13]))
        if i == SHIELD:
            mu.mem_write(va + 0x68, struct.pack('<Q', [0, INSTA, 0x123456][v[12]]))

    def get_obj(self, i, v):
        mu, va = self.mu, obj_va(i)
        out = list(v)
        for j, ((off, f), _) in enumerate(zip(FIELDS, v[:10])):
            x = struct.unpack('<' + f, bytes(mu.mem_read(va + off, struct.calcsize(f))))[0]
            out[j] = x
        out[10] = struct.unpack('<H', bytes(mu.mem_read(va + 0x3e, 2)))[0]
        k = kind_of(i)
        if k == 'flicky':
            out[46:49] = struct.unpack('<iii', bytes(mu.mem_read(va + 0xc0, 12)))
        elif k == 'hammer':
            out[14:46] = struct.unpack('<32H', bytes(mu.mem_read(va + 0x98, 64)))
            out[13] = struct.unpack('<i', bytes(mu.mem_read(va + 0xd8, 4)))[0]
        return out

    def run(self, ov, hb, hbn, pl, ctx, tg, g):
        mu = self.mu
        self.g, self.hbn, self.log = g, hbn, []
        for i in range(N_OBJ):
            self.put_obj(i, ov[i])
        p = obj_va(PLAYER)
        mu.mem_write(p + 0x144, struct.pack('<H', pl[0]))
        mu.mem_write(p + 0x196, struct.pack('<H', pl[1]))
        mu.mem_write(p + 0x198, struct.pack('<Q', self.hb_va(1) if pl[2] else 0))
        mu.mem_write(p + 0x1a8, struct.pack('<i', pl[3]))
        mu.mem_write(p + 0x1e8, struct.pack('<i', pl[4]))
        mu.mem_write(p + 0x3a4, struct.pack('<i', pl[5]))
        mu.mem_write(p + 0x304, struct.pack('<i', pl[6]))
        for k in range(N_HB):
            mu.mem_write(self.hb_va(k), struct.pack('<4h', *hb[k * 4:k * 4 + 4]))
        mu.mem_write(DEF_HB, struct.pack('<4h', *hb[16:20]))
        mu.mem_write(STATIC + 0x1174, struct.pack('<H', ctx[0]))
        mu.mem_write(STATIC + 0x115c, struct.pack('<4h', *hb[20:24]))
        mu.mem_write(SHIELD_ST, struct.pack('<H', ctx[1]))
        mu.mem_write(HAMMER_ST, struct.pack('<H', g[2]))
        mu.mem_write(0x1428bdcd0, struct.pack('<Q', HAMMER_ST if ctx[2] else 0))
        mu.mem_write(FLICKY_ST, struct.pack('<H', g[3]))
        mu.mem_write(FLICKY_ST + 0x10, struct.pack('<4h', *hb[24:28]))
        mu.mem_write(0x143fba590, struct.pack('<Q', FLICKY_ST if ctx[3] else 0))
        mu.mem_write(ZONE + 0x8a0, struct.pack('<h', ctx[4]))
        for i in range(8):
            mu.mem_write(ZONE + 0x8a4 + 16 * i, struct.pack('<HHiii', ctx[5 + 4 * i], 0x5a5a, *ctx[6 + 4 * i:9 + 4 * i]))
        for i in range(128):
            t = tg[i * 10:i * 10 + 10]
            mu.mem_write(ZONE + 0x10a4 + 32 * i, struct.pack('<iHHi4hiiHH', t[0], t[1], 0x5a5a, t[2], *t[3:7], t[7], t[8],
                                                             t[9], 0x5a5a))
        sp = STACK - 0x100
        mu.mem_write(sp, struct.pack('<Q', DONE) + bytes(0x40))
        mu.reg_write(UC_X86_REG_RSP, sp)
        mu.reg_write(UC_X86_REG_RCX, p)
        mu.reg_write(UC_X86_REG_RDX, obj_va(BADNIK))
        mu.reg_write(UC_X86_REG_R8, 0 if hbn[0] else self.hb_va(0))
        mu.emu_start(ENTRY, DONE, count=200000)
        if mu.reg_read(UC_X86_REG_RIP) != DONE:
            raise RuntimeError('emulation did not return')
        objs = [self.get_obj(i, ov[i]) for i in range(N_OBJ)]
        boxes = []
        for k in range(N_HB):
            boxes += struct.unpack('<4h', bytes(mu.mem_read(self.hb_va(k), 8)))
        targets = []
        for i in range(128):
            s, c, _, a, l, t, rr, b, x, y, f, _ = struct.unpack('<iHHi4hiiHH', bytes(mu.mem_read(ZONE + 0x10a4 + 32 * i, 32)))
            targets += [s, c, a, l, t, rr, b, x, y, f]
        return mu.reg_read(UC_X86_REG_RAX) & 0xff, objs, boxes, targets, self.log


def rnd_obj(r, base, near):
    v = entity(r, near, 3) + [r.randint(0, 0xffff), r.choice([0, 1, 1, 2]), r.choice([0, 1, 1, 2]),
                              r.choice([0, 0, 1, 3, 31, 32, -1]), *[r.randint(0, 0xffff) for _ in range(32)],
                              r.choice([0, 0, 0, 5]), r.choice([-1, 0, 1, 2, 3, r.randint(0, 127)]), r.randint(-3, 3)]
    return v


def main(exe, iterations):
    r = random.Random(0x4241444e)
    emu = BadnikEmu(exe)
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        for _ in range(iterations):
            base = [r.choice([0, r.randint(-0x7000, 0x7000)]) << 16, r.choice([0, r.randint(-0x7000, 0x7000)]) << 16]
            ov = [rnd_obj(r, base, base) for _ in range(N_OBJ)]
            badnik_class = r.randint(1, 0xfff0)
            ov[BADNIK][10] = badnik_class
            hammer_class, flicky_class = 0x7001, 0x7002
            hb = []
            for _ in range(N_HB):
                hb += hitbox(r)
            hbn = [0] * N_HB
            hbn[0] = r.random() < 0.03
            hbn[2] = r.random() < 0.1
            hbn[3] = r.random() < 0.2
            for k in range(7, N_HB):
                hbn[k] = r.random() < 0.1
            badnik_slot = r.choice([r.randint(0, 20), r.randint(0, 0xffff)])
            gen_slots = [r.choice([badnik_slot, r.randint(0, 40)]) for _ in range(N_GENERIC)]
            shield_class = r.randint(1, 0xffff)
            ctx = [r.choice([1, 2, 4]), shield_class, r.random() < 0.9, r.random() < 0.9,
                   r.choice([0, 1, 3, 8, 8, -1, -3])]
            for i in range(8):
                ctx += [r.choice([badnik_class, badnik_class, r.randint(0, 0xffff)]), r.choice([0, 0, 1]),
                        r.choice([0, 0, 1]), r.choice([0, 1, 1])]
            pl = [r.choice([0, 0x46, 0x47, 0x45, 0x48, r.randint(0, 0xffff)]), r.randint(0, 3), r.random() < 0.2,
                  r.choice([1, 2, 4, 8, 8]), r.choice([0, 0, 1]), r.choice([0, 0, 1, 2, 3, 3, 5]), r.random() < 0.08]
            if hbn[0]:   # the target table copies the badnik hitbox: the original needs one there
                pl[5] = 0
            g = [r.random() < 0.85, badnik_slot, hammer_class, flicky_class] + gen_slots
            g.append((ctx[0] + pl[1]) & 0xffff if r.random() < 0.7 else r.randint(0, 0xffff))
            ov[SHIELD][10] = r.choice([shield_class, shield_class, r.randint(0, 0xffff)])
            for i in range(N_GENERIC):
                ov[GENERIC0 + i][10] = r.choice([badnik_class, r.randint(0, 0xffff)])
            # hammers and flickies near the badnik some of the time
            for i in range(HAMMER0, GENERIC0):
                if r.random() < 0.5:
                    ov[i][0] = s32(ov[BADNIK][0] + r.randint(-40, 40) * 0x10000)
                    ov[i][1] = s32(ov[BADNIK][1] + r.randint(-40, 40) * 0x10000)
            for i in range(HAMMER0, FLICKY0):   # hit lists holding the badnik slot sometimes
                if r.random() < 0.3 and ov[i][13] > 0:
                    ov[i][14 + r.randrange(min(ov[i][13], 32))] = badnik_slot & 0xffff
            tg = []
            for i in range(128):
                if r.random() < 0.6:
                    t = [-1, 0, 0, 0, 0, 0, 0, 0, 0, 0xffff]
                else:
                    t = [r.choice([badnik_slot, *gen_slots, r.randint(0, 60)]), r.choice([badnik_class, r.randint(0, 0xffff)]),
                         r.choice([0, 1, 1]), *hitbox(r), r.randint(-2**31, 2**31 - 1), r.randint(-2**31, 2**31 - 1),
                         r.randint(0, 0xffff)]
                tg += t
            if r.random() < 0.08:   # a full table without the badnik, or with room only at the end
                for i in range(128):
                    if tg[i * 10] in (-1, badnik_slot):
                        tg[i * 10] = 0x10000 + i
                if r.random() < 0.5:
                    tg[127 * 10] = r.choice([-1, badnik_slot])
            for i in range(128):   # other negative slots are not free
                if tg[i * 10] == -1 and r.random() < 0.05:
                    tg[i * 10] = r.choice([-2, -0x8000])
            if r.random() < 0.5:   # flicky targets that are live
                for i in range(FLICKY0, GENERIC0):
                    k = r.randrange(128)
                    ov[i][47] = r.choice([k, -1, k])
                    tg[k * 10:k * 10 + 3] = [r.choice([badnik_slot, *gen_slots]), r.choice([badnik_class, ov[GENERIC0][10]]), 1]
                    if r.random() < 0.5:
                        tg[k * 10 + 7] = ov[BADNIK][0]
            if r.random() < 0.3:   # an attacking insta-shield, halved, with the badnik on its edge
                ov[SHIELD][10] = shield_class
                ov[SHIELD][12] = 1
                g[4 + N_GENERIC] = (ctx[0] + pl[1]) & 0xffff
                pl[4] = 1
                ov[PLAYER][8] = 0
                ov[BADNIK][8] = 0
                il = int(hb[20] / 2)
                ir = int(hb[22] / 2)
                if r.random() < 0.5:
                    ov[BADNIK][0] = s32(ov[PLAYER][0] + ((il - hb[2]) << 16) + r.choice([-0x10000, 0, 0x10000]))
                else:
                    ov[BADNIK][0] = s32(ov[PLAYER][0] + ((ir - hb[0]) << 16) + r.choice([-0x10000, 0, 0x10000]))
                ov[BADNIK][1] = ov[PLAYER][1]
            for i in range(N_OBJ):   # each state field exists only for its kind of entity
                if kind_of(i) != 'flicky':
                    ov[i][11] = 0
                if i != SHIELD:
                    ov[i][12] = 0
            want = emu.run(ov, hb, hbn, pl, ctx, tg, g)
            ovc = (ctypes.c_int * (N_OBJ * OBJ_INTS))(*[s32(x) for o in ov for x in o])
            hbc = (ctypes.c_short * (N_HB * 4))(*hb)
            hbnc = (ctypes.c_int * N_HB)(*hbn)
            plc = (ctypes.c_int * 7)(*pl)
            ctxc = (ctypes.c_int * len(ctx))(*ctx)
            tgc = (ctypes.c_int * (128 * 10))(*[s32(x) for x in tg])
            gc = (ctypes.c_int * len(g))(*g)
            log = Log()
            ret = dll.run(ovc, hbc, hbnc, plc, ctxc, tgc, gc, ctypes.byref(log))
            objs = []
            for i in range(N_OBJ):
                o = list(ovc[i * OBJ_INTS:(i + 1) * OBJ_INTS])
                o[8] &= 0xff
                o[9] &= 0xff
                o[10] &= 0xffff
                o[14:46] = [x & 0xffff for x in o[14:46]]
                k = kind_of(i)
                if k != 'flicky':
                    o[46:49] = ov[i][46:49]
                if k != 'hammer':
                    o[13:46] = ov[i][13:46]
                o[11:13] = ov[i][11:13]
                objs.append(o)
            targets = list(tgc)
            for i in range(128):
                targets[i * 10 + 1] &= 0xffff
                targets[i * 10 + 9] &= 0xffff
            got = (ret, objs, list(hbc), targets, ([tuple(log.e[i]) for i in range(min(log.n, 64))], log.n))
            want = (want[0], [[*o[:8], o[8] & 0xff, o[9] & 0xff, *o[10:]] for o in want[1]], *want[2:4],
                    (want[4][:64], len(want[4])))
            if got != want:
                bad += 1
                if bad <= 3:
                    parts = ['ret', 'objects', 'hitboxes', 'targets', 'calls']
                    for name, a, b in zip(parts, want, got):
                        if a != b:
                            if isinstance(a, list) and len(a) == len(b):
                                d = [(i, x, y) for i, (x, y) in enumerate(zip(a, b)) if x != y][:6]
                                print(f'MISMATCH {name} pl={pl} ctx={ctx[:5]} g={g}: {d}')
                            else:
                                print(f'MISMATCH {name} pl={pl}: want {a} got {b}')
        print(f'routine check_badnik_touch: {iterations - bad}/{iterations} identical')
        return 1 if bad else 0


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 100000))
