#!/usr/bin/env python3
"""Differential check of spikes.hpp against the Spikes object of SonicOrigins.exe.

Runs Create 0x1f72c0 (with data, and in the editor), Update 0x1f7b20 (all move states, offsets, up to three
players on and off its plane, with and without interaction), the hurt 0x1f6f20 (also directly: states, timers,
Amy's hammer animations, speeds) and Draw_Normal 0x1f7470 in the Unicorn emulator, with the original validity check
0x1df450 and state-slot setter 0x1400ad920; stubs for the engine calls (the entity loop API +0x20, SetSpriteAnimation
+0x388, PlaySfx +0x4d0, StopSfx +0x4d8, DrawSprite +0x2e8), the player box check 0x1dfe20 (a side and a deterministic
push from the scenario) and Player_Hurt 0x1e36a0 (a death flag, a state and a shield from the scenario). Every field
of the spikes and the players and the order and arguments of all calls are compared with the core. The executable
is read locally and never committed.

    python3 diff_spikes.py /path/to/SonicOrigins.exe [iterations]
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
ZONE_PTR, PLAYER_PTR, SPIKES_PTR = 0x143db5ce0, 0x143db5958, 0x143db5b78
CREATE, UPDATE, HURT, DRAW = 0x1401f72c0, 0x1401f7b20, 0x1401f6f20, 0x1401f7470
CHECK_BOX, PLAYER_HURT = 0x1401dfe20, 0x1401e36a0
API, STUBS, DATA, SPIKE, PLAYERS, STACK, RET = (0x310000000, 0x320000000, 0x330000000, 0x340000000, 0x350000000,
                                                0x7ff00000, 0x370000000)
SCENEINFO, ZONE, PSTATIC, SSTATIC = DATA, DATA + 0x1000, DATA + 0x2000, DATA + 0x4000
FN = {0x20: 'all', 0x388: 'anim', 0x4d0: 'sfx', 0x4d8: 'stop', 0x2e8: 'draw'}
PLAYER_CLASS = 7
PSIZE = 0x3c0
SLOTS = (0xf0, 0x100, 0x110)

WRAP = r'''
#include "spikes.hpp"
#include <cstring>
#include <vector>
using namespace s3k_spikes;
typedef long long i64;

#define FIELD(s, m, off) std::memcpy(dir ? (void*)(b + (off)) : (void*)&(s).m, dir ? (const void*)&(s).m : (const void*)(b + (off)), sizeof((s).m))
static void slot(StateSlot& s, unsigned char* b, int dir) {
    FIELD(s, callback, 0); FIELD(s, timer, 8); FIELD(s, priority, 0xf);
}
static void spikes_io(SpikesEntity& e, unsigned char* b, int dir) {
    FIELD(e, x, 8); FIELD(e, y, 0xc); FIELD(e, vel_x, 0x18); FIELD(e, vel_y, 0x1c); FIELD(e, update_range_x, 0x20);
    FIELD(e, update_range_y, 0x24); FIELD(e, alpha, 0x2c); FIELD(e, active, 0x54); FIELD(e, direction, 0x56);
    FIELD(e, draw_group, 0x57); FIELD(e, draw_fx, 0x5b); FIELD(e, visible, 0x5d); FIELD(e, on_screen, 0x5e);
    FIELD(e, type, 0x60); FIELD(e, moving, 0x64); FIELD(e, count, 0x68); FIELD(e, stagger, 0x69); FIELD(e, timer, 0x6a);
    FIELD(e, plane_filter, 0x6c); FIELD(e, move_state, 0x70); FIELD(e, move_offset, 0x74); FIELD(e, offset_x, 0x78);
    FIELD(e, offset_y, 0x7c); FIELD(e, hitbox_left, 0x84); FIELD(e, hitbox_top, 0x86); FIELD(e, hitbox_right, 0x88);
    FIELD(e, hitbox_bottom, 0x8a);
}
static void player_io(SpikesPlayer& p, unsigned char* b, int dir) {
    FIELD(p, x, 8); FIELD(p, y, 0xc); FIELD(p, vel_x, 0x18); FIELD(p, vel_y, 0x1c); FIELD(p, class_id, 0x3e);
    FIELD(p, interaction, 0x4c); FIELD(p, on_ground, 0x50); FIELD(p, direction, 0x56); FIELD(p, collision_plane, 0x59);
    FIELD(p, shield, 0xe8); slot(p.state, b + 0xf0, dir); slot(p.next_air_state, b + 0x100, dir);
    slot(p.next_ground_state, b + 0x110, dir); FIELD(p, animation, 0x144); FIELD(p, ani_frames, 0x190);
    FIELD(p, invincible_timer, 0x1c4); FIELD(p, blink_timer, 0x1cc); FIELD(p, character, 0x1a8);
    FIELD(p, underwater, 0x1dc); FIELD(p, field_1e0, 0x1e0); FIELD(p, field_218, 0x218); FIELD(p, field_21c, 0x21c);
    FIELD(p, sidekick, 0x20c); FIELD(p, apply_jump_cap, 0x2c0); FIELD(p, field_2c4, 0x2c4); FIELD(p, death_flag, 0x2fc);
    FIELD(p, field_388, 0x388); FIELD(p, field_38c, 0x38c);
}

struct Eng {
    unsigned char* pb; int n; const i64* sides; int nsides; const i64* hurts; int nhurts;
    i64* log; int nlog = 0; int ks = 0, kh = 0;
    std::vector<SpikesPlayer> ps;
    const SpikesEntity* spikes = nullptr;
    void put(i64 v) { log[nlog++] = v; }
    void play_sfx(std::uint16_t s) { put(4); put(s); }
    void stop_sfx(std::uint16_t s) { put(5); put(s); }
    void set_animation(SpikesPlayer& p, std::uint16_t frames, std::uint16_t anim) {
        put(3); put(frames); put(anim); put(0); put(0);
        p.animation = anim;
    }
    template <class F> void for_each_player(F f) {
        for (int i = 0; i < n; ++i) f(ps[i]);
    }
    int check_box(SpikesPlayer& p, const SpikesEntity& e) {
        put(1); put(e.x); put(e.y);
        const int side = (int)sides[ks++ % nsides];
        if (side) {
            p.y = (std::int32_t)((std::uint32_t)p.y + (std::uint32_t)(side * 0x111));
            p.vel_y >>= 1;
            if (side == 2) p.vel_x = -p.vel_x;
        }
        return side;
    }
    void player_hurt(SpikesPlayer& p) {
        put(2); put(p.vel_x);
        const i64* h = hurts + 4 * (kh++ % nhurts);
        p.death_flag = (std::uint8_t)h[0];
        p.state.callback = (std::uint64_t)h[1];
        p.state.priority = (std::uint8_t)h[2];
        p.shield = (std::uint8_t)h[3];
    }
};

extern "C" int run(int mode, unsigned char* sb, unsigned char* pb, int n, const i64* par, const i64* sides, int nsides,
                   const i64* hurts, int nhurts, i64* log) {
    SpikesEntity e; spikes_io(e, sb, 0);
    SpikesContext c;
    c.in_editor = par[0] != 0; c.draw_group_low = (std::uint8_t)par[1]; c.draw_group_high = (std::uint8_t)par[2];
    c.zone_timer = (std::int32_t)par[3]; c.player_class = (std::uint16_t)par[4]; c.sfx_move = (std::uint16_t)par[5];
    c.sfx_spike = (std::uint16_t)par[6]; c.sfx_hurt = (std::uint16_t)par[7]; c.sfx_pimpom = (std::uint16_t)par[8];
    c.sfx_1282 = (std::uint16_t)par[9]; c.sfx_1286 = (std::uint16_t)par[10];
    Eng g{pb, n, sides, nsides, hurts, nhurts, log, 0, 0, 0, {}, nullptr};
    g.ps.resize(n);
    for (int i = 0; i < n; ++i) player_io(g.ps[i], pb + i * 0x3c0, 0);
    if (mode == 0) create(e, (std::uint64_t)par[11], c);
    else if (mode == 1) update(e, c, g);
    else if (mode == 2) hurt(e, g.ps[0], (std::int32_t)par[12], (std::int32_t)par[13], c, g);
    else draw(e, [&](int a, std::int32_t x, std::int32_t y) { g.put(6); g.put(a); g.put(x); g.put(y); });
    spikes_io(e, sb, 1);
    for (int i = 0; i < n; ++i) player_io(g.ps[i], pb + i * 0x3c0, 1);
    return g.nlog;
}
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
        for va, size in ((API, 0x1000), (STUBS, 0x1000), (DATA, 0x10000), (SPIKE, 0x1000), (PLAYERS, 0x2000),
                         (RET, 0x1000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        mu.mem_map(STACK - 0x10000, 0x20000, UC_PROT_ALL)
        mu.mem_write(API_PTR, struct.pack('<Q', API))
        mu.mem_write(SCENEINFO_PTR, struct.pack('<Q', SCENEINFO))
        for ptr, va in ((ZONE_PTR, ZONE), (PLAYER_PTR, PSTATIC), (SPIKES_PTR, SSTATIC)):
            mu.mem_write(ptr, struct.pack('<Q', va))
        for off in FN:
            mu.mem_write(API + off, struct.pack('<Q', STUBS + off))
            mu.mem_write(STUBS + off, b'\xc3')
        mu.mem_write(RET, b'\xf4')
        mu.hook_add(UC_HOOK_CODE, self.stub, begin=STUBS, end=STUBS + 0xfff)
        for a in (CHECK_BOX, PLAYER_HURT):
            mu.hook_add(UC_HOOK_CODE, self.hooked, begin=a, end=a)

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
        p = mu.reg_read(UC_X86_REG_RCX)
        if address == CHECK_BOX:
            spike = mu.reg_read(UC_X86_REG_RDX)
            assert mu.reg_read(UC_X86_REG_R8) == spike + 0x84
            self.log += [1, self.i32(spike + 8), self.i32(spike + 0xc)]
            side = self.sides[self.ks % len(self.sides)]
            self.ks += 1
            if side:
                self.put32(p + 0xc, self.i32(p + 0xc) + side * 0x111)
                self.put32(p + 0x1c, self.i32(p + 0x1c) >> 1)
                if side == 2:
                    self.put32(p + 0x18, -self.i32(p + 0x18))
            self.ret(side)
        else:
            self.log += [2, self.i32(p + 0x18)]
            h = self.hurts[self.kh % len(self.hurts)]
            self.kh += 1
            mu.mem_write(p + 0x2fc, bytes([h[0]]))
            mu.mem_write(p + 0xf0, struct.pack('<Q', h[1] + BASE if h[1] else 0))
            mu.mem_write(p + 0xff, bytes([h[2]]))
            mu.mem_write(p + 0xe8, bytes([h[3]]))
            self.ret()

    def stub(self, mu, address, size, user):
        name = FN[address - STUBS]
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        r8, r9 = mu.reg_read(UC_X86_REG_R8), mu.reg_read(UC_X86_REG_R9)
        if name == 'all':
            assert rcx & 0xffff == PLAYER_CLASS
            cur = struct.unpack('<Q', mu.mem_read(rdx, 8))[0]
            lst = [PLAYERS + i * PSIZE for i in range(self.n)]
            nxt = lst[0] if cur == 0 and lst else (lst[lst.index(cur) + 1] if cur in lst and lst.index(cur) + 1 < len(lst) else 0)
            mu.mem_write(rdx, struct.pack('<Q', nxt))
            mu.reg_write(UC_X86_REG_RAX, 1 if nxt else 0)
        elif name == 'anim':
            frame = struct.unpack('<i', mu.mem_read(mu.reg_read(UC_X86_REG_RSP) + 0x28, 4))[0]
            self.log += [3, rcx & 0xffff, rdx & 0xffff, r9 & 0xff, frame]
            mu.mem_write(r8 + 0xc, struct.pack('<H', rdx & 0xffff))
        elif name == 'sfx':
            assert rdx & 0xffffffff == 0 and r8 & 0xff == 0xff
            self.log += [4, rcx & 0xffff]
        elif name == 'stop':
            self.log += [5, rcx & 0xffff]
        elif name == 'draw':
            assert r8 & 0xffffffff == 0
            a = {SSTATIC + 0x18: 0, SSTATIC + 0x38: 1}[rcx]
            x, y = struct.unpack('<ii', mu.mem_read(rdx, 8))
            self.log += [6, a, x, y]
        self.ret()

    def run(self, mode, sb, pb, n, par, sides, hurts):
        mu = self.mu
        self.n, self.sides, self.hurts, self.log, self.ks, self.kh = n, sides, hurts, [], 0, 0
        mu.mem_write(SPIKE, bytes(sb))
        pb = bytearray(pb)
        for i in range(n):
            for s in SLOTS:
                o = i * PSIZE + s
                cb = struct.unpack_from('<Q', pb, o)[0]
                if cb:
                    struct.pack_into('<Q', pb, o, cb + BASE)
        mu.mem_write(PLAYERS, bytes(pb))
        mu.mem_write(SCENEINFO + 0x2c, struct.pack('<i', 1 if par[0] else 0))
        mu.mem_write(ZONE + 0x25e, bytes([par[1], par[2]]))
        mu.mem_write(ZONE + 0x14c, struct.pack('<i', par[3]))
        mu.mem_write(PSTATIC, struct.pack('<H', par[4]))
        for off, v in ((0x125c, par[7]), (0x125e, par[8]), (0x1282, par[9]), (0x1286, par[10])):
            mu.mem_write(PSTATIC + off, struct.pack('<H', v))
        mu.mem_write(SSTATIC + 0x64, struct.pack('<HH', par[5], par[6]))
        mu.mem_write(STACK, struct.pack('<Q', RET))
        mu.reg_write(UC_X86_REG_RSP, STACK)
        if mode == 0:
            mu.reg_write(UC_X86_REG_RCX, SPIKE)
            mu.reg_write(UC_X86_REG_RDX, par[11])
            start = CREATE
        elif mode == 1:
            mu.reg_write(UC_X86_REG_RCX, SPIKE)
            start = UPDATE
        elif mode == 2:
            mu.reg_write(UC_X86_REG_RCX, SPIKE)
            mu.reg_write(UC_X86_REG_RDX, PLAYERS)
            mu.reg_write(UC_X86_REG_R8, (par[12] & 0xffffffff) | ((par[13] & 0xffffffff) << 32))
            start = HURT
        else:
            mu.reg_write(UC_X86_REG_RCX, SPIKE)
            start = DRAW
        mu.emu_start(start, RET, count=200000)
        assert mu.reg_read(UC_X86_REG_RIP) == RET
        sb = bytearray(mu.mem_read(SPIKE, 0xb0))
        pb = bytearray(mu.mem_read(PLAYERS, n * PSIZE))
        for i in range(n):
            for s in SLOTS:
                o = i * PSIZE + s
                cb = struct.unpack_from('<Q', pb, o)[0]
                if cb:
                    struct.pack_into('<Q', pb, o, cb - BASE)
        return sb, pb, self.log


def rnd32(r):
    return r.choice([r.randint(-0x80000000, 0x7fffffff), r.randint(-0x80000, 0x80000), 0])


STATES = [0, 0x1eaa20, 0x1e63a0, 0x1ea160, 0x1e7bf0, 0x1e7ac0, 0x1e7f80, 0x1ea790, 0x1e89e0, 0x1eb890, 0x1ec280,
          0x1eba50]


def scenario(r, mode):
    sb = bytearray(0xb0)
    # spike fields
    for off, fmt, v in ((8, 'i', rnd32(r)), (0xc, 'i', rnd32(r)), (0x18, 'i', r.choice([0, 0x80000, -0x80000, rnd32(r)])),
                        (0x1c, 'i', r.choice([0, 0x80000, -0x80000, rnd32(r)])), (0x5e, 'B', r.choice([0, 1, 1, 2])),
                        (0x60, 'i', r.choice([0, 1, 2, 3, 4, 5, r.randint(-3, 9), rnd32(r)])),
                        (0x64, 'i', r.choice([0, 1, 1, 2])), (0x68, 'B', r.randint(0, 255) if r.random() < 0.3 else r.randint(0, 9)),
                        (0x69, 'B', r.choice([0, 1, r.randint(0, 255)])), (0x6a, 'B', r.choice([0, r.randint(0, 63), r.randint(0, 255)])),
                        (0x6c, 'i', r.choice([0, 1, 2, 3, 4, -1, rnd32(r)])), (0x70, 'i', r.choice([0, 1, 2, 3, 4, 5, 6, r.randint(-2, 9)])),
                        (0x74, 'i', r.choice([0, 0x80000, 0x200000, 0x180000, 0x280000, 0x278000, -0x80000, rnd32(r)])),
                        (0x78, 'i', r.choice([0, 0, rnd32(r)])), (0x7c, 'i', r.choice([0, 0, rnd32(r)])),
                        (0x84, 'h', r.randint(-64, 0)), (0x86, 'h', r.randint(-64, 0)), (0x88, 'h', r.randint(0, 64)),
                        (0x8a, 'h', r.randint(0, 64))):
        struct.pack_into('<' + fmt, sb, off, v)
    n = 1 if mode == 2 else r.choice([0, 1, 1, 2, 3])
    pb = bytearray(n * PSIZE)
    for i in range(n):
        o = i * PSIZE
        for off, fmt, v in ((8, 'i', rnd32(r)), (0xc, 'i', rnd32(r)), (0x18, 'i', rnd32(r)), (0x1c, 'i', rnd32(r)),
                            (0x3e, 'H', r.choice([PLAYER_CLASS] * 6 + [3])), (0x4c, 'i', r.choice([1, 1, 1, 0])),
                            (0x50, 'i', r.choice([0, 1])), (0x56, 'B', r.randint(0, 3)), (0x59, 'B', r.choice([0, 1, 2])),
                            (0xe8, 'B', r.choice([0, 0, 1, 2, 3])),
                            (0x144, 'H', r.choice([0xf, 0x14, 0x46, 0x47, 0x16, 0, r.randint(0, 0x50)])),
                            (0x190, 'H', r.randint(0, 9)), (0x1a8, 'i', r.choice([0, 1, 2, 0x10, 0x10])),
                            (0x1c4, 'i', r.choice([0, 0, 0, 5])), (0x1cc, 'i', r.choice([0, 0, 0, 5, -3])),
                            (0x1dc, 'i', r.choice([0, 0, 1])), (0x1e0, 'i', rnd32(r)), (0x20c, 'i', r.choice([0, 1, 2])),
                            (0x218, 'i', r.randint(0, 7)), (0x21c, 'i', r.randint(0, 7)), (0x2c0, 'i', rnd32(r)),
                            (0x2c4, 'i', rnd32(r)), (0x2fc, 'B', r.choice([0, 0, 0, 1, 2])),
                            (0x388, 'i', r.choice([0, 0, 1])), (0x38c, 'i', r.choice([0, 0, 1]))):
            struct.pack_into('<' + fmt, pb, o + off, v)
        for s in SLOTS:
            struct.pack_into('<Q', pb, o + s, r.choice(STATES))
            struct.pack_into('<i', pb, o + s + 8, r.randint(0, 3))
            pb[o + s + 0xf] = r.choice([0, 0, 1, 0xff])
    if mode in (1, 2) and r.random() < 0.8:
        struct.pack_into('<i', sb, 0x60, r.randint(1, 4))
        if mode == 1 and sb[0x70] == 1 and r.random() < 0.7:
            struct.pack_into('<i', sb, 0x70, r.choice([0, 2, 3, 4]))
    for i in range(n):
        if mode in (1, 2) and r.random() < 0.7:
            # a player the hurt takes: valid, without timers; often Amy with her hammer
            o = i * PSIZE
            struct.pack_into('<Q', pb, o + 0xf0, r.choice([0, 0x1e63a0, 0x1ea160, 0x1eba50]))
            struct.pack_into('<ii', pb, o + 0x1c4, 0, 0)
            struct.pack_into('<i', pb, o + 0x1cc, 0)
            pb[o + 0x2fc] = 0
            struct.pack_into('<H', pb, o + 0x3e, PLAYER_CLASS)
            struct.pack_into('<i', pb, o + 0x4c, 1)
            if r.random() < 0.5:
                struct.pack_into('<i', pb, o + 0x1a8, 0x10)
                struct.pack_into('<H', pb, o + 0x144, r.choice([0xf, 0x14, 0x46]))
    par = [r.random() < 0.1 if mode == 0 else 0, r.randint(0, 15), r.randint(0, 15),
           r.choice([0, 0x40, r.randint(0, 0xff), rnd32(r)]), PLAYER_CLASS, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26,
           r.choice([0, 0, 1, 2, 3, r.randint(0, 0xffffffff), 1 << 33]), rnd32(r), rnd32(r)]
    if mode == 1 and r.random() < 0.5:
        # the zone timer matching the spikes' stagger and timer
        par[3] = (sb[0x69] << 6 & 0x40) | (sb[0x6a] & 0x3f) | (r.randint(0, 0xffff) << 7)
    if mode == 2:
        par[12] = r.choice([0, 0x1ffff, -0x1ffff, 0x20000, -0x20000, rnd32(r)])
        par[13] = r.choice([0x28000, 0x28001, 0, rnd32(r)])
    sides = [r.choice([0, 1, 2, 3, 4, r.randint(0, 6)]) for _ in range(r.randint(1, 4))]
    hurts = [(r.choice([0, 0, 1, 2]), r.choice(STATES), r.choice([0, 0, 1, 0xff]), r.choice([0, 1]))
             for _ in range(r.randint(1, 3))]
    return sb, pb, n, par, sides, hurts


def main(exe, iterations=20000):
    r = random.Random(7)
    orig = Original(exe)
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'w.cpp'
        src.write_text(WRAP)
        lib = Path(tmp) / 'w.so'
        subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', f'-I{ROOT}',
                        str(src), '-o', str(lib)], check=True)
        dll = ctypes.CDLL(str(lib))
        I64P = ctypes.POINTER(ctypes.c_longlong)
        dll.run.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int, I64P, I64P, ctypes.c_int,
                            I64P, ctypes.c_int, I64P]
        for it in range(iterations):
            mode = it % 4
            sb, pb, n, par, sides, hurts = scenario(r, mode)
            osb, opb, olog = orig.run(mode, sb, pb, n, par, sides, hurts)
            csb, cpb = ctypes.create_string_buffer(bytes(sb), len(sb)), ctypes.create_string_buffer(bytes(pb) or b'\0', max(len(pb), 1))
            arr = lambda v: (ctypes.c_longlong * max(len(v), 1))(*v)
            flat = [x for h in hurts for x in h]
            log = (ctypes.c_longlong * 4096)()
            k = dll.run(mode, csb, cpb, n, arr([int(x) for x in par]), arr(sides), len(sides), arr(flat), len(hurts), log)
            clog = [log[i] for i in range(k)]
            olog = [s32(v) if i % 1 == 0 else v for i, v in enumerate(olog)]
            clog = [s32(v) for v in clog]
            ok = bytes(osb) == csb.raw[:0xb0] and bytes(opb) == cpb.raw[:n * PSIZE] and olog == clog
            if not ok:
                bad += 1
                if bad <= 5:
                    ds = [hex(i) for i in range(0xb0) if osb[i] != csb.raw[i]]
                    dp = [hex(i) for i in range(n * PSIZE) if opb[i] != cpb.raw[i]]
                    print('mode', mode, 'spike', ds, 'player', dp[:12], 'log', olog[:30], clog[:30])
    print(f'{iterations - bad}/{iterations} identical')
    return bad


if __name__ == '__main__':
    sys.exit(1 if main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000) else 0)
