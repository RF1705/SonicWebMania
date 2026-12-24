#!/usr/bin/env python3
"""Differential test of aiz_fire.hpp against the original S3K_AIZFire (the end of Angel Island Act 1).

Runs Create 0x2b0120, State_Init 0x2b0ab0, State_Enter_Arena 0x2b0520 and State_Next_Stage 0x2b0b70 of your
local SonicOrigins.exe in the Unicorn emulator with the original slot setter. The engine API they use (the
active entity loop, GetEntity, ResetEntity, SetSpriteAnimation, SetScene, LoadScene, API +0x628) and the
callees (the music's fade 0x1d4e30 and stop 0x1d6f10, the player's park 0x1e4250 and arrival 0x1dde30, the
store 0x1ffd80) are stubbed and logged. Random fire entities, up to four players, bounds markers, the Zone,
StarPost and S3K_AIZSetup statics, the screen, the scene's globals and timer are compared with the core: every
field it uses, every call (with its arguments) and the scene's list position.

    python3 diff_aiz_fire.py /path/to/SonicOrigins.exe [iterations]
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
                               UC_X86_REG_RIP, UC_X86_REG_RSP, UC_X86_REG_XMM0)

ROOT = Path(__file__).resolve().parent
BASE = 0x140000000
CODE = (0x140001000, 0x140400000)
ENTRIES = [0x2b0120, 0x2b0ab0, 0x2b0520, 0x2b0b70]
STATES = [0, 0x2b0ab0, 0x2b0520, 0x2b0b70]
ENT, PLAY, MARK, API, STUBS, SETTINGS, SCREENS = (0x300000000, 0x301000000, 0x302000000, 0x310000000, 0x320000000,
                                                  0x321000000, 0x330000000)
SCENE, ZONE, FSTATIC, PSTATIC, BSTATIC, SETUP, SPSTATIC, DONE = (0x340000000, 0x350000000, 0x351000000, 0x352000000,
                                                                 0x353000000, 0x354000000, 0x355000000, 0x360000000)
BLANK = PLAY + 0x8000
STACK = 0x7ff00000
PLAY_STRIDE, MARK_STRIDE, ENT_SIZE, ZONE_SIZE = 0x400, 0x200, 0x100, 0x200
API_STUBS = {0x18: 'active', 0x20: 'all', 0x38: 'get', 0x60: 'reset', 0x388: 'anim', 0x628: 'api628', 0xa8: 'scene', 0xd0: 'load'}
CALLS = {0x1d4e30: 'fade', 0x1d6f10: 'stop', 0x1e4250: 'park', 0x1dde30: 'arrive', 0x1ffd80: 'store'}
PLAYER_CLASS, MARKER_CLASS = 7, 23
STRINGS = {'Regular Stages': 1, 'Angel Island Zone 1': 2}

ENTF = [('x', 'i', 0x8), ('vel_x', 'i', 0x18), ('range_x', 'i', 0x20), ('range_y', 'i', 0x24), ('active', 'B', 0x54),
        ('draw_group', 'B', 0x57), ('visible', 'B', 0x5d), ('on_screen', 'B', 0x5e), ('state.callback', 'S', 0x60),
        ('state.timer', 'i', 0x68), ('state.priority', 'B', 0x6f), ('timer', 'i', 0x90)]
PLAYF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('vel_x', 'i', 0x18), ('ground_speed', 'i', 0x34), ('class_id', 'H', 0x3e),
         ('on_ground', 'i', 0x50), ('direction', 'B', 0x56), ('on_screen', 'B', 0x5e), ('state', 'S', 0xf0),
         ('gravity', 'S', 0x120), ('anim', 'H', 0x144), ('sidekick', 'i', 0x20c), ('acceleration', 'i', 0x224),
         ('input_state', 'S', 0x290), ('input_up', 'i', 0x2a8), ('input_left', 'i', 0x2b0)]
MARKF = [('x', 'i', 0x8), ('type', 'B', 0x90), ('width', 'i', 0x94), ('parameter', 'i', 0x1a0)]
ZONEF = [('camera_r', 'i', 0x160), ('camera_t', 'i', 0x170), ('camera_b', 'i', 0x180), ('player_r', 'i', 0x1a0),
         ('right_on[0]', 'i', 0x1f0), ('right_on[1]', 'i', 0x1f4)]
GLOBF = [('special', 0x4c3410), ('aiz_flag', 0x4c3418), ('field_b2cb0', 0xb2cb0), ('starpost_id', 0xc334c),
         ('starpost_x', 0xc32e0), ('starpost_y', 0xc32e4), ('starpost_dir', 0xc3310), ('minutes', 0xc3320),
         ('seconds', 0xc3324), ('centi', 0xc3328)]
STF = [('ani_frames', 'H', 0x4), ('timer', 'i', 0x8)]
SPF = [('pos_x', 'i', 0x10), ('pos_y', 'i', 0x14), ('dir', 'B', 0x30), ('id', 'H', 0x34)]
CTYPES = {'i': 'std::int32_t', 'H': 'std::uint16_t', 'B': 'std::uint8_t'}
FMT = {'i': 'i', 'H': 'H', 'B': 'B', 'S': 'Q'}


def _io(var, fields, buf):
    load, store = [], []
    for name, f, off in fields:
        if f == 'S':
            load.append(f'{{ std::uint64_t a; std::memcpy(&a, {buf} + {off}, 8); {var}.{name} = a ? a - 0x{BASE:x}ull : 0; }}')
            store.append(f'{{ std::uint64_t a = {var}.{name} ? {var}.{name} + 0x{BASE:x}ull : 0; std::memcpy({buf} + {off}, &a, 8); }}')
        else:
            load.append(f'std::memcpy(&{var}.{name}, {buf} + {off}, sizeof({CTYPES[f]}));')
            store.append(f'std::memcpy({buf} + {off}, &{var}.{name}, sizeof({CTYPES[f]}));')
    return '\n    '.join(load), '\n    '.join(store)


def _wrapper():
    gl = [(n, 'i', 4 * k) for k, (n, _) in enumerate(GLOBF)]
    io = {k: _io(v, f, 'b') for k, v, f in (('e', 'e', ENTF), ('p', 'p', PLAYF), ('m', 'm', MARKF), ('z', 'z', ZONEF),
                                           ('g', 'g', gl), ('s', 's', STF), ('sp', 's', SPF))}
    d = {f'{k}l': v[0] for k, v in io.items()}
    d.update({f'{k}s': v[1] for k, v in io.items()})
    d.update(pc=PLAYER_CLASS, mc=MARKER_CLASS, pstride=PLAY_STRIDE, mstride=MARK_STRIDE)
    return r'''
#include <cstring>
#include "aiz_fire.hpp"
using namespace s3k_aiz_fire;
struct Log { int n; long long e[96][4]; };
static Log* lg;
static void add(long long a, long long b, long long c, long long d) {
    if (lg->n < 96) { long long* x = lg->e[lg->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; }
    ++lg->n;
}
static void load_e(FireEntity& e, const unsigned char* b) { %(el)s }
static void store_e(const FireEntity& e, unsigned char* b) { %(es)s }
static void load_p(FirePlayer& p, const unsigned char* b) { %(pl)s }
static void store_p(const FirePlayer& p, unsigned char* b) { %(ps)s }
static void load_m(FireMarker& m, const unsigned char* b) { %(ml)s }
static void store_m(const FireMarker& m, unsigned char* b) { %(ms)s }
static void load_z(FireZone& z, const unsigned char* b) { %(zl)s }
static void store_z(const FireZone& z, unsigned char* b) { %(zs)s }
static void load_g(FireGlobals& g, const unsigned char* b) { %(gl)s }
static void store_g(const FireGlobals& g, unsigned char* b) { %(gs)s }
static void load_s(FireStatic& s, const unsigned char* b) { %(sl)s }
static void store_s(const FireStatic& s, unsigned char* b) { %(ss)s }
static void load_sp(FireStarPost& s, const unsigned char* b) { %(spl)s }
static int code(const char* s) { return !std::strcmp(s, "Regular Stages") ? 1 : !std::strcmp(s, "Angel Island Zone 1") ? 2 : 0; }
struct Eng {
    FirePlayer* players; int nplay; const int* slots; FirePlayer blank;
    FireMarker* marks; int nmark; int* list_pos; FireEntity* ent;
    int index(const FirePlayer& p) { return &p == &blank ? -1 : int(&p - players); }
    FirePlayer* entity(int slot) {
        add(12, slot, 0, 0);
        for (int k = 0; k < nplay; ++k) if (slots[k] == slot) return &players[k];
        return &blank;
    }
    template <class F> void for_each_marker(F f) { add(10, %(mc)d, 0x18, 0); for (int k = 0; k < nmark; ++k) f(marks[k]); }
    template <class F> void for_each_player(F f) { add(10, %(pc)d, 0x20, 0); for (int k = 0; k < nplay; ++k) f(players[k]); }
    void set_animation(std::uint16_t frames, std::uint16_t anim, bool force, std::int32_t frame) { add(20, frames, anim * 2 + force, frame); }
    void music_fade_out(float s) { std::uint32_t u; std::memcpy(&u, &s, 4); add(21, u, 0, 0); }
    void music_stop() { add(22, 0, 0, 0); }
    void park(FirePlayer& p, bool save) { add(23, index(p), save, 0); }
    void arrive(FirePlayer& p, FirePlayer& l) { add(24, index(p), index(l), 0); }
    void store_entities(std::int32_t x, std::int32_t y) { add(25, x, y, 0); }
    void destroy(FireEntity& e) { add(14, &e == ent ? 0 : 1, 0, 0); }
    void api_628(int v) { add(26, v, 0, 0); }
    void set_scene(const char* c, const char* n) { add(27, code(c), code(n), 0); }
    void next_scene() { *list_pos = (std::uint16_t)(*list_pos + 1); }
    void load_scene() { add(28, 0, 0, 0); }
};
extern "C" void run(int which, unsigned char* ent, unsigned char* players, int nplay, const int* slots, unsigned char* marks,
                    int nmark, unsigned char* zone, unsigned char* glob, unsigned char* st, const unsigned char* sp,
                    const int* scr, int* m, Log* log) {
    lg = log;
    FireEntity e; load_e(e, ent);
    FirePlayer pp[4]; for (int k = 0; k < nplay; ++k) load_p(pp[k], players + k * %(pstride)d);
    FireMarker mk[4]; for (int k = 0; k < nmark; ++k) load_m(mk[k], marks + k * %(mstride)d);
    FireZone z; load_z(z, zone);
    FireGlobals g; load_g(g, glob);
    FireStatic s; load_s(s, st);
    FireStarPost spost; load_sp(spost, sp);
    FireScreen screen; screen.x = scr[0]; screen.y = scr[1]; screen.w = scr[2]; screen.h = scr[3]; screen.cx = scr[4];
    FireContext c; c.st = &s; c.zone = &z; c.screen = &screen; c.globals = &g; c.starpost = &spost;
    c.player_class = %(pc)d; c.setup_cb4 = m[0]; c.in_editor = m[1] != 0;
    c.minutes = (std::uint8_t)m[2]; c.seconds = (std::uint8_t)m[3]; c.centi = (std::uint8_t)m[4];
    Eng eng; eng.players = pp; eng.nplay = nplay; eng.slots = slots; eng.marks = mk; eng.nmark = nmark; eng.list_pos = &m[5];
    eng.ent = &e;
    switch (which) {
    case 0: create(e, c, eng); break;
    case 1: state_init(e, c, eng); break;
    case 2: state_enter_arena(e, c, eng); break;
    case 3: state_next_stage(e, c, eng); break;
    }
    store_e(e, ent);
    for (int k = 0; k < nplay; ++k) store_p(pp[k], players + k * %(pstride)d);
    for (int k = 0; k < nmark; ++k) store_m(mk[k], marks + k * %(mstride)d);
    store_z(z, zone); store_g(g, glob); store_s(s, st);
}
''' % d


class Log(ctypes.Structure):
    _fields_ = [('n', ctypes.c_int), ('e', (ctypes.c_longlong * 4) * 96)]


def build_lib(tmp, src_dir=ROOT, extra=()):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(_wrapper())
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', *extra,
                    f'-I{src_dir}', str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    bp, ip = ctypes.POINTER(ctypes.c_ubyte), ctypes.POINTER(ctypes.c_int)
    dll.run.argtypes = [ctypes.c_int, bp, bp, ctypes.c_int, ip, bp, ctypes.c_int, bp, bp, bp, bp, ip, ip,
                        ctypes.POINTER(Log)]
    dll.run.restype = None
    return dll


class FireEmu:
    def __init__(self, exe):
        data = Path(exe).read_bytes()
        mu = self.mu = Uc(UC_ARCH_X86, UC_MODE_64)
        pe = struct.unpack_from('<I', data, 0x3c)[0]
        count, opt = struct.unpack_from('<H', data, pe + 6)[0], struct.unpack_from('<H', data, pe + 20)[0]
        sections = [struct.unpack_from('<IIII', data, pe + 24 + opt + 40 * k + 8) for k in range(count)]
        lo, hi = CODE
        vsize, sva, rsize, raw = next(s for s in sections if s[1] <= lo - BASE < s[1] + s[0])
        mu.mem_map(lo, hi - lo, UC_PROT_ALL)
        mu.mem_write(lo, data[raw + lo - BASE - sva:raw + hi - BASE - sva])
        self.rdata = {}
        for va in (0x140ab1000, 0x140b94000, 0x140ab9000):   # the fade speed and the scene names
            for s in sections:
                if s[1] <= va - BASE < s[1] + s[0]:
                    mu.mem_map(va, 0x1000, UC_PROT_ALL)
                    off = s[3] + va - BASE - s[1]
                    mu.mem_write(va, data[off:off + 0x1000])
        for va in (0x142e70000, 0x142e8c000, 0x143db5000, 0x143db7000, 0x143db8000, 0x144000000):
            mu.mem_map(va, 0x1000, UC_PROT_ALL)
        for va, size in ((ENT, 0x1000), (PLAY, 0x10000), (MARK, 0x1000), (API, 0x1000), (STUBS, 0x1000),
                         (SETTINGS, 0x1000), (SCREENS, 0x97000), (SCENE, 0x4c4000), (ZONE, 0x1000), (FSTATIC, 0x1000),
                         (PSTATIC, 0x1000), (BSTATIC, 0x1000), (SETUP, 0x1000), (SPSTATIC, 0x1000), (DONE, 0x1000),
                         (STACK - 0x10000, 0x20000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        for va, ptr in ((0x142e70150, API), (0x142e70188, SETTINGS), (0x142e70190, SCREENS), (0x144000210, SCENE),
                        (0x143db5ce0, ZONE), (0x143db8a10, FSTATIC), (0x143db5958, PSTATIC), (0x143db5368, BSTATIC),
                        (0x143db7990, SETUP), (0x143db5c28, SPSTATIC)):
            mu.mem_write(va, struct.pack('<Q', ptr))
        for off in API_STUBS:
            mu.mem_write(API + off, struct.pack('<Q', STUBS + off))
        mu.mem_write(STUBS, b'\xc3' * 0x1000)
        mu.mem_write(DONE, b'\xc3')
        mu.mem_write(PSTATIC, struct.pack('<H', PLAYER_CLASS))
        mu.mem_write(BSTATIC, struct.pack('<H', MARKER_CLASS))
        mu.hook_add(UC_HOOK_CODE, self.on_api, begin=STUBS, end=STUBS + 0xfff)
        for rva in CALLS:
            mu.hook_add(UC_HOOK_CODE, self.on_call, begin=BASE + rva, end=BASE + rva)

    def cstr(self, va):
        out = b''
        while True:
            c = bytes(self.mu.mem_read(va + len(out), 1))
            if c == b'\0':
                return out.decode()
            out += c

    def index(self, addr):
        return -1 if addr == BLANK else (addr - PLAY) // PLAY_STRIDE

    def on_call(self, mu, address, size, user):
        kind = CALLS[address - BASE]
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        if kind == 'fade':
            self.log.append((21, mu.reg_read(UC_X86_REG_XMM0) & 0xffffffff, 0, 0))
        elif kind == 'stop':
            self.log.append((22, 0, 0, 0))
        elif kind == 'park':
            self.log.append((23, self.index(rcx), rdx & 0xff, 0))
        elif kind == 'arrive':
            self.log.append((24, self.index(rcx), self.index(rdx), 0))
        elif kind == 'store':
            self.log.append((25, s32(rcx), s32(rcx >> 32), 0))
        rsp = mu.reg_read(UC_X86_REG_RSP)
        ret = struct.unpack('<Q', bytes(mu.mem_read(rsp, 8)))[0]
        mu.reg_write(UC_X86_REG_RSP, rsp + 8)
        mu.reg_write(UC_X86_REG_RIP, ret)

    def on_api(self, mu, address, size, user):
        kind = API_STUBS.get(address - STUBS)
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        ret = 0
        if kind in ('active', 'all'):
            cls = rcx & 0xffff
            items = ([PLAY + PLAY_STRIDE * k for k in range(self.nplay)] if cls == PLAYER_CLASS else
                     [MARK + MARK_STRIDE * k for k in range(self.nmark)] if cls == MARKER_CLASS else [])
            cur = struct.unpack('<Q', bytes(mu.mem_read(rdx, 8)))[0]
            if cur == 0:
                self.log.append((10, cls, 0x18 if kind == 'active' else 0x20, 0))
                nxt = 0
            else:
                nxt = items.index(cur) + 1
            if nxt < len(items):
                mu.mem_write(rdx, struct.pack('<Q', items[nxt]))
                ret = 1
        elif kind == 'get':
            slot = rcx & 0xffff
            self.log.append((12, slot, 0, 0))
            ret = next((PLAY + PLAY_STRIDE * k for k in range(self.nplay) if self.slots[k] == slot), BLANK)
        elif kind == 'reset':
            assert rdx & 0xffff == 0 and mu.reg_read(UC_X86_REG_R8) == 0
            self.log.append((14, 0 if rcx == ENT else 1, 0, 0))
        elif kind == 'anim':
            rsp = mu.reg_read(UC_X86_REG_RSP)
            frame = struct.unpack('<i', bytes(mu.mem_read(rsp + 0x28, 4)))[0]
            assert mu.reg_read(UC_X86_REG_R8) == ENT + 0x70
            self.log.append((20, rcx & 0xffff, (rdx & 0xffff) * 2 + (mu.reg_read(UC_X86_REG_R9) & 0xff), frame))
        elif kind == 'api628':
            self.log.append((26, rcx & 0xffffffff, 0, 0))
        elif kind == 'scene':
            self.log.append((27, STRINGS.get(self.cstr(rcx), 0), STRINGS.get(self.cstr(rdx), 0), 0))
        elif kind == 'load':
            self.log.append((28, 0, 0, 0))
        mu.reg_write(UC_X86_REG_RAX, ret & 0xffffffffffffffff)

    def run(self, which, ent, players, nplay, slots, marks, nmark, zone, glob, st, sp, scr, m):
        mu = self.mu
        self.log, self.nplay, self.nmark, self.slots = [], nplay, nmark, slots
        mu.mem_write(ENT, bytes(ent))
        for k in range(nplay):
            mu.mem_write(PLAY + PLAY_STRIDE * k, bytes(players[k * PLAY_STRIDE:(k + 1) * PLAY_STRIDE]))
        mu.mem_write(BLANK, bytes(PLAY_STRIDE))
        for k in range(nmark):
            mu.mem_write(MARK + MARK_STRIDE * k, bytes(marks[k * MARK_STRIDE:(k + 1) * MARK_STRIDE]))
        mu.mem_write(ZONE, bytes(zone))
        for k, (_, off) in enumerate(GLOBF):
            mu.mem_write(SCENE + off, bytes(glob[4 * k:4 * k + 4]))
        mu.mem_write(FSTATIC, bytes(st))
        mu.mem_write(SPSTATIC, bytes(sp))
        mu.mem_write(SCREENS + 0x96000, struct.pack('<5i', *scr))
        mu.mem_write(SETUP + 0xcb4, struct.pack('<i', m[0]))
        mu.mem_write(SETTINGS + 0x2c, struct.pack('<i', m[1]))
        mu.mem_write(SETTINGS + 0x44, bytes([m[4] & 0xff, m[3] & 0xff, m[2] & 0xff]))
        mu.mem_write(SETTINGS + 0x24, struct.pack('<H', m[5] & 0xffff))
        rsp = STACK - 0x100
        mu.mem_write(rsp, struct.pack('<Q', DONE))
        mu.reg_write(UC_X86_REG_RSP, rsp)
        mu.reg_write(UC_X86_REG_RCX, ENT)
        mu.reg_write(UC_X86_REG_RDX, 0)
        mu.reg_write(UC_X86_REG_R8, 0)
        mu.reg_write(UC_X86_REG_R9, 0)
        mu.emu_start(BASE + ENTRIES[which], DONE, count=400000)
        out_g = b''.join(bytes(mu.mem_read(SCENE + off, 4)) for _, off in GLOBF)
        list_pos = struct.unpack('<H', bytes(mu.mem_read(SETTINGS + 0x24, 2)))[0]
        return (bytes(mu.mem_read(ENT, ENT_SIZE)),
                b''.join(bytes(mu.mem_read(PLAY + PLAY_STRIDE * k, PLAY_STRIDE)) for k in range(nplay)),
                b''.join(bytes(mu.mem_read(MARK + MARK_STRIDE * k, MARK_STRIDE)) for k in range(nmark)),
                bytes(mu.mem_read(ZONE, ZONE_SIZE)), out_g, bytes(mu.mem_read(FSTATIC, 0x10)), self.log, list_pos)


def s32(x):
    x &= 0xffffffff
    return x - (1 << 32) if x >> 31 else x


def put(buf, fmt, off, v):
    struct.pack_into('<' + FMT[fmt], buf, off, s32(v) if fmt == 'i' else v)


def scenario(r, which):
    """Random inputs around the act's right end: the fire entity, players, markers, statics and the screen."""
    nplay = r.choice([1, 1, 2, 2, 3, 4])
    slots = list(range(nplay)) if r.random() < 0.8 else r.sample(range(4), nplay)
    nmark = r.choice([0, 1, 1, 2, 3])
    cx = r.choice([160, 212, 200])
    scr = [r.randint(11800, 12400), r.randint(600, 900), cx * 2, r.choice([240, 224]), cx]
    if r.random() < 0.1:
        scr = [r.randint(-0x8000, 0x8000) for _ in range(5)]
    right = r.randint(12000, 12600)
    zone = bytearray(r.getrandbits(8) for _ in range(ZONE_SIZE))
    for name, f, off in ZONEF:
        put(zone, f, off, r.randint(-2**31, 2**31 - 1))
    put(zone, 'i', 0x1a0, (right << 16) + r.choice([0, 0, r.randint(-0x8000, 0x8000)]))
    put(zone, 'i', 0x180, r.randint(-0x400, 0x1000))
    thr = (right - cx) << 16

    def near(v, spread):
        return v + r.choice([0, -0x10000, 0x10000, -0xffff, 0x1, -1, r.randint(-spread, spread)])

    ent = bytearray(r.getrandbits(8) for _ in range(ENT_SIZE))
    put(ent, 'i', 0x8, r.choice([12032 << 16, near(thr, 0x400000), r.randint(-2**31, 2**31 - 1)]))
    put(ent, 'i', 0x18, r.choice([0, 0, r.randint(-0x40000, 0x40000)]))
    put(ent, 'B', 0x5e, r.choice([0, 1, 1]))
    put(ent, 'S', 0x60, (lambda v: BASE + v if v else 0)(r.choice(STATES)))
    put(ent, 'i', 0x68, r.randint(-5, 5))
    put(ent, 'B', 0x6f, r.choice([0, 0, 0, 1, 0xff]))
    put(ent, 'i', 0x90, r.choice([r.randint(0, 70), 58, 59, 60, r.randint(-2**31, 2**31 - 1)]))
    players = bytearray()
    lead_x = near(thr, 0x200000)
    if which == 2 and r.random() < 0.3:   # exactly at State_Enter_Arena's bound
        lead_x = s32(struct.unpack_from('<i', zone, 0x1a0)[0] - (cx << 16) - 0x10000 + r.choice([0, 0, 1, -1]))
    for k in range(nplay):
        p = bytearray(r.getrandbits(8) for _ in range(PLAY_STRIDE))
        put(p, 'i', 0x8, lead_x if k == 0 else r.choice([lead_x, near(lead_x, 0x400000), near(12032 << 16, 0x100000)]))
        put(p, 'i', 0xc, r.choice([near((scr[1] + 0x20), 0x40), r.randint(-2**31, 2**31 - 1)]))
        put(p, 'i', 0x18, r.randint(-0x80000, 0x80000))
        put(p, 'i', 0x34, r.choice([0, r.randint(-0x80000, 0x80000), -1]))
        put(p, 'H', 0x3e, PLAYER_CLASS if r.random() < 0.9 else r.randint(0, 50))
        put(p, 'i', 0x50, r.choice([0, 1, 1]))
        put(p, 'B', 0x56, r.randint(0, 3))
        put(p, 'B', 0x5e, r.choice([0, 1, 1]))
        put(p, 'S', 0xf0, BASE + r.choice([0x1ea160, 0x1e89e0, 0x1eba50]) if r.random() < 0.9 else 0)
        put(p, 'S', 0x120, BASE + r.choice([0x1e31e0, 0x1e31d0, 0x1e31a0]))
        put(p, 'H', 0x144, r.choice([3, 3, 0, 5, r.randint(0, 0xffff)]))
        put(p, 'i', 0x20c, (0 if k == 0 else 1) if r.random() < 0.85 else r.choice([0, 1, 2]))
        put(p, 'i', 0x224, r.choice([0xc, 0x18, r.randint(-2**31, 2**31 - 1)]))
        put(p, 'S', 0x290, BASE + r.choice([0x1e4590, 0x1e42a0, 0x1e3a90]))
        put(p, 'i', 0x2a8, r.choice([0, 1, r.randint(-5, 5)]))
        put(p, 'i', 0x2b0, r.choice([0, 1]))
        players += p
    marks = bytearray()
    for k in range(nmark):
        mk = bytearray(r.getrandbits(8) for _ in range(MARK_STRIDE))
        w = r.choice([0x200000, 0x400000, r.randint(-2**31, 2**31 - 1)])
        put(mk, 'i', 0x94, w)
        put(mk, 'i', 0x8, r.choice([near((right << 16) - w + 0x20, 0x8000), r.randint(-2**31, 2**31 - 1)]))
        put(mk, 'B', 0x90, r.choice([0, 0, 1, 2]))
        put(mk, 'i', 0x1a0, r.choice([1, 1, 0, 2]))
        marks += mk
    glob = bytes(r.getrandbits(8) for _ in range(4 * len(GLOBF)))
    st = bytearray(r.getrandbits(8) for _ in range(0x10))
    put(st, 'i', 0x8, r.choice([r.randint(0, 0x100), 0xd1, 0xd2, r.randint(-2**31, 2**31 - 1)]))
    sp = bytes(r.getrandbits(8) for _ in range(0x40))
    m = [r.choice([0, 0, 0, 1]), r.choice([0, 0, 1]), r.randint(0, 255), r.randint(0, 255), r.randint(0, 255),
         r.randint(0, 0xffff)]
    return ent, players, nplay, slots, marks, nmark, zone, glob, st, sp, scr, m


