#!/usr/bin/env python3
"""Differential check of spring.hpp against the Spring object of SonicOrigins.exe.

Runs Create 0x1f7e70 (all types, data, the velocity override, the flip flags, plane filters, in the editor, with
and without a ScreenWrap) and Update 0x1f98d0 with State_Vertical 0x1f8fd0 (up, down, with the gravity turned; the
platform types and passThrough), State_Horizontal 0x1f8b50 and State_Diagonal 0x1f8790, for up to three players
(planes, speeds, on the ground or not, animations, carried and rolling states, shields, the super flag), in the
Unicorn emulator with the original state-slot setter and runner. Stubs: the engine calls (the entity loop API
+0x18, SetSpriteAnimation +0x388, ProcessAnimation +0x3c8, PlaySfx +0x4d0), the player checks (box 0x1dfe20,
platform 0x1dfab0, touch 0x1dff50: a result from the scenario and a deterministic push of the player), the
ScreenWrap check 0x1b1110 and wrap 0x1b1230; the S3K_BS_GachaSetup static (0x143db1e40) is null. Every field of
the spring and the players and the order and arguments of all calls (with the hitboxes passed) are compared with
the core. The executable is read locally and never committed.

    python3 diff_spring.py /path/to/SonicOrigins.exe [iterations]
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
ZONE_PTR, PLAYER_PTR, SPRING_PTR, GACHA_PTR, SCENE_PTR = 0x143db5ce0, 0x143db5958, 0x143db5bd0, 0x143db1e40, 0x144000210
SCENE = 0x380000000
CREATE, UPDATE = 0x1401f7e70, 0x1401f98d0
CHECK_BOX, CHECK_PLATFORM, CHECK_TOUCH, WRAP_CHECK, WRAP_MOVE = 0x1401dfe20, 0x1401dfab0, 0x1401dff50, 0x1401b1110, 0x1401b1230
API, STUBS, DATA, SPRING, PLAYERS, STACK, RET = (0x310000000, 0x320000000, 0x330000000, 0x340000000, 0x350000000,
                                                0x7ff00000, 0x370000000)
SCENEINFO, ZONE, PSTATIC, SSTATIC = DATA, DATA + 0x1000, DATA + 0x2000, DATA + 0x4000
FN = {0x18: 'active', 0x388: 'anim', 0x3c8: 'process', 0x4d0: 'sfx'}
CHECKS = {CHECK_BOX: 1, CHECK_PLATFORM: 2, CHECK_TOUCH: 3}
PLAYER_CLASS = 7
PSIZE, SSIZE = 0x3c0, 0xb8

WRAP = r'''
#include "spring.hpp"
#include <cstring>
#include <vector>
using namespace s3k_spring;
typedef long long i64;

#define FIELD(s, m, off) std::memcpy(dir ? (void*)(b + (off)) : (void*)&(s).m, dir ? (const void*)&(s).m : (const void*)(b + (off)), sizeof((s).m))
static void slot(StateSlot& s, unsigned char* b, int dir) {
    FIELD(s, callback, 0); FIELD(s, timer, 8); FIELD(s, priority, 0xf);
}
static void spring_io(SpringEntity& e, unsigned char* b, int dir) {
    FIELD(e, x, 8); FIELD(e, y, 0xc); FIELD(e, vel_x, 0x18); FIELD(e, vel_y, 0x1c); FIELD(e, update_range_x, 0x20);
    FIELD(e, update_range_y, 0x24); FIELD(e, interaction, 0x4c); FIELD(e, on_ground, 0x50); FIELD(e, active, 0x54);
    FIELD(e, direction, 0x56); FIELD(e, draw_group, 0x57); FIELD(e, draw_fx, 0x5b); FIELD(e, visible, 0x5d);
    slot(e.state, b + 0x60, dir); FIELD(e, type, 0x70); FIELD(e, flip_flag, 0x74); FIELD(e, plane_filter, 0x78);
    FIELD(e, twirl, 0x7c); FIELD(e, swap, 0x80); FIELD(e, timer, 0x84); FIELD(e, frame_id, 0x90);
    FIELD(e, anim_speed, 0x98); FIELD(e, anim_timer, 0x9a); FIELD(e, frame_count, 0x9e); FIELD(e, hitbox_left, 0xa8);
    FIELD(e, hitbox_top, 0xaa); FIELD(e, hitbox_right, 0xac); FIELD(e, hitbox_bottom, 0xae);
    FIELD(e, pass_through, 0xb0); FIELD(e, vel_override, 0xb4);
}
static void player_io(SpringPlayer& p, unsigned char* b, int dir) {
    FIELD(p, x, 8); FIELD(p, y, 0xc); FIELD(p, vel_x, 0x18); FIELD(p, vel_y, 0x1c); FIELD(p, rotation, 0x30);
    FIELD(p, ground_vel, 0x34); FIELD(p, tile_mode, 0x48); FIELD(p, on_ground, 0x50); FIELD(p, direction, 0x56);
    FIELD(p, collision_plane, 0x59); FIELD(p, collision_mode, 0x5a); FIELD(p, shield, 0xe8);
    slot(p.state, b + 0xf0, dir); FIELD(p, animation, 0x144); FIELD(p, ani_frames, 0x190);
    FIELD(p, prev_animation, 0x194); FIELD(p, field_1d4, 0x1d4); FIELD(p, field_1d8, 0x1d8);
    FIELD(p, jump_offset, 0x214); FIELD(p, control_lock, 0x2a4); FIELD(p, field_2c0, 0x2c0); FIELD(p, super, 0x36c);
}

struct Eng {
    int n; const i64* res; int nres; const i64* par;
    i64* log; int nlog = 0; int k = 0;
    std::vector<SpringPlayer> ps;
    void put(i64 v) { log[nlog++] = v; }
    void set_animation(std::uint16_t frames, std::uint16_t anim) { put(3); put(0); put(frames); put(anim); put(1); put(0); }
    void set_player_animation(SpringPlayer& p, std::uint16_t frames, std::uint16_t anim) {
        put(3); put(1); put(frames); put(anim); put(1); put(0);
        p.animation = anim;
    }
    void play_sfx(std::uint16_t s) { put(4); put(s); }
    void process_animation(SpringEntity& e) {
        put(5); put(e.frame_id); put(e.anim_speed);
        e.frame_id = (std::int32_t)par[8];
        e.frame_count = (std::uint16_t)par[9];
    }
    template <class F> void for_each_player(F f) {
        for (int i = 0; i < n; ++i) f(ps[i]);
    }
    int check(int kind, SpringPlayer& p, const Hitbox& h) {
        put(kind); put(&p - ps.data()); put(h.left); put(h.top); put(h.right); put(h.bottom);
        const int v = (int)res[k++ % nres];
        p.y = (std::int32_t)((std::uint32_t)p.y + (std::uint32_t)((kind + 1) * 0x10101));
        p.vel_y = (std::int32_t)((std::uint32_t)p.vel_y + (std::uint32_t)(v * 0x111));
        if (v == 3) p.on_ground ^= 1;
        return kind == 1 ? v % 6 : (v & 1);
    }
    int check_box(SpringPlayer& p, const Hitbox& h) { return check(1, p, h); }
    bool check_platform(SpringPlayer& p, const Hitbox& h) { return check(2, p, h) != 0; }
    bool check_touch(SpringPlayer& p, const Hitbox& h) { return check(3, p, h) != 0; }
};

extern "C" int run(int mode, unsigned char* eb, unsigned char* pb, int n, const i64* par, const i64* res, int nres,
                   i64* log) {
    Eng g{n, res, nres, par, log, 0, 0, {}};
    g.ps.resize(n);
    for (int i = 0; i < n; ++i) player_io(g.ps[i], pb + i * 0x3c0, 0);
    SpringEntity e; spring_io(e, eb, 0);
    SpringContext c;
    c.in_editor = par[0] == 1; c.draw_group_low = (std::uint8_t)par[1]; c.draw_group_high = (std::uint8_t)par[2];
    c.floor_mode = (std::uint8_t)par[3]; c.tile_mode = (std::int32_t)par[4]; c.sfx_spring = (std::uint16_t)par[5];
    c.screen_wrap = par[6] != 0;
    if (mode == 0) create(e, (std::uint64_t)par[7], (std::uint16_t)par[10], c, g);
    else update(e, c, g);
    spring_io(e, eb, 1);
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
        for va, size in ((API, 0x1000), (STUBS, 0x1000), (DATA, 0x10000), (SPRING, 0x1000), (PLAYERS, 0x2000),
                         (RET, 0x1000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        mu.mem_map(STACK - 0x10000, 0x20000, UC_PROT_ALL)
        mu.mem_map(SCENE, 0x4c4000, UC_PROT_ALL)
        mu.mem_write(SCENE_PTR, struct.pack('<Q', SCENE))
        mu.mem_write(API_PTR, struct.pack('<Q', API))
        mu.mem_write(SCENEINFO_PTR, struct.pack('<Q', SCENEINFO))
        for ptr, va in ((ZONE_PTR, ZONE), (PLAYER_PTR, PSTATIC), (SPRING_PTR, SSTATIC)):
            mu.mem_write(ptr, struct.pack('<Q', va))
        mu.mem_write(GACHA_PTR, struct.pack('<Q', 0))
        for off in FN:
            mu.mem_write(API + off, struct.pack('<Q', STUBS + off))
            mu.mem_write(STUBS + off, b'\xc3')
        mu.mem_write(RET, b'\xf4')
        mu.hook_add(UC_HOOK_CODE, self.stub, begin=STUBS, end=STUBS + 0xfff)
        for a in tuple(CHECKS) + (WRAP_CHECK, WRAP_MOVE):
            mu.hook_add(UC_HOOK_CODE, self.hooked, begin=a, end=a)
        mu.mem_write(PSTATIC, struct.pack('<H', PLAYER_CLASS))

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
        if address == WRAP_CHECK:
            self.ret(1 if self.par[6] else 0)
            return
        if address == WRAP_MOVE:
            self.ret()
            return
        kind = CHECKS[address]
        assert rdx == SPRING
        p = rcx
        h = list(struct.unpack('<hhhh', mu.mem_read(r8, 8)))
        self.log += [kind, (p - PLAYERS) // PSIZE] + h
        v = self.res[self.k % len(self.res)]
        self.k += 1
        self.put32(p + 0xc, self.i32(p + 0xc) + (kind + 1) * 0x10101)
        self.put32(p + 0x1c, self.i32(p + 0x1c) + v * 0x111)
        if v == 3:
            self.put32(p + 0x50, self.i32(p + 0x50) ^ 1)
        self.ret(v % 6 if kind == 1 else v & 1)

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
        elif name == 'anim':
            frame = struct.unpack('<i', mu.mem_read(mu.reg_read(UC_X86_REG_RSP) + 0x28, 4))[0]
            if r8 == SPRING + 0x88:
                kind = 0
            else:
                assert (r8 - PLAYERS) % PSIZE == 0x138
                kind = 1
                mu.mem_write(r8 + 0xc, struct.pack('<H', rdx & 0xffff))
            self.log += [3, kind, rcx & 0xffff, rdx & 0xffff, r9 & 0xff, frame]
        elif name == 'process':
            assert rcx == SPRING + 0x88
            self.log += [5, struct.unpack('<i', mu.mem_read(SPRING + 0x90, 4))[0],
                         struct.unpack('<H', mu.mem_read(SPRING + 0x98, 2))[0]]
            mu.mem_write(SPRING + 0x90, struct.pack('<i', par[8]))
            mu.mem_write(SPRING + 0x9e, struct.pack('<H', par[9] & 0xffff))
        elif name == 'sfx':
            assert rdx & 0xffffffff == 0 and r8 & 0xff == 0xff
            self.log += [4, rcx & 0xffff]
        self.ret()

    def run(self, mode, eb, pb, n, par, res):
        mu = self.mu
        self.n, self.par, self.res, self.log, self.k = n, par, res, [], 0
        eb = bytearray(eb)
        v = struct.unpack_from('<Q', eb, 0x60)[0]
        if v:
            struct.pack_into('<Q', eb, 0x60, v + BASE)
        mu.mem_write(SPRING, bytes(eb))
        pb = bytearray(pb)
        for i in range(n):
            o = i * PSIZE + 0xf0
            cb = struct.unpack_from('<Q', pb, o)[0]
            if cb:
                struct.pack_into('<Q', pb, o, cb + BASE)
        mu.mem_write(PLAYERS, bytes(pb))
        mu.mem_write(SCENEINFO + 0x2c, struct.pack('<i', par[0]))
        mu.mem_write(ZONE + 0x25e, bytes([par[1], par[2]]))
        mu.mem_write(SCENE + 0x4c34ac, bytes([par[3]]))
        mu.mem_write(SCENE + 0x4c34a8, struct.pack('<i', par[4]))
        mu.mem_write(SSTATIC + 4, struct.pack('<HH', par[10], par[5]))
        mu.mem_write(STACK, struct.pack('<Q', RET))
        mu.reg_write(UC_X86_REG_RSP, STACK)
        mu.reg_write(UC_X86_REG_RCX, SPRING)
        mu.reg_write(UC_X86_REG_RDX, par[7] & 0xffffffffffffffff)
        mu.emu_start((CREATE, UPDATE)[mode], RET, count=400000)
        assert mu.reg_read(UC_X86_REG_RIP) == RET
        eb = bytearray(mu.mem_read(SPRING, SSIZE))
        v = struct.unpack_from('<Q', eb, 0x60)[0]
        if v:
            struct.pack_into('<Q', eb, 0x60, v - BASE)
        pb = bytearray(mu.mem_read(PLAYERS, n * PSIZE))
        for i in range(n):
            o = i * PSIZE + 0xf0
            cb = struct.unpack_from('<Q', pb, o)[0]
            if cb:
                struct.pack_into('<Q', pb, o, cb - BASE)
        return eb, pb, self.log


def rnd32(r):
    return r.choice([r.randint(-0x80000000, 0x7fffffff), r.randint(-0x80000, 0x80000), 0])


STATES = [0, 0x1e63a0, 0x1ea160, 0x1eba50, 0x1ec590, 0x1ec680, 0x1eaa20]
SPRING_STATES = [0x1f8fd0, 0x1f8b50, 0x1f8790]


def scenario(r, mode):
    eb = bytearray(SSIZE)
    for off, fmt, v in ((8, 'i', rnd32(r)), (0xc, 'i', rnd32(r)), (0x18, 'i', r.choice([0x100000, -0xa0000, 0xb4000, -0x74000, rnd32(r)])),
                        (0x1c, 'i', r.choice([-0x100000, 0xa0000, -0xb4000, 0x74000, 0, rnd32(r)])),
                        (0x4c, 'i', r.choice([1, 1, 1, 0])), (0x50, 'i', r.choice([0, 0, 1])),
                        (0x56, 'B', r.choice([0, 1, 2, 3, r.randint(0, 255)])), (0x5b, 'B', r.randint(0, 3)),
                        (0x70, 'i', r.choice([0, 1, 2, 3, 4, 5, 6, 7, 11, -1, -7, 0xfe, 0xff, rnd32(r)])),
                        (0x74, 'i', r.choice([0, 1, 2, 3, r.randint(-5, 300)])),
                        (0x78, 'B', r.choice([0, 0, 1, 2, 3, 4, r.randint(0, 255)])), (0x7c, 'i', r.choice([0, 0, 1])),
                        (0x80, 'B', r.choice([0, 0, 1, 2, r.randint(0, 255)])), (0x84, 'i', r.choice([0, 0, 1, 8, -1, rnd32(r)])),
                        (0x90, 'i', r.randint(-1, 5)), (0x98, 'H', r.choice([0, 0x80, r.randint(0, 0xffff)])),
                        (0x9a, 'H', r.randint(0, 0xffff)), (0x9e, 'H', r.choice([0, 1, 2, 3, 6])),
                        (0xa8, 'h', r.choice([-16, -8, -12, r.randint(-0x8000, 0x7fff)])),
                        (0xaa, 'h', r.choice([-8, -16, -12, r.randint(-0x8000, 0x7fff)])),
                        (0xac, 'h', r.choice([16, 8, 12, r.randint(-0x8000, 0x7fff)])),
                        (0xae, 'h', r.choice([8, 16, 12, r.randint(-0x8000, 0x7fff)])),
                        (0xb0, 'i', r.choice([0, 0, 0, 1])), (0xb4, 'h', r.choice([0, 0, 0, 5, -5, 0x7fff, r.randint(-0x8000, 0x7fff)]))):
        struct.pack_into('<' + fmt, eb, off, v)
    if mode == 1:
        struct.pack_into('<Q', eb, 0x60, r.choice(SPRING_STATES + [0]))
        struct.pack_into('<i', eb, 0x68, r.choice([0, 0, 1, 5]))
        eb[0x6f] = r.choice([0, 1])
        if r.random() < 0.3:
            struct.pack_into('<i', eb, 0x70, r.choice([0xfe, 0xff]))
    n = r.choice([0, 1, 1, 1, 2, 3]) if mode == 1 else 0
    pb = bytearray(n * PSIZE)
    for i in range(n):
        o = i * PSIZE
        for off, fmt, v in ((8, 'i', rnd32(r)), (0xc, 'i', rnd32(r)),
                            (0x18, 'i', r.choice([0, 0, 0x40000, -0x40000, 0x60000, rnd32(r)])),
                            (0x1c, 'i', r.choice([0, 0, -0x40000, -0x60000, -0x50000, -0x50001, 0x50000, 0x50001, -0x20000, 0x20000, -0x80000, rnd32(r)])),
                            (0x30, 'i', rnd32(r)), (0x34, 'i', rnd32(r)), (0x48, 'i', r.randint(0, 3)),
                            (0x50, 'i', r.choice([0, 1, 1, 2])), (0x56, 'B', r.choice([0, 1, 2])),
                            (0x59, 'B', r.choice([0, 1, 2])), (0x5a, 'B', r.choice([0, 1, 2, 3])),
                            (0xe8, 'b', r.choice([0, 0, 3, 5, 6, -1, 4])),
                            (0x144, 'H', r.choice([0, 5, 7, 9, 0xb, 0xd, 0xf, 0xf, 0x11, 0x13, 0x15, r.randint(0, 0x60)])),
                            (0x190, 'H', r.randint(0, 9)), (0x194, 'H', r.randint(0, 0x60)),
                            (0x1d4, 'i', rnd32(r)), (0x1d8, 'i', rnd32(r)), (0x214, 'i', r.choice([0x50000, rnd32(r)])),
                            (0x2a4, 'i', rnd32(r)), (0x2c0, 'i', rnd32(r)), (0x36c, 'i', r.choice([0, 0, 1]))):
            struct.pack_into('<' + fmt, pb, o + off, v)
        struct.pack_into('<Q', pb, o + 0xf0, r.choice(STATES))
        struct.pack_into('<i', pb, o + 0xf8, r.randint(0, 3))
        pb[o + 0xff] = r.choice([0, 0, 1, 0xff])
    par = [r.choice([0, 0, 0, 1, 2]) if mode == 0 else 0, r.randint(0, 15), r.randint(0, 15),
           r.choice([0, 0, 2, 1]), r.choice([0, 1, 1, 2]), 0x33, r.choice([0, 0, 0, 1]),
           r.choice([0, 0, 0x100, 0x203, 0x0105, 0x1ff, 3, r.randint(0, 0xffffffff), 1 << 33]) if mode == 0 else 0,
           r.randint(-1, 5), r.choice([0, 1, 2, 3, 6]), r.randint(0, 99)]
    res = [r.choice([0, 0, 1, 1, 2, 3, 4, 5]) for _ in range(r.randint(1, 5))]
    return eb, pb, n, par, res


def main(exe, iterations=20000):
    r = random.Random(13)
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
        dll.run.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int, I64P, I64P, ctypes.c_int, I64P]
        for it in range(iterations):
            mode = (0, 1, 1, 1)[it % 4]
            eb, pb, n, par, res = scenario(r, mode)
            oeb, opb, olog = orig.run(mode, eb, pb, n, par, res)
            ceb = ctypes.create_string_buffer(bytes(eb), len(eb))
            cpb = ctypes.create_string_buffer(bytes(pb) or b'\0', max(len(pb), 1))
            arr = lambda v: (ctypes.c_longlong * max(len(v), 1))(*v)
            log = (ctypes.c_longlong * 4096)()
            k = dll.run(mode, ceb, cpb, n, arr([int(x) for x in par]), arr(res), len(res), log)
            clog = [s32(log[i]) for i in range(k)]
            olog = [s32(v) for v in olog]
            ok = bytes(oeb) == ceb.raw[:SSIZE] and bytes(opb) == cpb.raw[:n * PSIZE] and olog == clog
            if not ok:
                bad += 1
                if bad <= 5:
                    de = [hex(i) for i in range(SSIZE) if oeb[i] != ceb.raw[i]]
                    dp = [hex(i % PSIZE) for i in range(n * PSIZE) if opb[i] != cpb.raw[i]]
                    j = next((i for i in range(min(len(olog), len(clog))) if olog[i] != clog[i]), min(len(olog), len(clog)))
                    print('mode', mode, 'state', hex(struct.unpack_from('<Q', eb, 0x60)[0]), 'dir', eb[0x56], 'type',
                          struct.unpack_from('<i', eb, 0x70)[0], 'floor', par[3], 'entity', de, 'player', dp[:12],
                          'log@', j, olog[j:j + 10], clog[j:j + 10])
    print(f'{iterations - bad}/{iterations} identical')
    return bad


if __name__ == '__main__':
    sys.exit(1 if main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000) else 0)
