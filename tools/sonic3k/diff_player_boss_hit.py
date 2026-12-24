#!/usr/bin/env python3
"""Differential test of player_boss_hit.hpp against the original Player_CheckBossHit.

Runs Player_CheckBossHit 0x1dad10 (and through it the hammer hit-list check 0x09d950, the state slot setter
0x1400ad920 and the engine Touch +0x410) of your local SonicOrigins.exe in the Unicorn emulator, with stubs for the
other engine calls (GetEntitySlot +0x40, GetEntity +0x38, the active-entity iterator +0x18 and its break +0x28,
SetSpriteAnimation +0x388) and for Player_Hurt 0x1e3360. Random players (every character, attack animations, states
and their priorities, timers, super forms), bosses, Amy's hammers, super flickies, class lists and target tables are
compared field by field with the core, with the return value and the order and arguments of all calls.

    python3 diff_player_boss_hit.py /path/to/SonicOrigins.exe [iterations]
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

from diff_object_collision import FIELDS, entity, hitbox, s32

ROOT = Path(__file__).resolve().parent
CODE_VA, CODE_FILE, BASE = 0x140001000, 0x600, 0x140000000
CODE = ((0x14009d000, 0x14009e000), (0x1400ad000, 0x1400ae000), (0x1400e1000, 0x1400e5000), (0x1401da000, 0x1401e4000))
ENTRY, HURT, GIVE_LIFE = 0x1401dad10, 0x1401e3360, 0x1401e2d90
INSTA, FLICKY_ATTACK = BASE + 0x1f3ac0, BASE + 0x317bf0
OBJ = 0x300000000
API, STUBS, STATIC, ZONE, SCENE, HB, SETTINGS = (0x310000000, 0x320000000, 0x330000000, 0x340000000, 0x350000000,
                                                 0x370000000, 0x380000000)
ANIMAL_ST, EXPL_ST, SCORE_ST, HAMMER_ST, FLICKY_ST = STATIC + 0x2000, STATIC + 0x3000, STATIC + 0x4000, STATIC + 0x5000, STATIC + 0x6000
STACK, DONE = 0x7ff00000, 0x360000000
NAME_CYCLONE = 0x140b93d48
STATES = [0, 0x1eaa20, 0x1e7ac0, 0x1e7f80, 0x1e7c10, 0x1eb880, 0x1e63a0, 0x1e8fc0, 0x1ea160]
N_HAMMER, N_FLICKY, N_GENERIC, N_SPAWN = 3, 4, 4, 3
PLAYER, LEADER, BADNIK = 0, 1, 2
HAMMER0 = 3
FLICKY0 = HAMMER0 + N_HAMMER
GENERIC0 = FLICKY0 + N_FLICKY
SPAWN0 = GENERIC0 + N_GENERIC
N_OBJ = SPAWN0 + N_SPAWN
OBJ_INTS = 50
PL = [('x', 'i', 0x8), ('y', 'i', 0xc), ('vx', 'i', 0x18), ('vy', 'i', 0x1c), ('ground_vel', 'i', 0x34),
      ('state', 'Q', 0xf0), ('state_timer', 'i', 0xf8), ('state_priority', 'B', 0xff), ('animation', 'H', 0x144),
      ('ani_frames', 'H', 0x190), ('character_id', 'i', 0x1a8), ('invincible_timer', 'i', 0x1c4),
      ('blink_timer', 'i', 0x1cc), ('hyper', 'i', 0x3a4)]
N_PL = len(PL)

WRAPPER = r'''
#include "player_boss_hit.hpp"
using namespace s3k_player_badnik;
struct Log { int n; long long e[96][5]; };
static void add(Log* l, long long a, long long b, long long c, long long d, long long e) {
    if (l->n < 96) { long long* x = l->e[l->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; x[4]=e; }
    ++l->n;
}
enum { N_HAMMER = %(nh)d, N_FLICKY = %(nf)d, N_GENERIC = %(ng)d, N_SPAWN = %(ns)d, HAMMER0 = 3, FLICKY0 = HAMMER0 + N_HAMMER,
       GENERIC0 = FLICKY0 + N_FLICKY, SPAWN0 = GENERIC0 + N_GENERIC, N_OBJ = SPAWN0 + N_SPAWN };
static Entity objs[N_OBJ];
static BossPlayer players[2];
static int obj_index(const void* e) {
    if (e == &players[0]) return 0;
    if (e == &players[1]) return 1;
    return (int)((const Entity*)e - objs);
}
// g: 0 leader is the player, 1 rand, 2 Cyclone class, 3 achievement present, 4 badnik slot, 5 hammer class,
//    6 flicky class, 7.. generic slots
struct Eng {
    Log* log; const int* g; int spawned = 0;
    std::uint16_t entity_slot(const Entity& e) { add(log, 1, obj_index(&e), 0, 0, 0); return (std::uint16_t)g[4]; }
    bool next(std::uint16_t cls, Entity*& cur) {
        add(log, 2, cls, cur ? obj_index(cur) : -1, 0, 0);
        int lo = 0, n = 0;
        if (cls == (std::uint16_t)g[5]) { lo = HAMMER0; n = N_HAMMER; }
        else if (cls == (std::uint16_t)g[6]) { lo = FLICKY0; n = N_FLICKY; }
        int i = cur ? obj_index(cur) - lo + 1 : 0;
        if (i >= n) return false;
        cur = &objs[lo + i];
        return true;
    }
    void break_loop() { add(log, 3, 0, 0, 0, 0); }
    Entity* get_entity(std::uint16_t slot) {
        add(log, 6, slot, 0, 0, 0);
        for (int i = 0; i < N_GENERIC; ++i) if (slot == (std::uint16_t)g[7 + i]) return &objs[GENERIC0 + i];
        return &objs[GENERIC0 + N_GENERIC - 1];
    }
    void hurt(BossPlayer& p) { add(log, 14, obj_index(&p), 0, 0, 0); }
    void set_animation(BossPlayer&, std::uint16_t frames, std::uint16_t anim, bool force, std::int32_t frame) {
        add(log, 15, frames, anim, force, frame);
    }
};
static void load(Entity& e, const int* v) {
    ObjectEntity& b = e.body;
    b.x = v[0]; b.y = v[1]; b.vx = v[2]; b.vy = v[3]; b.angle = v[4]; b.ground_vel = v[5];
    b.tile_collisions = v[6]; b.on_ground = v[7]; b.direction = (unsigned char)v[8]; b.collision_mode = (unsigned char)v[9];
    e.class_id = (std::uint16_t)v[10];
    e.state_60 = v[11] == 1 ? STATE_FLICKY_ATTACK : v[11] ? 0x123456 : 0;
    e.hit_count = v[13];
    for (int i = 0; i < 32; ++i) e.hit_list[i] = (std::uint16_t)v[14 + i];
    e.flicky_timer = v[46]; e.flicky_target = v[47]; e.flicky_c8 = v[48]; e.field_54 = (std::uint8_t)v[49];
}
static void store(const Entity& e, int* v) {
    v[10] = e.class_id; v[13] = e.hit_count;
    for (int i = 0; i < 32; ++i) v[14 + i] = e.hit_list[i];
    v[46] = e.flicky_timer; v[47] = e.flicky_target; v[48] = e.flicky_c8; v[49] = e.field_54;
}
static const unsigned long long STATE_LIST[9] = {0, 0x1eaa20, 0x1e7ac0, 0x1e7f80, 0x1e7c10, 0x1eb880, 0x1e63a0, 0x1e8fc0,
                                                0x1ea160};
static void load_player(BossPlayer& p, const int* v) {
    p.x = v[0]; p.y = v[1]; p.vx = v[2]; p.vy = v[3]; p.ground_vel = v[4]; p.state.callback = STATE_LIST[v[5]];
    p.state.timer = v[6]; p.state.priority = (std::uint8_t)v[7]; p.animation = (std::uint16_t)v[8];
    p.ani_frames = (std::uint16_t)v[9]; p.character_id = v[10]; p.invincible_timer = v[11]; p.blink_timer = v[12];
    p.hyper = v[13];
}
static void store_player(const BossPlayer& p, int* v) {
    v[0] = p.x; v[1] = p.y; v[2] = p.vx; v[3] = p.vy; v[4] = p.ground_vel;
    for (int i = 0; i < 9; ++i) if (STATE_LIST[i] == p.state.callback) v[5] = i;
    v[6] = p.state.timer; v[7] = p.state.priority; v[8] = p.animation; v[9] = p.ani_frames; v[10] = p.character_id;
    v[11] = p.invincible_timer; v[12] = p.blink_timer; v[13] = p.hyper;
}
// ctx: 0 class count, 1..32 classes (8 x 4), 48 has hammer class, 49 has flicky class, 50..53 flicky hitbox
extern "C" int run(int* pv, int* ov, int* sp, int* ctx, int* tg, int* g, Log* log) {
    (void)sp;
    for (int i = 0; i < 2; ++i) players[i] = BossPlayer(), load_player(players[i], pv + i * %(npl)d);
    for (int i = 0; i < N_OBJ; ++i) objs[i] = Entity(), load(objs[i], ov + i * %(oi)d);
    static BadnikClass classes[8];
    static Target targets[128];
    static Hitbox flicky_box;
    for (int i = 0; i < 8; ++i) classes[i] = {(std::uint16_t)ctx[1 + i*4], ctx[2 + i*4], ctx[3 + i*4], ctx[4 + i*4]};
    for (int i = 0; i < 128; ++i) {
        const int* t = tg + i * 10;
        targets[i].slot = t[0]; targets[i].class_id = (std::uint16_t)t[1]; targets[i].active = t[2];
        targets[i].hitbox = {(short)t[3], (short)t[4], (short)t[5], (short)t[6]};
        targets[i].x = t[7]; targets[i].y = t[8]; targets[i].field_1c = (std::uint16_t)t[9];
    }
    flicky_box = {(short)ctx[50], (short)ctx[51], (short)ctx[52], (short)ctx[53]};
    Context c;
    c.class_count = (std::int16_t)ctx[0]; c.classes = classes; c.targets = targets;
    c.has_hammer_class = ctx[48] != 0; c.hammer_class = (std::uint16_t)g[5];
    c.has_flicky_class = ctx[49] != 0; c.flicky_class = (std::uint16_t)g[6]; c.flicky_hitbox = &flicky_box;
    Eng e{log, g};
    const int r = check_boss_hit(players[0], objs[2], c, e) ? 1 : 0;
    for (int i = 0; i < 2; ++i) store_player(players[i], pv + i * %(npl)d);
    for (int i = 0; i < N_OBJ; ++i) store(objs[i], ov + i * %(oi)d);
    for (int i = 0; i < 128; ++i) {
        int* t = tg + i * 10;
        t[0] = targets[i].slot; t[1] = targets[i].class_id; t[2] = targets[i].active;
        t[3] = targets[i].hitbox.left; t[4] = targets[i].hitbox.top; t[5] = targets[i].hitbox.right; t[6] = targets[i].hitbox.bottom;
        t[7] = targets[i].x; t[8] = targets[i].y; t[9] = targets[i].field_1c;
    }
    return r;
}
''' % dict(nh=N_HAMMER, nf=N_FLICKY, ng=N_GENERIC, ns=N_SPAWN, npl=N_PL, oi=OBJ_INTS)


class Log(ctypes.Structure):
    _fields_ = [('n', ctypes.c_int), ('e', (ctypes.c_longlong * 5) * 96)]


def build_lib(tmp, src_dir=ROOT, extra=()):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(WRAPPER)
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-fwrapv', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC',
                    *extra, f'-I{src_dir}', str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    ip = ctypes.POINTER(ctypes.c_int)
    dll.run.argtypes = [ip, ip, ip, ip, ip, ip, ctypes.POINTER(Log)]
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


class BossEmu:
    NAMES = ['slot', 'next', 'brk', 'entity', 'anim']
    OFFS = [0x40, 0x18, 0x28, 0x38, 0x388]

    def __init__(self, exe):
        data = bytearray(Path(exe).read_bytes())
        mu = self.mu = Uc(UC_ARCH_X86, UC_MODE_64)
        for lo, hi in CODE:
            mu.mem_map(lo, hi - lo, UC_PROT_ALL)
            mu.mem_write(lo, bytes(data[CODE_FILE + lo - CODE_VA:CODE_FILE + hi - CODE_VA]))
        for va in (HURT, GIVE_LIFE):   # stubbed game routines
            mu.mem_write(va, b'\xc3')
        for va in (0x1428bd000, 0x142e70000, 0x143db5000, 0x143fba000, 0x144000000):
            mu.mem_map(va, 0x1000, UC_PROT_ALL)
        mu.mem_map(OBJ, 0x1000 * N_OBJ, UC_PROT_ALL)
        for va, size in ((API, 0x1000), (STUBS, 0x1000), (STATIC, 0x7000), (ZONE, 0x3000), (SCENE, 0x1000),
                         (SCENE + 0x4c3000, 0x1000), (HB, 0x1000), (SETTINGS, 0x1000), (DONE, 0x1000),
                         (STACK - 0x10000, 0x20000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        mu.mem_write(0x142e70150, struct.pack('<Q', API))
        mu.mem_write(0x142e70188, struct.pack('<Q', SETTINGS))
        mu.mem_write(0x143db5958, struct.pack('<Q', STATIC))
        mu.mem_write(0x143db5308, struct.pack('<Q', ANIMAL_ST))
        mu.mem_write(0x143db55d0, struct.pack('<Q', EXPL_ST))
        mu.mem_write(0x143db5a18, struct.pack('<Q', SCORE_ST))
        mu.mem_write(0x143db5ce0, struct.pack('<Q', ZONE))
        mu.mem_write(0x144000210, struct.pack('<Q', SCENE))
        self.stub = {}
        for k, (name, off) in enumerate(zip(self.NAMES, self.OFFS)):
            self.stub[STUBS + 0x10 * k] = name
            mu.mem_write(API + off, struct.pack('<Q', STUBS + 0x10 * k))
        mu.mem_write(API + 0x410, struct.pack('<Q', 0x1400e3f90))
        mu.mem_write(STUBS, b'\xc3' * 0x100)
        mu.mem_write(DONE, b'\xc3')
        mu.hook_add(UC_HOOK_CODE, self.on_stub, begin=STUBS, end=STUBS + 0x100)
        mu.hook_add(UC_HOOK_CODE, self.on_game, begin=GIVE_LIFE, end=GIVE_LIFE)
        mu.hook_add(UC_HOOK_CODE, self.on_game, begin=HURT, end=HURT)

    def idx(self, va):
        return (va - OBJ) // 0x1000

    def on_game(self, mu, address, size, _):
        o = self.idx(mu.reg_read(UC_X86_REG_RCX))
        if address == HURT:
            assert mu.reg_read(UC_X86_REG_RDX) & 0xff == 0
            self.log.append((14, o, 0, 0, 0))
        else:
            self.log.append((13, o, 0, 0, 0))

    def on_stub(self, mu, address, size, _):
        name = self.stub.get(address)
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        g = self.g
        if name == 'slot':
            self.log.append((1, self.idx(rcx), 0, 0, 0))
            mu.reg_write(UC_X86_REG_RAX, 0xbeef0000 | (g[4] & 0xffff))
        elif name == 'next':
            cls = rcx & 0xffff
            cur = struct.unpack('<Q', bytes(mu.mem_read(rdx, 8)))[0]
            self.log.append((2, cls, self.idx(cur) if cur else -1, 0, 0))
            lo, n = 0, 0
            if cls == g[5] & 0xffff:
                lo, n = HAMMER0, N_HAMMER
            elif cls == g[6] & 0xffff:
                lo, n = FLICKY0, N_FLICKY
            i = self.idx(cur) - lo + 1 if cur else 0
            if i >= n:
                mu.reg_write(UC_X86_REG_RAX, 0)
            else:
                mu.mem_write(rdx, struct.pack('<Q', obj_va(lo + i)))
                mu.reg_write(UC_X86_REG_RAX, 1)
        elif name == 'brk':
            self.log.append((3, 0, 0, 0, 0))
        elif name == 'entity':
            slot = rcx & 0xffff
            self.log.append((6, slot, 0, 0, 0))
            if slot == 0:
                o = PLAYER if g[0] else LEADER
            else:
                o = GENERIC0 + N_GENERIC - 1
                for i in range(N_GENERIC):
                    if slot == g[7 + i] & 0xffff:
                        o = GENERIC0 + i
                        break
            mu.reg_write(UC_X86_REG_RAX, obj_va(o))
        elif name == 'anim':
            assert mu.reg_read(UC_X86_REG_R8) == obj_va(PLAYER) + 0x138
            frame = struct.unpack('<i', bytes(mu.mem_read(mu.reg_read(UC_X86_REG_RSP) + 0x28, 4)))[0]
            self.log.append((15, rcx & 0xffff, rdx & 0xffff, mu.reg_read(UC_X86_REG_R9) & 0xff, frame))
        elif name == 'rand':
            self.log.append((7, s32(rcx & 0xffffffff), s32(rdx & 0xffffffff), 0, 0))
            mu.reg_write(UC_X86_REG_RAX, 0x77770000_00000000 | (g[1] & 0xffffffff))
        elif name == 'create':
            if STACK - 0x10000 <= rdx < STACK + 0x10000:
                d = struct.unpack('<i', bytes(mu.mem_read(rdx, 4)))[0]
            else:
                d = rdx
            self.log.append((8, rcx & 0xffff, d, s32(mu.reg_read(UC_X86_REG_R8) & 0xffffffff),
                             s32(mu.reg_read(UC_X86_REG_R9) & 0xffffffff)))
            mu.reg_write(UC_X86_REG_RAX, obj_va(SPAWN0 + self.spawned))
            self.spawned += 1
        elif name == 'sfx':
            self.log.append((9, rcx & 0xffff, rdx & 0xffffffff, mu.reg_read(UC_X86_REG_R8) & 0xff, 0))
        elif name == 'find':
            assert rcx == NAME_CYCLONE
            self.log.append((10, 0, 0, 0, 0))
            mu.reg_write(UC_X86_REG_RAX, g[2] & 0xffff)
        elif name == 'reset':
            assert rdx & 0xffff == 0 and mu.reg_read(UC_X86_REG_R8) == 0
            self.log.append((11, self.idx(rcx), 0, 0, 0))
        elif name == 'achieve':
            assert rdx & 0xffffffff == 0 and mu.reg_read(UC_X86_REG_R8) & 0xffffffff == 0 and \
                mu.reg_read(UC_X86_REG_R9) & 0xffffffff == 0
            self.log.append((12, rcx & 0xffffffff, 0, 0, 0))

    def put_player(self, i, v):
        va = obj_va(i)
        self.mu.mem_write(va, bytes(0x400))
        for (n, f, off), x in zip(PL, v):
            if n == 'state':
                x = BASE + STATES[x] if STATES[x] else 0
            self.mu.mem_write(va + off, struct.pack('<' + f, x))

    def get_player(self, i):
        va, out = obj_va(i), []
        for n, f, off in PL:
            x = struct.unpack('<' + f, bytes(self.mu.mem_read(va + off, struct.calcsize(f))))[0]
            if n == 'state':
                x = STATES.index(x - BASE if x else 0)
            out.append(x)
        return out

    def put_obj(self, i, v):
        mu, va = self.mu, obj_va(i)
        mu.mem_write(va, bytes(0x400))
        for (off, f), x in zip(FIELDS, v[:10]):
            mu.mem_write(va + off, struct.pack('<' + f, x))
        mu.mem_write(va + 0x3e, struct.pack('<H', v[10]))
        mu.mem_write(va + 0x54, struct.pack('<B', v[49]))
        k = kind_of(i)
        if k == 'flicky':
            mu.mem_write(va + 0x60, struct.pack('<Q', [0, FLICKY_ATTACK, 0x123456][v[11]]))
            mu.mem_write(va + 0xc0, struct.pack('<iii', v[46], v[47], v[48]))
        elif k == 'hammer':
            mu.mem_write(va + 0x98, struct.pack('<32H', *v[14:46]))
            mu.mem_write(va + 0xd8, struct.pack('<i', v[13]))

    def get_obj(self, i, v):
        mu, va = self.mu, obj_va(i)
        out = list(v)
        out[10] = struct.unpack('<H', bytes(mu.mem_read(va + 0x3e, 2)))[0]
        out[49] = mu.mem_read(va + 0x54, 1)[0]
        k = kind_of(i)
        if k == 'flicky':
            out[46:49] = struct.unpack('<iii', bytes(mu.mem_read(va + 0xc0, 12)))
        elif k == 'hammer':
            out[14:46] = struct.unpack('<32H', bytes(mu.mem_read(va + 0x98, 64)))
            out[13] = struct.unpack('<i', bytes(mu.mem_read(va + 0xd8, 4)))[0]
        return out

    def run(self, pv, ov, ctx, tg, g):
        mu = self.mu
        self.g, self.log, self.spawned = g, [], 0
        for i in range(N_OBJ):
            if i not in (PLAYER, LEADER):
                self.put_obj(i, ov[i])
        self.put_player(PLAYER, pv[0])
        self.put_player(LEADER, pv[1])
        mu.mem_write(ZONE + 0x8a0, struct.pack('<h', ctx[0]))
        for i in range(8):
            mu.mem_write(ZONE + 0x8a4 + 16 * i, struct.pack('<HHiii', ctx[1 + 4 * i], 0x5a5a, *ctx[2 + 4 * i:5 + 4 * i]))
        for i in range(128):
            t = tg[i * 10:i * 10 + 10]
            mu.mem_write(ZONE + 0x10a4 + 32 * i, struct.pack('<iHHi4hiiHH', t[0], t[1], 0x5a5a, t[2], *t[3:7], t[7], t[8],
                                                             t[9], 0x5a5a))
        mu.mem_write(ZONE + 0x25f, bytes([ctx[41]]))
        mu.mem_write(ANIMAL_ST, struct.pack('<HHI3i', ctx[33], 0, 0, *ctx[34:37]))
        mu.mem_write(EXPL_ST, struct.pack('<H', ctx[37]))
        mu.mem_write(EXPL_ST + 0x10, struct.pack('<H', ctx[38]))
        mu.mem_write(STATIC + 0x128e, struct.pack('<H', ctx[39]))
        mu.mem_write(SCORE_ST, struct.pack('<H', ctx[40]))
        mu.mem_write(SCENE, struct.pack('<i', ctx[42]))
        mu.mem_write(SCENE + 0x4c34ac, bytes([ctx[43]]))
        mu.mem_write(SCENE + 0x4c3510, struct.pack('<i', ctx[44]))
        mu.mem_write(SCENE + 0x4c3534, struct.pack('<i', ctx[45]))
        mu.mem_write(SCENE + 0x4c352c, struct.pack('<i', ctx[46]))
        mu.mem_write(SETTINGS + 0x3c, struct.pack('<i', ctx[47]))
        mu.mem_write(HAMMER_ST, struct.pack('<H', g[5]))
        mu.mem_write(0x1428bdcd0, struct.pack('<Q', HAMMER_ST if ctx[48] else 0))
        mu.mem_write(FLICKY_ST, struct.pack('<H', g[6]))
        mu.mem_write(FLICKY_ST + 0x10, struct.pack('<4h', *ctx[50:54]))
        mu.mem_write(0x143fba590, struct.pack('<Q', FLICKY_ST if ctx[49] else 0))
        sp = STACK - 0x100
        mu.mem_write(sp, struct.pack('<Q', DONE) + bytes(0x40))
        mu.reg_write(UC_X86_REG_RSP, sp)
        mu.reg_write(UC_X86_REG_RCX, obj_va(PLAYER))
        mu.reg_write(UC_X86_REG_RDX, obj_va(BADNIK))
        mu.emu_start(ENTRY, DONE, count=300000)
        if mu.reg_read(UC_X86_REG_RIP) != DONE:
            raise RuntimeError('emulation did not return')
        players = [self.get_player(PLAYER), self.get_player(LEADER)]
        objs = [self.get_obj(i, ov[i]) for i in range(N_OBJ) if i not in (PLAYER, LEADER)]
        targets = []
        for i in range(128):
            s, c, _, a, l, t, rr, b, x, y, f, _ = struct.unpack('<iHHi4hiiHH', bytes(mu.mem_read(ZONE + 0x10a4 + 32 * i, 32)))
            targets += [s, c, a, l, t, rr, b, x, y, f]
        return (mu.reg_read(UC_X86_REG_RAX) & 0xff, players, objs, targets, self.log)


def rnd_player(r, near):
    anim = r.choice([0, 0x14, 0xf, 0x46, 0x47, 0x48, 0x4a, 0x4b, 0x4c, 0x4d, 0x4e, 0x4f, 0x45, r.randint(0, 0xffff)])
    return [s32(near[0] + r.randint(-64, 64) * 0x10000), s32(near[1] + r.randint(-64, 64) * 0x10000),
            r.choice([0, r.randint(-0x80000, 0x80000), -2**31]),
            r.choice([0, 0x10000, -0x10000, 0x40000, -0x40000, 0x40001, 0x3ffff, r.randint(-0x100000, 0x100000), -2**31,
                      2**31 - 1]),
            r.choice([0, r.randint(-0x80000, 0x80000), -2**31]), r.randrange(len(STATES)), r.choice([0, 0, 3]),
            r.choice([0, 0, 0, 1, 0xff]), anim, r.randint(0, 0xffff), r.choice([1, 2, 4, 8, 8, 3, 0]),
            r.choice([0, 0, 0, 5]), r.choice([0, 0, 0, 3]), r.choice([0, 0, 1, 2, 3, 3, 2, 5])]


def rnd_obj(r, near):
    return entity(r, near, 3) + [r.randint(0, 0xffff), r.choice([0, 1, 1, 2]), 0,
                                 r.choice([0, 0, 1, 3, 31, 32, -1]), *[r.randint(0, 0xffff) for _ in range(32)],
                                 r.choice([0, 0, 0, 5]), r.choice([-1, 0, 1, 2, 3, r.randint(0, 127)]), r.randint(-3, 3),
                                 r.randint(0, 255)]


def main(exe, iterations, src_dir=ROOT, quiet=False, extra=()):
    r = random.Random(0x424f5353)
    emu = BossEmu(exe)
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp, src_dir, extra)
        for _ in range(iterations):
            base = [r.choice([0, r.randint(-0x7000, 0x7000)]) << 16, r.choice([0, r.randint(-0x7000, 0x7000)]) << 16]
            pv = [rnd_player(r, base), rnd_player(r, base)]
            ov = [rnd_obj(r, base) for _ in range(N_OBJ)]
            badnik_class = r.randint(1, 0xfff0)
            ov[BADNIK][10] = badnik_class
            if r.random() < 0.3:
                pv[0][1] = ov[BADNIK][1] + r.choice([-1, 0, 1])
            for i in range(N_OBJ):
                if kind_of(i) != 'flicky':
                    ov[i][11] = 0
            hammer_class, flicky_class = 0x7001, 0x7002
            badnik_slot = r.choice([r.randint(1, 20), r.randint(1, 0xffff)])
            gen_slots = [r.choice([badnik_slot, r.randint(1, 40)]) for _ in range(N_GENERIC)]
            for i in range(N_GENERIC):
                ov[GENERIC0 + i][10] = r.choice([badnik_class, r.randint(0, 0xffff)])
            for i in range(HAMMER0, GENERIC0):
                if r.random() < 0.5:
                    ov[i][0] = s32(ov[BADNIK][0] + r.randint(-40, 40) * 0x10000)
                    ov[i][1] = s32(ov[BADNIK][1] + r.randint(-40, 40) * 0x10000)
            for i in range(HAMMER0, FLICKY0):
                if r.random() < 0.3 and ov[i][13] > 0:
                    ov[i][14 + r.randrange(min(ov[i][13], 32))] = badnik_slot & 0xffff
                elif r.random() < 0.2 and 0 <= ov[i][13] < 32:   # just past the count
                    ov[i][14 + ov[i][13]] = badnik_slot & 0xffff
            if r.random() < 0.1:   # Tails flying level with the boss
                pv[0][10], pv[0][8], pv[0][11] = 2, 0x4b + r.randrange(4), 0
                pv[0][1] = ov[BADNIK][1] + r.choice([-1, 0, 0, 1])
            ctx = [r.choice([0, 1, 3, 8, 8, -1])]
            for i in range(8):
                ctx += [r.choice([badnik_class, badnik_class, r.randint(0, 0xffff)]), r.choice([0, 0, 1]),
                        r.choice([0, 0, 1]), r.choice([0, 1, 1])]
            ctx += [0] * 15 + [r.random() < 0.9, r.random() < 0.9, *hitbox(r)]
            tg = []
            for i in range(128):
                if r.random() < 0.6:
                    tg += [-1, 0, 0, 0, 0, 0, 0, 0, 0, 0xffff]
                else:
                    tg += [r.choice([badnik_slot, *gen_slots, r.randint(1, 60)]), r.choice([badnik_class, r.randint(0, 0xffff)]),
                           r.choice([0, 1, 1]), *hitbox(r), r.randint(-2**31, 2**31 - 1), r.randint(-2**31, 2**31 - 1),
                           r.randint(0, 0xffff)]
            if r.random() < 0.6:   # live flicky targets
                for i in range(FLICKY0, GENERIC0):
                    k = r.randrange(128)
                    ov[i][47] = r.choice([k, -1, k])
                    ov[i][46] = r.choice([0, 0, 0, 3])
                    tg[k * 10:k * 10 + 3] = [r.choice([badnik_slot, *gen_slots]), r.choice([badnik_class, ov[GENERIC0][10]]), 1]
                    tg[k * 10 + 3:k * 10 + 7] = hitbox(r)
                    ov[i][0], ov[i][1] = s32(ov[BADNIK][0] + r.randint(-20, 20) * 0x10000), ov[BADNIK][1]
            g = [r.random() < 0.3, r.choice([0, 15, 16, 31, 32, r.randint(0, 32)]), r.choice([badnik_class, r.randint(0, 0xffff)]),
                 r.random() < 0.7, badnik_slot, hammer_class, flicky_class] + gen_slots
            want = emu.run(pv, ov, ctx, tg, g)
            pvc = (ctypes.c_int * (2 * N_PL))(*[s32(x) for p in pv for x in p])
            ovc = (ctypes.c_int * (N_OBJ * OBJ_INTS))(*[s32(x) for o in ov for x in o])
            spc = (ctypes.c_int * 2)()
            ctxc = (ctypes.c_int * len(ctx))(*ctx)
            tgc = (ctypes.c_int * (128 * 10))(*[s32(x) for x in tg])
            gc = (ctypes.c_int * len(g))(*g)
            log = Log()
            ret = dll.run(pvc, ovc, spc, ctxc, tgc, gc, ctypes.byref(log))
            players = [list(pvc[i * N_PL:(i + 1) * N_PL]) for i in range(2)]
            for p in players:
                p[7] &= 0xff
                p[8] &= 0xffff
                p[9] &= 0xffff
            objs = []
            for i in range(N_OBJ):
                if i in (PLAYER, LEADER):
                    continue
                o = list(ov[i])
                c = list(ovc[i * OBJ_INTS:(i + 1) * OBJ_INTS])
                o[10] = c[10] & 0xffff
                o[49] = c[49] & 0xff
                k = kind_of(i)
                if k == 'flicky':
                    o[46:49] = c[46:49]
                elif k == 'hammer':
                    o[13] = c[13]
                    o[14:46] = [x & 0xffff for x in c[14:46]]
                objs.append(o)
            targets = list(tgc)
            for i in range(128):
                targets[i * 10 + 1] &= 0xffff
                targets[i * 10 + 9] &= 0xffff
            got = (ret, players, objs, targets, ([tuple(log.e[i]) for i in range(min(log.n, 96))], log.n))
            want = (want[0], want[1], want[2], want[3], (want[4][:96], len(want[4])))
            if got != want:
                bad += 1
                if bad <= 3 and not quiet:
                    for name, a, b in zip(['ret', 'players', 'objects', 'targets', 'calls'], want, got):
                        if a != b:
                            print(f'MISMATCH {name} pv0={pv[0]} g={g}:\n  want {a}\n  got  {b}')
        if not quiet:
            print(f'routine check_boss_hit: {iterations - bad}/{iterations} identical')
        return 1 if bad else 0


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 100000))
