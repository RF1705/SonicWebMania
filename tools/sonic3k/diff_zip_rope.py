#!/usr/bin/env python3
"""Differential check of zip_rope.hpp against SonicOrigins.exe.

Runs the ZipRope's Create 0x27af10 (in and out of the editor), Update 0x27c490 (State_Init 0x27c070, State_Idle
0x27c000, State_Slide 0x27c240, State_Spin 0x27c410, State_LetGo 0x27c130, State_Rest 0x27c1c0, State_Falling
0x27bfa0 and another callback through the original state runner 0x1ad8f0 and setter 0x1ad920, with the end
0x27bdb0, the grab 0x27b900 and the spin's hold 0x27b590), LateUpdate 0x27b440 and Draw 0x27b070 in the Unicorn
emulator, on random ropes and up to four players. Stubs: the engine calls (the entity loop API +0x18, GetEntity
+0x38, GetEntitySlot +0x40, ResetEntity +0x60, CreateEntity +0x70, CheckOnScreen +0x80, CheckPosOnScreen +0x88,
Sin512 +0x130, Cos512 +0x138, DrawSprite +0x2e8, SetSpriteAnimation +0x388, GetHitbox +0x3b0,
CheckObjectCollisionTouchBox +0x410, PlaySfx +0x4d0), Player_CheckCollisionTouch 0x1dff50, the Camera's
LateUpdate 0x1c1e40 and an other state callback. Every byte of the rope, the players and the Debris' position and
the order and arguments of all calls are compared with the core. The executable is read locally and never
committed.

    python3 diff_zip_rope.py /path/to/SonicOrigins.exe [iterations]
"""
import ctypes
import math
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
ZONE_PTR, PLAYER_PTR, ZIP_PTR, DEBRIS_PTR = 0x143db5ce0, 0x143db5958, 0x143db7b48, 0x143db5470
DEFAULT_HITBOX = 0x144000218
CREATE, UPDATE, LATE, DRAW = 0x14027af10, 0x14027c490, 0x14027b440, 0x14027b070
TOUCH, CAMERA, OTHER = 0x1401dff50, 0x1401c1e40, 0x14027b390
API, STUBS, DATA, ENT, STACK, RET = 0x310000000, 0x320000000, 0x330000000, 0x340000000, 0x7ff00000, 0x370000000
SCENEINFO, ZONE, PSTATIC, ZSTATIC, DSTATIC = DATA, DATA + 0x1000, DATA + 0x2000, DATA + 0x4000, DATA + 0x5000
HITBOX, DEBRIS, PLAYERS = DATA + 0x6000, DATA + 0x7000, DATA + 0x8000
PSTRIDE, PSIZE = 0x400, 0x2d0
FN = {0x18: 'active', 0x38: 'getentity', 0x40: 'getslot', 0x60: 'reset', 0x70: 'create', 0x80: 'onscreen',
      0x88: 'posonscreen', 0x130: 'sin', 0x138: 'cos', 0x2e8: 'draw', 0x388: 'anim', 0x3b0: 'hitbox', 0x410: 'touchbox',
      0x4d0: 'sfx'}
PLAYER_CLASS, DEBRIS_CLASS = 7, 11
ESIZE = 0x158
SLOTS = (0x60,)
PSLOTS = (0xf0, 0x100, 0x110, 0x120)

