#!/usr/bin/env python3
"""Differential check of explosion.hpp against the Explosion object of SonicOrigins.exe.

Runs Create 0x1cb970 (the data's type, placed type 10, in the editor), Update 0x1cbf90 (every type: the plain and
delayed explosions, the spawners 7 and 9 with their random offsets and sounds, the chain 8, the placed type 10),
LateUpdate 0x1cbb90 (type 6 on a parent, a position or alone), Draw 0x1cb620, StaticUpdate 0x1cbf80 and StageLoad
0x1cbe30 (every ring style) in the Unicorn emulator; the hurting explosions reach players through the original
fiery hurt 0x1dd960. Stubs: the engine calls (the entity loop +0x18, ResetEntity +0x60, CreateEntity +0x70,
RandSeeded +0x188 with the Zone's seed, DrawSprite +0x2e8, LoadSpriteAnimation +0x378, SetSpriteAnimation +0x388,
GetHitbox +0x3b0, GetFrameID +0x3b8, ProcessAnimation +0x3c8, GetSfx +0x4c8, PlaySfx +0x4d0, StopSfx +0x4d8), the
player's touch 0x1dff50 and hurt 0x1e3360. Every field of the explosion, its static, the players and the entities it
creates and the order and arguments of all calls are compared with the core. The executable is read locally and
never committed.

    python3 diff_explosion.py /path/to/SonicOrigins.exe [iterations]
"""
import ctypes
import random
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64, UC_PROT_ALL, Uc
from unicorn.x86_const import (UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX,
                               UC_X86_REG_RIP, UC_X86_REG_RSP)

from diff_item_box import load

ROOT = Path(__file__).resolve().parent
BASE = 0x140000000
API_PTR, SCENEINFO_PTR, SCREEN_PTR, SCENE_PTR = 0x142e70150, 0x142e70188, 0x142e70190, 0x144000210
STATIC_PTR, ZONE_PTR, PLAYER_PTR = 0x143db55d0, 0x143db5ce0, 0x143db5958
ENTRY = {'create': 0x1401cb970, 'update': 0x1401cbf90, 'late': 0x1401cbb90, 'draw': 0x1401cb620,
         'static': 0x1401cbf80, 'load': 0x1401cbe30}
HOOKS = {0x1401dff50: 'touch', 0x1401e3360: 'hurt'}
API, STUBS, DATA, ENT, OTHERS, CREATED, PLAYERS, STACK, RET = (0x310000000, 0x320000000, 0x330000000, 0x340000000,
                                                               0x348000000, 0x350000000, 0x358000000, 0x7ff00000,
                                                               0x370000000)
SCENE, SCREEN = 0x380000000, 0x390000000
SINFO, XSTATIC, ZONE, PSTATIC, HITBOX = DATA, DATA + 0x1000, DATA + 0x2000, DATA + 0x4000, DATA + 0x5000
PARENT, ANCHOR = OTHERS, OTHERS + 0x400
FN = {0x18: 'active', 0x60: 'reset', 0x70: 'create', 0x188: 'rand', 0x2e8: 'draw', 0x378: 'frames', 0x388: 'anim',
      0x3b0: 'hitbox', 0x3b8: 'frameid', 0x3c8: 'process', 0x4c8: 'sfx', 0x4d0: 'play', 0x4d8: 'stop'}
PLAYER_CLASS, XCLASS = 7, 9
PSIZE, NP, NC = 0x400, 3, 48
PATHS = ['S1_Global/Explosions.bin', 'S2_Global/Explosions.bin', 'Global/Explosions.bin', '3K_Global/Explosions.bin',
         'Stage/Explosion.wav', 'Stage/Explosion2.wav', 'Global/Destroy.wav']

