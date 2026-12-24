#!/usr/bin/env python3
"""Differential test of aiz_fire_burn.hpp against the original S3K_AIZFire in Angel Island Act 2 (the fire).

Runs the StaticLoad 0x2b0010, State_Wait 0x2b0fa0, State_Fire_Enter 0x2b06e0, State_Fire_Wait 0x2b0a50,
State_Fire_Up 0x2b0840, State_Fire_Out 0x2b0760, State_BG 0x2b0510 and State_Mini 0x2b0b10 of your local
SonicOrigins.exe in the Unicorn emulator; the wall 0x2b0370, the sparks 0x2b0190 and the slot setter run as they
are. The engine API (the entity loops, CreateEntity, ResetEntity, SetSpriteAnimation, GetTileLayer, CopyPalette,
DrawDynamicAniTiles, RandSeeded, Sin, the sounds) and the callees (the player's park 0x1e4250, off-screen check
0x1df580 and input 0x1e46c0, the music's 0x1d5590, 0x1d4e30, 0x1d5d50, 0x1d54b0) are stubbed and logged. Random fire
entities, pieces, decorations, players, the layers, the statics, the screen and the scene's globals are compared
with the core: every byte of the entities and layers, the statics' fields, the globals and every call.

    python3 diff_aiz_fire_burn.py /path/to/SonicOrigins.exe [iterations]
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
NAMES = ['static_load', 'state_wait', 'state_fire_enter', 'state_fire_wait', 'state_fire_up', 'state_fire_out',
         'state_bg', 'state_mini']
ENTRIES = [0x2b0010, 0x2b0fa0, 0x2b06e0, 0x2b0a50, 0x2b0840, 0x2b0760, 0x2b0510, 0x2b0b10]
STATES = [0x2b0fa0, 0x2b06e0, 0x2b0a50, 0x2b0840, 0x2b0760, 0x2b0510, 0x2b0b10, 0]
STRIDE = 0x200
NDEC, NPLAY, NNEW = 6, 4, 16
ENT, DECS, PLAYS, NEW, API, STUBS, SETTINGS, SCREENS, SCENE, STATICS, LAYERS, DONE = (
    0x300000000, 0x301000000, 0x302000000, 0x303000000, 0x310000000, 0x320000000, 0x321000000, 0x330000000,
    0x340000000, 0x350000000, 0x358000000, 0x360000000)
STACK = 0x7ff00000
LAYER_SIZE, NLAYERS = 0x2100, 8
STATIC_SIZE = 0x1000
API_STUBS = {0x20: 'all', 0x60: 'reset', 0x70: 'create', 0x130: 'sin', 0x188: 'rand', 0x290: 'palette',
             0x318: 'anitiles', 0x388: 'anim', 0x3d8: 'layer', 0x4d0: 'play', 0x4d8: 'stopsfx'}
CALLS = {0x1e4250: 'park', 0x1df580: 'offscreen', 0x1e46c0: 'input', 0x1d5590: 'track', 0x1d4e30: 'fade',
         0x1d5d50: 'settrack', 0x1d54b0: 'now'}
# name: (class id, static pointer)
CLASSES = {'S3K_AIZFire': (30, 0x143db8a10), 'Zone': (31, 0x143db5ce0), 'S3K_AIZSetup': (32, 0x143db7990),
           'Decoration': (33, 0x143db4cd8), 'Player': (34, 0x143db5958), 'FireBreath': (35, 0x143db7888),
           'Debris': (36, 0x143db5470), 'Explosion': (37, 0x143db55d0), 'FXAniTiles': (38, 0x143db47a8)}
GLOB = [('stored', 0x18), ('special', 0x4c3410), ('aiz_flag', 0x4c3418), ('field_c3348', 0xc3348)]
ENTF = [('active', 'B', 0x54), ('state', 'T', 0x60), ('vel_y', 'i', 0x1c), ('angle', 'i', 0x28), ('timer', 'i', 0x90),
        ('height', 'i', 0x94), ('counter', 'i', 0x98)]
DECF = [('visible', 'B', 0x5d), ('frame', 'i', 0x68), ('anim', 'H', 0x6c)]
PLAYF = [('state', 'S', 0xf0), ('anim', 'H', 0x144), ('frame_count', 'H', 0x14e), ('ani_frames', 'H', 0x190),
         ('sidekick', 'i', 0x20c), ('input_up', 'i', 0x2a8)]
BREATHF = [('visible', 'B', 0x5d), ('state', 'T', 0x60), ('field_a4', 'i', 0xa4), ('field_ac', 'B', 0xac),
           ('field_d4', 'i', 0xd4)]
PIECEF = [('x', 'i', 0x8), ('vel_x', 'i', 0x18), ('range_x', 'i', 0x20), ('range_y', 'i', 0x24), ('field_44', 'i', 0x44),
          ('draw_group', 'B', 0x57), ('state', 'T', 0x60), ('delay', 'i', 0x10c)]
SPARKF = [('x_px', 'h', 0xa), ('y_px', 'h', 0xe), ('draw_group', 'B', 0x57), ('field_84', 'B', 0x84)]
ZONEF = [('timer', 'i', 0x14c), ('camera_r', 'i', 0x160), ('camera_t', 'i', 0x170), ('camera_b', 'i', 0x180),
         ('player_r', 'i', 0x1a0), ('player_t', 'i', 0x1b0), ('right_on', 'i', 0x1f0), ('layer_242', 'H', 0x242)]
SETUPF = [('c9c', 'i', 0xc9c), ('ca8', 'i', 0xca8), ('cac', 'i', 0xcac), ('cb0', 'i', 0xcb0), ('cb4', 'i', 0xcb4)]
CT = {'i': 'std::int32_t', 'H': 'std::uint16_t', 'B': 'std::uint8_t', 'h': 'std::int16_t', 'S': 'std::uint64_t'}


def _io(fields):
    load, store = [], []
    for name, f, off in fields:
        if f == 'S':
            load.append(f'{{ std::uint64_t a; std::memcpy(&a, b + {off}, 8); s.{name} = a ? a - 0x{BASE:x}ull : 0; }}')
            store.append(f'{{ std::uint64_t a = s.{name} ? s.{name} + 0x{BASE:x}ull : 0; std::memcpy(b + {off}, &a, 8); }}')
        elif f == 'T':
            load.append(f'{{ std::uint64_t a; std::memcpy(&a, b + {off}, 8); s.{name}.callback = a ? a - 0x{BASE:x}ull : 0;'
                        f' std::memcpy(&s.{name}.timer, b + {off + 8}, 4); s.{name}.priority = b[{off + 15}]; }}')
            store.append(f'{{ std::uint64_t a = s.{name}.callback ? s.{name}.callback + 0x{BASE:x}ull : 0;'
                         f' std::memcpy(b + {off}, &a, 8); std::memcpy(b + {off + 8}, &s.{name}.timer, 4);'
                         f' b[{off + 15}] = s.{name}.priority; }}')
        else:
            load.append(f'std::memcpy(&s.{name}, b + {off}, sizeof({CT[f]}));')
            store.append(f'std::memcpy(b + {off}, &s.{name}, sizeof({CT[f]}));')
    return ' '.join(load), ' '.join(store)


def _wrapper():
    parts = []
    for st, fl in (('BurnEntity', ENTF), ('BurnDecoration', DECF), ('BurnPlayer', PLAYF), ('BurnBreath', BREATHF),
                   ('BurnPiece', PIECEF), ('BurnSpark', SPARKF), ('BurnZone', ZONEF), ('BurnSetup', SETUPF)):
        lo, so = _io(fl)
        parts.append(f'static void ld({st}& s, const unsigned char* b) {{ {lo} }}\n'
                     f'static void sto(const {st}& s, unsigned char* b) {{ {so} }}')
    ids = {k: v[0] for k, v in CLASSES.items()}
    return r'''
#include <cstring>
#include <deque>
#include <functional>
#include <vector>
#include "aiz_fire_burn.hpp"
using namespace s3k_aiz_burn;
struct Log { int n; long long e[256][4]; };
static Log* lg;
static void add(long long a, long long b, long long c, long long d) {
    if (lg->n < 256) { long long* x = lg->e[lg->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; }
    ++lg->n;
}
%(parts)s
enum { STRIDE = %(stride)d, LSIZE = %(lsize)d };
struct Eng {
    unsigned char *decs, *plays, *news, *layers; int ndec, nplay, next; const int *rands; int nrand; const int* sines;
    std::deque<BurnBreath> br; std::deque<BurnPiece> pc; std::deque<BurnSpark> sp;
    std::vector<std::function<void()>> flushes;
    std::vector<std::pair<const void*, unsigned char*>> where;
    unsigned char* raw(const void* s) { for (auto& w : where) if (w.first == s) return w.second; return nullptr; }
    template <class F> void for_each_decoration(F f) {
        add(10, %(Decoration)d, 0x20, 0);
        for (int k = 0; k < ndec; ++k) { BurnDecoration d; ld(d, decs + k * STRIDE); where.push_back({&d, decs + k * STRIDE}); f(d); sto(d, decs + k * STRIDE); where.pop_back(); }
    }
    template <class F> void for_each_player(F f) {
        add(10, %(Player)d, 0x20, 0);
        for (int k = 0; k < nplay; ++k) {
            BurnPlayer p; ld(p, plays + k * STRIDE); where.push_back({&p, plays + k * STRIDE});
            f(p); sto(p, plays + k * STRIDE); where.pop_back();
        }
    }
    int who(const void* s) { unsigned char* b = raw(s); return int((b - news) / STRIDE); }
    void decoration_animation(BurnDecoration& d, std::uint16_t f, std::uint16_t a, bool force, std::int32_t fr) {
        add(20, f, a * 2 + force, fr); add(21, 1, int((raw(&d) - decs) / STRIDE), 0x60);
    }
    void player_animation(BurnPlayer& p, std::uint16_t f, std::uint16_t a, bool force, std::int32_t fr) {
        add(20, f, a * 2 + force, fr); add(21, 2, int((raw(&p) - plays) / STRIDE), 0x138);
    }
    void piece_animation(BurnPiece& p, std::uint16_t f, std::uint16_t a, bool force, std::int32_t fr) {
        add(20, f, a * 2 + force, fr); add(21, 3, who(&p), 0x70);
    }
    void setup_animation(std::uint16_t f, std::uint16_t a, bool force, std::int32_t fr) { add(20, f, a * 2 + force, fr); add(21, 4, 0, 8); }
    unsigned char* layer(int id) { add(40, id, 0, 0); return layers + id * LSIZE; }
    std::uint16_t layer_ysize(int id) { std::uint16_t v; std::memcpy(&v, layer(id) + 0xa, 2); return v; }
    std::uint16_t layer_xsize(int id) { std::uint16_t v; std::memcpy(&v, layer(id) + 0x8, 2); return v; }
    void layer_scroll_px_add(int id, std::int16_t d) { unsigned char* l = layer(id); std::int16_t v; std::memcpy(&v, l + 0x1e, 2); v = (std::int16_t)(v + d); std::memcpy(l + 0x1e, &v, 2); }
    void layer_draw_group(int id, int g) { layer(id)[1] = (unsigned char)g; }
    void layer_scroll_add(int id, std::int32_t d) { unsigned char* l = layer(id); std::uint32_t v; std::memcpy(&v, l + 0x1c, 4); v += (std::uint32_t)d; std::memcpy(l + 0x1c, &v, 4); }
    void layer_line_scroll(int id, int line, std::int32_t v) { std::memcpy(layer(id) + 0x2034 + 0x14 * line + 0xc, &v, 4); }
    void copy_palette(int a, int b, int c, int d, int e) { add(41, a * 256 + b, c * 256 + d, e); }
    void draw_ani_tiles(int t) { add(42, t, 0, 0); }
    void park(BurnPlayer& p, bool save) { sto(p, raw(&p)); add(23, int((raw(&p) - plays) / STRIDE), save, 0); }
    void sidekick_offscreen(BurnPlayer& p) { sto(p, raw(&p)); add(24, int((raw(&p) - plays) / STRIDE), 0, 0); }
    void restore_input(BurnPlayer& p) { sto(p, raw(&p)); add(25, int((raw(&p) - plays) / STRIDE), 0, 0); }
    void music_play_track(int t, bool stop) { add(26, t, stop, 0); }
    void music_fade_out(float s) { std::uint32_t u; std::memcpy(&u, &s, 4); add(27, u, 0, 0); }
    void music_set_track(int t, const char* p, std::uint32_t loop) { add(28, t, !std::strcmp(p, "3K/AngelIsland1.ogg"), loop); }
    void music_play_now() { add(29, 0, 0, 0); }
    template <class T> T& made(std::deque<T>& d) {
        unsigned char* b = news + (next++) * STRIDE;
        d.emplace_back(); T& s = d.back(); ld(s, b); where.push_back({&s, b}); flushes.push_back([&s, b] { sto(s, b); });
        return s;
    }
    BurnBreath& create_breath(std::int32_t x, std::int32_t y) { add(13, %(FireBreath)d, x, y); add(14, 0, 0, 0); return made(br); }
    BurnPiece& create_piece(std::int32_t x, std::int32_t y) { add(13, %(Debris)d, x, y); add(14, 3, 0, 0); return made(pc); }
    BurnSpark& create_spark(std::int32_t x, std::int32_t y) { add(13, %(Explosion)d, x, y); add(14, 2, 0, 0); return made(sp); }
    int rk = 0;
    std::int32_t rand(std::int32_t lo, std::int32_t hi) { add(30, lo, hi, 0); return rands[rk++ %% nrand]; }
    std::int32_t sin(std::uint8_t a) { add(31, a, 0, 0); return sines[a]; }
    void stop_sfx(std::uint16_t s) { add(32, s, 0, 0); }
    void play_sfx(std::uint16_t s, int loop, int prio) { add(33, s, loop, prio); }
    void destroy_piece(BurnPiece&) { add(34, 0, 0, 0); }
};
// m: 0 scene_4, 1 list_pos, 2 player_1218, 3 setup present, 4..7 screen, 8 dec frames, 9 breath frames, 10 fx frames, 11 sfx
extern "C" void run(int which, unsigned char* ent, unsigned char* st, unsigned char* zone, unsigned char* setup,
                    int* glob, int* m, unsigned char* decs, int ndec, unsigned char* plays, int nplay,
                    unsigned char* news, unsigned char* layers, const int* rands, int nrand, const int* sines, Log* log) {
    lg = log;
    Eng eng; eng.decs = decs; eng.plays = plays; eng.news = news; eng.layers = layers; eng.ndec = ndec; eng.nplay = nplay;
    eng.next = 0; eng.rands = rands; eng.nrand = nrand; eng.sines = sines;
    BurnStatic s;
    std::memcpy(&s.ani_frames, st + 4, 2); std::memcpy(&s.timer, st + 8, 4);
    for (int k = 0; k < 9; ++k) {
        s.delays[k] = st[0xc + k]; std::memcpy(&s.offsets[k][0], st + 0x18 + 8 * k, 4); std::memcpy(&s.offsets[k][1], st + 0x1c + 8 * k, 4);
        std::memcpy(&s.speeds[k], st + 0x60 + 4 * k, 4); s.frames[k] = st[0x84 + k];
    }
    BurnZone z; ld(z, zone);
    BurnSetup su; ld(su, setup);
    BurnGlobals g; g.stored = glob[0]; g.special = glob[1]; g.aiz_flag = glob[2]; g.field_c3348 = glob[3];
    BurnScreen scr; scr.x = m[4]; scr.y = m[5]; scr.w = m[6]; scr.h = m[7];
    std::uint16_t list_pos = (std::uint16_t)m[1];
    BurnContext c; c.st = &s; c.zone = &z; c.setup = m[3] ? &su : nullptr; c.globals = &g; c.screen = &scr;
    c.list_pos = &list_pos; c.player_1218 = &m[2]; c.scene_4 = (std::uint8_t)m[0]; c.decoration_frames = (std::uint16_t)m[8];
    c.breath_frames = (std::uint16_t)m[9]; c.fx_ani_frames = (std::uint16_t)m[10]; c.spark_sfx = (std::uint16_t)m[11];
    if (which == 0) {
        static_load(s);
        std::memset(st, 0, 0x90);
        std::memcpy(st + 4, &s.ani_frames, 2); std::memcpy(st + 8, &s.timer, 4);
        for (int k = 0; k < 9; ++k) {
            st[0xc + k] = s.delays[k]; std::memcpy(st + 0x18 + 8 * k, &s.offsets[k][0], 4); std::memcpy(st + 0x1c + 8 * k, &s.offsets[k][1], 4);
            std::memcpy(st + 0x60 + 4 * k, &s.speeds[k], 4); st[0x84 + k] = s.frames[k];
        }
    } else if (which == 7) {
        BurnPiece p; ld(p, ent);
        state_mini(p, scr, eng);
        sto(p, ent);
    } else {
        BurnEntity e; ld(e, ent);
        switch (which) {
        case 1: state_wait(e, c, eng); break;
        case 2: state_fire_enter(e, c, eng); break;
        case 3: state_fire_wait(e, c, eng); break;
        case 4: state_fire_up(e, c, eng); break;
        case 5: state_fire_out(e, c, eng); break;
        default: break;   // State_BG: nothing
        }
        sto(e, ent);
    }
    for (auto& f : eng.flushes) f();
    sto(z, zone); sto(su, setup);
    glob[0] = g.stored; glob[1] = g.special; glob[2] = g.aiz_flag; glob[3] = g.field_c3348;
    m[1] = list_pos;
}
''' % dict(parts='\n'.join(parts), stride=STRIDE, lsize=LAYER_SIZE, **ids)


class Log(ctypes.Structure):
    _fields_ = [('n', ctypes.c_int), ('e', (ctypes.c_longlong * 4) * 256)]


def build_lib(tmp, src_dir=ROOT, extra=()):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(_wrapper())
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-Wno-unused-function', '-shared',
                    '-fPIC', *extra, f'-I{src_dir}', str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    bp, ip = ctypes.POINTER(ctypes.c_ubyte), ctypes.POINTER(ctypes.c_int)
    dll.run.argtypes = [ctypes.c_int, bp, bp, bp, bp, ip, ip, bp, ctypes.c_int, bp, ctypes.c_int, bp, bp, ip,
                        ctypes.c_int, ip, ctypes.POINTER(Log)]
    dll.run.restype = None
    return dll


def s32(x):
    x &= 0xffffffff
    return x - (1 << 32) if x >> 31 else x


class Emu:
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
        for va in (0x140ab1000, 0x140c44000, 0x140a4c000):
            for s in sections:
                if s[1] <= va - BASE < s[1] + s[0]:
                    mu.mem_map(va, 0x1000, UC_PROT_ALL)
                    off = s[3] + va - BASE - s[1]
                    mu.mem_write(va, data[off:off + 0x1000])
        for va in (0x142e70000, 0x142e8c000, 0x143db4000, 0x143db5000, 0x143db7000, 0x143db8000, 0x144000000):
            mu.mem_map(va, 0x1000, UC_PROT_ALL)
        for va, size in ((ENT, 0x1000), (DECS, NDEC * STRIDE), (PLAYS, 0x1000 * 2), (NEW, NNEW * STRIDE),
                         (API, 0x1000), (STUBS, 0x1000), (SETTINGS, 0x1000), (SCREENS, 0x97000), (SCENE, 0x4c4000),
                         (STATICS, STATIC_SIZE * len(CLASSES)), (LAYERS, LAYER_SIZE * NLAYERS), (DONE, 0x1000),
                         (STACK - 0x10000, 0x20000)):
            mu.mem_map(va, (size + 0xfff) & ~0xfff, UC_PROT_ALL)
        for va, ptr in ((0x142e70150, API), (0x142e70188, SETTINGS), (0x142e70190, SCREENS), (0x144000210, SCENE)):
            mu.mem_write(va, struct.pack('<Q', ptr))
        for off in API_STUBS:
            mu.mem_write(API + off, struct.pack('<Q', STUBS + off))
        mu.mem_write(STUBS, b'\xc3' * 0x1000)
        mu.mem_write(DONE, b'\xc3')
        mu.hook_add(UC_HOOK_CODE, self.on_api, begin=STUBS, end=STUBS + 0xfff)
        for rva in CALLS:
            mu.hook_add(UC_HOOK_CODE, self.on_call, begin=BASE + rva, end=BASE + rva)
        mu.hook_add(UC_HOOK_CODE, self.on_memset, begin=0x140a4c040, end=0x140a4c040)

    def static(self, name):
        return STATICS + STATIC_SIZE * list(CLASSES).index(name)

    def cstr(self, va):
        out = b''
        while True:
            c = bytes(self.mu.mem_read(va + len(out), 1))
            if c == b'\0':
                return out.decode()
            out += c

    def ret(self):
        mu = self.mu
        rsp = mu.reg_read(UC_X86_REG_RSP)
        mu.reg_write(UC_X86_REG_RIP, struct.unpack('<Q', bytes(mu.mem_read(rsp, 8)))[0])
        mu.reg_write(UC_X86_REG_RSP, rsp + 8)

    def on_memset(self, mu, address, size, user):
        rcx, rdx, r8 = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX), mu.reg_read(UC_X86_REG_R8)
        mu.mem_write(rcx, bytes([rdx & 0xff]) * r8)
        self.ret()

    def player(self, addr):
        return (addr - PLAYS) // STRIDE

    def on_call(self, mu, address, size, user):
        kind = CALLS[address - BASE]
        rcx, rdx, r8 = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX), mu.reg_read(UC_X86_REG_R8)
        if kind == 'park':
            self.log.append((23, self.player(rcx), rdx & 0xff, 0))
        elif kind == 'offscreen':
            self.log.append((24, self.player(rcx), 0, 0))
        elif kind == 'input':
            self.log.append((25, self.player(rcx), 0, 0))
        elif kind == 'track':
            self.log.append((26, s32(rcx), rdx & 0xff, 0))
        elif kind == 'fade':
            self.log.append((27, mu.reg_read(UC_X86_REG_XMM0) & 0xffffffff, 0, 0))
        elif kind == 'settrack':
            self.log.append((28, s32(rcx), int(self.cstr(rdx) == '3K/AngelIsland1.ogg'), r8 & 0xffffffff))
        elif kind == 'now':
            self.log.append((29, 0, 0, 0))
        self.ret()

    def on_api(self, mu, address, size, user):
        kind = API_STUBS.get(address - STUBS)
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        r8, r9 = mu.reg_read(UC_X86_REG_R8), mu.reg_read(UC_X86_REG_R9)
        rsp = mu.reg_read(UC_X86_REG_RSP)
        ids = {k: v[0] for k, v in CLASSES.items()}
        ret = 0
        if kind == 'all':
            cls = rcx & 0xffff
            items = ([DECS + STRIDE * k for k in range(self.ndec)] if cls == ids['Decoration'] else
                     [PLAYS + STRIDE * k for k in range(self.nplay)] if cls == ids['Player'] else [])
            cur = struct.unpack('<Q', bytes(mu.mem_read(rdx, 8)))[0]
            if cur == 0:
                self.log.append((10, cls, 0x20, 0))
                nxt = 0
            else:
                nxt = items.index(cur) + 1
            if nxt < len(items):
                mu.mem_write(rdx, struct.pack('<Q', items[nxt]))
                ret = 1
        elif kind == 'reset':
            assert rcx == ENT and rdx & 0xffff == 0 and r8 == 0
            self.log.append((34, 0, 0, 0))
        elif kind == 'create':
            self.log.append((13, rcx & 0xffff, s32(r8), s32(r9)))
            self.log.append((14, rdx, 0, 0))
            ret = NEW + STRIDE * self.next
            self.next += 1
        elif kind == 'sin':
            self.log.append((31, rcx & 0xff, 0, 0))
            ret = self.sines[rcx & 0xff] & 0xffffffff
        elif kind == 'rand':
            assert r8 == self.static('Zone') + 0x890
            self.log.append((30, s32(rcx), s32(rdx), 0))
            ret = self.rands[self.rk % len(self.rands)] & 0xffffffff
            self.rk += 1
        elif kind == 'palette':
            count = bytes(mu.mem_read(rsp + 0x28, 1))[0]
            self.log.append((41, (rcx & 0xff) * 256 + (rdx & 0xff), (r8 & 0xff) * 256 + (r9 & 0xff), count))
        elif kind == 'anitiles':
            assert rcx == self.static('S3K_AIZSetup') + 8
            self.log.append((42, rdx & 0xffff, 0, 0))
        elif kind == 'anim':
            frame = struct.unpack('<i', bytes(mu.mem_read(rsp + 0x28, 4)))[0]
            self.log.append((20, rcx & 0xffff, (rdx & 0xffff) * 2 + (r9 & 0xff), frame))
            if DECS <= r8 < DECS + NDEC * STRIDE:
                self.log.append((21, 1, (r8 - DECS) // STRIDE, (r8 - DECS) % STRIDE))
            elif PLAYS <= r8 < PLAYS + NPLAY * STRIDE:
                self.log.append((21, 2, (r8 - PLAYS) // STRIDE, (r8 - PLAYS) % STRIDE))
            elif NEW <= r8 < NEW + NNEW * STRIDE:
                self.log.append((21, 3, (r8 - NEW) // STRIDE, (r8 - NEW) % STRIDE))
            else:
                self.log.append((21, 4, 0, r8 - self.static('S3K_AIZSetup')))
        elif kind == 'layer':
            self.log.append((40, rcx & 0xffff, 0, 0))
            ret = LAYERS + LAYER_SIZE * ((rcx & 0xffff) % NLAYERS)
        elif kind == 'play':
            self.log.append((33, rcx & 0xffff, rdx & 0xffffffff, r8 & 0xff))
        elif kind == 'stopsfx':
            self.log.append((32, rcx & 0xffff, 0, 0))
        mu.reg_write(UC_X86_REG_RAX, ret & 0xffffffffffffffff)

    def run(self, which, inp):
        mu = self.mu
        self.log, self.next, self.rk = [], 0, 0
        self.ndec, self.nplay, self.rands, self.sines = inp['ndec'], inp['nplay'], inp['rands'], inp['sines']
        ids = {k: v[0] for k, v in CLASSES.items()}
        mu.mem_write(ENT, bytes(inp['ent']))
        mu.mem_write(DECS, bytes(inp['decs']))
        mu.mem_write(PLAYS, bytes(inp['plays']))
        mu.mem_write(NEW, bytes(inp['news']))
        mu.mem_write(LAYERS, bytes(inp['layers']))
        for name, (cid, ptr) in CLASSES.items():
            mu.mem_write(self.static(name), bytes(STATIC_SIZE))
            mu.mem_write(self.static(name), struct.pack('<H', cid))
            mu.mem_write(ptr, struct.pack('<Q', 0 if (name == 'S3K_AIZSetup' and not inp['m'][3]) else self.static(name)))
        mu.mem_write(self.static('S3K_AIZFire'), bytes(inp['st']))
        mu.mem_write(self.static('S3K_AIZFire'), struct.pack('<H', ids['S3K_AIZFire']))
        mu.mem_write(self.static('Zone'), bytes(inp['zone']))
        mu.mem_write(self.static('Zone'), struct.pack('<H', ids['Zone']))
        mu.mem_write(self.static('S3K_AIZSetup') + 0xc00, bytes(inp['setup'][0xc00:0xd00]))
        mu.mem_write(self.static('Decoration') + 4, struct.pack('<H', inp['m'][8] & 0xffff))
        mu.mem_write(self.static('FireBreath') + 4, struct.pack('<H', inp['m'][9] & 0xffff))
        mu.mem_write(self.static('FXAniTiles') + 4, struct.pack('<H', inp['m'][10] & 0xffff))
        mu.mem_write(self.static('Explosion') + 0xe, struct.pack('<H', inp['m'][11] & 0xffff))
        mu.mem_write(self.static('Player') + 0x1218, struct.pack('<i', inp['m'][2]))
        for (name, off), v in zip(GLOB, inp['glob']):
            mu.mem_write(SCENE + off, struct.pack('<i', v))
        mu.mem_write(SCENE + 4, bytes([inp['m'][0] & 0xff]))
        mu.mem_write(SETTINGS + 0x24, struct.pack('<H', inp['m'][1] & 0xffff))
        mu.mem_write(SCREENS + 0x96000, struct.pack('<4i', *inp['m'][4:8]))
        rsp = STACK - 0x100
        mu.mem_write(rsp, struct.pack('<Q', DONE))
        mu.reg_write(UC_X86_REG_RSP, rsp)
        mu.reg_write(UC_X86_REG_RCX, ENT)
        mu.reg_write(UC_X86_REG_RDX, self.static('S3K_AIZFire'))
        mu.emu_start(BASE + ENTRIES[which], DONE, count=400000)
        st = bytearray(mu.mem_read(self.static('S3K_AIZFire'), 0x90))
        st[0:2] = inp['st'][0:2]
        zone = bytearray(mu.mem_read(self.static('Zone'), 0x300))
        zone[0:2] = inp['zone'][0:2]
        setup = bytearray(inp['setup'])
        if inp['m'][3]:
            setup[0xc00:0xd00] = mu.mem_read(self.static('S3K_AIZSetup') + 0xc00, 0x100)
        return dict(ent=bytes(mu.mem_read(ENT, STRIDE)), st=bytes(st), zone=bytes(zone), setup=bytes(setup),
                    glob=[struct.unpack('<i', bytes(mu.mem_read(SCENE + off, 4)))[0] for _, off in GLOB],
                    list_pos=struct.unpack('<H', bytes(mu.mem_read(SETTINGS + 0x24, 2)))[0],
                    p1218=struct.unpack('<i', bytes(mu.mem_read(self.static('Player') + 0x1218, 4)))[0],
                    decs=bytes(mu.mem_read(DECS, NDEC * STRIDE)), plays=bytes(mu.mem_read(PLAYS, NPLAY * STRIDE)),
                    news=bytes(mu.mem_read(NEW, NNEW * STRIDE)), layers=bytes(mu.mem_read(LAYERS, LAYER_SIZE * NLAYERS)),
                    log=self.log)


def scenario(r, which):
    ent = bytearray(r.getrandbits(8) for _ in range(STRIDE))
    timer = r.choice([0, 0, 1, 2, 0x1d, 0x1e, 0x8b, 0x8c, 0x13f, 0x140, 0x200, r.randint(-5, 0x150),
                      r.randint(-2**31, 2**31 - 1)])
    struct.pack_into('<i', ent, 0x90, timer)
    struct.pack_into('<Q', ent, 0x60, BASE + STATES[which - 1] if 0 < which < 8 else 0)
    ent[0x6f] = r.choice([0, 0, 0, 1, 0xff])
    struct.pack_into('<i', ent, 0x1c, r.choice([0x40000, 0x10000, 0x10001, 0x12000, 0x7e000, 0x80000, 0x80001,
                                                r.randint(-2**31, 2**31 - 1)]))
    struct.pack_into('<i', ent, 0x94, r.choice([0x780000, 0x77ffff, 0x3ffffff, 0x4000000, 0x5ffffff, 0x6000000,
                                                r.randint(0, 0x7000000), r.randint(-2**31, 2**31 - 1)]))
    struct.pack_into('<i', ent, 0x98, r.choice([5, 4, 6, r.randint(-3, 10)]))
    struct.pack_into('<i', ent, 0x28, r.randint(-2**31, 2**31 - 1) if r.random() < 0.3 else r.randint(0, 0x400))
    vel = struct.unpack_from('<i', ent, 0x1c)[0]
    if which in (2, 4, 5) and r.random() < 0.5:   # the wall's height around its next limit
        nv = (vel - 0x2000 if vel > 0x10000 else vel) if which == 2 else \
             (vel + 0x2000 if vel < 0x80000 else vel) if which == 4 else vel
        limit = {2: 0x780000, 4: 0x4000000, 5: 0x6000000}[which]
        struct.pack_into('<i', ent, 0x94, s32(limit - nv + r.choice([0, 0, -1, 1])))
    if which == 3:
        struct.pack_into('<i', ent, 0x90, r.choice([0x3a, 0x3b, 0x3c, 0, timer]))
    if which == 1 and r.random() < 0.3:
        struct.pack_into('<i', ent, 0x90, r.choice([0, 1, 2]))
    if which == 7:   # a piece
        struct.pack_into('<i', ent, 0x10c, r.choice([0, 1, -1, 5, r.randint(-2**31, 2**31 - 1)]))
    st = bytearray(r.getrandbits(8) for _ in range(0x90))
    zone = bytearray(r.getrandbits(8) for _ in range(0x300))
    struct.pack_into('<i', zone, 0x14c, r.choice([0, 3, 4, 5, -3, -4, r.randint(-2**31, 2**31 - 1)]))
    struct.pack_into('<H', zone, 0x242, r.choice([1, 5, 6, 7]))
    setup = bytearray(r.getrandbits(8) for _ in range(0xd00))
    ndec = r.randint(0, NDEC)
    decs = bytearray(r.getrandbits(8) for _ in range(NDEC * STRIDE))
    for k in range(NDEC):
        struct.pack_into('<H', decs, k * STRIDE + 0x6c, r.choice([0, 1, 2, 3, 6, 6, 0xffff]))
    nplay = r.randint(0, NPLAY)
    plays = bytearray(r.getrandbits(8) for _ in range(NPLAY * STRIDE * 2))
    for k in range(NPLAY):
        struct.pack_into('<H', plays, k * STRIDE + 0x144, r.choice([3, 3, 0, 5]))
        struct.pack_into('<i', plays, k * STRIDE + 0x20c, r.choice([0, 1, 1, 2]))
        struct.pack_into('<Q', plays, k * STRIDE + 0xf0, BASE + r.choice([0x1e89e0, 0x1ea160, 0x1eba50]))
    plays = plays[:NPLAY * STRIDE]
    news = bytearray(r.getrandbits(8) for _ in range(NNEW * STRIDE))
    for k in range(NNEW):   # a made entity's state slot priority: mostly none
        if r.random() < 0.8:
            news[k * STRIDE + 0x6f] = 0
    layers = bytes(r.getrandbits(8) for _ in range(LAYER_SIZE * NLAYERS))
    m = [r.choice([4, 4, 0, 3]), r.randint(0, 0xffff), r.randint(-2**31, 2**31 - 1), 1 if which in (1, 4) else r.choice([1, 1, 0]),
         r.randint(-0x8000, 0x8000), r.randint(-0x8000, 0x8000), r.choice([424, 320, r.randint(-0x8000, 0x8000)]),
         r.choice([240, 224, r.randint(-0x8000, 0x8000)]), r.randint(0, 0xffff), r.randint(0, 0xffff),
         r.randint(0, 0xffff), r.randint(0, 0xffff)]
    if which == 7:   # around the screen's right edge
        edge = s32((m[6] + 0x20 + m[4]) << 16)
        struct.pack_into('<i', ent, 0x8, s32(edge - r.choice([0, 1, -1, 0x10000, r.randint(-0x400000, 0x400000)])))
        struct.pack_into('<i', ent, 0x18, r.choice([0, 1, 0x10000, 0x20000]))
    glob = [r.randint(-2**31, 2**31 - 1) for _ in GLOB]
    rands = [r.randint(-0x8000, 0x8000) for _ in range(4)]
    sines = [r.randint(-0x200, 0x200) for _ in range(256)]
    return dict(ent=ent, st=st, zone=zone, setup=setup, ndec=ndec, decs=decs, nplay=nplay, plays=plays, news=news,
                layers=layers, m=m, glob=glob, rands=rands, sines=sines)


def compare(dll, emu, which, inp):
    o = emu.run(which, inp)
    B = lambda b: (ctypes.c_ubyte * len(b)).from_buffer_copy(bytes(b))
    ent, st, zone, setup = B(inp['ent']), B(inp['st']), B(inp['zone']), B(inp['setup'])
    decs, plays, news, layers = B(inp['decs']), B(inp['plays']), B(inp['news']), B(inp['layers'])
    glob = (ctypes.c_int * len(GLOB))(*inp['glob'])
    m = (ctypes.c_int * 12)(*inp['m'])
    rands = (ctypes.c_int * len(inp['rands']))(*inp['rands'])
    sines = (ctypes.c_int * 256)(*inp['sines'])
    log = Log()
    dll.run(which, ent, st, zone, setup, glob, m, decs, inp['ndec'], plays, inp['nplay'], news, layers, rands,
            len(inp['rands']), sines, ctypes.byref(log))
    diffs = []

    def cmp(name, a, b):
        if a != b:
            at = next((i for i in range(min(len(a), len(b))) if a[i] != b[i]), 0)
            diffs.append(f'{name} +{at:#x}: {a[at:at + 8].hex()} vs {b[at:at + 8].hex()}')

    cmp('ent', o['ent'], bytes(ent)[:STRIDE])
    cmp('static', o['st'][2:], bytes(st)[2:0x90])
    cmp('zone', o['zone'][2:], bytes(zone)[2:0x300])
    cmp('setup', o['setup'][0xc00:], bytes(setup)[0xc00:])
    cmp('decs', o['decs'], bytes(decs))
    cmp('plays', o['plays'], bytes(plays))
    cmp('news', o['news'], bytes(news))
    cmp('layers', o['layers'], bytes(layers))
    if o['glob'] != list(glob):
        diffs.append(f'glob {o["glob"]} vs {list(glob)}')
    if o['list_pos'] != (m[1] & 0xffff):
        diffs.append(f'list_pos {o["list_pos"]} vs {m[1]}')
    if o['p1218'] != m[2]:
        diffs.append(f'p1218 {o["p1218"]} vs {m[2]}')
    mine = [tuple(log.e[k]) for k in range(min(log.n, 256))]
    a = [tuple(x) for x in o['log']]
    if a[:256] != mine or len(a) != log.n:
        at = next((i for i in range(min(len(a), len(mine))) if a[i] != mine[i]), min(len(a), len(mine)))
        diffs.append(f'log at {at}: {a[at:at + 3]} vs {mine[at:at + 3]} ({len(a)} vs {log.n})')
    return diffs


def main(exe, iterations=20000, src_dir=ROOT, quiet=False, seed=1, extra=()):
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp, src_dir, extra)
        emu = Emu(exe)
        r = random.Random(seed)
        bad = 0
        for which, name in enumerate(NAMES):
            bad_here = 0
            n = iterations if which else max(1, iterations // 100)
            for it in range(n):
                diffs = compare(dll, emu, which, scenario(r, which))
                if diffs:
                    bad_here += 1
                    if not quiet and bad_here <= 3:
                        print(name, it, diffs[:4])
            if not quiet:
                print(f'{name}: {n - bad_here}/{n} identical')
            bad += bad_here
        return bad


if __name__ == '__main__':
    sys.exit(1 if main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000) else 0)
