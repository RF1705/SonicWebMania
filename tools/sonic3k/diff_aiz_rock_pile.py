#!/usr/bin/env python3
"""Differential check of aiz_rock_pile.hpp and debris.hpp against SonicOrigins.exe.

Runs the AIZRockPile's StaticLoad 0x26cd50 once (its tables, compared with the core's), then its Create 0x26d2b0
(sizes, in the editor), Update 0x26d910 (up to three players of all characters, pushing, rolling, on its top and
its sides, sidekicks, shields, a SuperHammer) with the break 0x26d6b0, and the Debris' Create 0x1c5e80 (all types,
with and without a ScreenWrap) and Update 0x1c6aa0 (delays, State_Move 0x1c6460, the other states, timers, off
screen) in the Unicorn emulator, with the original state-slot setter and runner. Stubs: the engine calls (the
entity loop API +0x18, BreakForeachLoop +0x28, GetEntity +0x38, GetEntitySlot +0x40, ResetEntity +0x60,
CreateEntity +0x70, CheckOnScreen +0x80, SetSpriteAnimation +0x388, GetHitbox +0x3b0, GetFrameID +0x3b8,
ProcessAnimation +0x3c8, GetTileLayer +0x3d8, PlaySfx +0x4d0), the player box check 0x1dfe20 (a side and a
deterministic push from the scenario), the SuperHammer check 0x9d600, the ScreenWrap check 0x1b1110 and wrap
0x1b1230, the Debris' player check 0x1c5da0 and its other states. Every field of the entities and the players and
the order and arguments of all calls are compared with the cores. The executable is read locally and never
committed.

    python3 diff_aiz_rock_pile.py /path/to/SonicOrigins.exe [iterations]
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

ROOT = Path(__file__).resolve().parent
BASE = 0x140000000
API_PTR, SCENEINFO_PTR = 0x142e70150, 0x142e70188
ZONE_PTR, PLAYER_PTR, ROCK_PTR, DEBRIS_PTR = 0x143db5ce0, 0x143db5958, 0x143db7780, 0x143db5470
WRAP_A, WRAP_B = 0x143fba480, 0x143db5048
STATIC_LOAD, CREATE, UPDATE = 0x14026cd50, 0x14026d2b0, 0x14026d910
D_CREATE, D_UPDATE = 0x1401c5e80, 0x1401c6aa0
CHECK_BOX, HAMMER, WRAP_CHECK, WRAP_MOVE, D_PLAYERS = 0x1401dfe20, 0x14009d600, 0x1401b1110, 0x1401b1230, 0x1401c5da0
D_OTHER = (0x1401c6530, 0x1401c69d0)
API, STUBS, DATA, ROCK, PLAYERS, PIECES, STACK, RET = (0x310000000, 0x320000000, 0x330000000, 0x340000000,
                                                       0x350000000, 0x360000000, 0x7ff00000, 0x370000000)
SCENEINFO, ZONE, PSTATIC, RSTATIC, DSTATIC, HITBOX, SHIELD, HAMMER_E, LAYER = (
    DATA, DATA + 0x1000, DATA + 0x2000, DATA + 0x4000, DATA + 0x5000, DATA + 0x6000, DATA + 0x7000, DATA + 0x8000,
    DATA + 0x9000)
FN = {0x18: 'active', 0x28: 'break', 0x38: 'entity', 0x40: 'slot', 0x60: 'reset', 0x70: 'create', 0x80: 'onscreen',
      0x388: 'anim', 0x3b0: 'hitbox', 0x3b8: 'frameid', 0x3c8: 'process', 0x3d8: 'layer', 0x4d0: 'sfx'}
PLAYER_CLASS, DEBRIS_CLASS = 7, 0x2d
PSIZE, RSIZE, DSIZE = 0x3c0, 0xc8, 0x148
SLOTS = (0xf0,)
TABLE_OFFS = (0x4, 0x24, 0x44, 0x64, 0x84, 0xac, 0xd4, 0x104, 0x134, 0x174, 0x1b4, 0x1f4)

WRAP = r'''
#include "aiz_rock_pile.hpp"
#include "debris.hpp"
#include <cstring>
#include <vector>
using namespace s3k_rock_pile;
typedef long long i64;

#define FIELD(s, m, off) std::memcpy(dir ? (void*)(b + (off)) : (void*)&(s).m, dir ? (const void*)&(s).m : (const void*)(b + (off)), sizeof((s).m))
static void slot(StateSlot& s, unsigned char* b, int dir) {
    FIELD(s, callback, 0); FIELD(s, timer, 8); FIELD(s, priority, 0xf);
}
static void rock_io(RockPileEntity& e, unsigned char* b, int dir) {
    FIELD(e, x, 8); FIELD(e, y, 0xc); FIELD(e, update_range_x, 0x20); FIELD(e, update_range_y, 0x24);
    FIELD(e, active, 0x54); FIELD(e, draw_group, 0x57); FIELD(e, visible, 0x5d); FIELD(e, smash_top, 0x60);
    FIELD(e, pushable, 0x64); FIELD(e, smash_sides, 0x68); FIELD(e, size, 0x6c); FIELD(e, only_knux, 0x70);
    FIELD(e, only_mighty, 0x74); FIELD(e, offsets, 0x78); FIELD(e, speeds_top, 0x80); FIELD(e, speeds_right, 0x88);
    FIELD(e, speeds_left, 0x90); FIELD(e, start_x, 0xb8); FIELD(e, start_y, 0xbc); FIELD(e, push_timer, 0xc0);
}
static void player_io(RockPlayer& p, unsigned char* b, int dir) {
    FIELD(p, x, 8); FIELD(p, y, 0xc); FIELD(p, vel_x, 0x18); FIELD(p, vel_y, 0x1c); FIELD(p, ground_vel, 0x34);
    FIELD(p, on_ground, 0x50); FIELD(p, direction, 0x56); FIELD(p, collision_mode, 0x5a); FIELD(p, shield, 0xe8);
    slot(p.state, b + 0xf0, dir); FIELD(p, animation, 0x144); FIELD(p, ani_frames, 0x190);
    FIELD(p, character, 0x1a8); FIELD(p, field_1e0, 0x1e0); FIELD(p, field_1f4, 0x1f4); FIELD(p, sidekick, 0x20c);
}
static void debris_io(s3k_debris::DebrisEntity& e, unsigned char* b, int dir) {
    FIELD(e, x, 8); FIELD(e, y, 0xc); FIELD(e, vel_x, 0x18); FIELD(e, vel_y, 0x1c); FIELD(e, update_range_x, 0x20);
    FIELD(e, update_range_y, 0x24); FIELD(e, rotation, 0x30); FIELD(e, active, 0x54); FIELD(e, draw_group, 0x57);
    FIELD(e, draw_fx, 0x5b); FIELD(e, visible, 0x5d); slot(e.state, b + 0x60, dir);
    FIELD(e, fragment_timer, 0xf0); FIELD(e, gravity, 0xf4); FIELD(e, blink, 0xf8); FIELD(e, animating, 0xfc);
    FIELD(e, rotate_speed, 0x100); FIELD(e, delay_rotation, 0x104); FIELD(e, field_108, 0x108);
    FIELD(e, timer, 0x10c); FIELD(e, delay, 0x110); FIELD(e, type, 0x114); FIELD(e, start_x, 0x118);
    FIELD(e, start_y, 0x11c); FIELD(e, hurts, 0x120); FIELD(e, screen_relative, 0x130); slot(e.draw, b + 0x138, dir);
}

struct Eng {
    int n; const i64* sides; int nsides; const i64* par;
    i64* log; int nlog = 0; int ks = 0;
    std::vector<RockPlayer> ps;
    std::vector<Piece> pieces;
    bool reset = false;
    s3k_debris::DebrisEntity* debris = nullptr;
    void put(i64 v) { log[nlog++] = v; }
    // the rock pile
    void set_animation(std::uint16_t frames, std::uint16_t anim, std::int32_t frame) {
        put(3); put(0); put(frames); put(anim); put(1); put(frame);
    }
    void set_player_animation(RockPlayer& p, std::uint16_t frames, std::uint16_t anim) {
        put(3); put(1); put(frames); put(anim); put(0); put(0);
        p.animation = anim;
    }
    void set_debris_animation(Piece&, std::uint16_t frames, std::uint16_t anim) {
        put(3); put(2); put(frames); put(anim); put(1); put(0);
    }
    Piece& create_debris(std::int32_t x, std::int32_t y) {
        put(7); put(2); put(x); put(y);
        pieces.emplace_back();
        return pieces.back();
    }
    void play_sfx(std::uint16_t s) { put(4); put(s); }
    void reset_self() { put(8); reset = true; }
    template <class F> void for_each_player(F f) {
        for (int i = 0; i < n; ++i) {
            if (!f(ps[i])) { put(9); return; }
        }
    }
    int check_box(RockPlayer& p) {
        put(1); put(&p - ps.data());
        const int side = (int)sides[ks++ % nsides];
        p.x = (std::int32_t)((std::uint32_t)p.x + (std::uint32_t)(side * 0x10101));
        p.y = (std::int32_t)((std::uint32_t)p.y - (std::uint32_t)(side * 0x111));
        p.vel_x >>= 1;
        p.vel_y = -p.vel_y;
        p.ground_vel = (std::int32_t)((std::uint32_t)p.ground_vel ^ (std::uint32_t)(side << 15));
        if (side == 1) p.on_ground = 1;
        if (p.y & 0x1000) p.animation = (std::uint16_t)(p.animation + side);
        p.collision_mode = (std::uint8_t)(p.collision_mode ^ side);
        return side;
    }
    int shield_animation(RockPlayer& p) {
        put(10); put((i64)(&p - ps.data()) + 0x10 + par[8]);
        return (int)par[9];
    }
    bool super_hammer(std::int32_t& vx, std::int32_t& vy) {
        put(11);
        vx = (std::int32_t)par[11]; vy = (std::int32_t)par[12];
        return par[10] != 0;
    }
    // the debris
    void clear_animators(s3k_debris::DebrisEntity&) {
        put(3); put(3); put(0xffff); put(0); put(1); put(0);
        put(3); put(4); put(0xffff); put(0); put(1); put(0);
    }
    void process_animation(s3k_debris::DebrisEntity&) { put(12); }
    int frame_id(s3k_debris::DebrisEntity&) { put(13); return (int)par[13]; }
    void destroy(s3k_debris::DebrisEntity& e) { put(8); e = s3k_debris::DebrisEntity{}; }
    bool run_state(s3k_debris::DebrisEntity&, std::uint64_t cb) { put(14); put(cb); return true; }
    void check_players(s3k_debris::DebrisEntity&) { put(15); }
    bool on_screen(s3k_debris::DebrisEntity&) { put(16); return par[14] != 0; }
    int layer_height() { put(17); put(par[16]); return (int)par[15]; }
};

extern "C" int run(int mode, unsigned char* eb, unsigned char* pb, int n, const i64* par, const i64* sides,
                   int nsides, i64* log, unsigned char* pieces_out) {
    Eng g{n, sides, nsides, par, log, 0, 0, {}, {}, false, nullptr};
    g.ps.resize(n);
    for (int i = 0; i < n; ++i) player_io(g.ps[i], pb + i * 0x3c0, 0);
    if (mode < 2) {
        RockPileEntity e; rock_io(e, eb, 0);
        RockPileContext c;
        c.in_editor = par[0] == 1; c.act = (std::int32_t)par[1]; c.draw_group = (std::uint8_t)par[2];
        c.debris_group = (std::uint8_t)par[3]; c.ani_frames = (std::uint16_t)par[4];
        c.sfx_break = (std::uint16_t)par[5]; c.sfx_push = (std::uint16_t)par[6];
        if (mode == 0) create(e, c, g);
        else update(e, c, g);
        if (g.reset) e = RockPileEntity{};
        rock_io(e, eb, 1);
    } else {
        s3k_debris::DebrisEntity e; debris_io(e, eb, 0);
        s3k_debris::DebrisContext c;
        c.in_editor = par[0] != 0; c.draw_group = (std::uint8_t)par[3]; c.screen_wrap = par[7] != 0;
        if (mode == 2) s3k_debris::create(e, (std::uint64_t)par[17], c, g);
        else s3k_debris::update(e, c, g);
        debris_io(e, eb, 1);
    }
    for (int i = 0; i < n; ++i) player_io(g.ps[i], pb + i * 0x3c0, 1);
    for (std::size_t i = 0; i < g.pieces.size(); ++i) {
        std::int32_t* o = (std::int32_t*)(pieces_out + 24 * i);
        o[0] = g.pieces[i].vel_x; o[1] = g.pieces[i].vel_y; o[2] = g.pieces[i].draw_group;
        o[3] = g.pieces[i].update_range_x; o[4] = g.pieces[i].update_range_y; o[5] = g.pieces[i].gravity;
    }
    log[g.nlog++] = (i64)g.pieces.size();
    return g.nlog;
}

extern "C" int table(int i) { return kTable[i]; }
'''


def load(mu, exe):
    data = Path(exe).read_bytes()
    pe = struct.unpack_from('<I', data, 0x3c)[0]
    count, opt = struct.unpack_from('<H', data, pe + 6)[0], struct.unpack_from('<H', data, pe + 20)[0]
    for i in range(count):
        o = pe + 24 + opt + 40 * i
        vsize, va, rsize, raw = struct.unpack_from('<IIII', data, o + 8)
        mu.mem_map(BASE + va, (max(vsize, rsize) + 0xfff) & ~0xfff, UC_PROT_ALL)
        mu.mem_write(BASE + va, data[raw:raw + min(rsize, vsize)])


def s32(v):
    v &= 0xffffffff
    return v - (1 << 32) if v >> 31 else v


class Original:
    def __init__(self, exe):
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_64)
        load(mu, exe)
        for va, size in ((API, 0x1000), (STUBS, 0x1000), (DATA, 0x10000), (ROCK, 0x1000), (PLAYERS, 0x2000),
                         (PIECES, 0x2000), (RET, 0x1000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        mu.mem_map(STACK - 0x10000, 0x20000, UC_PROT_ALL)
        mu.mem_write(API_PTR, struct.pack('<Q', API))
        mu.mem_write(SCENEINFO_PTR, struct.pack('<Q', SCENEINFO))
        for ptr, va in ((ZONE_PTR, ZONE), (PLAYER_PTR, PSTATIC), (ROCK_PTR, RSTATIC), (DEBRIS_PTR, DSTATIC)):
            mu.mem_write(ptr, struct.pack('<Q', va))
        for off in FN:
            mu.mem_write(API + off, struct.pack('<Q', STUBS + off))
            mu.mem_write(STUBS + off, b'\xc3')
        mu.mem_write(RET, b'\xf4')
        mu.hook_add(UC_HOOK_CODE, self.stub, begin=STUBS, end=STUBS + 0xfff)
        for a in (CHECK_BOX, HAMMER, WRAP_CHECK, WRAP_MOVE, D_PLAYERS) + D_OTHER:
            mu.hook_add(UC_HOOK_CODE, self.hooked, begin=a, end=a)
        mu.mem_write(PSTATIC, struct.pack('<H', PLAYER_CLASS))
        mu.mem_write(DSTATIC, struct.pack('<H', DEBRIS_CLASS))
        # the rock pile's StaticLoad
        self.log = []
        mu.mem_write(STACK, struct.pack('<Q', RET))
        mu.reg_write(UC_X86_REG_RSP, STACK)
        mu.reg_write(UC_X86_REG_RCX, RSTATIC)
        mu.emu_start(STATIC_LOAD, RET, count=200000)
        self.static = bytes(mu.mem_read(RSTATIC, 0x23c))

    def ret(self, value=None):
        mu = self.mu
        rsp = mu.reg_read(UC_X86_REG_RSP)
        mu.reg_write(UC_X86_REG_RIP, struct.unpack('<Q', mu.mem_read(rsp, 8))[0])
        mu.reg_write(UC_X86_REG_RSP, rsp + 8)
        if value is not None:
            mu.reg_write(UC_X86_REG_RAX, value & 0xffffffffffffffff)

    def i32(self, a):
        return struct.unpack('<i', self.mu.mem_read(a, 4))[0]

    def put32(self, a, v):
        self.mu.mem_write(a, struct.pack('<I', v & 0xffffffff))

    def hooked(self, mu, address, size, user):
        rcx, rdx, r8 = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX), mu.reg_read(UC_X86_REG_R8)
        if address == CHECK_BOX:
            assert rdx == ROCK and r8 == HITBOX
            p = rcx
            self.log += [1, (p - PLAYERS) // PSIZE]
            side = self.sides[self.ks % len(self.sides)]
            self.ks += 1
            self.put32(p + 8, self.i32(p + 8) + side * 0x10101)
            self.put32(p + 0xc, self.i32(p + 0xc) - side * 0x111)
            self.put32(p + 0x18, self.i32(p + 0x18) >> 1)
            self.put32(p + 0x1c, -self.i32(p + 0x1c))
            self.put32(p + 0x34, self.i32(p + 0x34) ^ (side << 15))
            if side == 1:
                self.put32(p + 0x50, 1)
            if self.i32(p + 0xc) & 0x1000:
                a = struct.unpack('<H', mu.mem_read(p + 0x144, 2))[0]
                mu.mem_write(p + 0x144, struct.pack('<H', (a + side) & 0xffff))
            mu.mem_write(p + 0x5a, bytes([mu.mem_read(p + 0x5a, 1)[0] ^ side]))
            self.ret(side)
        elif address == HAMMER:
            assert rcx == ROCK and rdx == HITBOX
            self.log += [11]
            mu.mem_write(r8, struct.pack('<Q', HAMMER_E))
            mu.mem_write(HAMMER_E + 0x18, struct.pack('<ii', self.par[11], self.par[12]))
            self.ret(1 if self.par[10] else 0)
        elif address == WRAP_CHECK:
            self.ret(1 if self.par[7] else 0)
        elif address == WRAP_MOVE:
            self.ret()
        elif address == D_PLAYERS:
            assert rcx == ROCK
            if self.i32(ROCK + 0x120):
                self.log += [15]
            self.ret()
        else:
            assert rcx == ROCK
            self.log += [14, address - BASE]
            self.ret()

    def stub(self, mu, address, size, user):
        name = FN[address - STUBS]
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        r8, r9 = mu.reg_read(UC_X86_REG_R8), mu.reg_read(UC_X86_REG_R9)
        par = self.par
        if name == 'active':
            assert rcx & 0xffff == PLAYER_CLASS
            cur = struct.unpack('<Q', mu.mem_read(rdx, 8))[0]
            lst = [PLAYERS + i * PSIZE for i in range(self.n)]
            nxt = lst[0] if cur == 0 and lst else (lst[lst.index(cur) + 1] if cur in lst and lst.index(cur) + 1 < len(lst) else 0)
            mu.mem_write(rdx, struct.pack('<Q', nxt))
            mu.reg_write(UC_X86_REG_RAX, 1 if nxt else 0)
        elif name == 'break':
            self.log += [9]
        elif name == 'slot':
            self.slot_of = (rcx - PLAYERS) // PSIZE + 0x10
            mu.reg_write(UC_X86_REG_RAX, self.slot_of)
        elif name == 'entity':
            self.log += [10, rcx & 0xffff]
            mu.mem_write(SHIELD + 0x94, struct.pack('<H', par[9] & 0xffff))
            mu.reg_write(UC_X86_REG_RAX, SHIELD)
        elif name == 'reset':
            assert rcx == ROCK and rdx == 0 and r8 == 0
            self.log += [8]
            mu.mem_write(ROCK, bytes(0x148))
        elif name == 'create':
            assert rcx & 0xffff == DEBRIS_CLASS
            self.log += [7, rdx, s32(r8), s32(r9)]
            mu.reg_write(UC_X86_REG_RAX, PIECES + self.npieces * DSIZE)
            self.npieces += 1
        elif name == 'onscreen':
            assert rcx == ROCK and rdx == ROCK + 0x20
            self.log += [16]
            mu.reg_write(UC_X86_REG_RAX, 1 if par[14] else 0)
        elif name == 'anim':
            frame = struct.unpack('<i', mu.mem_read(mu.reg_read(UC_X86_REG_RSP) + 0x28, 4))[0]
            if r8 == ROCK + 0x98:
                kind = 0
            elif r8 == ROCK + 0x90:
                kind = 3
            elif r8 == ROCK + 0xb0:
                kind = 4
            elif PLAYERS <= r8 < PLAYERS + 0x2000:
                assert (r8 - PLAYERS) % PSIZE == 0x138
                kind = 1
                mu.mem_write(r8 + 0xc, struct.pack('<H', rdx & 0xffff))
            else:
                assert (r8 - PIECES) % DSIZE == 0x70
                kind = 2
            self.log += [3, kind, rcx & 0xffff, rdx & 0xffff, r9 & 0xff, frame]
        elif name == 'hitbox':
            assert rcx == ROCK + 0x98 and rdx & 0xff == 1
            mu.reg_write(UC_X86_REG_RAX, HITBOX)
        elif name == 'frameid':
            assert rcx == ROCK + 0x70
            self.log += [13]
            mu.reg_write(UC_X86_REG_RAX, par[13] & 0xffff)
        elif name == 'process':
            assert rcx == ROCK + 0x70
            self.log += [12]
        elif name == 'layer':
            self.log += [17, rcx & 0xffff]
            mu.mem_write(LAYER + 0xa, struct.pack('<H', par[15] & 0xffff))
            mu.reg_write(UC_X86_REG_RAX, LAYER)
        elif name == 'sfx':
            assert rdx & 0xffffffff == 0 and r8 & 0xff == 0xff
            self.log += [4, rcx & 0xffff]
        self.ret()

    def run(self, mode, eb, pb, n, par, sides):
        mu = self.mu
        self.n, self.par, self.sides, self.log, self.ks, self.npieces = n, par, sides, [], 0, 0
        eb = bytearray(eb)
        if mode < 2:
            for o in (0x78, 0x80, 0x88, 0x90):
                v = struct.unpack_from('<Q', eb, o)[0]
                if v:
                    struct.pack_into('<Q', eb, o, v + RSTATIC)
        else:
            for o in (0x60, 0x138):
                v = struct.unpack_from('<Q', eb, o)[0]
                if v:
                    struct.pack_into('<Q', eb, o, v + BASE)
        mu.mem_write(ROCK, bytes(eb) + bytes(0x148 - len(eb)))
        pb = bytearray(pb)
        for i in range(n):
            o = i * PSIZE + 0xf0
            cb = struct.unpack_from('<Q', pb, o)[0]
            if cb:
                struct.pack_into('<Q', pb, o, cb + BASE)
        mu.mem_write(PLAYERS, bytes(pb))
        mu.mem_write(PIECES, bytes(0x2000))
        mu.mem_write(SCENEINFO + 0x2c, struct.pack('<i', par[0]))
        mu.mem_write(ZONE + 4, struct.pack('<i', par[1]))
        mu.mem_write(ZONE + 0x25e, bytes([par[2], par[3]]))
        mu.mem_write(ZONE + 0x244, struct.pack('<H', par[16]))
        mu.mem_write(RSTATIC + 0x234, struct.pack('<HHH', par[4], par[5], par[6]))
        mu.mem_write(PSTATIC + 0x1174, struct.pack('<H', par[8]))
        mu.mem_write(STACK, struct.pack('<Q', RET))
        mu.reg_write(UC_X86_REG_RSP, STACK)
        mu.reg_write(UC_X86_REG_RCX, ROCK)
        mu.reg_write(UC_X86_REG_RDX, par[17] & 0xffffffffffffffff)
        mu.emu_start((CREATE, UPDATE, D_CREATE, D_UPDATE)[mode], RET, count=400000)
        assert mu.reg_read(UC_X86_REG_RIP) == RET
        size = RSIZE if mode < 2 else DSIZE
        eb = bytearray(mu.mem_read(ROCK, size))
        if mode < 2:
            for o in (0x78, 0x80, 0x88, 0x90):
                v = struct.unpack_from('<Q', eb, o)[0]
                if v:
                    struct.pack_into('<Q', eb, o, v - RSTATIC)
        else:
            for o in (0x60, 0x138):
                v = struct.unpack_from('<Q', eb, o)[0]
                if v:
                    struct.pack_into('<Q', eb, o, v - BASE)
        pb = bytearray(mu.mem_read(PLAYERS, n * PSIZE))
        for i in range(n):
            o = i * PSIZE + 0xf0
            cb = struct.unpack_from('<Q', pb, o)[0]
            if cb:
                struct.pack_into('<Q', pb, o, cb - BASE)
        pieces = []
        for i in range(self.npieces):
            d = bytes(mu.mem_read(PIECES + i * DSIZE, DSIZE))
            pieces += [struct.unpack_from('<i', d, 0x18)[0], struct.unpack_from('<i', d, 0x1c)[0], d[0x57],
                       struct.unpack_from('<i', d, 0x20)[0], struct.unpack_from('<i', d, 0x24)[0],
                       struct.unpack_from('<i', d, 0xf4)[0]]
            rest = bytearray(d)
            for o, k in ((0x18, 8), (0x20, 8), (0x57, 1), (0xf4, 4)):
                rest[o:o + k] = bytes(k)
            assert not any(rest), 'the break writes only these fields of a piece'
        return eb, pb, self.log + [self.npieces], pieces


def rnd32(r):
    return r.choice([r.randint(-0x80000000, 0x7fffffff), r.randint(-0x80000, 0x80000), 0])


STATES = [0, 0x1eaa20, 0x1e63a0, 0x1ea160, 0x1e7c10, 0x1eba50]
CHARS = [1, 2, 4, 8, 0x10]


def rock_scenario(r, mode):
    eb = bytearray(RSIZE)
    size = r.choice([0, 1, 2, 0, 1, 2, 3, r.randint(-2, 9)])
    if mode == 1 and size not in (0, 1, 2) and r.random() < 0.8:
        size = r.randint(0, 2)
    tables = {0: (0x4, 0x24, 0x44, 0x64), 1: (0x84, 0xac, 0xd4, 0x104), 2: (0x134, 0x174, 0x1b4, 0x1f4)}
    for off, fmt, v in ((8, 'i', rnd32(r)), (0xc, 'i', rnd32(r)), (0x60, 'i', r.choice([0, 1, 1, 2])),
                        (0x64, 'i', r.choice([0, 0, 8, 32, -8, -32, r.randint(-0x8000, 0x8000), rnd32(r)])),
                        (0x68, 'i', r.choice([0, 1, 1, 2])), (0x70, 'i', r.choice([0, 0, 1, 2])),
                        (0x74, 'i', r.choice([0, 0, 0, 1, 1, 2])), (0xc0, 'i', r.choice([0, r.randint(0, 100), 17, 34, 68, -17, rnd32(r)]))):
        struct.pack_into('<' + fmt, eb, off, v)
    if mode == 0:
        struct.pack_into('<i', eb, 0x6c, size)
    else:
        sz = size if size in tables else 0
        struct.pack_into('<i', eb, 0x6c, (4, 5, 8)[sz])
        for o, t in zip((0x78, 0x80, 0x88, 0x90), tables[sz]):
            struct.pack_into('<Q', eb, o, t)
        sx = struct.unpack_from('<i', eb, 8)[0]
        if r.random() < 0.7:
            struct.pack_into('<i', eb, 0xb8, s32(sx + r.choice([0, 0x10000, -0x10000, r.randint(-0x400000, 0x400000)])))
        else:
            struct.pack_into('<i', eb, 0xb8, rnd32(r))
        struct.pack_into('<i', eb, 0xbc, rnd32(r))
        if r.random() < 0.2:
            # at the end of its range, a step either side
            limit = s32(struct.unpack_from('<i', eb, 0xb8)[0] + (struct.unpack_from('<i', eb, 0x64)[0] << 16))
            struct.pack_into('<i', eb, 8, s32(limit + r.choice([0, 0, 0x10000, -0x10000])))
            struct.pack_into('<i', eb, 0xc0, r.choice([0, 34, 68, 17]))
    n = r.choice([0, 1, 1, 1, 2, 3]) if mode == 1 else 0
    pb = bytearray(n * PSIZE)
    for i in range(n):
        o = i * PSIZE
        for off, fmt, v in ((8, 'i', rnd32(r)), (0xc, 'i', rnd32(r)), (0x18, 'i', rnd32(r)), (0x1c, 'i', rnd32(r)),
                            (0x34, 'i', r.choice([0, 0x48000, -0x48000, 0x47fff, -0x47fff, 0x60000, rnd32(r)])),
                            (0x50, 'i', r.choice([0, 1, 1, 2])), (0x56, 'B', r.choice([0, 1, 2])),
                            (0x5a, 'B', r.choice([0, 1, 2, 3])), (0xe8, 'B', r.choice([0, 0, 3, 3, 1])),
                            (0x144, 'H', r.choice([0xf, 0xf, 0x14, 0x15, 0x16, 0x46, 0x47, 0x48, 0x49, 0x4a, 0x4b, 0x13, 0,
                                                   r.randint(0, 0x60)])),
                            (0x190, 'H', r.randint(0, 9)), (0x1a8, 'i', r.choice(CHARS + [0])),
                            (0x1e0, 'i', r.choice([0, 0, 1])), (0x1f4, 'i', r.choice([0, 2, 2, 1])),
                            (0x20c, 'i', r.choice([0, 0, 0, 1]))):
            struct.pack_into('<' + fmt, pb, o + off, v)
        if r.random() < 0.15:
            # a player the only-Knuckles and only-Mighty piles let through
            struct.pack_into('<ii', eb, 0x70, r.choice([0, 1]), 1)
            struct.pack_into('<i', pb, o + 0x1a8, r.choice([0x10, 4]))
            struct.pack_into('<H', pb, o + 0x144, r.choice([0x46, 0xf, 0x48]))
        struct.pack_into('<Q', pb, o + 0xf0, r.choice(STATES))
        struct.pack_into('<i', pb, o + 0xf8, r.randint(0, 3))
        pb[o + 0xff] = r.choice([0, 0, 1, 0xff])
    sides = [r.choice([0, 1, 1, 2, 3, 2, 3, 4, r.randint(0, 6)]) for _ in range(r.randint(1, 4))]
    return eb, pb, n, sides


DSTATES = [0, 0x1c6460, 0x1c6460, 0x1c6460, 0x1c6530, 0x1c69d0]


def debris_scenario(r, mode):
    eb = bytearray(DSIZE)
    for off, fmt, v in ((8, 'i', rnd32(r)), (0xc, 'i', rnd32(r)), (0x18, 'i', rnd32(r)), (0x1c, 'i', rnd32(r)),
                        (0x20, 'i', r.choice([0x800000, 0x800000, -1, 0, rnd32(r)])),
                        (0x24, 'i', r.choice([0x800000, 0x800000, -1, 0, rnd32(r)])), (0x30, 'i', rnd32(r)),
                        (0x54, 'B', r.choice([2, 2, 4, 0, 1])), (0x57, 'B', r.randint(0, 15)), (0x5d, 'B', r.choice([0, 1, 2])),
                        (0xf0, 'H', r.randint(0, 5)), (0xf4, 'i', r.choice([0x1800, rnd32(r)])), (0xf8, 'i', r.choice([0, 0, 1])),
                        (0xfc, 'i', r.choice([0, 1, 1])), (0x100, 'b', r.randint(-128, 127)), (0x104, 'i', rnd32(r)),
                        (0x108, 'i', r.choice([0, rnd32(r)])), (0x10c, 'i', r.choice([0, 0, 1, 2, -1, r.randint(0, 100)])),
                        (0x110, 'i', r.choice([0, 0, 0, 1, 2, -1, r.randint(0, 100)])), (0x114, 'b', r.choice([0, 1, 2, 3, 4, -1])),
                        (0x118, 'i', rnd32(r)), (0x11c, 'i', rnd32(r)), (0x120, 'i', r.choice([0, 0, 1])),
                        (0x130, 'i', r.choice([0, 0, 0, 1]))):
        struct.pack_into('<' + fmt, eb, off, v)
    struct.pack_into('<Q', eb, 0x60, r.choice(DSTATES))
    struct.pack_into('<i', eb, 0x68, r.choice([0, 0, 1, 5]))
    eb[0x6f] = r.choice([0, 1])
    struct.pack_into('<Q', eb, 0x138, r.choice([0, 0x1c6390]))
    return eb, bytearray(), 0, [0]


def scenario(r, mode):
    eb, pb, n, sides = rock_scenario(r, mode) if mode < 2 else debris_scenario(r, mode)
    par = [r.choice([0, 0, 0, 1, 2]) if mode in (0, 2) else 0, r.choice([0, 0, 1, r.randint(0, 3)]),
           r.randint(0, 15), r.randint(0, 15), r.randint(0, 99), 0x31, 0x32, r.choice([0, 0, 1]),
           r.choice([1, 2, 4]), r.choice([0, 2, 2, 1, 3]), 1 if r.random() < 0.15 else 0,
           r.choice([0, 0x40000, -0x40000, rnd32(r)]), r.choice([0, 0x40000, -0x40000, rnd32(r)]),
           r.choice([0, 0x39, 0x39, 3, 0x139]), r.choice([0, 1, 1]), r.choice([0, 0x80, r.randint(0, 0xffff)]),
           r.randint(0, 7), r.choice([0, 0, 1, 2, 3, 4, 0xff, 0x100, 1 << 33])]
    if mode in (0, 1) and r.random() < 0.3:
        par[7] = 0
    return eb, pb, n, par, sides


def main(exe, iterations=20000):
    r = random.Random(11)
    orig = Original(exe)
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'w.cpp'
        src.write_text(WRAP)
        lib = Path(tmp) / 'w.so'
        subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', f'-I{ROOT}',
                        str(src), '-o', str(lib)], check=True)
        dll = ctypes.CDLL(str(lib))
        dll.table.restype = ctypes.c_int
        for i in range((0x234 - 4) // 4):
            assert struct.unpack_from('<i', orig.static, 4 + 4 * i)[0] == dll.table(i), hex(4 + 4 * i)
        print('static tables identical')
        I64P = ctypes.POINTER(ctypes.c_longlong)
        dll.run.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int, I64P, I64P, ctypes.c_int,
                            I64P, ctypes.c_char_p]
        for it in range(iterations):
            mode = (0, 1, 1, 1, 2, 3, 3)[it % 7]
            eb, pb, n, par, sides = scenario(r, mode)
            oeb, opb, olog, opieces = orig.run(mode, eb, pb, n, par, sides)
            ceb = ctypes.create_string_buffer(bytes(eb), len(eb))
            cpb = ctypes.create_string_buffer(bytes(pb) or b'\0', max(len(pb), 1))
            arr = lambda v: (ctypes.c_longlong * max(len(v), 1))(*v)
            log = (ctypes.c_longlong * 4096)()
            out = ctypes.create_string_buffer(24 * 16)
            k = dll.run(mode, ceb, cpb, n, arr([int(x) for x in par]), arr(sides), len(sides), log, out)
            clog = [s32(log[i]) for i in range(k)]
            olog = [s32(v) for v in olog]
            cpieces = list(struct.unpack_from('<%di' % (6 * clog[-1]), out.raw)) if clog[-1] <= 16 else []
            ok = (bytes(oeb) == ceb.raw[:len(oeb)] and bytes(opb) == cpb.raw[:n * PSIZE] and olog == clog
                  and opieces == cpieces)
            if not ok:
                bad += 1
                if bad <= 5:
                    de = [hex(i) for i in range(len(oeb)) if oeb[i] != ceb.raw[i]]
                    dp = [hex(i) for i in range(n * PSIZE) if opb[i] != cpb.raw[i]]
                    j = next((i for i in range(min(len(olog), len(clog))) if olog[i] != clog[i]), min(len(olog), len(clog)))
                    print('mode', mode, 'entity', de, 'player', dp[:12], 'log@', j, olog[j:j + 12], clog[j:j + 12],
                          'pieces', [(i, opieces[i], cpieces[i] if i < len(cpieces) else None) for i in range(len(opieces)) if i >= len(cpieces) or opieces[i] != cpieces[i]][:8], par[10:13])
    print(f'{iterations - bad}/{iterations} identical')
    return bad


if __name__ == '__main__':
    sys.exit(1 if main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000) else 0)