# The explosion's fields: (name, format, offset).
EF = [('x', 'i', 8), ('y', 'i', 0xc), ('vx', 'i', 0x18), ('vy', 'i', 0x1c), ('count', 'i', 0x28), ('active', 'B', 0x54),
      ('draw_group', 'B', 0x57), ('visible', 'B', 0x5d), ('anim.frame_id', 'i', 0x68), ('anim.animation', 'H', 0x6c),
      ('anim.frame_count', 'H', 0x76), ('field_80', 'i', 0x80), ('type', 'B', 0x84), ('spawn_type', 'B', 0x85),
      ('parent', 'Q', 0x88), ('range_x', 'i', 0x90), ('range_y', 'i', 0x94), ('offset_x', 'i', 0x98),
      ('offset_y', 'i', 0x9c), ('anchor', 'Q', 0xa0), ('interval', 'h', 0xa8), ('timer', 'h', 0xaa), ('hurts', 'i', 0xac),
      ('silent', 'i', 0xb0), ('parameter', 'i', 0xb4), ('ani_id', 'H', 0xb8), ('sound_id', 'i', 0xbc),
      ('accel_x', 'i', 0xc0), ('accel_y', 'i', 0xc4), ('on_screen', 'B', 0xc8)]
PF = [('x', 'i', 8), ('vx', 'i', 0x18), ('shield', 'b', 0xe8), ('state', 'Q', 0xf0), ('invincibility', 'i', 0x1c4),
      ('blink', 'i', 0x1cc)]
CT = {'i': 'std::int32_t', 'B': 'std::uint8_t', 'H': 'std::uint16_t', 'h': 'std::int16_t', 'Q': 'std::uint64_t',
      'b': 'std::int8_t'}


def io(fields, var):
    return '\n'.join(f'    F({var}, {n}, 0x{o:x});' for n, _, o in fields)