WRAP = r'''
#include "zip_rope.hpp"
#include <cmath>
#include <cstring>
using namespace s3k_zip_rope;
typedef long long i64;

#define FIELD(s, m, off) std::memcpy(dir ? (void*)(b + (off)) : (void*)&(s).m, dir ? (const void*)&(s).m : (const void*)(b + (off)), sizeof((s).m))
static void slot_io(StateSlot& s, unsigned char* b, int dir) { FIELD(s, callback, 0); FIELD(s, timer, 8); FIELD(s, priority, 0xf); }
static void io(ZipEntity& e, unsigned char* b, int dir) {
    FIELD(e, x, 8); FIELD(e, y, 0xc); FIELD(e, vel_x, 0x18); FIELD(e, vel_y, 0x1c);
    FIELD(e, update_range_x, 0x20); FIELD(e, update_range_y, 0x24); FIELD(e, angle, 0x28); FIELD(e, rotation, 0x30);
    FIELD(e, active, 0x54); FIELD(e, draw_group, 0x57); FIELD(e, draw_fx, 0x5b); FIELD(e, visible, 0x5d);
    slot_io(e.state, b + 0x60, dir);
    FIELD(e, segments, 0x90); FIELD(e, cooldown, 0x94); FIELD(e, slide_timer, 0x98); FIELD(e, swing, 0x9c);
    FIELD(e, step, 0xa0); FIELD(e, phase, 0xa4); FIELD(e, draw_groups, 0xa8); FIELD(e, drawn_x, 0xbc);
    FIELD(e, drawn_y, 0xc0); FIELD(e, end_x, 0xc4); FIELD(e, end_y, 0xc8); FIELD(e, segment_frame, 0xd8);
    FIELD(e, catch_fire, 0x130); FIELD(e, limit, 0x134); FIELD(e, rest_amp, 0x138); FIELD(e, held, 0x139);
    FIELD(e, debris_slot, 0x13c); FIELD(e, start_x, 0x140); FIELD(e, start_y, 0x144); FIELD(e, kept, 0x148);
}
static void pio(ZipPlayer& p, unsigned char* b, int dir) {
    FIELD(p, x, 8); FIELD(p, y, 0xc); FIELD(p, vel_x, 0x18); FIELD(p, vel_y, 0x1c); FIELD(p, rotation, 0x30);
    FIELD(p, ground_vel, 0x34); FIELD(p, on_ground, 0x50); FIELD(p, draw_group, 0x57);
    slot_io(p.state, b + 0xf0, dir); slot_io(p.next_air, b + 0x100, dir); slot_io(p.next_ground, b + 0x110, dir);
    slot_io(p.gravity, b + 0x120, dir);
    FIELD(p, anim_speed, 0x148); FIELD(p, ani_frames, 0x190); FIELD(p, player_id, 0x196); FIELD(p, left, 0x2b0);
    FIELD(p, right, 0x2b4); FIELD(p, jump_press, 0x2b8); FIELD(p, field_2c0, 0x2c0); FIELD(p, field_2c4, 0x2c4);
}

static int sin_t(int a) { return (int)std::lround(512.0 * std::sin((a & 0x1ff) * 3.141592653589793 / 256.0)); }

struct Eng {
    int n = 0; const i64* par = nullptr; i64* log = nullptr; unsigned char* pb = nullptr; int nlog = 0; int screens = 0, touches = 0, boxes = 0;
    ZipPlayer ps[4]; Box hb[4]; i64 dx = 0, dy = 0;
    void put(i64 v) { log[nlog++] = v; }
    int idx(const ZipPlayer& p) { return (int)(&p - ps); }
    void set_animation(ZipEntity&, int which, std::uint16_t frames, std::uint16_t anim, bool forced, std::int32_t frame) {
        put(3); put(which); put(frames); put(anim); put(forced ? 1 : 0); put(frame);
    }
    void set_player_animation(ZipPlayer& p, std::uint16_t frames, std::uint16_t anim) {
        put(3); put(10 + idx(p)); put(frames); put(anim); put(0); put(0);
        p.anim_speed = (std::uint16_t)(anim * 7 + frames);
    }
    void play_sfx(std::uint16_t s) { put(4); put(s); put(0); put(0xff); }
    std::int32_t sin512(std::int32_t a) { return sin_t(a); }
    std::int32_t cos512(std::int32_t a) { return sin_t(a + 128); }
    const Box* player_hitbox(ZipPlayer& p) {
        int i = idx(p); put(7); put(i);
        return par[20 + i] ? &hb[i] : nullptr;
    }
    Box default_hitbox() {
        Box b; b.left = (std::int16_t)par[40]; b.top = (std::int16_t)par[41]; b.right = (std::int16_t)par[42];
        b.bottom = (std::int16_t)par[43]; return b;
    }
    int touch(ZipPlayer& p, ZipEntity& e, Box b) {
        put(1); put(idx(p)); put(e.x); put(e.y); put(b.left); put(b.top); put(b.right); put(b.bottom);
        return (int)par[44 + (touches++ & 7)];
    }
    int touch_box(ZipEntity& e, Box b, ZipPlayer& p, Box q) {
        put(2); put(idx(p)); put(e.x); put(e.y); put(b.left); put(b.top); put(b.right); put(b.bottom);
        put(q.left); put(q.top); put(q.right); put(q.bottom);
        return (int)par[52 + (boxes++ & 7)];
    }
    template <class F> void for_each_player(F f) {
        for (int i = 0; i < n; ++i) { pio(ps[i], pb + i * 0x400, 0); f(ps[i]); pio(ps[i], pb + i * 0x400, 1); }
    }
    std::int32_t create_debris(std::int32_t x, std::int32_t y) {
        put(10); put(11); put(3); put(x); put(y); put(11);
        return (std::int32_t)(par[60] & 0xffff);
    }
    void move_debris(std::int32_t slot, std::int32_t x, std::int32_t y) { put(12); put(slot & 0xffff); dx = x; dy = y; }
    void reset_debris(std::int32_t slot) { put(12); put((std::int32_t)slot); put(14); put(0); put(0); }
    void run_state(ZipEntity&, std::uint64_t cb) { put(6); put((i64)cb); }
    bool on_screen(ZipEntity& e) {
        put(8); put(e.x); put(e.y); put(e.update_range_x); put(e.update_range_y);
        return par[16 + (screens++ & 1)] != 0;
    }
    bool pos_on_screen(std::int32_t x, std::int32_t y, std::int32_t rx, std::int32_t ry) {
        put(8); put(x); put(y); put(rx); put(ry);
        return par[16 + (screens++ & 1)] != 0;
    }
    bool has_camera(ZipPlayer& p) { std::uint64_t c; std::memcpy(&c, pb + idx(p) * 0x400 + 0x130, 8); return c != 0; }
    void camera_late_update(ZipPlayer& p) {
        std::uint64_t c; std::memcpy(&c, pb + idx(p) * 0x400 + 0x130, 8); put(15); put((i64)(c & 0xffffffff));
    }
    void draw(ZipEntity& e, int which, bool at) {
        put(9); put(which); put(at ? 1 : 0); put(at ? e.drawn_x : 0); put(at ? e.drawn_y : 0);
        put(e.segment_frame); put(e.rotation); put(e.draw_fx);
    }
};

extern "C" int run(int mode, unsigned char* eb, int n, unsigned char* pb, const i64* par, i64* log, i64* debris) {
    Eng g; g.n = n; g.par = par; g.log = log; g.pb = pb;
    for (int i = 0; i < 4; ++i) {
        g.hb[i].left = (std::int16_t)par[24 + i * 4]; g.hb[i].top = (std::int16_t)par[25 + i * 4];
        g.hb[i].right = (std::int16_t)par[26 + i * 4]; g.hb[i].bottom = (std::int16_t)par[27 + i * 4];
    }
    g.dx = debris[0]; g.dy = debris[1];
    ZipEntity e; io(e, eb, 0);
    ZipContext c;
    c.in_editor = par[0] != 0; c.draw_group = (std::uint8_t)par[2]; c.ani_frames = (std::uint16_t)par[3];
    c.sfx_jump = 0x55; c.sfx_grab = 0x66;
    if (mode == 0) create(e, c, g);
    else if (mode == 1) update(e, c, g);
    else if (mode == 2) late_update(e, g);
    else draw(e, g);
    io(e, eb, 1);
    debris[0] = g.dx; debris[1] = g.dy;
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


def s16(v):
    v &= 0xffff
    return v - 0x10000 if v >> 15 else v




def sin_t(a):
    return int(math.floor(512.0 * math.sin((a & 0x1ff) * math.pi / 256.0) + 0.5)) if True else 0


def cvt(eb, offs, delta):
    for off in offs:
        cb = struct.unpack_from('<Q', eb, off)[0]
        if cb:
            struct.pack_into('<Q', eb, off, (cb + delta) & 0xffffffffffffffff)


class Original:
    def __init__(self, exe):
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_64)
        load(mu, exe)
        for va, size in ((API, 0x1000), (STUBS, 0x1000), (DATA, 0x10000), (ENT, 0x1000), (RET, 0x1000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        mu.mem_map(STACK - 0x10000, 0x20000, UC_PROT_ALL)
        mu.mem_write(API_PTR, struct.pack('<Q', API))
        mu.mem_write(SCENEINFO_PTR, struct.pack('<Q', SCENEINFO))
        for ptr, va in ((ZONE_PTR, ZONE), (PLAYER_PTR, PSTATIC), (ZIP_PTR, ZSTATIC), (DEBRIS_PTR, DSTATIC)):
            mu.mem_write(ptr, struct.pack('<Q', va))
        for off in FN:
            mu.mem_write(API + off, struct.pack('<Q', STUBS + off))
            mu.mem_write(STUBS + off, b'\xc3')
        mu.mem_write(RET, b'\xf4')
        mu.hook_add(UC_HOOK_CODE, self.stub, begin=STUBS, end=STUBS + 0xfff)
        for a in (TOUCH, CAMERA, OTHER):
            mu.hook_add(UC_HOOK_CODE, self.hooked, begin=a, end=a)
        mu.mem_write(PSTATIC, struct.pack('<H', PLAYER_CLASS))
        mu.mem_write(PSTATIC + 0x124c, struct.pack('<H', 0x55))
        mu.mem_write(PSTATIC + 0x1262, struct.pack('<H', 0x66))
        mu.mem_write(DSTATIC, struct.pack('<H', DEBRIS_CLASS))
        mu.mem_write(SCENEINFO, struct.pack('<Q', ENT))

    def ret(self, value=None):
        mu = self.mu
        rsp = mu.reg_read(UC_X86_REG_RSP)
        mu.reg_write(UC_X86_REG_RIP, struct.unpack('<Q', mu.mem_read(rsp, 8))[0])
        mu.reg_write(UC_X86_REG_RSP, rsp + 8)
        if value is not None:
            mu.reg_write(UC_X86_REG_RAX, value & 0xffffffffffffffff)

    def pidx(self, v):
        assert PLAYERS <= v < PLAYERS + 4 * PSTRIDE and (v - PLAYERS) % PSTRIDE == 0
        return (v - PLAYERS) // PSTRIDE

    def hooked(self, mu, address, size, user):
        rcx, rdx, r8 = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX), mu.reg_read(UC_X86_REG_R8)
        if address == TOUCH:
            assert rdx == ENT
            x, y = struct.unpack('<ii', mu.mem_read(ENT + 8, 8))
            self.log += [1, self.pidx(rcx), x, y] + list(struct.unpack('<hhhh', mu.mem_read(r8, 8)))
            self.ret(self.par[44 + (self.touches & 7)])
            self.touches += 1
        elif address == CAMERA:
            self.log += [15, rcx & 0xffffffff]
            self.ret()
        else:
            assert rcx == ENT
            self.log += [6, address - BASE]
            self.ret()

    def stub(self, mu, address, size, user):
        name = FN[address - STUBS]
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        r8, r9 = mu.reg_read(UC_X86_REG_R8), mu.reg_read(UC_X86_REG_R9)
        par = self.par
        value = None
        if name == 'active':
            assert rcx & 0xffff == PLAYER_CLASS
            cur = struct.unpack('<Q', mu.mem_read(rdx, 8))[0]
            lst = [PLAYERS + i * PSTRIDE for i in range(self.n)]
            nxt = lst[0] if cur == 0 and lst else (lst[lst.index(cur) + 1] if cur in lst and lst.index(cur) + 1 < len(lst) else 0)
            mu.mem_write(rdx, struct.pack('<Q', nxt))
            value = 1 if nxt else 0
        elif name == 'getentity':
            self.log += [12, rcx & 0xffffffff]
            value = DEBRIS
        elif name == 'getslot':
            assert rcx == DEBRIS
            self.log += [11]
            value = par[60]
        elif name == 'reset':
            assert rcx == DEBRIS
            self.log += [14, rdx & 0xffff, r8]
        elif name == 'create':
            self.log += [10, rcx & 0xffff, rdx, s32(r8), s32(r9)]
            value = DEBRIS
        elif name in ('onscreen', 'posonscreen'):
            if name == 'onscreen':
                assert rcx == ENT and rdx == 0
                x, y = struct.unpack('<ii', mu.mem_read(ENT + 8, 8))
            else:
                assert rcx == ENT + 0x140 and rdx == ENT + 0x20
                x, y = struct.unpack('<ii', mu.mem_read(rcx, 8))
            rx, ry = struct.unpack('<ii', mu.mem_read(ENT + 0x20, 8))
            self.log += [8, x, y, rx, ry]
            value = 1 if par[16 + (self.screens & 1)] else 0
            self.screens += 1
        elif name == 'sin':
            value = sin_t(rcx & 0xffffffff) & 0xffffffff
        elif name == 'cos':
            value = sin_t((rcx & 0xffffffff) + 128) & 0xffffffff
        elif name == 'draw':
            assert r8 & 0xff == 0
            which = {ENT + 0xd0: 0, ENT + 0xf0: 1, ENT + 0x110: 2}[rcx]
            if rdx:
                assert rdx == ENT + 0xbc
                px, py = struct.unpack('<ii', mu.mem_read(ENT + 0xbc, 8))
            else:
                px = py = 0
            frame, = struct.unpack('<i', mu.mem_read(ENT + 0xd8, 4))
            rot, = struct.unpack('<i', mu.mem_read(ENT + 0x30, 4))
            fx = mu.mem_read(ENT + 0x5b, 1)[0]
            self.log += [9, which, 1 if rdx else 0, px, py, frame, rot, fx]
        elif name == 'anim':
            frame = struct.unpack('<i', mu.mem_read(mu.reg_read(UC_X86_REG_RSP) + 0x28, 4))[0]
            anim = rdx & 0xffff
            if PLAYERS <= r8 < PLAYERS + 4 * PSTRIDE:
                i = self.pidx(r8 - 0x138)
                self.log += [3, 10 + i, rcx & 0xffff, anim, r9 & 0xff, frame]
                mu.mem_write(r8 + 0x10, struct.pack('<H', (anim * 7 + (rcx & 0xffff)) & 0xffff))
            else:
                which = {ENT + 0xd0: 0, ENT + 0xf0: 1, ENT + 0x110: 2, ENT + 0x70: 3}[r8]
                self.log += [3, which, rcx & 0xffff, anim, r9 & 0xff, frame]
        elif name == 'hitbox':
            i = self.pidx(rcx - 0x138)
            assert rdx & 0xff == 0
            self.log += [7, i]
            if par[20 + i]:
                mu.mem_write(HITBOX + 8 * i, struct.pack('<hhhh', *(s16(v) for v in par[24 + 4 * i:28 + 4 * i])))
                value = HITBOX + 8 * i
            else:
                value = 0
        elif name == 'touchbox':
            assert rcx == ENT
            x, y = struct.unpack('<ii', mu.mem_read(ENT + 8, 8))
            self.log += [2, self.pidx(r8), x, y] + list(struct.unpack('<hhhh', mu.mem_read(rdx, 8))) + \
                list(struct.unpack('<hhhh', mu.mem_read(r9, 8)))
            value = par[52 + (self.boxes & 7)]
            self.boxes += 1
        elif name == 'sfx':
            self.log += [4, rcx & 0xffff, rdx & 0xff, r8 & 0xff]
        self.ret(value)

    def run(self, mode, eb, n, pb, par, debris):
        mu = self.mu
        self.n, self.par, self.log, self.screens, self.touches, self.boxes = n, par, [], 0, 0, 0
        eb = bytearray(eb)
        cvt(eb, SLOTS, BASE)
        pb = bytearray(pb)
        for i in range(4):
            cvt(memoryview(pb)[i * PSTRIDE:], PSLOTS, BASE)
        mu.mem_write(ENT, bytes(eb))
        mu.mem_write(PLAYERS, bytes(pb))
        mu.mem_write(DEBRIS + 8, struct.pack('<ii', *debris))
        mu.mem_write(SCENEINFO + 0x2c, struct.pack('<i', par[0]))
        mu.mem_write(ZONE + 0x25e, bytes([par[2]]))
        mu.mem_write(ZSTATIC + 4, struct.pack('<H', par[3]))
        mu.mem_write(DEFAULT_HITBOX, struct.pack('<hhhh', *(s16(v) for v in par[40:44])))
        mu.mem_write(STACK, struct.pack('<Q', RET))
        mu.reg_write(UC_X86_REG_RSP, STACK)
        mu.reg_write(UC_X86_REG_RCX, ENT)
        mu.reg_write(UC_X86_REG_RDX, 0)
        mu.emu_start((CREATE, UPDATE, LATE, DRAW)[mode], RET, count=400000)
        assert mu.reg_read(UC_X86_REG_RIP) == RET
        eb = bytearray(mu.mem_read(ENT, ESIZE))
        cvt(eb, SLOTS, -BASE)
        pb = bytearray(mu.mem_read(PLAYERS, 4 * PSTRIDE))
        for i in range(4):
            cvt(memoryview(pb)[i * PSTRIDE:], PSLOTS, -BASE)
        dx, dy = struct.unpack('<ii', mu.mem_read(DEBRIS + 8, 8))
        return eb, pb, self.log, [dx, dy]


def rnd32(r):
    return r.choice([r.randint(-0x80000000, 0x7fffffff), r.randint(-0x80000, 0x80000), 0])


STATES = [0, 0x27c070, 0x27c000, 0x27c000, 0x27c240, 0x27c240, 0x27c410, 0x27c410, 0x27c130, 0x27c130, 0x27c1c0,
          0x27c1c0, 0x27bfa0, 0x27b390]
PSTATES = [0x15fa20, 0x15fa20, 0x1e63a0, 0, 0x1ea160, 0x123456]


def scenario(r, mode):
    eb = bytearray(ESIZE)
    for o in range(ESIZE):
        if r.random() < 0.3:
            eb[o] = r.randint(0, 255)
    limit = r.choice([0, 1, 30, 60, r.randint(-5, 200), rnd32(r)])
    for off, fmt, v in ((8, 'i', rnd32(r)), (0xc, 'i', rnd32(r)), (0x18, 'i', rnd32(r)), (0x1c, 'i', rnd32(r)),
                        (0x20, 'i', r.choice([0x800000, rnd32(r)])), (0x24, 'i', r.choice([0x800000, rnd32(r)])),
                        (0x28, 'i', r.choice([r.randint(0, 0x1ff), rnd32(r)])), (0x54, 'B', r.choice([2, 4, 0, 1])),
                        (0x60, 'Q', r.choice(STATES)), (0x68, 'i', r.choice([0, 0, 1, 5, -1])),
                        (0x6f, 'B', r.choice([0, 0, 0, 1, 0xff])), (0x90, 'B', r.choice([3, 3, 3, 0, 1, 2, 5])),
                        (0x94, 'i', r.choice([0, 0, 0, 1, 2, 30, -1])),
                        (0x98, 'i', r.choice([limit - 1, limit - 1, limit, r.randint(-3, 100), rnd32(r)])),
                        (0x9c, 'i', r.choice([r.randint(-0x1000, 0x8000), r.randint(0x3f0, 0x5d0), 0, 0x800, rnd32(r)])),
                        (0xa0, 'i', r.choice([r.randint(-0x200, 0x200), 0, 16, 15, rnd32(r)])),
                        (0xa4, 'i', r.choice([r.randint(0, 0x1ff), 0, 4, 0x100, rnd32(r)])),
                        (0x130, 'i', r.choice([0, 1, 1, 2])), (0x134, 'i', limit),
                        (0x138, 'B', r.choice([0, 1, 3, 4, 0x10, r.randint(0, 255)])),
                        (0x139, 'B', r.choice([0, 0, 1, 2, 3, r.randint(0, 255)])),
                        (0x13c, 'i', r.choice([0, 0, r.randint(1, 0x4ff), rnd32(r)]))):
        struct.pack_into('<' + fmt, eb, off, v)
    for i in range(4):
        struct.pack_into('<i', eb, 0x148 + 4 * i, r.choice([0, 0, 1, r.randint(-2, 2)]))
    n = r.choice([0, 1, 1, 2, 2, 3, 4])
    pb = bytearray(4 * PSTRIDE)
    for i in range(4):
        b = i * PSTRIDE
        for o in range(PSIZE):
            if r.random() < 0.2:
                pb[b + o] = r.randint(0, 255)
        for off, fmt, v in ((8, 'i', rnd32(r)), (0xc, 'i', rnd32(r)), (0x18, 'i', rnd32(r)), (0x1c, 'i', rnd32(r)),
                            (0x34, 'i', rnd32(r)), (0x50, 'i', r.choice([0, 0, 1, 2])),
                            (0x130, 'Q', r.choice([0, 0, 0x7000 + i, 0x123456789])),
                            (0x190, 'H', r.randint(0, 50)), (0x196, 'H', r.choice([i, i, r.randint(0, 3), 0])),
                            (0x2b0, 'i', r.choice([0, 0, 1, 2])), (0x2b4, 'i', r.choice([0, 0, 1, 2])),
                            (0x2b8, 'i', r.choice([0, 0, 1, 2]))):
            struct.pack_into('<' + fmt, pb, b + off, v)
        for s in PSLOTS:
            struct.pack_into('<Q', pb, b + s, r.choice(PSTATES))
            struct.pack_into('<i', pb, b + s + 8, r.choice([0, 0, 3]))
            struct.pack_into('<B', pb, b + s + 0xf, r.choice([0, 0, 0, 1, 0xff]))
    par = [r.choice([0, 0, 0, 1, 2]) if mode == 0 else 0, 0, r.randint(0, 15), r.randint(0, 99)] + [0] * 12 + \
          [r.choice([0, 1, 1]), r.choice([0, 0, 1])] + [0, 0] + [r.choice([0, 1, 1, 1]) for _ in range(4)] + \
          [r.choice([0, -16, -20, -8, r.randint(-0x8000, 0x7fff)]) for _ in range(16)] + \
          [r.choice([0, -20, 4, r.randint(-0x8000, 0x7fff)]) for _ in range(4)] + \
          [r.choice([0, 1, 1, 2]) for _ in range(8)] + [r.choice([0, 1, 1, 2]) for _ in range(8)] + \
          [r.choice([r.randint(0, 0x4ff), r.randint(0, 0xfffff)])]
    debris = [rnd32(r), rnd32(r)]
    return eb, n, pb, par, debris


def main(exe, iterations=20000):
    r = random.Random(29)
    orig = Original(exe)
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'z.cpp'
        src.write_text(WRAP)
        lib = Path(tmp) / 'z.so'
        subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', f'-I{ROOT}',
                        str(src), '-o', str(lib)], check=True)
        dll = ctypes.CDLL(str(lib))
        I64P = ctypes.POINTER(ctypes.c_longlong)
        dll.run.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, I64P, I64P, I64P]
        for it in range(iterations):
            mode = (0, 1, 1, 1, 1, 1, 1, 2, 3)[it % 9]
            eb, n, pb, par, debris = scenario(r, mode)
            oeb, opb, olog, odeb = orig.run(mode, eb, n, pb, par, debris)
            ceb = ctypes.create_string_buffer(bytes(eb), len(eb))
            cpb = ctypes.create_string_buffer(bytes(pb), len(pb))
            log = (ctypes.c_longlong * 4096)()
            cdeb = (ctypes.c_longlong * 2)(*debris)
            k = dll.run(mode, ceb, n, cpb, (ctypes.c_longlong * len(par))(*par), log, cdeb)
            clog = [s32(log[i]) for i in range(k)]
            olog = [s32(v) for v in olog]
            cdebl = [s32(cdeb[0]), s32(cdeb[1])]
            if bytes(oeb) != ceb.raw[:ESIZE] or bytes(opb) != cpb.raw[:len(pb)] or olog != clog or odeb != cdebl:
                bad += 1
                if bad <= 5:
                    de = [hex(i) for i in range(ESIZE) if oeb[i] != ceb.raw[i]]
                    dp = [hex(i) for i in range(len(pb)) if opb[i] != cpb.raw[i]][:12]
                    j = next((i for i in range(min(len(olog), len(clog))) if olog[i] != clog[i]), min(len(olog), len(clog)))
                    print('mode', mode, 'state', hex(struct.unpack_from('<Q', eb, 0x60)[0]), 'entity', de, 'players', dp,
                          'debris', odeb, cdebl, 'log@', j, olog[j:j + 14], clog[j:j + 14])
    print(f'{iterations - bad}/{iterations} identical')
    return bad


if __name__ == '__main__':
    sys.exit(1 if main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000) else 0)
