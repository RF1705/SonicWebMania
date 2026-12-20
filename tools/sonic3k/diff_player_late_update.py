#!/usr/bin/env python3
"""Differential test of player_late_update.hpp against the original Player_LateUpdate.

Runs 0x1e4730 of your local SonicOrigins.exe (with the original slot setter and runner and the tail
routine 0x1dea70) in the Unicorn emulator. The super transformation, the physics, the music, the
gravity flip and every state callback are patched to return at once, and the engine API (GetEntity,
GetEntitySlot, ResetEntity, the range check, API +0xb0, ATan2, SetSpriteAnimation, ProcessAnimation,
PlaySfx) is stubbed; all are logged with their arguments. Random players (states and queued states
with their priorities, death types, ground flags, animations of every tail class, collision modes,
cameras, sidekicks, tails, hammer states, timers on their limits), game modes, floor modes, the
shield entity (insta-shield or not), debug settings and buttons are compared field by field with the
core, with all calls.

    python3 diff_player_late_update.py /path/to/SonicOrigins.exe [iterations]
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
ENTRY = 0x1401e4730
SUBS = {0x1401de520: 2, 0x1401e5670: 3, 0x1401d6e70: 4, 0x1401db770: 5}   # transform, physics, music, flip
STATES = [0, 0x1e89e0, 0x1eaa20, 0x1e69b0, 0x1ec280, 0x1e7ac0, 0x1e7f80, 0x1ec560, 0x1e31a0, 0x1e31d0, 0x1e31e0,
          0x1ea160, 0x1e63a0, 0x1e74e0]
SHIELD_STATES = [0, 0x1f3ac0, 0x1f3b00]
PLAYER, CAM, ENTS, API, STUBS, SETTINGS = 0x300000000, 0x300010000, 0x301000000, 0x310000000, 0x320000000, 0x321000000
SCENE, PSTATIC, ZONE, WATER, SHSTATIC, CTRL = (0x322000000, 0x334000000, 0x335000000, 0x336000000, 0x337000000,
                                               0x338000000)
STACK, DONE = 0x7ff00000, 0x360000000
ENT_STRIDE = 0x400
API_STUBS = {0x38: 'get', 0x40: 'slot', 0x60: 'reset', 0x80: 'range', 0xb0: 'b0', 0x198: 'atan',
             0x388: 'anim', 0x3c8: 'process', 0x4d0: 'sfx'}
PL = [('x', 'i', 0x8), ('y', 'i', 0xc), ('scale_x', 'i', 0x10), ('vx', 'i', 0x18), ('vy', 'i', 0x1c),
      ('rotation', 'i', 0x30), ('ground_vel', 'i', 0x34), ('field_38', 'i', 0x38), ('tile_collisions', 'i', 0x48),
      ('interaction', 'i', 0x4c), ('on_ground', 'i', 0x50), ('active', 'B', 0x54), ('direction', 'B', 0x56),
      ('draw_group', 'B', 0x57), ('collision_mode', 'B', 0x5a), ('draw_fx', 'B', 0x5b), ('visible', 'B', 0x5d),
      ('on_screen', 'B', 0x5e), ('shield', 'B', 0xe8)]
for _name, _off in (('state', 0xf0), ('air_state', 0x100), ('ground_state', 0x110), ('gravity_state', 0x120)):
    PL += [(_name + '.callback', 'S', _off), (_name + '.timer', 'i', _off + 8), (_name + '.priority', 'B', _off + 0xf)]
PL += [('camera', 'C', 0x130), ('animation', 'H', 0x144), ('tail_speed', 'h', 0x168), ('tail_rotation', 'i', 0x188),
       ('tail_direction', 'i', 0x18c), ('tail_frames', 'H', 0x192), ('player_id', 'H', 0x196),
       ('field_1b0', 'i', 0x1b0), ('invincibility', 'i', 0x1c4), ('speed_shoes', 'i', 0x1c8),
       ('camera_timer', 'i', 0x1d0), ('field_1d4', 'i', 0x1d4), ('field_1dc', 'i', 0x1dc), ('field_1f0', 'i', 0x1f0),
       ('super_state', 'i', 0x1f4), ('sidekick', 'i', 0x20c), ('field_210', 'i', 0x210), ('field_214', 'i', 0x214),
       ('field_218', 'i', 0x218), ('field_21c', 'i', 0x21c), ('field_240', 'i', 0x240), ('controller', 'B', 0x2a0),
       ('carry_x', 'i', 0x2f4), ('carry_y', 'i', 0x2f8), ('death_type', 'B', 0x2fc), ('field_308', 'i', 0x308),
       ('field_36c', 'i', 0x36c), ('hammer_state', 'i', 0x3a4)]
CAMF = [('cam.state.callback', 'S', 0x60), ('cam.state.timer', 'i', 0x68), ('cam.state.priority', 'B', 0x6f), ('cam.c4', 'i', 0xc4)]
# outputs besides the player and the camera: entity 0's +0x210, SceneInfo +0x3c
EXTRA = ['ent0_210', 'time']
N_V = len(PL) + len(CAMF) + len(EXTRA)
# context: game mode, 4c33e4, 4c3404, floor mode, draw group, shield base, sfx hurt, sfx drown, shield class,
# shield frames, debug setting, then 9 zone tops
N_CX = 11 + 9
# engine: class of entity 1, shield class id, shield state index, shield frame count, in range, entity slot,
# atan2 result
N_EX = 7
N_BUTTONS = 256 * 36


def _wrapper():
    load, store = [], []
    fields = PL + CAMF
    for i, (name, f, off) in enumerate(fields):
        lhs = ('cam.' + name[4:]) if name.startswith('cam.') else 'p.' + name
        if name == 'cam.c4':
            lhs = 'cam.field_c4'
        if f == 'S':
            load.append(f'{lhs} = STATE_LIST[v[{i}]];')
            store.append(f'v[{i}] = sti({lhs});')
        elif f == 'C':
            load.append(f'{lhs} = v[{i}] ? &cam : nullptr;')
            store.append(f'v[{i}] = {lhs} ? 1 : 0;')
        else:
            ty = {'i': 'std::int32_t', 'H': 'std::uint16_t', 'h': 'std::int16_t', 'B': 'std::uint8_t'}[f]
            load.append(f'{lhs} = ({ty})v[{i}];')
            store.append(f'v[{i}] = (long long){lhs};')
    n = len(fields)
    return r'''
#include "player_late_update.hpp"
using namespace s3k_player_late_update;
struct Log { int n; long long e[48][6]; };
static Log* lg;
static void add(long long a, long long b, long long c, long long d, long long e, long long f) {
    if (lg->n < 48) { long long* x = lg->e[lg->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; x[4]=e; x[5]=f; }
    ++lg->n;
}
static const unsigned long long STATE_LIST[%(ns)d] = {%(states)s};
static const unsigned long long SHIELD_LIST[3] = {%(shields)s};
static int sti(std::uint64_t s) { for (int i = 0; i < %(ns)d; ++i) if (STATE_LIST[i] == s) return i; return -1; }
struct Eng {
    const int* ex; std::uint16_t shield_slot; LateShield sh; long long* ent0_210; long long* time;
    void run_state(std::uint64_t cb, LatePlayer*) { add(1, sti(cb), 0, 0, 0, 0); }
    void try_transform(LatePlayer&) { add(2, 0, 0, 0, 0, 0); }
    void update_physics(LatePlayer&) { add(3, 0, 0, 0, 0, 0); }
    void music(int t, int a) { add(4, t, a, 0, 0, 0); }
    void flip_gravity() { add(5, 0, 0, 0, 0, 0); }
    std::uint16_t entity_slot(LatePlayer&) { return (std::uint16_t)ex[5]; }
    void reset_entity(std::uint16_t s) { add(6, s, 0, 0, 0, 0); }
    bool in_range(LatePlayer&) { add(7, 0, 0, 0, 0, 0); return ex[4] != 0; }
    void play_sfx(std::uint16_t s) { add(8, s, 0, 0, 0, 0); }
    void api_b0(int a) { add(9, a, 0, 0, 0, 0); }
    void clear_time() { *time = 0; }
    std::uint16_t entity_class(std::uint16_t s) { return s == shield_slot ? sh.class_id : s == 1 ? (std::uint16_t)ex[0] : 0; }
    LateShield other;
    LateShield& shield(std::uint16_t s) {   // any other entity: of class 0 (entity 1: its class), no state
        if (s == shield_slot) return sh;
        other = LateShield();
        other.class_id = s == 1 ? (std::uint16_t)ex[0] : 0;
        return other;
    }
    void clear_210(std::uint16_t s) { if (s == 0) *ent0_210 = 0; }
    void set_shield_animation(std::uint16_t f, int a, LateShield&, bool force, int frame) { add(10, f, a, 2, force, frame); }
    void set_tail_animation(LatePlayer&, std::uint16_t f, int a) { add(10, f, a, 1, 0, 0); }
    std::int32_t atan2(std::int32_t x, std::int32_t y) { add(11, x, y, 0, 0, 0); return ex[6]; }
    void process_tail_animation(LatePlayer&) { add(12, 1, 0, 0, 0, 0); }
    void process_animation(LatePlayer&) { add(12, 0, 0, 0, 0, 0); }
};
extern "C" void run(long long* v, const int* cx, const int* ex, const int* buttons, Log* log) {
    lg = log;
    LatePlayer p;
    LateCamera cam;
    %(load)s
    LateContext c;
    c.game_mode = cx[0]; c.scene_4c33e4 = cx[1]; c.scene_4c3404 = cx[2]; c.floor_mode = (std::uint8_t)cx[3];
    c.zone_draw_group = (std::uint8_t)cx[4]; c.shield_base = (std::uint16_t)cx[5]; c.sfx_hurt = (std::uint16_t)cx[6];
    c.sfx_drown = (std::uint16_t)cx[7]; c.shield_class = (std::uint16_t)cx[8]; c.shield_frames = (std::uint16_t)cx[9];
    c.debug_setting = cx[10]; c.zone_top = cx + 11;
    c.buttons = reinterpret_cast<const std::int32_t (*)[36]>(buttons);
    Eng e;
    e.ex = ex;
    e.shield_slot = (std::uint16_t)(c.shield_base + p.player_id);
    e.sh.class_id = (std::uint16_t)ex[1]; e.sh.state = SHIELD_LIST[ex[2]]; e.sh.frame_count = (std::uint16_t)ex[3];
    e.ent0_210 = &v[%(n)d]; e.time = &v[%(n1)d];
    late_update(p, c, e);
    %(store)s
}
''' % dict(ns=len(STATES), states=', '.join(hex(s) for s in STATES), shields=', '.join(hex(s) for s in SHIELD_STATES),
           load='\n    '.join(load), store='\n    '.join(store), n=n, n1=n + 1)


class Log(ctypes.Structure):
    _fields_ = [('n', ctypes.c_int), ('e', (ctypes.c_longlong * 6) * 48)]


def build_lib(tmp, src_dir=ROOT):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(_wrapper())
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-fwrapv', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC',
                    f'-I{src_dir}', str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    ip, lp = ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_longlong)
    dll.run.argtypes = [lp, ip, ip, ip, ctypes.POINTER(Log)]
    return dll


def s16(x):
    x &= 0xffff
    return x - 0x10000 if x & 0x8000 else x


class LateEmu:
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
        for va in list(SUBS) + [BASE + s for s in STATES if s]:
            mu.mem_write(va, b'\xc3')
        for va in (0x142e70000, 0x142e8c000, 0x143db5000, 0x144000000):
            mu.mem_map(va, 0x1000, UC_PROT_ALL)
        for va, size in ((PLAYER, 0x1000), (CAM, 0x1000), (ENTS, 0x10000 * ENT_STRIDE), (API, 0x1000), (STUBS, 0x1000),
                         (SETTINGS, 0x1000), (SCENE, 0x4c4000), (PSTATIC, 0x2000), (ZONE, 0x1000), (WATER, 0x1000),
                         (SHSTATIC, 0x1000), (CTRL, 0xa000), (DONE, 0x1000), (STACK - 0x10000, 0x20000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        for va, ptr in ((0x142e70150, API), (0x142e70188, SETTINGS), (0x142e70198, CTRL), (0x144000210, SCENE),
                        (0x143db5958, PSTATIC), (0x143db5ce0, ZONE), (0x143db5258, WATER), (0x143db5a70, SHSTATIC)):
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

    def on_state(self, mu, address, size, _):
        assert mu.reg_read(UC_X86_REG_RCX) == PLAYER
        self.log.append((1, STATES.index(address - BASE), 0, 0, 0, 0))

    def on_sub(self, mu, address, size, _):
        k = SUBS[address]
        if k == 4:
            self.log.append((4, mu.reg_read(UC_X86_REG_RCX) & 0xff, mu.reg_read(UC_X86_REG_RDX) & 0xff, 0, 0, 0))
        else:
            if k != 5:
                assert mu.reg_read(UC_X86_REG_RCX) == PLAYER
            if k == 2:
                assert mu.reg_read(UC_X86_REG_RDX) & 0xff == 0 and mu.reg_read(UC_X86_REG_R8) & 0xff == 0
            self.log.append((k, 0, 0, 0, 0, 0))

    def animator(self, a):
        if a == PLAYER + 0x138:
            return 0
        if a == PLAYER + 0x158:
            return 1
        assert a == ENTS + self.shield_slot * ENT_STRIDE + 0x88, hex(a)
        return 2

    def on_api(self, mu, address, size, _):
        name = API_STUBS.get(address - STUBS)
        if name is None:
            return
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        r8, r9 = mu.reg_read(UC_X86_REG_R8), mu.reg_read(UC_X86_REG_R9)
        ret = 0
        if name == 'get':
            ret = ENTS + (rcx & 0xffff) * ENT_STRIDE
        elif name == 'slot':
            assert rcx == PLAYER
            ret = self.ex[5]
        elif name == 'reset':
            assert (rcx - ENTS) % ENT_STRIDE == 0 and rdx & 0xffff == 0 and r8 == 0
            self.log.append((6, (rcx - ENTS) // ENT_STRIDE, 0, 0, 0, 0))
        elif name == 'range':
            assert rcx == PLAYER and rdx == PLAYER + 0x20
            self.log.append((7, 0, 0, 0, 0, 0))
            ret = self.ex[4]
        elif name == 'b0':
            self.log.append((9, rcx & 0xff, 0, 0, 0, 0))
        elif name == 'atan':
            x, y = rcx & 0xffffffff, rdx & 0xffffffff
            self.log.append((11, x - (1 << 32) if x >> 31 else x, y - (1 << 32) if y >> 31 else y, 0, 0, 0))
            ret = self.ex[6] & 0xffffffff
        elif name == 'anim':
            sp = mu.reg_read(UC_X86_REG_RSP)
            self.log.append((10, rcx & 0xffff, rdx & 0xffff, self.animator(r8), r9 & 0xffffffff, self.rd(sp + 0x28, 'i')))
        elif name == 'process':
            self.log.append((12, self.animator(rcx), 0, 0, 0, 0))
        elif name == 'sfx':
            assert rdx & 0xffffffff == 0 and r8 & 0xff == 0xff
            self.log.append((8, rcx & 0xffff, 0, 0, 0, 0))
        mu.reg_write(UC_X86_REG_RAX, ret)

    def run(self, v, cx, ex, buttons, junk):
        mu = self.mu
        self.log, self.ex = [], ex
        mu.mem_write(PLAYER, junk)
        mu.mem_write(CAM, junk[:0x100])
        for (name, f, off), x in zip(PL + CAMF, v):
            at = CAM if name.startswith('cam.') else PLAYER
            if f == 'S':
                mu.mem_write(at + off, struct.pack('<Q', BASE + STATES[x] if STATES[x] else 0))
            elif f == 'C':
                mu.mem_write(at + off, struct.pack('<Q', CAM if x else 0))
            else:
                mu.mem_write(at + off, struct.pack('<' + f, x))
        names = [n for n, *_ in PL]
        pid = v[names.index('player_id')]
        mu.mem_write(SCENE, struct.pack('<i', cx[0]))
        mu.mem_write(SCENE + 0x4c33e4, struct.pack('<i', cx[1]))
        mu.mem_write(SCENE + 0x4c3404, struct.pack('<i', cx[2]))
        mu.mem_write(SCENE + 0x4c34ac, bytes([cx[3]]))
        mu.mem_write(ZONE + 0x261, bytes([cx[4]]))
        mu.mem_write(PSTATIC + 0x1174, struct.pack('<H', cx[5]))
        mu.mem_write(PSTATIC + 0x125c, struct.pack('<H', cx[6]))
        mu.mem_write(WATER + 0xaa, struct.pack('<H', cx[7]))
        mu.mem_write(SHSTATIC, struct.pack('<HHH', cx[8], 0, cx[9]))
        mu.mem_write(SETTINGS + 0x34, struct.pack('<ii', cx[10], 0))
        mu.mem_write(SETTINGS + 0x3c, struct.pack('<i', v[len(PL) + len(CAMF) + 1]))
        mu.mem_write(ZONE + 0x1b0, struct.pack('<9i', *cx[11:20]))
        mu.mem_write(CTRL, struct.pack(f'<{N_BUTTONS}i', *buttons))
        mu.mem_write(ENTS + ENT_STRIDE + 0x3e, struct.pack('<H', ex[0]))
        mu.mem_write(ENTS + 0x210, struct.pack('<i', v[len(PL) + len(CAMF)]))
        self.shield_slot = (cx[5] + pid) & 0xffff
        sh = ENTS + self.shield_slot * ENT_STRIDE
        mu.mem_write(sh + 0x3e, struct.pack('<H', ex[1]))
        mu.mem_write(sh + 0x68, struct.pack('<Q', BASE + SHIELD_STATES[ex[2]] if SHIELD_STATES[ex[2]] else 0))
        mu.mem_write(sh + 0x9e, struct.pack('<H', ex[3]))
        sp = STACK - 0x100
        mu.mem_write(sp, struct.pack('<Q', DONE) + bytes(0x80))
        mu.reg_write(UC_X86_REG_RSP, sp)
        mu.reg_write(UC_X86_REG_RCX, PLAYER)
        mu.emu_start(ENTRY, DONE, count=200000)
        if mu.reg_read(UC_X86_REG_RIP) != DONE:
            raise RuntimeError('emulation did not return')
        out = []
        for name, f, off in PL + CAMF:
            at = CAM if name.startswith('cam.') else PLAYER
            if f == 'S':
                x = self.rd(at + off, 'Q')
                out.append(STATES.index(x - BASE if x else 0))
            elif f == 'C':
                out.append(1 if self.rd(at + off, 'Q') else 0)
            else:
                out.append(self.rd(at + off, f))
        mu.mem_write(sh + 0x3e, bytes(2))   # the next scenario's entities start empty
        mu.mem_write(sh + 0x68, bytes(8))
        mu.mem_write(sh + 0x9e, bytes(2))
        out.append(self.rd(ENTS + 0x210, 'i'))
        out.append(self.rd(SETTINGS + 0x3c, 'i'))
        return out, self.log


ANIMS = [0, 1, 2, 3, 4, 5, 9, 0xe, 0xf, 0xf, 0x10, 0x12, 0x13, 0x14, 0x15, 0x16, 0x20, 0x21, 0x22, 0x23, 0x24, 0x25,
         0x2b, 0x2c, 0x2d, 0x3e, 0x3f, 0x40, 0x4a, 0x4b, 0x4d, 0x4f, 0x50, 0x51, 0xffff]


def scenario(r):
    v = []
    for name, f, off in PL + CAMF:
        if f == 'S':
            x = r.randrange(len(STATES)) if r.random() < 0.5 else 0
            if name == 'state.callback' and r.random() < 0.5:
                x = r.choice([1, 2, 3, 4, 7, 7, 11, 12])
        elif f == 'C':
            x = r.choice([0, 1, 1])
        elif name.endswith('priority'):
            x = r.choice([0, 0, 0, 1, 0xff])
        elif name.endswith('timer') and name != 'camera_timer':
            x = r.choice([0, 0, 1, 2, -1])
        elif name == 'death_type':
            x = r.choice([0, 0, 0, 1, 2, 3, 4, 0xff])
        elif name == 'on_screen':
            x = r.choice([0, 1, 1, r.randint(0, 255)])
        elif name == 'on_ground':
            x = r.choice([0, 1, 1, 2, -1])
        elif name == 'animation':
            x = r.choice(ANIMS + [r.randint(0, 0x60)]) if r.random() < 0.8 else 0xf
        elif name == 'collision_mode':
            x = r.choice([0, 1, 2, 3, 4])
        elif name == 'tail_frames':
            x = r.choice([0xffff, 0xffff, 3, r.randint(0, 0xfffe)])
        elif name == 'player_id':
            x = r.randrange(9)
        elif name == 'controller':
            x = r.choice([0, 1, 2, 3, 4, r.randint(0, 255)])
        elif name in ('sidekick', 'field_1f0', 'field_36c', 'field_38'):
            x = r.choice([0, 0, 1, 2, -1])
        elif name == 'super_state':
            x = r.choice([0, 1, 1, 2, 3, 4, -1])
        elif name == 'hammer_state':
            x = r.choice([0, 1, 2, 3, 4, 5, 6, -1])
        elif name in ('invincibility', 'speed_shoes'):
            x = r.choice([0, 1, 2, -1, r.randint(-100, 1000)])
        elif name == 'scale_x':
            x = r.choice([0x200, 0x200, 0x100, r.randint(-2**31, 2**31 - 1)])
        elif name in ('draw_fx', 'direction'):
            x = r.choice([0, 1, 4, 5, r.randint(0, 255)])
        elif name in ('vx', 'vy', 'ground_vel'):
            x = r.choice([0, 0, 1, -1, 0x10000, -0x10000, r.randint(-2**31, 2**31 - 1)])
        elif f == 'i':
            x = r.choice([0, 1, -1, r.randint(-2**31, 2**31 - 1)])
        elif f == 'H':
            x = r.randint(0, 0xffff)
        elif f == 'h':
            x = r.randint(-0x8000, 0x7fff)
        else:
            x = r.randint(0, 255)
        v.append(x)
    v += [r.choice([0, 0x5a5a]), r.choice([1, 7])]
    names = [n for n, *_ in PL]
    if r.random() < 0.3:   # a hurt player above the zone's top bound
        v[names.index('state.callback')] = STATES.index(0x1eaa20)
    cx = [r.choice([0, 1, 1, 2, 3, 3, 4]), r.choice([0, 0, 1]), r.choice([0, 3, 3, 2]), r.choice([0, 0, 2, 2, 1]),
          r.randint(0, 255), r.randint(0, 0xffff) if r.random() < 0.2 else r.randint(2, 20), r.randint(0, 0xffff),
          r.randint(0, 0xffff), r.choice([5, 9]), r.randint(0, 0xffff), r.choice([0, 1, 1, 2])]
    y = v[names.index('y')]
    cx += [r.choice([(y >> 1) - 0x80000, y - 0x100000, y - 0x100001, y - 0xfffff, r.randint(-2**31, 2**31 - 1)])
           for _ in range(9)]
    cx = [((x + 2**31) % 2**32) - 2**31 if i >= 11 else x for i, x in enumerate(cx)]
    shield_class = cx[8] if r.random() < 0.7 else cx[8] + 1
    ex = [r.choice([0, 0, 5]), shield_class, r.choice([1, 1, 0, 2]), r.choice([0, 1, 5, 0xffff]), r.choice([0, 1]),
          r.randint(0, 0xffff), r.randint(-5, 300)]
    junk = r.randbytes(0x400)
    return v, cx, ex, junk


def main(exe, iterations, src_dir=ROOT, quiet=False):
    r = random.Random(0x4c415445)
    emu = LateEmu(exe)
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp, src_dir)
        buttons = bc = None
        for it in range(iterations):
            if it % 200 == 0:
                buttons = [r.choice([0, 0, 0, 1, 2, -1]) for _ in range(N_BUTTONS)]
                bc = (ctypes.c_int * N_BUTTONS)(*buttons)
            v, cx, ex, junk = scenario(r)
            want = emu.run(v, cx, ex, buttons, junk)
            vc = (ctypes.c_longlong * N_V)(*v)
            log = Log()
            dll.run(vc, (ctypes.c_int * N_CX)(*cx), (ctypes.c_int * N_EX)(*ex), bc, ctypes.byref(log))
            got = (list(vc), [tuple(log.e[i]) for i in range(min(log.n, 48))])
            want = (want[0], [tuple(e) for e in want[1][:48]])
            if got != want:
                bad += 1
                if bad <= 3 and not quiet:
                    fields = [n for n, *_ in PL + CAMF] + EXTRA
                    for what, a, b in zip(['fields', 'calls'], want, got):
                        if a != b:
                            if what == 'fields':
                                a = [(fields[i], x, y) for i, (x, y) in enumerate(zip(a, b)) if x != y]
                                b = ''
                            print(f'MISMATCH {what} v={v} cx={cx} ex={ex}:\n  want {a}\n  got  {b}')
    if not quiet:
        print(f'late_update: {iterations - bad}/{iterations} identical')
    return bad


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(1 if main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 100000) else 0)