WRAP = r'''
#include "explosion.hpp"
#include <cstring>
#include <deque>
using namespace s3k_explosion;
typedef long long i64;
#define F(s, m, off) std::memcpy(dir ? (void*)(b + (off)) : (void*)&(s).m, dir ? (const void*)&(s).m : (const void*)(b + (off)), sizeof((s).m))
static void eio(ExplosionEntity& e, unsigned char* b, int dir) {
%s
}
static void pio(ExplosionPlayer& p, unsigned char* b, int dir) {
%s
}
struct Ctx { unsigned char* self; unsigned char* players; int np; unsigned char* parent; unsigned char* anchor;
             unsigned char* created; int* ncreated; const int* par; i64* log; int nlog; int rands; };
struct Eng {
    Ctx& c; ExplosionEntity& self;
    std::deque<std::pair<unsigned char*, ExplosionEntity>> made;
    ExplosionParent par_;
    void add(std::initializer_list<i64> v) { for (i64 x : v) c.log[c.nlog++] = x; }
    void set_animation(ExplosionEntity& e, std::uint16_t f, std::uint16_t a, bool force, std::int32_t frame) {
        add({1, f, a, force, frame});
        if (e.anim.animation != a || force) { e.anim.animation = a; e.anim.frame_id = frame; e.anim.frame_count = (std::uint16_t)(a * 3 + 2); }
    }
    void process_animation(ExplosionEntity& e) { add({6}); e.anim.frame_id += c.par[0]; }
    std::int32_t frame_id(ExplosionEntity&) { add({7}); return c.par[1]; }
    void draw_sprite(ExplosionEntity& e) { add({12, e.x, e.y}); }
    void reset_self(ExplosionEntity&) { add({14}); }
    ExplosionEntity& create(std::uint16_t cls, std::int64_t data, std::int32_t x, std::int32_t y) {
        add({4, cls, data, x, y});
        unsigned char* b = c.created + 0x100 * (*c.ncreated)++;
        made.emplace_back(b, ExplosionEntity());
        made.back().second.x = x; made.back().second.y = y;
        return made.back().second;
    }
    std::int32_t rand(std::int32_t lo, std::int32_t hi) { add({5, lo, hi}); return c.par[10 + (c.rands++ & 15)]; }
    void stop_sfx(std::uint16_t s) { add({9, s}); }
    void play_sfx(std::uint16_t s) { add({8, s}); }
    ExplosionParent* parent(std::uint64_t) {
        std::memcpy(&par_.x, c.parent + 8, 4); std::memcpy(&par_.y, c.parent + 0xc, 4);
        std::memcpy(&par_.class_id, c.parent + 0x3e, 2); par_.draw_group = c.parent[0x57];
        return &par_;
    }
    void anchor(std::uint64_t, std::int32_t& x, std::int32_t& y) { std::memcpy(&x, c.anchor, 4); std::memcpy(&y, c.anchor + 4, 4); }
    std::deque<std::pair<int, ExplosionPlayer>> ps;
    template <class Fn> void for_each_player(Fn f) {
        for (int i = 0; i < c.np; ++i) {
            ps.emplace_back(i, ExplosionPlayer()); pio(ps.back().second, c.players + 0x400 * i, 0);
            ps.back().second.state -= 0x140000000ull;   // the cores hold the states as RVAs
            f(ps.back().second);
            ps.back().second.state += 0x140000000ull;
            pio(ps.back().second, c.players + 0x400 * i, 1);
        }
    }
    int idx(const ExplosionPlayer& p) { for (auto& k : ps) if (&k.second == &p) return k.first; return -1; }
    int touch(ExplosionPlayer& p, ExplosionEntity&, const Hitbox& h) {
        add({20, idx(p), h.left, h.top, h.right, h.bottom}); return c.par[30 + idx(p)];
    }
    void hurt(ExplosionPlayer& p) { add({21, idx(p), p.vx}); }
    std::uint16_t load_frames(const char* path) { add({30, path[0], (i64)std::strlen(path)}); return (std::uint16_t)(0x40 + std::strlen(path)); }
    std::uint16_t get_sfx(const char* path) { add({31, path[0], (i64)std::strlen(path)}); return (std::uint16_t)(0x80 + std::strlen(path)); }
    Hitbox hitbox(std::uint16_t f) { add({1, f, 2, 1, 0}); add({32}); return Hitbox{(short)c.par[40], (short)c.par[41], (short)c.par[42], (short)c.par[43]}; }
    ~Eng() {
        for (auto& k : made) { unsigned char* b = k.first; std::memcpy(b + 8, &k.second.x, 4); std::memcpy(b + 0xc, &k.second.y, 4);
            b[0x57] = k.second.draw_group; b[0x84] = k.second.type; std::memcpy(b + 0xac, &k.second.hurts, 4); }
    }
};
extern "C" int step(int mode, unsigned char* self, unsigned char* st, unsigned char* players, int np, unsigned char* parent,
                    unsigned char* anchor, unsigned char* created, int* ncreated, const int* par, i64* log, long long data) {
    ExplosionEntity e; eio(e, self, 0);
    ExplosionStatic s; s.frames = *(std::uint16_t*)(st + 4); std::memcpy(&s.hitbox, st + 6, 8);
    s.sfx_explosion = *(std::uint16_t*)(st + 0xe); s.sfx_destroy = *(std::uint16_t*)(st + 0x10); std::memcpy(&s.sound_timer, st + 0x14, 4);
    std::memcpy(s.chain, st + 0x18, sizeof(s.chain));
    ExplosionContext cx; cx.in_editor = par[2] != 0; cx.class_id = (std::uint16_t)par[3]; cx.draw_group_low = (std::uint8_t)par[4];
    cx.draw_group_high = (std::uint8_t)par[5]; cx.screen_x = par[6]; cx.screen_y = par[7]; cx.ring_style = par[8];
    Ctx c{ self, players, np, parent, anchor, created, ncreated, par, log, 0, 0 };
    {
        Eng g{ c, e, {}, {}, {} };
        if (mode == 0) create(e, (std::uint64_t)data, s, cx, g);
        else if (mode == 1) update(e, s, cx, g);
        else if (mode == 2) late_update(e, s, g);
        else if (mode == 3) draw(e, g);
        else if (mode == 4) static_update(s);
        else stage_load(s, cx, g);
    }
    eio(e, self, 1);
    *(std::uint16_t*)(st + 4) = s.frames; std::memcpy(st + 6, &s.hitbox, 8); *(std::uint16_t*)(st + 0xe) = s.sfx_explosion;
    *(std::uint16_t*)(st + 0x10) = s.sfx_destroy; std::memcpy(st + 0x14, &s.sound_timer, 4);
    return c.nlog;
}
''' % (io(EF, 'e'), io(PF, 'p'))


def s32(v):
    v &= 0xffffffff
    return v - (1 << 32) if v >> 31 else v


