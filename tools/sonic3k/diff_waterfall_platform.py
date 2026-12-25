#!/usr/bin/env python3
"""Differential check of waterfall_platform.hpp against SonicOrigins.exe.

Runs the WaterfallPlatform's Create 0x27a7b0 (in and out of the editor), Update 0x27ad50 (State_Init 0x27ac80,
State_Idle 0x27ab70 and other callbacks through the original state runner 0x1ad8f0 and setter 0x1ad920, beats on
and off their first frame, empty and full hitboxes, up to three players, on and off screen) and Draw 0x27a880 in
the Unicorn emulator. Stubs: the engine calls (the entity loop API +0x18, CheckOnScreen +0x80, CheckPosOnScreen
+0x88, DrawSprite +0x2e8, SetSpriteAnimation +0x388 and ProcessAnimation +0x3c8 writing the animators by fixed
rules, GetHitbox +0x3b0), the player box check 0x1dfe20, the positional sound 0x187d70 and an other state
callback. Every field of the entity and the order and arguments of all calls are compared with the core. The
executable is read locally and never committed.

    python3 diff_waterfall_platform.py /path/to/SonicOrigins.exe [iterations]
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
ZONE_PTR, PLAYER_PTR, WF_PTR = 0x143db5ce0, 0x143db5958, 0x143db7af0
CREATE, UPDATE, DRAW = 0x14027a7b0, 0x14027ad50, 0x14027a880
CHECK_BOX, SFX, OTHER = 0x1401dfe20, 0x140187d70, 0x14027a900
API, STUBS, DATA, ENT, STACK, RET = 0x310000000, 0x320000000, 0x330000000, 0x340000000, 0x7ff00000, 0x370000000
SCENEINFO, ZONE, PSTATIC, WSTATIC, HITBOX = DATA, DATA + 0x1000, DATA + 0x2000, DATA + 0x3000, DATA + 0x4000
PLAYERS = DATA + 0x8000
FN = {0x18: 'active', 0x80: 'onscreen', 0x88: 'posonscreen', 0x2e8: 'draw', 0x388: 'anim', 0x3b0: 'hitbox',
      0x3c8: 'process'}
PLAYER_CLASS = 7
ESIZE = 0xc8

WRAP = r'''
#include "waterfall_platform.hpp"
#include <cstring>
using namespace s3k_waterfall_platform;
typedef long long i64;

#define FIELD(s, m, off) std::memcpy(dir ? (void*)(b + (off)) : (void*)&(s).m, dir ? (const void*)&(s).m : (const void*)(b + (off)), sizeof((s).m))
static void anim_io(AnimatorView& a, unsigned char* b, int dir) {
    FIELD(a, frame_id, 8); FIELD(a, animation_id, 0xc); FIELD(a, frame_count, 0x16); FIELD(a, loop_index, 0x18);
}
static void io(WaterfallEntity& e, unsigned char* b, int dir) {
    FIELD(e, x, 8); FIELD(e, y, 0xc); FIELD(e, update_range_x, 0x20); FIELD(e, update_range_y, 0x24);
    FIELD(e, active, 0x54); FIELD(e, draw_group, 0x57); FIELD(e, visible, 0x5d); FIELD(e, frequency, 0x60);
    FIELD(e, frequency_offset, 0x64); FIELD(e, out_time, 0x68);
    FIELD(e.state, callback, 0x70); FIELD(e.state, timer, 0x78); FIELD(e.state, priority, 0x7f);
    anim_io(e.ledge, b + 0x80, dir); anim_io(e.splash, b + 0xa0, dir);
    FIELD(e, start_x, 0xc0); FIELD(e, start_y, 0xc4);
}

struct Eng {
    int n; const i64* par; i64* log; int nlog = 0; int screens = 0;
    void put(i64 v) { log[nlog++] = v; }
    AnimatorView& of(WaterfallEntity& e, int which) { return which ? e.splash : e.ledge; }
    void set_animation(WaterfallEntity& e, int which, std::uint16_t frames, std::uint16_t anim, std::int32_t frame) {
        put(3); put(which); put(frames); put(anim); put(1); put(frame);
        AnimatorView& a = of(e, which);
        a.frame_id = frame; a.animation_id = anim;
        a.frame_count = (std::uint16_t)par[8 + (anim & 3)]; a.loop_index = (std::uint8_t)par[12 + (anim & 3)];
    }
    void process_animation(WaterfallEntity& e, int which) {
        put(5); put(which);
        AnimatorView& a = of(e, which);
        a.frame_id = a.frame_id + 1 < (std::int32_t)a.frame_count ? a.frame_id + 1 : (std::int32_t)a.loop_index;
    }
    void play_sfx(std::uint16_t s, std::int32_t x, std::int32_t y) { put(4); put(s); put(x); put(y); }
    void run_state(WaterfallEntity&, std::uint64_t cb) { put(6); put((i64)cb); }
    Box hitbox(WaterfallEntity&) {
        put(7);
        Box b; b.left = (std::int16_t)par[4]; b.top = (std::int16_t)par[5]; b.right = (std::int16_t)par[6];
        b.bottom = (std::int16_t)par[7];
        return b;
    }
    template <class F> void for_each_player(F f) { for (int i = 0; i < n; ++i) f(i); }
    void check_box(int p, const Box& b) { put(1); put(p); put(b.left); put(b.top); put(b.right); put(b.bottom); }
    bool on_screen(std::int32_t x, std::int32_t y, std::int32_t rx, std::int32_t ry) {
        put(8); put(x); put(y); put(rx); put(ry);
        return par[16 + (screens++ & 1)] != 0;
    }
};

extern "C" int run(int mode, unsigned char* eb, int n, const i64* par, i64* log) {
    Eng g{n, par, log};
    WaterfallEntity e; io(e, eb, 0);
    WaterfallContext c;
    c.in_editor = par[0] != 0; c.timer = (std::int32_t)par[1]; c.draw_group = (std::uint8_t)par[2];
    c.ani_frames = (std::uint16_t)par[3]; c.sfx_splash = 0x77;
    if (mode == 0) create(e, c, g);
    else if (mode == 1) update(e, c, g);
    else { g.put(9); g.put(0); if (draw_splash(e)) { g.put(9); g.put(1); } }
    io(e, eb, 1);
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


class Original:
    def __init__(self, exe):
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_64)
        load(mu, exe)
        for va, size in ((API, 0x1000), (STUBS, 0x1000), (DATA, 0x10000), (ENT, 0x1000), (RET, 0x1000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        mu.mem_map(STACK - 0x10000, 0x20000, UC_PROT_ALL)
        mu.mem_write(API_PTR, struct.pack('<Q', API))
        mu.mem_write(SCENEINFO_PTR, struct.pack('<Q', SCENEINFO))
        for ptr, va in ((ZONE_PTR, ZONE), (PLAYER_PTR, PSTATIC), (WF_PTR, WSTATIC)):
            mu.mem_write(ptr, struct.pack('<Q', va))
        for off in FN:
            mu.mem_write(API + off, struct.pack('<Q', STUBS + off))
            mu.mem_write(STUBS + off, b'\xc3')
        mu.mem_write(RET, b'\xf4')
        mu.hook_add(UC_HOOK_CODE, self.stub, begin=STUBS, end=STUBS + 0xfff)
        for a in (CHECK_BOX, SFX, OTHER):
            mu.hook_add(UC_HOOK_CODE, self.hooked, begin=a, end=a)
        mu.mem_write(PSTATIC, struct.pack('<H', PLAYER_CLASS))
        mu.mem_write(SCENEINFO, struct.pack('<Q', ENT))   # SceneInfo->entity, for the wrappers

    def ret(self, value=None):
        mu = self.mu
        rsp = mu.reg_read(UC_X86_REG_RSP)
        mu.reg_write(UC_X86_REG_RIP, struct.unpack('<Q', mu.mem_read(rsp, 8))[0])
        mu.reg_write(UC_X86_REG_RSP, rsp + 8)
        if value is not None:
            mu.reg_write(UC_X86_REG_RAX, value & 0xffffffffffffffff)

    def hooked(self, mu, address, size, user):
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        r8, r9 = mu.reg_read(UC_X86_REG_R8), mu.reg_read(UC_X86_REG_R9)
        if address == CHECK_BOX:
            assert rdx == ENT
            l, t, r, b = struct.unpack('<hhhh', mu.mem_read(r8, 8))
            self.log += [1, (rcx - PLAYERS) // 0x400, l, t, r, b]
            self.ret(3)
        elif address == SFX:
            assert rdx & 0xffffffff == 0 and r8 & 0xff == 0xff
            self.log += [4, rcx & 0xffff, s32(r9), s32(r9 >> 32)]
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
        if name == 'active':
            assert rcx & 0xffff == PLAYER_CLASS
            cur = struct.unpack('<Q', mu.mem_read(rdx, 8))[0]
            lst = [PLAYERS + i * 0x400 for i in range(self.n)]
            nxt = lst[0] if cur == 0 and lst else (lst[lst.index(cur) + 1] if cur in lst and lst.index(cur) + 1 < len(lst) else 0)
            mu.mem_write(rdx, struct.pack('<Q', nxt))
            mu.reg_write(UC_X86_REG_RAX, 1 if nxt else 0)
        elif name in ('onscreen', 'posonscreen'):
            if name == 'onscreen':
                assert rcx == ENT and rdx == ENT + 0x20
                x, y = struct.unpack('<ii', mu.mem_read(ENT + 8, 8))
            else:
                assert rcx == ENT + 0xc0 and rdx == ENT + 0x20
                x, y = struct.unpack('<ii', mu.mem_read(rcx, 8))
            rx, ry = struct.unpack('<ii', mu.mem_read(rdx, 8))
            self.log += [8, x, y, rx, ry]
            mu.reg_write(UC_X86_REG_RAX, 1 if par[16 + (self.screens & 1)] else 0)
            self.screens += 1
        elif name == 'draw':
            assert rdx == ENT + 8 and r8 & 0xff == 0
            self.log += [9, {ENT + 0x80: 0, ENT + 0xa0: 1}[rcx]]
        elif name == 'anim':
            frame = struct.unpack('<i', mu.mem_read(mu.reg_read(UC_X86_REG_RSP) + 0x28, 4))[0]
            which = {ENT + 0x80: 0, ENT + 0xa0: 1}[r8]
            anim = rdx & 0xffff
            self.log += [3, which, rcx & 0xffff, anim, r9 & 0xff, frame]
            mu.mem_write(r8 + 8, struct.pack('<iH', frame, anim))
            mu.mem_write(r8 + 0x16, struct.pack('<HB', par[8 + (anim & 3)] & 0xffff, par[12 + (anim & 3)] & 0xff))
        elif name == 'hitbox':
            assert rcx == ENT + 0x80 and rdx & 0xff == 1
            self.log += [7]
            mu.mem_write(HITBOX, struct.pack('<hhhh', *(s16(v) for v in par[4:8])))
            mu.reg_write(UC_X86_REG_RAX, HITBOX)
        elif name == 'process':
            which = {ENT + 0x80: 0, ENT + 0xa0: 1}[rcx]
            self.log += [5, which]
            fid = struct.unpack('<i', mu.mem_read(rcx + 8, 4))[0]
            cnt, loop = struct.unpack('<HB', mu.mem_read(rcx + 0x16, 3))
            mu.mem_write(rcx + 8, struct.pack('<i', fid + 1 if fid + 1 < cnt else loop))
        self.ret()

    def run(self, mode, eb, n, par):
        mu = self.mu
        self.n, self.par, self.log, self.screens = n, par, [], 0
        eb = bytearray(eb)
        cb = struct.unpack_from('<Q', eb, 0x70)[0]
        if cb:
            struct.pack_into('<Q', eb, 0x70, cb + BASE)
        mu.mem_write(ENT, bytes(eb))
        mu.mem_write(SCENEINFO + 0x2c, struct.pack('<i', par[0]))
        mu.mem_write(ZONE + 0x14c, struct.pack('<i', s32(par[1])))
        mu.mem_write(ZONE + 0x25e, bytes([par[2]]))
        mu.mem_write(WSTATIC + 4, struct.pack('<HH', par[3], 0x77))
        mu.mem_write(STACK, struct.pack('<Q', RET))
        mu.reg_write(UC_X86_REG_RSP, STACK)
        mu.reg_write(UC_X86_REG_RCX, ENT)
        mu.reg_write(UC_X86_REG_RDX, 0)
        mu.emu_start((CREATE, UPDATE, DRAW)[mode], RET, count=200000)
        assert mu.reg_read(UC_X86_REG_RIP) == RET
        eb = bytearray(mu.mem_read(ENT, ESIZE))
        cb = struct.unpack_from('<Q', eb, 0x70)[0]
        if cb:
            struct.pack_into('<Q', eb, 0x70, cb - BASE)
        return eb, self.log


def rnd32(r):
    return r.choice([r.randint(-0x80000000, 0x7fffffff), r.randint(-0x80000, 0x80000), 0])


STATES = [0, 0x27ac80, 0x27ab70, 0x27ab70, 0x27ab70, 0x27a900]


def scenario(r, mode):
    eb = bytearray(ESIZE)
    for o in range(ESIZE):
        if r.random() < 0.3:
            eb[o] = r.randint(0, 255)
    freq = r.choice([1, 2, 3, 60, 120, 180, 240, r.randint(1, 600), r.randint(-600, -1), rnd32(r) or 7])
    offset = r.choice([0, 0, 30, r.randint(0, 600), rnd32(r)])
    timer = r.choice([r.randint(0, 0x7fff), rnd32(r)])
    if r.random() < 0.35:
        timer = s32(offset + 1 + freq * r.randint(-50, 50))   # the beat's first frame
    elif r.random() < 0.2:
        timer = s32(offset + 1 + freq * r.randint(-50, 50) + r.choice([1, -1, 2]))
    n = s32(timer - offset - 1)
    if freq == -1 and n == -0x80000000:
        freq = 3
    out_time = r.choice([0, 1, 30, 60, 90, r.randint(-5, 200), rnd32(r)])
    for off, fmt, v in ((8, 'i', rnd32(r)), (0xc, 'i', rnd32(r)), (0x20, 'i', r.choice([0x800000, rnd32(r)])),
                        (0x24, 'i', r.choice([0x400000, rnd32(r)])), (0x54, 'B', r.choice([2, 2, 4, 0, 1, 2])),
                        (0x5d, 'B', r.choice([0, 1])), (0x60, 'i', freq), (0x64, 'i', offset), (0x68, 'i', out_time),
                        (0x70, 'Q', r.choice(STATES)), (0x78, 'i', r.choice([0, 0, 1, 5, -1])),
                        (0x7f, 'B', r.choice([0, 0, 0, 1, 0xff])),
                        (0x88, 'i', r.choice([0, 1, 2, 3, 5, 9, -1, r.randint(0, 20)])),
                        (0x8c, 'H', r.choice([0, 0, 1, 1, 2, 3])), (0x96, 'H', r.choice([1, 4, 6, 10, 0])),
                        (0x98, 'B', r.choice([0, 2, 3, 5, 9])), (0xa8, 'i', r.randint(-1, 12)),
                        (0xb6, 'H', r.choice([1, 4, 6])), (0xb8, 'B', r.choice([0, 1, 3])),
                        (0xc0, 'i', rnd32(r)), (0xc4, 'i', rnd32(r))):
        struct.pack_into('<' + fmt, eb, off, v)
    hit = [0, 0, 0, 0] if r.random() < 0.4 else [r.choice([0, 0, -16, r.randint(-0x8000, 0x7fff)]) for _ in range(4)]
    par = [r.choice([0, 0, 0, 1, 2]) if mode == 0 else 0, timer, r.randint(0, 15), r.randint(0, 99)] + hit + \
          [r.choice([1, 4, 6, 10, 0]) for _ in range(4)] + [r.choice([0, 2, 3, 5]) for _ in range(4)] + \
          [r.choice([0, 1, 1]), r.choice([0, 0, 1])]
    return eb, r.choice([0, 1, 1, 2, 3]), par


def main(exe, iterations=20000):
    r = random.Random(23)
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
        dll.run.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, I64P, I64P]
        for it in range(iterations):
            mode = (0, 1, 1, 1, 1, 2)[it % 6]
            eb, n, par = scenario(r, mode)
            oeb, olog = orig.run(mode, eb, n, par)
            ceb = ctypes.create_string_buffer(bytes(eb), len(eb))
            log = (ctypes.c_longlong * 1024)()
            k = dll.run(mode, ceb, n, (ctypes.c_longlong * len(par))(*par), log)
            clog = [s32(log[i]) for i in range(k)]
            olog = [s32(v) for v in olog]
            if bytes(oeb) != ceb.raw[:ESIZE] or olog != clog:
                bad += 1
                if bad <= 5:
                    de = [hex(i) for i in range(ESIZE) if oeb[i] != ceb.raw[i]]
                    j = next((i for i in range(min(len(olog), len(clog))) if olog[i] != clog[i]), min(len(olog), len(clog)))
                    print('mode', mode, 'entity', de, 'log@', j, olog[j:j + 12], clog[j:j + 12])
    print(f'{iterations - bad}/{iterations} identical')
    return bad


if __name__ == '__main__':
    sys.exit(1 if main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000) else 0)