def compare(dll, emu, which, inputs):
    ent, players, nplay, slots, marks, nmark, zone, glob, st, sp, scr, m = inputs
    o = emu.run(which, ent, players, nplay, slots, marks, nmark, zone, glob, st, sp, scr, m)
    be = (ctypes.c_ubyte * ENT_SIZE).from_buffer_copy(ent)
    bp = (ctypes.c_ubyte * max(1, len(players))).from_buffer_copy(players or b'\0')
    bm = (ctypes.c_ubyte * max(1, len(marks))).from_buffer_copy(marks or b'\0')
    bz = (ctypes.c_ubyte * ZONE_SIZE).from_buffer_copy(zone)
    bg = (ctypes.c_ubyte * len(glob)).from_buffer_copy(glob)
    bs = (ctypes.c_ubyte * 0x10).from_buffer_copy(st)
    bsp = (ctypes.c_ubyte * len(sp)).from_buffer_copy(sp)
    sl = (ctypes.c_int * 4)(*(slots + [0] * (4 - nplay)))
    sc, mm, log = (ctypes.c_int * 5)(*scr), (ctypes.c_int * 6)(*m), Log()
    dll.run(which, be, bp, nplay, sl, bm, nmark, bz, bg, bs, bsp, sc, mm, ctypes.byref(log))
    diffs = []

    def fields(tag, a, b, fl):
        for name, f, off in fl:
            n = 8 if f == 'S' else struct.calcsize(FMT[f])
            if a[off:off + n] != b[off:off + n]:
                diffs.append(f'{tag}.{name}: {a[off:off + n].hex()} vs {b[off:off + n].hex()}')

    fields('ent', o[0], bytes(be), ENTF)
    for k in range(nplay):
        fields(f'p{k}', o[1][k * PLAY_STRIDE:(k + 1) * PLAY_STRIDE], bytes(bp)[k * PLAY_STRIDE:(k + 1) * PLAY_STRIDE], PLAYF)
    for k in range(nmark):
        fields(f'm{k}', o[2][k * MARK_STRIDE:(k + 1) * MARK_STRIDE], bytes(bm)[k * MARK_STRIDE:(k + 1) * MARK_STRIDE], MARKF)
    fields('zone', o[3], bytes(bz), ZONEF)
    fields('glob', o[4], bytes(bg), [(n, 'i', 4 * k) for k, (n, _) in enumerate(GLOBF)])
    fields('static', o[5], bytes(bs), STF)
    mine = [tuple(log.e[k]) for k in range(min(log.n, 96))]
    if [tuple(x) for x in o[6]] != mine:
        diffs.append(f'log: {o[6]} vs {mine}')
    if o[7] != (mm[5] & 0xffff):
        diffs.append(f'list_pos: {o[7]} vs {mm[5]}')
    return diffs


def main(exe, iterations=20000, src_dir=ROOT, quiet=False, seed=1, extra=()):
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp, src_dir, extra)
        emu = FireEmu(exe)
        r = random.Random(seed)
        bad = 0
        for which, name in enumerate(['create', 'state_init', 'state_enter_arena', 'state_next_stage']):
            bad_here = 0
            for it in range(iterations):
                diffs = compare(dll, emu, which, scenario(r, which))
                if diffs:
                    bad_here += 1
                    if not quiet and bad_here <= 3:
                        print(name, it, diffs[:6])
            if not quiet:
                print(f'{name}: {iterations - bad_here}/{iterations} identical')
            bad += bad_here
        return bad


if __name__ == '__main__':
    sys.exit(1 if main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000) else 0)