class Original:
    def __init__(self, exe):
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_64)
        load(mu, exe)
        for va, size in ((API, 0x1000), (STUBS, 0x1000), (DATA, 0x8000), (ENT, 0x1000), (OTHERS, 0x1000),
                         (CREATED, NC * 0x100), (PLAYERS, 0x1000), (RET, 0x1000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        mu.mem_map(STACK - 0x10000, 0x20000, UC_PROT_ALL)
        mu.mem_map(SCENE, 0x4c4000, UC_PROT_ALL)
        mu.mem_map(SCREEN, 0x97000, UC_PROT_ALL)
        for ptr, va in ((SCENE_PTR, SCENE), (SCREEN_PTR, SCREEN), (API_PTR, API), (SCENEINFO_PTR, SINFO),
                        (STATIC_PTR, XSTATIC), (ZONE_PTR, ZONE), (PLAYER_PTR, PSTATIC)):
            mu.mem_write(ptr, struct.pack('<Q', va))
        for off in FN:
            mu.mem_write(API + off, struct.pack('<Q', STUBS + off))
            mu.mem_write(STUBS + off, b'\xc3')
        mu.mem_write(RET, b'\xf4')
        mu.hook_add(UC_HOOK_CODE, self.stub, begin=STUBS, end=STUBS + 0xfff)
        for a in HOOKS:
            mu.hook_add(UC_HOOK_CODE, self.hooked, begin=a, end=a)

    def rd(self, a, fmt):
        return struct.unpack('<' + fmt, self.mu.mem_read(a, struct.calcsize(fmt)))[0]

    def wr(self, a, fmt, v):
        self.mu.mem_write(a, struct.pack('<' + fmt, v))

    def ret(self, value=None):
        mu = self.mu
        rsp = mu.reg_read(UC_X86_REG_RSP)
        mu.reg_write(UC_X86_REG_RIP, self.rd(rsp, 'Q'))
        mu.reg_write(UC_X86_REG_RSP, rsp + 8)
        if value is not None:
            mu.reg_write(UC_X86_REG_RAX, value & 0xffffffffffffffff)

    def string(self, a):
        b = bytes(self.mu.mem_read(a, 64))
        return b[:b.index(0)].decode()

    def pidx(self, p):
        return (p - PLAYERS) // PSIZE

    def hooked(self, mu, address, size, _):
        name = HOOKS[address]
        rcx, rdx, r8 = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX), mu.reg_read(UC_X86_REG_R8)
        i = self.pidx(rcx)
        if name == 'touch':
            assert rdx == ENT and r8 == XSTATIC + 6
            h = struct.unpack('<4h', bytes(mu.mem_read(r8, 8)))
            self.log += [20, i, *h]
            self.ret(self.par[30 + i])
        else:
            assert rdx & 0xff == 0
            self.log += [21, i, self.rd(rcx + 0x18, 'i')]
            self.ret(0)

    def stub(self, mu, address, size, _):
        name = FN[address - STUBS]
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        r8, r9 = mu.reg_read(UC_X86_REG_R8), mu.reg_read(UC_X86_REG_R9)
        par, log = self.par, self.log
        value = None
        if name == 'active':
            assert rcx & 0xffff == PLAYER_CLASS
            cur = self.rd(rdx, 'Q')
            lst = [PLAYERS + i * PSIZE for i in range(self.np)]
            nxt = lst[0] if cur == 0 and lst else (lst[lst.index(cur) + 1] if cur in lst and lst.index(cur) + 1 < len(lst) else 0)
            self.wr(rdx, 'Q', nxt)
            value = 1 if nxt else 0
        elif name == 'reset':
            assert rcx == ENT and rdx & 0xffff == 0 and r8 == 0
            log.append(14)
        elif name == 'create':
            a = CREATED + 0x100 * self.ncreated
            self.ncreated += 1
            log += [4, rcx & 0xffff, rdx, s32(r8), s32(r9)]
            self.wr(a + 8, 'i', s32(r8))
            self.wr(a + 0xc, 'i', s32(r9))
            value = a
        elif name == 'rand':
            assert r8 == ZONE + 0x890
            log += [5, s32(rcx), s32(rdx)]
            value = par[10 + (self.rands & 15)] & 0xffffffff
            self.rands += 1
        elif name == 'draw':
            assert rcx == ENT + 0x60 and rdx == ENT + 8 and r8 & 0xff == 0
            log += [12, self.rd(ENT + 8, 'i'), self.rd(ENT + 0xc, 'i')]
        elif name == 'frames':
            assert rdx & 0xff == 2
            p = self.string(rcx)
            log += [30, ord(p[0]), len(p)]
            value = 0x40 + len(p)
        elif name == 'sfx':
            p = self.string(rcx)
            log += [31, ord(p[0]), len(p)]
            value = 0x80 + len(p)
        elif name == 'anim':
            frame = self.rd(mu.reg_read(UC_X86_REG_RSP) + 0x28, 'i')
            force = r9 & 0xff
            log += [1, rcx & 0xffff, rdx & 0xffff, force, frame]
            if r8 == ENT + 0x60:
                if self.rd(r8 + 0xc, 'H') != rdx & 0xffff or force:
                    self.wr(r8 + 0xc, 'H', rdx & 0xffff)
                    self.wr(r8 + 8, 'i', frame)
                    self.wr(r8 + 0x16, 'H', ((rdx & 0xffff) * 3 + 2) & 0xffff)
        elif name == 'hitbox':
            assert rdx & 0xff == 0
            log.append(32)
            self.mu.mem_write(HITBOX, struct.pack('<4h', *par[40:44]))
            value = HITBOX
        elif name == 'frameid':
            assert rcx == ENT + 0x60
            log.append(7)
            value = par[1] & 0xffff
        elif name == 'process':
            assert rcx == ENT + 0x60
            log.append(6)
            self.wr(ENT + 0x68, 'i', s32(self.rd(ENT + 0x68, 'i') + par[0]))
        elif name == 'play':
            assert rdx & 0xffffffff == 0 and r8 & 0xff == 0xff
            log += [8, rcx & 0xffff]
        else:
            log += [9, rcx & 0xffff]
        self.ret(value)

    def run(self, mode, ent, st, players, parent, anchor, par, data):
        mu = self.mu
        self.par, self.log, self.np, self.ncreated, self.rands = par, [], len(players), 0, 0
        mu.mem_write(ENT, bytes(ent))
        mu.mem_write(XSTATIC, bytes(st))
        mu.mem_write(CREATED, bytes(NC * 0x100))
        for i, p in enumerate(players):
            mu.mem_write(PLAYERS + i * PSIZE, bytes(p))
        mu.mem_write(PARENT, bytes(parent))
        mu.mem_write(ANCHOR, bytes(anchor))
        self.wr(XSTATIC, 'H', XCLASS)
        self.wr(PSTATIC, 'H', PLAYER_CLASS)
        self.wr(SINFO, 'Q', ENT)
        self.wr(SINFO + 0x2c, 'i', par[2])
        self.wr(ZONE + 0x25e, 'B', par[4])
        self.wr(ZONE + 0x25f, 'B', par[5])
        self.wr(SCREEN + 0x96000, 'i', par[6])
        self.wr(SCREEN + 0x96004, 'i', par[7])
        self.wr(SCENE + 0x4c3404, 'i', par[8])
        sp = STACK - 0x100
        self.wr(sp, 'Q', RET)
        mu.reg_write(UC_X86_REG_RSP, sp)
        mu.reg_write(UC_X86_REG_RCX, ENT)
        mu.reg_write(UC_X86_REG_RDX, data)
        mu.emu_start(ENTRY[mode], RET, count=2000000)
        out_e = bytearray(mu.mem_read(ENT, 0x100))
        out_s = bytearray(mu.mem_read(XSTATIC, 0x50))
        out_p = [bytearray(mu.mem_read(PLAYERS + i * PSIZE, PSIZE)) for i in range(len(players))]
        out_c = bytes(mu.mem_read(CREATED, 0x100 * self.ncreated))
        return out_e, out_s, out_p, out_c, self.log


def scenario(r):
    mode = r.choice(['create', 'update', 'update', 'update', 'update', 'late', 'late', 'draw', 'static', 'load'])
    ent = bytearray(0x100)
    pk = lambda o, f, v: struct.pack_into('<' + f, ent, o, v)
    ty = r.choice([0, 1, 2, 3, 4, 5, 5, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 200])
    if mode == 'late' and r.random() < 0.8:
        ty = 6                                                          # the only type LateUpdate handles
    for n, f, o in EF:
        if f == 'i':
            v = r.choice([0, 0, 1, -1, r.randint(-0x80000, 0x80000), r.randint(-2**31, 2**31 - 1)])
        elif f == 'B':
            v = r.randint(0, 255)
        elif f == 'H':
            v = r.randint(0, 0xffff)
        elif f == 'h':
            v = r.choice([0, 1, 2, 3, 4, 7, -1, r.randint(-40, 40)])
        else:
            v = 0
        pk(o, f, v)
    pk(0x84, 'B', ty)
    pk(0x85, 'B', r.choice([0, 1, 2, 2, 3]))
    pk(0x28, 'i', r.choice([0, 1, 2, -1, -2]))
    pk(0x80, 'i', r.choice([0, 1, 2, 3, 4, -3, 7]))
    pk(0x5d, 'B', r.randint(0, 1))
    cnt = r.choice([1, 2, 5, 9, 0])
    pk(0x76, 'H', cnt)
    pk(0x68, 'i', r.choice([cnt - 1, cnt - 2, cnt, r.randint(-2, 12)]))
    pk(0xb0, 'i', r.choice([0, 0, 1]))
    pk(0xac, 'i', r.choice([0, 1, 1]))
    pk(0xb4, 'i', r.choice([0, 0, 0, 1]))
    pk(0xbc, 'i', r.choice([0, 1, 2, 3]))
    pk(0xc8, 'B', r.choice([0, 1, 1, 2]))
    pk(0xaa, 'h', r.choice([-1, 0, 1, 2, 3, 4, 5, 8, 12, r.randint(-5, 30)]))
    if ty == 6 and r.random() < 0.7:
        pk(0xaa, 'h', r.choice([0, -1, -7]))
    if ty in (7, 9):
        pk(0xa8, 'h', r.choice([1, 2, 3, 4, -3, r.randint(1, 9)]))   # the interval (a zero would divide by it)
    if ty == 8:
        pk(0xa8, 'h', r.randint(0, 6))                                # the chain's index
    pk(0x88, 'Q', PARENT if r.random() < 0.5 else 0)
    pk(0xa0, 'Q', ANCHOR if r.random() < 0.4 else 0)
    st = bytearray(0x50)
    struct.pack_into('<H', st, 4, r.randint(0, 0xffff))
    struct.pack_into('<4h', st, 6, *[r.randint(-30, 30) for _ in range(4)])
    struct.pack_into('<HH', st, 0xe, r.randint(0, 0xffff), r.randint(0, 0xffff))
    struct.pack_into('<i', st, 0x14, r.choice([0, 1, 2, 3, 50, -1]))
    struct.pack_into('<14i', st, 0x18, -0x40000, -0x40000, 0x40000, -0x40000, -0x40000, -0x140000, 0x40000, -0x140000,
                     -0x80000, -0x1c0000, 0x80000, -0x1c0000, 0, -0x240000)
    players = []
    for _ in range(r.randint(0, NP)):
        p = bytearray(PSIZE)
        ex = struct.unpack_from('<i', ent, 8)[0]
        struct.pack_into('<i', p, 8, ex if r.random() < 0.4 else s32(r.randint(-0x100000, 0x100000) + ex))
        struct.pack_into('<i', p, 0x18, r.randint(-0x50000, 0x50000))
        struct.pack_into('<b', p, 0xe8, r.choice([0, 0, 1, 2, 3, 4]))
        struct.pack_into('<Q', p, 0xf0, BASE + r.choice([0x1e9b80, 0x1eaa20, 0x1e7ac0, 0x1e7f80, 0x1ea160]))
        struct.pack_into('<i', p, 0x1c4, r.choice([0, 0, 0, 1, -1]))
        struct.pack_into('<i', p, 0x1cc, r.choice([0, 0, 0, 5]))
        players.append(p)
    parent = bytearray(0x100)
    struct.pack_into('<ii', parent, 8, r.randint(-2**31, 2**31 - 1), r.randint(-2**31, 2**31 - 1))
    struct.pack_into('<H', parent, 0x3e, r.choice([0, 3, 3, 3]))
    parent[0x57] = r.randint(0, 15)
    anchor = bytearray(struct.pack('<ii', r.randint(-2**31, 2**31 - 1), r.randint(-2**31, 2**31 - 1)))
    par = [0] * 50
    par[0] = r.choice([0, 1, 1, 2, -1])
    par[1] = r.choice([0x31, 0x31, 0, 5])
    par[2] = r.choice([0, 0, 0, 0, 1])
    par[3] = XCLASS
    par[4], par[5] = r.randint(0, 15), r.randint(0, 15)
    par[6], par[7] = r.randint(-0x8000, 0x7fff), r.randint(-0x8000, 0x7fff)
    par[8] = r.choice([0, 1, 2, 3, 4, 5, 6, -1])
    for k in range(16):
        par[10 + k] = r.randint(-40, 40)
    for k in range(NP):
        par[30 + k] = r.choice([0, 1, 1, 2])
    par[40:44] = [r.randint(-30, 30) for _ in range(4)]
    data = r.choice([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 0x1234, 0x7fff0102])
    return mode, ent, st, players, parent, anchor, par, data


MODES = ['create', 'update', 'late', 'draw', 'static', 'load']


def main(exe, iterations=20000):
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'w.cpp'
        src.write_text(WRAP)
        lib = Path(tmp) / 'w.so'
        subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', f'-I{ROOT}',
                        str(src), '-o', str(lib)], check=True)
        dll = ctypes.CDLL(str(lib))
        dll.step.restype = ctypes.c_int
        orig = Original(exe)
        r = random.Random(0x45585031)
        bad = {m: 0 for m in MODES}
        runs = {m: 0 for m in MODES}
        for it in range(iterations):
            mode, ent, st, players, parent, anchor, par, data = scenario(r)
            runs[mode] += 1
            we, ws, wp, wc, wlog = orig.run(mode, ent, st, players, parent, anchor, par, data)
            ge = (ctypes.c_ubyte * 0x100).from_buffer_copy(ent)
            gs = (ctypes.c_ubyte * 0x50).from_buffer_copy(st)
            gp = (ctypes.c_ubyte * (NP * PSIZE)).from_buffer_copy(b''.join(players) + bytes((NP - len(players)) * PSIZE))
            gc = (ctypes.c_ubyte * (NC * 0x100))()
            n = ctypes.c_int(0)
            log = (ctypes.c_longlong * 4000)()
            nl = dll.step(MODES.index(mode), ge, gs, gp, len(players), (ctypes.c_ubyte * 0x100).from_buffer_copy(parent),
                          (ctypes.c_ubyte * 8).from_buffer_copy(anchor), gc, ctypes.byref(n),
                          (ctypes.c_int * len(par))(*par), log, data)
            glog = list(log[:nl])
            gpl = [bytearray(bytes(gp)[i * PSIZE:(i + 1) * PSIZE]) for i in range(len(players))]
            diffs = []
            for name, f, o in EF:
                a, b = struct.unpack_from('<' + f, we, o)[0], struct.unpack_from('<' + f, bytes(ge), o)[0]
                if a != b:
                    diffs.append((name, a, b))
            if bytes(ws[4:0x18]) != bytes(gs)[4:0x18]:
                diffs.append(('static', bytes(ws[4:0x18]).hex(), bytes(gs)[4:0x18].hex()))
            for i in range(len(players)):
                for name, f, o in PF:
                    a, b = struct.unpack_from('<' + f, wp[i], o)[0], struct.unpack_from('<' + f, gpl[i], o)[0]
                    if a != b:
                        diffs.append((f'p{i}.{name}', a, b))
            if wc != bytes(gc)[:len(wc)] or n.value * 0x100 != len(wc):
                diffs.append(('created', n.value, len(wc) // 0x100))
            if [x & 0xffffffffffffffff for x in wlog] != [x & 0xffffffffffffffff for x in glog]:
                diffs.append(('calls', wlog[:40], glog[:40]))
            if diffs:
                bad[mode] += 1
                if sum(bad.values()) <= 4:
                    print('MISMATCH', it, mode, 'type', ent[0x84], diffs)
        for m in MODES:
            print(f'{m}: {runs[m] - bad[m]}/{runs[m]} identical')
        total = sum(runs.values()) - sum(bad.values())
        print(f'{total}/{iterations} identical')
        return 1 if any(bad.values()) else 0


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000))
