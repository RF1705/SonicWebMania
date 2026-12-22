#!/usr/bin/env python3
"""Differential check of invincible_stars.hpp against the InvincibleStars object of SonicOrigins.exe.

Runs Create 0x1d0370 (with and without a player, in the editor), Update 0x1d09e0 (with and without the scene's
reload flag, a player with and without a hitbox, every direction, fading and super) and Draw 0x1d0530 (the size from
the player or the normal one) and StageLoad 0x1d0950 (every ring style) in the Unicorn emulator. Stubs: the engine
calls (ResetEntity +0x60, GetEntity +0x38, GetEntitySlot +0x40, Sin512 +0x130, Cos512 +0x138, DrawSprite +0x2e8,
LoadSpriteAnimation +0x378, SetSpriteAnimation +0x388, GetHitbox +0x3b0, ProcessAnimation +0x3c8). Every field of
the stars and the order and arguments of all calls (each star's position) are compared with the core. The
executable is read locally and never committed.

    python3 diff_invincible_stars.py /path/to/SonicOrigins.exe [iterations]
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
API_PTR, SCENEINFO_PTR, SCENE_PTR, STATIC_PTR = 0x142e70150, 0x142e70188, 0x144000210, 0x143db5738
ENTRY = {'create': 0x1401d0370, 'update': 0x1401d09e0, 'draw': 0x1401d0530, 'load': 0x1401d0950}
API, STUBS, DATA, ENT, PLAYER, STACK, RET = (0x310000000, 0x320000000, 0x330000000, 0x340000000, 0x348000000,
                                             0x7ff00000, 0x370000000)
SINFO, XSTATIC, HITBOX = DATA, DATA + 0x1000, DATA + 0x2000
SCENE = 0x380000000
FN = {0x38: 'get', 0x40: 'slot', 0x60: 'reset', 0x130: 'sin', 0x138: 'cos', 0x2e8: 'draw', 0x378: 'frames',
      0x388: 'anim', 0x3b0: 'hitbox', 0x3c8: 'process'}
ANIMS = [0xb8, 0xd8, 0xf8, 0x118]

EF = [('scale_x', 'i', 0x10), ('scale_y', 'i', 0x14), ('alpha', 'i', 0x2c), ('active', 'B', 0x54),
      ('draw_group', 'B', 0x57), ('draw_fx', 'B', 0x5b), ('ink', 'B', 0x5c), ('visible', 'B', 0x5d),
      ('player_slot', 'i', 0x60)] + \
     [(f'{a}{i}', 'i', 0x64 + 8 * i + (4 if a == 'y' else 0)) for i in range(8) for a in 'xy'] + \
     [('lead_angle', 'i', 0xa4), ('angle', 'i', 0xa8), ('counter12', 'i', 0xac), ('counter10', 'i', 0xb0),
      ('shift', 'i', 0xb4), ('frame0', 'i', 0xc0), ('frame1', 'i', 0xe0), ('frame2', 'i', 0x100),
      ('frame3', 'i', 0x120)]
PF = [('x', 'i', 8), ('y', 'i', 0xc), ('scale_x', 'i', 0x10), ('scale_y', 'i', 0x14), ('direction', 'B', 0x56),
      ('draw_group', 'B', 0x57), ('draw_fx', 'B', 0x5b), ('visible', 'B', 0x5d), ('invincibility', 'i', 0x1c4),
      ('field_1e4', 'i', 0x1e4), ('field_1e8', 'i', 0x1e8), ('super_state', 'i', 0x1f4)]


def io(fields, var):
    return '\n'.join(f'    F({var}, {n}, 0x{o:x});' for n, _, o in fields)


WRAP = r'''
#include "invincible_stars.hpp"
#include <cstring>
#include <initializer_list>
using namespace s3k_invincible_stars;
typedef long long i64;
#define F(s, m, off) std::memcpy(dir ? (void*)(b + (off)) : (void*)&(s).m, dir ? (const void*)&(s).m : (const void*)(b + (off)), sizeof((s).m))
static void eio(StarsEntity& e, unsigned char* b, int dir) {
%s
}
static void pio(StarsPlayer& p, unsigned char* b, int dir) {
%s
}
static const int anims[4] = {0xb8, 0xd8, 0xf8, 0x118};
struct Eng {
    unsigned char* self; unsigned char* pl; const int* par; i64* log; int nlog; StarsPlayer p;
    void add(std::initializer_list<i64> v) { for (i64 x : v) log[nlog++] = x; }
    void reset_self() { add({14}); }
    std::uint16_t slot_of(const StarsPlayer&) { add({15}); return (std::uint16_t)par[0]; }
    void set_animation(StarsEntity& e, int w, std::uint16_t f, std::uint16_t a, bool force, std::int32_t frame) {
        add({1, anims[w], f, a, force, frame});
        std::int32_t* fr[4] = {&e.frame0, &e.frame1, &e.frame2, &e.frame3};
        *fr[w] = frame;
    }
    void process_animation(StarsEntity& e, int w) {
        add({6, anims[w]});
        std::int32_t* fr[4] = {&e.frame0, &e.frame1, &e.frame2, &e.frame3};
        *fr[w] += par[1];
    }
    const StarsPlayer& player(std::uint16_t s) { add({13, s}); pio(p, pl, 0); return p; }
    Hitbox hb;
    const Hitbox* hitbox(const StarsPlayer&) {
        add({32});
        if (!par[2]) return nullptr;
        hb = Hitbox{(short)par[3], (short)par[4], (short)par[5], (short)par[6]}; return &hb;
    }
    std::int32_t sin512(std::int32_t a) { add({40, a}); return (a * 7 + par[7]) %% 1000 - 500; }
    std::int32_t cos512(std::int32_t a) { add({41, a}); return (a * 13 + par[8]) %% 1000 - 500; }
    void draw_sprite(StarsEntity& e, int w, std::int32_t x, std::int32_t y) {
        add({12, anims[w], x, y, e.draw_fx, e.scale_x, e.scale_y});
    }
    std::uint16_t load_frames(const char* path) { add({30, path[0], (i64)std::strlen(path)}); return (std::uint16_t)(0x40 + std::strlen(path)); }
};
extern "C" int step(int mode, unsigned char* self, unsigned char* pl, unsigned char* st, const int* par, i64* log) {
    StarsEntity e; eio(e, self, 0);
    StarsContext c; c.in_editor = par[10] == 1; c.competition = par[11] != 0; c.reload = par[12] != 0;
    c.ring_style = par[13]; c.frames = *(std::uint16_t*)(st + 4);
    c.no_hitbox = Hitbox{(short)par[14], (short)par[15], (short)par[16], (short)par[17]};
    Eng g{ self, pl, par, log, 0, {}, {} };
    if (mode == 0) {
        StarsPlayer p; pio(p, pl, 0);
        create(e, par[9] ? &p : nullptr, c, g);
    } else if (mode == 1) update(e, c, g);
    else if (mode == 2) draw(e, g);
    else *(std::uint16_t*)(st + 4) = stage_load(c.ring_style, c.frames, g);
    eio(e, self, 1);
    return g.nlog;
}
''' % (io(EF, 'e'), io(PF, 'p'))


def s32(v):
    v &= 0xffffffff
    return v - (1 << 32) if v >> 31 else v


class Original:
    def __init__(self, exe):
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_64)
        load(mu, exe)
        for va, size in ((API, 0x1000), (STUBS, 0x1000), (DATA, 0x4000), (ENT, 0x1000), (PLAYER, 0x1000),
                         (RET, 0x1000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        mu.mem_map(STACK - 0x10000, 0x20000, UC_PROT_ALL)
        mu.mem_map(SCENE, 0x4c4000, UC_PROT_ALL)
        for ptr, va in ((API_PTR, API), (SCENEINFO_PTR, SINFO), (STATIC_PTR, XSTATIC), (SCENE_PTR, SCENE)):
            mu.mem_write(ptr, struct.pack('<Q', va))
        for off in FN:
            mu.mem_write(API + off, struct.pack('<Q', STUBS + off))
            mu.mem_write(STUBS + off, b'\xc3')
        mu.mem_write(RET, b'\xf4')
        mu.hook_add(UC_HOOK_CODE, self.stub, begin=STUBS, end=STUBS + 0xfff)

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

    def stub(self, mu, address, size, _):
        name = FN[address - STUBS]
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        r8, r9 = mu.reg_read(UC_X86_REG_R8), mu.reg_read(UC_X86_REG_R9)
        par, log = self.par, self.log
        value = None
        if name == 'reset':
            assert rcx == ENT and rdx & 0xffff == 0 and r8 == 0
            log.append(14)
        elif name == 'slot':
            assert rcx == PLAYER
            log.append(15)
            value = par[0] & 0xffff
        elif name == 'get':
            log += [13, rcx & 0xffff]
            value = PLAYER
        elif name == 'anim':
            frame = self.rd(mu.reg_read(UC_X86_REG_RSP) + 0x28, 'i')
            assert r8 - ENT in ANIMS
            log += [1, r8 - ENT, rcx & 0xffff, rdx & 0xffff, r9 & 0xff, frame]
            self.wr(r8 + 8, 'i', frame)
        elif name == 'process':
            assert rcx - ENT in ANIMS
            log += [6, rcx - ENT]
            self.wr(rcx + 8, 'i', s32(self.rd(rcx + 8, 'i') + par[1]))
        elif name == 'hitbox':
            assert rcx == PLAYER + 0x138 and rdx & 0xff == 0
            log.append(32)
            if par[2]:
                self.mu.mem_write(HITBOX, struct.pack('<4h', *par[3:7]))
                value = HITBOX
            else:
                value = 0
        elif name == 'sin':
            a = s32(rcx)
            log += [40, a]
            value = (a * 7 + par[7]) % 1000 - 500 if a * 7 + par[7] >= 0 else -((-(a * 7 + par[7])) % 1000) - 500
        elif name == 'cos':
            a = s32(rcx)
            log += [41, a]
            value = (a * 13 + par[8]) % 1000 - 500 if a * 13 + par[8] >= 0 else -((-(a * 13 + par[8])) % 1000) - 500
        elif name == 'draw':
            assert rcx - ENT in ANIMS and r8 & 0xff == 0
            x, y = struct.unpack('<ii', bytes(mu.mem_read(rdx, 8)))
            log += [12, rcx - ENT, x, y, self.rd(ENT + 0x5b, 'B'), self.rd(ENT + 0x10, 'i'), self.rd(ENT + 0x14, 'i')]
        elif name == 'frames':
            assert rdx & 0xff == 2
            b = bytes(mu.mem_read(rcx, 64))
            p = b[:b.index(0)].decode()
            log += [30, ord(p[0]), len(p)]
            value = 0x40 + len(p)
        self.ret(value)

    def run(self, mode, ent, player, st, par):
        mu = self.mu
        self.par, self.log = par, []
        mu.mem_write(ENT, bytes(ent))
        mu.mem_write(PLAYER, bytes(player))
        mu.mem_write(XSTATIC, bytes(st))
        self.wr(SINFO, 'Q', ENT)
        self.wr(SINFO + 0x2c, 'i', par[10])
        mu.mem_write(SCENE_PTR + 8, struct.pack('<4h', *par[14:18]))   # the hitbox without the player's
        scene = SCENE
        self.wr(scene + 0x4c34dc, 'i', par[11])
        self.wr(scene + 0x4c3410, 'i', par[12])
        self.wr(scene + 0x4c3404, 'i', par[13])
        sp = STACK - 0x100
        self.wr(sp, 'Q', RET)
        mu.reg_write(UC_X86_REG_RSP, sp)
        # The update and the draw are called on the entity; the create's wrapper passes the data in rdx.
        mu.reg_write(UC_X86_REG_RCX, ENT)
        mu.reg_write(UC_X86_REG_RDX, PLAYER if par[9] else 0)
        mu.emu_start(ENTRY[mode], RET, count=1000000)
        return bytearray(mu.mem_read(ENT, 0x140)), bytes(mu.mem_read(XSTATIC, 8)), self.log


def scenario(r):
    mode = r.choice(['create', 'update', 'update', 'update', 'draw', 'draw', 'load'])
    ent = bytearray(r.getrandbits(8) for _ in range(0x140))
    for n, f, o in EF:
        if n.startswith(('x', 'y')) or n in ('scale_x', 'scale_y'):
            struct.pack_into('<i', ent, o, r.randint(-2**31, 2**31 - 1))
    struct.pack_into('<i', ent, 0xa4, r.choice([0, 0x1ff, 0x80, r.randint(-0x400, 0x400)]))
    struct.pack_into('<i', ent, 0xa8, r.choice([0, 0x1f0, 0x1ff, r.randint(-0x400, 0x400)]))
    struct.pack_into('<i', ent, 0xac, r.choice([0, 10, 11, -5, r.randint(-30, 30)]))
    struct.pack_into('<i', ent, 0xb0, r.choice([0, 8, 9, -3, r.randint(-30, 30)]))
    struct.pack_into('<i', ent, 0xb4, r.choice([0, 11, 11, 31, 32, 40, -1]))
    player = bytearray(r.getrandbits(8) for _ in range(0x400))
    player[0x56] = r.choice([0, 1, 2, 3, 4, 5, 0xfd, 0xff])
    player[0x5b] = r.choice([0, 4, 5, 0xfb, 0xff])
    struct.pack_into('<i', player, 0x1c4, r.choice([0, 1, 0x1f, 0x20, 0x21, 500, -1]))
    struct.pack_into('<i', player, 0x1e4, r.choice([0, 1, 2]))
    struct.pack_into('<i', player, 0x1e8, r.choice([0, 0, 1, 2]))
    struct.pack_into('<i', player, 0x1f4, r.choice([0, 1, 2, 2, 3]))
    st = bytearray(8)
    struct.pack_into('<H', st, 4, r.randint(0, 0xffff))
    par = [0] * 20
    par[0] = r.randint(0, 0xffff)
    par[1] = r.choice([0, 1, 2, -1])
    par[2] = r.choice([0, 1, 1])
    par[3:7] = [r.randint(-40, 40) for _ in range(4)]
    par[7], par[8] = r.randint(0, 999), r.randint(0, 999)
    par[9] = r.choice([0, 1, 1, 1])
    par[10] = r.choice([0, 0, 0, 1, 2])
    par[11] = r.choice([0, 1, 5])
    par[12] = r.choice([0, 0, 1])
    par[13] = r.choice([0, 1, 2, 3, 4, 5, 6, -1])
    par[14:18] = [r.randint(-40, 40) for _ in range(4)]
    return mode, ent, player, st, par


MODES = ['create', 'update', 'draw', 'load']


def main(exe, iterations=20000):
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'w.cpp'
        src.write_text(WRAP)
        lib = Path(tmp) / 'w.so'
        subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', f'-I{ROOT}',
                        str(src), '-o', str(lib)], check=True)
        dll = ctypes.CDLL(str(lib))
        orig = Original(exe)
        r = random.Random(0x53544152)
        bad = {m: 0 for m in MODES}
        runs = {m: 0 for m in MODES}
        for it in range(iterations):
            mode, ent, player, st, par = scenario(r)
            runs[mode] += 1
            we, ws, wlog = orig.run(mode, ent, player, st, par)
            ge = (ctypes.c_ubyte * 0x140).from_buffer_copy(ent)
            gs = (ctypes.c_ubyte * 8).from_buffer_copy(st)
            log = (ctypes.c_longlong * 400)()
            nl = dll.step(MODES.index(mode), ge, (ctypes.c_ubyte * 0x400).from_buffer_copy(player), gs,
                          (ctypes.c_int * len(par))(*par), log)
            glog = list(log[:nl])
            diffs = []
            for name, f, o in EF:
                a, b = struct.unpack_from('<' + f, we, o)[0], struct.unpack_from('<' + f, bytes(ge), o)[0]
                if a != b:
                    diffs.append((name, a, b))
            if ws[4:6] != bytes(gs)[4:6]:
                diffs.append(('static', ws[4:6].hex(), bytes(gs)[4:6].hex()))
            if wlog != glog:
                diffs.append(('calls', wlog[:60], glog[:60]))
            if diffs:
                bad[mode] += 1
                if sum(bad.values()) <= 4:
                    print('MISMATCH', it, mode, diffs)
        for m in MODES:
            print(f'{m}: {runs[m] - bad[m]}/{runs[m]} identical')
        print(f'{sum(runs.values()) - sum(bad.values())}/{iterations} identical')
        return 1 if any(bad.values()) else 0


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000))
