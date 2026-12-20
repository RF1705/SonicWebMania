#!/usr/bin/env python3
"""Differential test of player_update.hpp against the original Player_Update.

Runs 0x1ed450 of your local SonicOrigins.exe in the Unicorn emulator with the original state slot
setter and runner (0x1400ad920, 0x1400ad8f0). The subroutines outside the core (super form, shield
restore, music, physics, the hammer checks, the move, the alternative object movement and every state
callback) are patched to return at once, and the engine API is stubbed; all of them are logged with
their arguments. Random players (states and slot priorities, timers on their edges, characters,
camera, hitboxes, collision layers and plane fields, controllers), other players for the entity
iteration, statics, zone layers, screen and stub results are compared field by field with the core,
with the order and arguments of all calls.

    python3 diff_player_update.py /path/to/SonicOrigins.exe [iterations]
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

ROOT = Path(__file__).resolve().parent
BASE = 0x140000000
CODE = (0x140001000, 0x140400000)
NO_HAMMER_LIST = (0x140b93000, 0x140b94000)   # the state list at 0x140b93d68
UPDATE = 0x1401ed450
SUBS = {0x1401e5670: 'physics', 0x1401df7d0: 'super', 0x1401e3040: 'shield', 0x1401d6e70: 'music',
        0x14009d5f0: 'hammer_allowed', 0x14009da10: 'hammer_queue', 0x1402d61d0: 'move', 0x1402c07f0: 'pom_alt'}
STATES = [0, 0x15fa20, 0x1eb2f0, 0x1e74e0, 0x1eaa20, 0x1eb880, 0x1e80b0, 0x1e8540, 0x1ea720, 0x1ea790, 0x1e31d0,
          0x1ec280, 0x1e63a0, 0x1ea160, 0x1e89e0, 0x1e2a80, 0x1c2280, 0x210790, 0x210ae0, 0x210c60, 0x210660,
          0x1e3a90, 0x1e43f0, 0x1e4590, 0x1e7bf0]
PLAYER, CAM, LEAD, E9, OTHERS = 0x300000000, 0x300002000, 0x300003000, 0x300004000, 0x300010000
API, STUBS, SCREEN, BUTTONS, PSTATIC, ZONE, MUSIC, SCENE = (0x310000000, 0x320000000, 0x330000000, 0x331000000,
                                                            0x334000000, 0x335000000, 0x336000000, 0x337000000)
HBX, LAYER, TOKEN = 0x338000000, 0x338001000, 0x338002000
STACK, DONE = 0x7ff00000, 0x360000000
API_STUBS = {0x18: 'next', 0x38: 'get', 0x60: 'reset', 0x388: 'anim', 0x3b0: 'hitbox', 0x3d8: 'layer',
             0x430: 'tilecol', 0x440: 'pom', 0x4d8: 'stopsfx'}

# name, format, offset, C++ field ('S' slot callback index, 'C' camera present, 'X' hitbox handle)
PL = [('x', 'i', 0x8), ('y', 'i', 0xc), ('scale_x', 'i', 0x10), ('scale_y', 'i', 0x14), ('vx', 'i', 0x18),
      ('vy', 'i', 0x1c), ('ground_vel', 'i', 0x34), ('class_id', 'H', 0x3e), ('field_48', 'Q', 0x48),
      ('on_ground', 'i', 0x50), ('direction', 'B', 0x56), ('collision_layers', 'B', 0x58),
      ('collision_mode', 'B', 0x5a), ('field_5b', 'B', 0x5b), ('visible', 'B', 0x5d), ('tile_collisions', 'Q', 0x78),
      ('rings', 'i', 0xd0), ('field_e9', 'B', 0xe9), ('animation', 'H', 0x144), ('sprite_set', 'H', 0x190),
      ('field_196', 'H', 0x196), ('character_id', 'i', 0x1a8), ('field_1c0', 'i', 0x1c0),
      ('invincibility', 'i', 0x1c4), ('speed_shoes', 'i', 0x1c8), ('blink_timer', 'i', 0x1cc),
      ('camera_timer', 'i', 0x1d0), ('field_1e0', 'i', 0x1e0), ('field_1e4', 'i', 0x1e4), ('field_1ec', 'i', 0x1ec),
      ('field_1f0', 'i', 0x1f0), ('super_state', 'i', 0x1f4), ('sidekick', 'i', 0x20c), ('field_218', 'i', 0x218),
      ('field_21c', 'i', 0x21c), ('fly_accel', 'i', 0x244), ('field_250', 'i', 0x250), ('field_26c', 'i', 0x26c),
      ('field_270', 'i', 0x270), ('field_274', 'i', 0x274), ('field_278', 'i', 0x278), ('controller', 'B', 0x2a0),
      ('field_2fc', 'B', 0x2fc), ('respawn', 'i', 0x300), ('field_304', 'i', 0x304), ('field_308', 'i', 0x308),
      ('field_368', 'i', 0x368), ('field_3a4', 'i', 0x3a4), ('field_3ac', 'i', 0x3ac), ('field_3b9', 'B', 0x3b9),
      ('camera', 'C', 0x130), ('outer_box', 'X', 0x198), ('inner_box', 'X', 0x1a0)]
for name, off in (('state', 0xf0), ('slot_100', 0x100), ('slot_110', 0x110), ('gravity_state', 0x120),
                  ('input_parked', 0x280), ('input', 0x290)):
    PL += [(name + '.callback', 'S', off), (name + '.timer', 'i', off + 8), (name + '.priority', 'B', off + 0xf)]
N_PL = len(PL)
# context: game mode, floor mode, 4c3408, class, 1218, 12cc, 127a, 1290, 1294, z244, z246, z250, z254,
# screen x, y, w, cx, cy, frame flag, alt movement, music slot callback, timer, priority,
# camera slot callback, timer, priority, look offset, layer scroll x, y, +0x18, lead class
N_CX = 31
HANDLES = [0, HBX, HBX + 8, TOKEN]

def _cpp_field(name):
    return 'p.' + name


def _wrapper():
    load, store = [], []
    for i, (name, f, off) in enumerate(PL):
        lhs = _cpp_field(name)
        if f == 'S':
            load.append(f'{lhs} = STATE_LIST[v[{i}]];')
            store.append(f'v[{i}] = sti({lhs});')
        elif f == 'C':
            load.append(f'{lhs} = v[{i}] ? &cam : nullptr;')
            store.append(f'v[{i}] = {lhs} ? 1 : 0;')
        elif f == 'X':
            load.append(f'{lhs} = handle(v[{i}]);')
            store.append(f'v[{i}] = hidx({lhs});')
        else:
            ty = {'i': 'std::int32_t', 'H': 'std::uint16_t', 'B': 'std::uint8_t', 'Q': 'std::uint64_t'}[f]
            load.append(f'{lhs} = ({ty})v[{i}];')
            store.append(f'v[{i}] = (long long){lhs};')
    return r'''
#include "player_update.hpp"
using namespace s3k_player_update;
struct Log { int n; long long e[48][5]; };
static Log* lg;
static void add(long long a, long long b, long long c, long long d, long long e) {
    if (lg->n < 48) { long long* x = lg->e[lg->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; x[4]=e; }
    ++lg->n;
}
static const unsigned long long STATE_LIST[%(ns)d] = {%(states)s};
static int sti(std::uint64_t s) { for (int i = 0; i < %(ns)d; ++i) if (STATE_LIST[i] == s) return i; return -1; }
static Hitbox boxes[3];
static const Hitbox* handle(long long i) { return i == 0 ? nullptr : &boxes[i - 1]; }
static int hidx(const Hitbox* h) { return h ? (int)(h - boxes) + 1 : 0; }
static UpdateCamera cam;
static TileLayer layer;
struct Other { int inv, shoes; bool self; };
struct Eng {
    UpdatePlayer* self; const int* sx; int lead_class;
    Other others[6]; int n_others;
    int collide[8]; int n_collide = 0;
    int hammer_ok, super_char, pom_ground;
    void run_state(std::uint64_t cb, UpdatePlayer* owner) { add(1, sti(cb), owner ? 0 : 1, 0, 0); }
    std::uint16_t entity_class(int slot) { add(2, slot, 0, 0, 0); return (std::uint16_t)lead_class; }
    template <class F> void for_each_player(std::uint16_t cls, F f) {
        for (int i = 0; i <= n_others; ++i) {
            add(17, cls, 0, 0, 0);
            if (i == n_others) break;
            if (others[i].self) f(*self);
            else { UpdatePlayer o; o.invincibility = others[i].inv; o.speed_shoes = others[i].shoes; f(o); }
        }
    }
    void restore_shield(UpdatePlayer&) { add(3, 0, 0, 0, 0); }
    void music(int t, int m) { add(4, t, m, 0, 0); }
    void update_physics(UpdatePlayer&) { add(5, 0, 0, 0, 0); }
    void super_form(UpdatePlayer& p) { add(6, 0, 0, 0, 0); p.character_id = super_char; }
    bool hammer_allowed() { add(7, hammer_ok, 0, 0, 0); return hammer_ok != 0; }
    void hammer_queue() { add(8, 0, 0, 0, 0); }
    void set_animation(std::uint16_t set, int anim, UpdatePlayer&, bool force, int frame) { add(9, set, anim, force, frame); }
    TileLayer& tile_layer(std::uint16_t id) { add(10, id, 0, 0, 0); return layer; }
    const Hitbox* hitbox(UpdatePlayer&, int idx) { add(11, idx, 0, 0, 0); return &boxes[idx]; }
    bool tile_collision(UpdatePlayer&, std::uint16_t layers, std::int32_t xo, std::int32_t yo) {
        int r = n_collide < 8 ? collide[n_collide] : 0; ++n_collide;
        add(12, layers, xo, yo, r); return r != 0;
    }
    void move(UpdatePlayer& p, std::int32_t dx, std::int32_t dy) {
        add(13, dx, dy, hidx(p.outer_box), hidx(p.inner_box));
    }
    void process_movement(UpdatePlayer& p, const Hitbox* o, const Hitbox* in, bool alt) {
        add(14, hidx(o), hidx(in), alt, 0); p.on_ground = pom_ground;
    }
    void reset_entity(int slot) { add(2, slot, 0, 0, 0); add(15, slot, 0, 0, 0); }
    void stop_sfx(std::uint16_t id) { add(16, id, 0, 0, 0); }
};
extern "C" void run(long long* v, int* cx, const int* buttons, const short* hb, const int* ex, Log* log) {
    lg = log;
    UpdatePlayer p;
    cam = UpdateCamera();
    %(load)s
    for (int i = 0; i < 3; ++i) { boxes[i].left = hb[4*i]; boxes[i].top = hb[4*i+1]; boxes[i].right = hb[4*i+2]; boxes[i].bottom = hb[4*i+3]; }
    UpdateContext c;
    c.game_mode = cx[0]; c.floor_mode = (std::uint8_t)cx[1]; c.scene_4c3408 = cx[2]; c.player_class = (std::uint16_t)cx[3];
    c.offscreen_timer = cx[4]; c.field_12cc = cx[5]; c.super_sfx = (std::uint16_t)cx[6]; c.field_1290 = cx[7];
    c.field_1294 = cx[8]; c.zone_layer_244 = (std::uint16_t)cx[9]; c.zone_layer_246 = (std::uint16_t)cx[10];
    c.zone_layers_250 = (std::uint16_t)cx[11]; c.zone_layers_254 = (std::uint32_t)cx[12];
    c.screen_x = cx[13]; c.screen_y = cx[14]; c.screen_w = cx[15]; c.screen_cx = cx[16]; c.screen_cy = cx[17];
    c.frame_flag = (std::uint8_t)cx[18]; c.alt_movement = cx[19] != 0;
    StateSlot music; music.callback = STATE_LIST[cx[20]]; music.timer = cx[21]; music.priority = (std::uint8_t)cx[22];
    c.music_slot = &music;
    cam.state.callback = STATE_LIST[cx[23]]; cam.state.timer = cx[24]; cam.state.priority = (std::uint8_t)cx[25];
    cam.look_offset = cx[26];
    layer.scroll_x = cx[27]; layer.scroll_y = cx[28]; layer.field_18 = cx[29];
    c.buttons = reinterpret_cast<const std::int32_t (*)[36]>(buttons);
    Eng e;
    e.self = &p; e.lead_class = cx[30];
    e.n_others = ex[0];
    for (int i = 0; i < e.n_others; ++i) { e.others[i].inv = ex[1 + 3*i]; e.others[i].shoes = ex[2 + 3*i]; e.others[i].self = ex[3 + 3*i] != 0; }
    for (int i = 0; i < 8; ++i) e.collide[i] = ex[19 + i];
    e.hammer_ok = ex[27]; e.super_char = ex[28]; e.pom_ground = ex[29];
    update(p, c, e);
    %(store)s
    cx[4] = c.offscreen_timer; cx[5] = c.field_12cc; cx[7] = c.field_1290; cx[8] = c.field_1294; cx[18] = c.frame_flag;
    cx[20] = sti(music.callback); cx[21] = music.timer; cx[22] = music.priority;
    cx[23] = sti(cam.state.callback); cx[24] = cam.state.timer; cx[25] = cam.state.priority; cx[26] = cam.look_offset;
    cx[27] = layer.scroll_x; cx[28] = layer.scroll_y; cx[29] = layer.field_18;
}
''' % dict(ns=len(STATES), states=', '.join(hex(s) for s in STATES), load='\n    '.join(load),
           store='\n    '.join(store))


class Log(ctypes.Structure):
    _fields_ = [('n', ctypes.c_int), ('e', (ctypes.c_longlong * 5) * 48)]


def build_lib(tmp):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(_wrapper())
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-fwrapv', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC',
                    f'-I{ROOT}', str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    ip, lp = ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_longlong)
    dll.run.argtypes = [lp, ip, ip, ctypes.POINTER(ctypes.c_short), ip, ctypes.POINTER(Log)]
    return dll


def s32(x):
    x &= 0xffffffff
    return x - (1 << 32) if x & 0x80000000 else x


class UpdateEmu:
    def __init__(self, exe):
        data = Path(exe).read_bytes()
        mu = self.mu = Uc(UC_ARCH_X86, UC_MODE_64)
        pe = struct.unpack_from('<I', data, 0x3c)[0]
        count, opt = struct.unpack_from('<H', data, pe + 6)[0], struct.unpack_from('<H', data, pe + 20)[0]
        sections = [struct.unpack_from('<IIII', data, pe + 24 + opt + 40 * k + 8) for k in range(count)]
        for lo, hi in (CODE, NO_HAMMER_LIST):
            vsize, sva, rsize, raw = next(s for s in sections if s[1] <= lo - BASE < s[1] + s[0])
            mu.mem_map(lo, hi - lo, UC_PROT_ALL)
            mu.mem_write(lo, data[raw + lo - BASE - sva:raw + hi - BASE - sva])
        for va in list(SUBS) + [BASE + s for s in STATES if s]:
            mu.mem_write(va, b'\xc3')
        for va in (0x142e70000, 0x142e8c000, 0x143db5000, 0x143db8000, 0x144000000, 0x14285a000):
            mu.mem_map(va, 0x1000, UC_PROT_ALL)
        for va, size in ((PLAYER, 0x20000), (API, 0x1000), (STUBS, 0x1000), (SCREEN + 0x96000, 0x1000),
                         (BUTTONS, 0x1000), (PSTATIC, 0x2000), (ZONE, 0x1000), (MUSIC, 0x1000), (SCENE, 0x1000),
                         (SCENE + 0x4c3000, 0x1000), (HBX, 0x3000), (DONE, 0x1000), (STACK - 0x10000, 0x20000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        for va, ptr in ((0x142e70150, API), (0x142e70190, SCREEN), (0x142e70198, BUTTONS), (0x143db5958, PSTATIC),
                        (0x143db5ce0, ZONE), (0x143db5848, MUSIC), (0x144000210, SCENE)):
            mu.mem_write(va, struct.pack('<Q', ptr))
        for off in API_STUBS:
            mu.mem_write(API + off, struct.pack('<Q', STUBS + off))
        mu.mem_write(STUBS, b'\xc3' * 0x1000)
        mu.mem_write(DONE, b'\xc3')
        mu.hook_add(UC_HOOK_CODE, self.on_api, begin=STUBS, end=STUBS + 0xfff)
        for va in SUBS:
            mu.hook_add(UC_HOOK_CODE, self.on_sub, begin=va, end=va)
        for s in STATES:
            if s:
                mu.hook_add(UC_HOOK_CODE, self.on_state, begin=BASE + s, end=BASE + s)

    def rd(self, va, f):
        return struct.unpack('<' + f, bytes(self.mu.mem_read(va, struct.calcsize(f))))[0]

    def arg(self, k):   # stack argument k (0-based, the fifth argument is k = 0) at a stub's entry
        return self.mu.reg_read(UC_X86_REG_RSP) + 0x28 + 8 * k

    def owner(self, rcx):
        return {PLAYER: 0, 0: 1}.get(rcx, 2)

    def on_state(self, mu, address, size, _):
        self.log.append((1, STATES.index(address - BASE), self.owner(mu.reg_read(UC_X86_REG_RCX)), 0, 0))

    def on_sub(self, mu, address, size, _):
        name = SUBS[address]
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        if name in ('physics', 'super', 'shield'):
            assert rcx == PLAYER, name
            self.log.append(({'shield': 3, 'physics': 5, 'super': 6}[name], 0, 0, 0, 0))
            if name == 'super':
                mu.mem_write(PLAYER + 0x1a8, struct.pack('<i', self.ex[28]))
        elif name == 'music':
            self.log.append((4, s32(rcx), s32(rdx), 0, 0))
        elif name == 'hammer_allowed':
            self.log.append((7, self.ex[27], 0, 0, 0))
            mu.reg_write(UC_X86_REG_RAX, 0x5a5a5a00 | (1 if self.ex[27] else 0))
        elif name == 'hammer_queue':
            self.log.append((8, 0, 0, 0, 0))
        elif name == 'move':
            assert rcx == PLAYER and rdx == PLAYER + 0x138 and self.rd(self.arg(0), 'Q') == PLAYER + 0x60
            assert self.rd(self.arg(2), 'i') == 0 and self.rd(self.arg(3), 'B') == 0 and self.rd(self.arg(4), 'Q') == 0
            self.log.append((13, self.rd(self.arg(1), 'i'), self.rd(self.arg(1) + 4, 'i'),
                             HANDLES.index(mu.reg_read(UC_X86_REG_R8)), HANDLES.index(mu.reg_read(UC_X86_REG_R9))))
        elif name == 'pom_alt':
            assert rcx == PLAYER and rdx == PLAYER + 0x138 and self.rd(self.arg(0), 'Q') == PLAYER + 0x60
            self.log.append((14, HANDLES.index(mu.reg_read(UC_X86_REG_R8)), HANDLES.index(mu.reg_read(UC_X86_REG_R9)), 1, 0))
            mu.mem_write(PLAYER + 0x50, struct.pack('<i', self.ex[29]))

    def on_api(self, mu, address, size, _):
        name = API_STUBS.get(address - STUBS)
        if name is None:
            return
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        r8, r9 = mu.reg_read(UC_X86_REG_R8), mu.reg_read(UC_X86_REG_R9)
        ret = 0
        if name == 'get':
            slot = rcx & 0xffff
            self.log.append((2, slot, 0, 0, 0))
            ret = {0: LEAD, 9: E9}[slot]
        elif name == 'next':
            self.log.append((17, rcx & 0xffff, 0, 0, 0))
            cur = self.rd(rdx, 'Q')
            seq = self.iter_list
            k = 0 if cur == 0 else seq.index(cur) + 1
            if k < len(seq):
                mu.mem_write(rdx, struct.pack('<Q', seq[k]))
                ret = 1
        elif name == 'reset':
            assert rcx == E9 and rdx & 0xffff == 0 and r8 == 0
            self.log.append((15, 9, 0, 0, 0))
        elif name == 'anim':
            assert r8 == PLAYER + 0x138
            self.log.append((9, rcx & 0xffff, rdx & 0xffffffff, r9 & 0xff, self.rd(self.arg(0), 'i')))
        elif name == 'hitbox':
            assert rcx == PLAYER + 0x138
            self.log.append((11, rdx & 0xff, 0, 0, 0))
            ret = HBX + 8 * (rdx & 0xff)
        elif name == 'layer':
            self.log.append((10, rcx & 0xffff, 0, 0, 0))
            ret = LAYER
        elif name == 'tilecol':
            assert rcx == PLAYER and r8 & 0xff == 0 and r9 & 0xff == 0 and self.rd(self.arg(2), 'i') == 0
            k = self.n_collide
            r = self.ex[19 + k] if k < 8 else 0
            self.n_collide += 1
            self.log.append((12, rdx & 0xffff, self.rd(self.arg(0), 'i'), self.rd(self.arg(1), 'i'), r))
            ret = r
        elif name == 'pom':
            assert rcx == PLAYER
            self.log.append((14, HANDLES.index(rdx), HANDLES.index(r8), 0, 0))
            mu.mem_write(PLAYER + 0x50, struct.pack('<i', self.ex[29]))
        elif name == 'stopsfx':
            self.log.append((16, rcx & 0xffff, 0, 0, 0))
        mu.reg_write(UC_X86_REG_RAX, ret)

    def run(self, v, cx, buttons, hb, ex, junk):
        mu = self.mu
        self.log, self.ex, self.n_collide = [], ex, 0
        mu.mem_write(PLAYER, junk)
        for (name, f, off), x in zip(PL, v):
            if f == 'S':
                mu.mem_write(PLAYER + off, struct.pack('<Q', BASE + STATES[x] if STATES[x] else 0))
            elif f == 'C':
                mu.mem_write(PLAYER + off, struct.pack('<Q', CAM if x else 0))
            elif f == 'X':
                mu.mem_write(PLAYER + off, struct.pack('<Q', HANDLES[x]))
            else:
                mu.mem_write(PLAYER + off, struct.pack('<' + f, x))
        mu.mem_write(SCENE, struct.pack('<i', cx[0]))
        mu.mem_write(SCENE + 0x4c34ac, bytes([cx[1]]))
        mu.mem_write(SCENE + 0x4c3408, struct.pack('<i', cx[2]))
        mu.mem_write(PSTATIC, struct.pack('<H', cx[3]))
        mu.mem_write(PSTATIC + 0x1218, struct.pack('<i', cx[4]))
        mu.mem_write(PSTATIC + 0x12cc, struct.pack('<i', cx[5]))
        mu.mem_write(PSTATIC + 0x127a, struct.pack('<H', cx[6]))
        mu.mem_write(PSTATIC + 0x1290, struct.pack('<ii', cx[7], cx[8]))
        mu.mem_write(ZONE + 0x244, struct.pack('<HH', cx[9], cx[10]))
        mu.mem_write(ZONE + 0x250, struct.pack('<H', cx[11]))
        mu.mem_write(ZONE + 0x254, struct.pack('<I', cx[12] & 0xffffffff))
        mu.mem_write(SCREEN + 0x96000, struct.pack('<5i', cx[13], cx[14], cx[15], 0x13579, cx[16]))
        mu.mem_write(SCREEN + 0x96014, struct.pack('<i', cx[17]))
        mu.mem_write(0x143db8c93, bytes([cx[18]]))
        mu.mem_write(0x14285ab3c, bytes([cx[19]]))
        mu.mem_write(MUSIC + 0x288, struct.pack('<Qi', BASE + STATES[cx[20]] if cx[20] else 0, cx[21]))
        mu.mem_write(MUSIC + 0x297, bytes([cx[22]]))
        mu.mem_write(CAM, junk[:0x100])
        mu.mem_write(CAM + 0x60, struct.pack('<Qi', BASE + STATES[cx[23]] if cx[23] else 0, cx[24]))
        mu.mem_write(CAM + 0x6f, bytes([cx[25]]))
        mu.mem_write(CAM + 0xb0, struct.pack('<i', cx[26]))
        mu.mem_write(LAYER + 0xc, struct.pack('<ii', cx[27], cx[28]))
        mu.mem_write(LAYER + 0x18, struct.pack('<i', cx[29]))
        mu.mem_write(LEAD + 0x3e, struct.pack('<H', cx[30]))
        mu.mem_write(BUTTONS, struct.pack('<180i', *buttons))
        mu.mem_write(HBX, struct.pack('<12h', *hb))
        self.iter_list = []
        for i in range(ex[0]):
            if ex[3 + 3 * i]:
                self.iter_list.append(PLAYER)
            else:
                a = OTHERS + 0x1000 * i
                mu.mem_write(a + 0x1c4, struct.pack('<ii', ex[1 + 3 * i], ex[2 + 3 * i]))
                self.iter_list.append(a)
        sp = STACK - 0x100
        mu.mem_write(sp, struct.pack('<Q', DONE) + bytes(0x80))
        mu.reg_write(UC_X86_REG_RSP, sp)
        mu.reg_write(UC_X86_REG_RCX, PLAYER)
        mu.emu_start(UPDATE, DONE, count=200000)
        if mu.reg_read(UC_X86_REG_RIP) != DONE:
            raise RuntimeError('emulation did not return')
        out = []
        for name, f, off in PL:
            if f == 'S':
                x = self.rd(PLAYER + off, 'Q')
                out.append(STATES.index(x - BASE if x else 0))
            elif f == 'C':
                out.append(1 if self.rd(PLAYER + off, 'Q') else 0)
            elif f == 'X':
                out.append(HANDLES.index(self.rd(PLAYER + off, 'Q')))
            else:
                out.append(self.rd(PLAYER + off, f))
        cxo = list(cx)
        cxo[4], cxo[5] = self.rd(PSTATIC + 0x1218, 'i'), self.rd(PSTATIC + 0x12cc, 'i')
        cxo[7], cxo[8] = self.rd(PSTATIC + 0x1290, 'i'), self.rd(PSTATIC + 0x1294, 'i')
        cxo[18] = self.rd(0x143db8c93, 'B')
        x = self.rd(MUSIC + 0x288, 'Q')
        cxo[20], cxo[21], cxo[22] = STATES.index(x - BASE if x else 0), self.rd(MUSIC + 0x290, 'i'), self.rd(MUSIC + 0x297, 'B')
        x = self.rd(CAM + 0x60, 'Q')
        cxo[23], cxo[24], cxo[25] = STATES.index(x - BASE if x else 0), self.rd(CAM + 0x68, 'i'), self.rd(CAM + 0x6f, 'B')
        cxo[26] = self.rd(CAM + 0xb0, 'i')
        cxo[27], cxo[28], cxo[29] = self.rd(LAYER + 0xc, 'i'), self.rd(LAYER + 0x10, 'i'), self.rd(LAYER + 0x18, 'i')
        return out, cxo, self.log


def edge(r, *values):
    return r.choice(list(values) + [r.randint(-2**31, 2**31 - 1)])


def scenario(r):
    cls = r.choice([0x40, 0x41, 0x40, 0x40])
    v = []
    for name, f, off in PL:
        if f == 'S':
            x = r.choice([0, r.randrange(len(STATES)), r.randrange(len(STATES)), r.randrange(len(STATES))])
        elif f == 'C':
            x = r.choice([0, 1, 1])
        elif f == 'X':
            x = r.choice([0, 0, 1, 2, 3])
        elif name.endswith('.priority'):
            x = r.choice([0, 0, 0, 1, 0xff])
        elif name.endswith('.timer'):
            x = r.choice([0, 0, 1, 2, -1])
        elif name in ('invincibility', 'speed_shoes', 'blink_timer', 'camera_timer', 'field_368'):
            x = r.choice([0, 0, 1, 1, 2, -1, -2, 5, edge(r, 0x7fffffff, -2**31)])
        elif name == 'character_id':
            x = r.choice([1, 2, 4, 8, 8, 0x20, 0, 3])
        elif name == 'class_id':
            x = r.choice([cls, cls, cls, 0x41])
        elif name == 'field_196':
            x = r.choice([0, 0, 1, r.randint(0, 0xffff)])
        elif name == 'controller':
            x = r.randint(0, 4)
        elif name == 'animation':
            x = r.choice([0, 4, 5, 0xf, 0x10, 0x13, 0x14, 0x15, 0x16, 0x18, 0x19, 0x1a, 0x1b, 0x30, 0x46, 0x47,
                          0x2f, r.randint(0, 0xffff)])
        elif name in ('super_state',):
            x = r.choice([0, 2, 2, 3, 1])
        elif name in ('field_3a4', 'sidekick', 'on_ground', 'respawn', 'field_1ec', 'field_1f0', 'field_3ac',
                      'field_304'):
            x = r.choice([0, 0, 1, 1, 2, -1])
        elif name in ('field_218', 'field_21c'):
            x = r.choice([0, 1, 2, 3, 3, -1])
        elif name == 'collision_mode':
            x = r.choice([0, 0, 1, 2, 2, 3, 0x80])
        elif name == 'tile_collisions':
            x = r.choice([0, 1, 2, 3, 0x10002, r.randint(0, 2**64 - 1)])
        elif name in ('field_26c', 'field_270', 'field_274', 'field_278'):
            x = r.choice([0, 0x10000, -0x10000, r.randint(-2**31, 2**31 - 1)])
        elif name in ('x', 'y'):
            x = r.choice([r.randint(-0x100, 0x500) << 16, r.randint(-2**31, 2**31 - 1)])
        elif name == 'vx':
            x = r.choice([0, 1, -1, 0x10000, -0x10000])
        elif name == 'field_250':
            x = r.choice([0, 1, -1, 5])
        elif f == 'i':
            x = r.choice([0, 0, 1, -1, r.randint(-2**31, 2**31 - 1)])
        elif f == 'H':
            x = r.randint(0, 0xffff)
        elif f == 'B':
            x = r.choice([0, 0, 1, r.randint(0, 255)])
        else:
            x = r.randint(0, 2**64 - 1)
        v.append(x)
    sx, sy = r.randint(-0x80, 0x400), r.randint(-0x80, 0x400)
    ccx, ccy = r.choice([0xd4, 0xa0, 0]), r.choice([0x78, 0x70, 0])
    if r.random() < 0.5:   # the player on the edges of the screen box
        v[0] = (sx + ccx + r.choice([1, -1]) * (ccx + 0x60 + r.choice([0, 1, -1]))) << 16 | r.randint(0, 0xffff)
        v[0] = s32(v[0])
    if r.random() < 0.3:
        v[1] = s32((sy + ccy + r.choice([1, -1]) * (ccy + 0x60 + r.choice([0, 1, -1]))) << 16)
    lay = [r.choice([0, 1, 2, 4, 0x10, 0x11, r.randint(0, 0xffff)]) for _ in range(3)]
    if r.random() < 0.5:
        v[[n for n, *_ in PL].index('tile_collisions')] = r.choice(lay[:2])
    cx = [r.choice([0, 1, 1, 2, 3, 3]), r.choice([0, 1, 2, 2, 3]), r.choice([0, 3, 3, 1]), cls,
          r.choice([0, 0xee, 0xef, 0xf0, 5, -1]), r.choice([0, 7]), r.randint(0, 0xffff), r.randint(-9, 9),
          r.randint(-9, 9), lay[0], lay[1], r.choice([0, 1, 2, 4, 0xff, 0x101]),
          r.choice([0, 1, 2, 4, 0xff, 0x100, 0x7fffff01, -1]), sx, sy, r.choice([0x1a8, 0x140, 0]), ccx, ccy,
          r.choice([0, 1]), r.choice([0, 0, 1]), r.randrange(len(STATES)), r.choice([0, 1, 2]), r.choice([0, 0, 1, 0xff]),
          r.randrange(len(STATES)), r.choice([0, 1]), r.choice([0, 0, 1, 0xff]), r.choice([0, 1, 2, -1, -2, 3, -3, 0x60]),
          r.randint(-2**31, 2**31 - 1), r.randint(-2**31, 2**31 - 1), r.choice([0, 1, -1, 5]), r.choice([cls, cls, 0x41])]
    if r.random() < 0.5:   # the camera timer on its screen edges
        i = [n for n, *_ in PL].index('x')
        px = r.choice([sx + 0x20, sx + 0x21, sx + 0x1f, sx + cx[15] - 0x20, sx + cx[15] - 0x21, sx + cx[15] - 0x1f])
        v[i] = s32((px << 16) | r.randint(0, 0xffff))
    names = [n for n, *_ in PL]
    ex_amy = False
    if r.random() < 0.15:   # super Amy on the hammer button
        v[names.index('character_id')] = 8
        v[names.index('super_state')] = 2
        v[names.index('field_3a4')] = 1
        ex_amy = True
        v[names.index('animation')] = r.choice([0, 4, 5, 0xf, 0x10, 0x14, 0x15, 0x16, 0x19, 0x1a, 0x1b, 0x30, 0x46, 0x47])
        v[names.index('state.callback')] = r.choice([r.randrange(len(STATES)), STATES.index(0x210790),
                                                     STATES.index(0x210660), STATES.index(0x210c60)])
    if r.random() < 0.15:   # a sidekick off screen in its last frame
        v[names.index('sidekick')] = 1
        v[names.index('x')] = s32((sx + 2000) << 16)
        cx[4] = 0xef
        cx[30] = cls
        v[names.index('state.callback')] = r.choice([STATES.index(0x1eaa20), STATES.index(0x1eb2f0),
                                                     STATES.index(0x1e80b0), STATES.index(0x1e63a0),
                                                     r.randrange(len(STATES))])
        v[names.index('state.priority')] = r.choice([0, 0, 1])
    if r.random() < 0.1:   # only the high layer bit in common
        v[names.index('collision_layers')] = 0x80 | r.choice([0, 0x01])
        cx[12] = r.choice([0x80, 0x180, 0x82])
    buttons = [0 if r.random() < 0.7 else r.choice([1, -1, 2]) for _ in range(180)]
    if ex_amy or r.random() < 0.5:
        buttons[v[names.index('controller')] * 36 + 25] = r.choice([1, 1, -1, 0])
    hb = [r.choice([0, 1, -1, 8, -8, 0x13, -0x14, 0x7fff, -0x8000, r.randint(-0x8000, 0x7fff)]) for _ in range(12)]
    n = r.randint(0, 6)
    ex = [n]
    self_at = r.randrange(n) if n and r.random() < 0.8 else -1
    for i in range(6):
        ex += [r.choice([0, 0, 1, -1, 5]), r.choice([0, 0, 1, -1, 5]), 1 if i == self_at else 0]
    ex += [r.choice([0, 1, 1]) for _ in range(8)]
    ex += [r.choice([0, 1]), r.choice([1, 2, 4, 8, 8, 8, 0x20]), r.choice([0, 1, 1, 2])]
    if ex_amy:   # the super form handler keeps her Amy and the hammer is allowed
        ex[27], ex[28] = r.choice([1, 1, 1, 0]), 8
    junk = r.randbytes(0x400)
    return v, cx, buttons, hb, ex, junk


def main(exe, iterations):
    r = random.Random(0x55504431)
    emu = UpdateEmu(exe)
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        bad = 0
        for _ in range(iterations):
            v, cx, buttons, hb, ex, junk = scenario(r)
            want = emu.run(v, cx, buttons, hb, ex, junk)
            vc = (ctypes.c_longlong * N_PL)(*v)
            cc = (ctypes.c_int * N_CX)(*cx)
            log = Log()
            dll.run(vc, cc, (ctypes.c_int * 180)(*buttons), (ctypes.c_short * 12)(*hb), (ctypes.c_int * 30)(*ex),
                    ctypes.byref(log))
            got_v = list(vc)
            for i, (name, f, off) in enumerate(PL):
                if f == 'Q':
                    got_v[i] &= 2**64 - 1
            got = (got_v, list(cc), [tuple(log.e[i]) for i in range(min(log.n, 48))])
            want = (want[0], want[1], [tuple(e) for e in want[2][:48]])
            if got != want:
                bad += 1
                if bad <= 3:
                    for what, a, b in zip(['player', 'context', 'calls'], want, got):
                        if a != b:
                            if what == 'player':
                                a = [(PL[i][0], x, y) for i, (x, y) in enumerate(zip(a, b)) if x != y]
                                b = ''
                            print(f'MISMATCH {what} cx={cx} ex={ex}:\n  want {a}\n  got  {b}')
        print(f'routine update: {iterations - bad}/{iterations} identical')
    return 1 if bad else 0


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 100000))
