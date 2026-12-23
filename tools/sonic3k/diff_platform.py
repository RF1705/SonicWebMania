#!/usr/bin/env python3
"""Differential check of platform.hpp against the Platform object of SonicOrigins.exe.

Runs Platform's Update 0x1aebe0 (with State_Fixed 0x1ab8b0, State_Linear 0x1acb50, Collision_Platform 0x1a7760 and
the stood handler 0x1a5f80), Create 0x1a4d70 (every type but 23), Draw 0x1a60a0 and StaticUpdate 0x1aeb30 in the
Unicorn emulator: four players in slots 0..3, the platform in slot 5, its children in slots 6..9; the statics, the
Zone's, the scene's and SceneInfo's values. Stubs for the engine calls (the iterator +0x18, GetEntity +0x38,
GetEntitySlot +0x40, Sin1024 +0x108, Cos1024 +0x110, Sin256 +0x158, DrawRect +0x2b8, DrawSprite +0x2e8,
SetSpriteAnimation +0x388, GetHitbox +0x3b0, GetFrameID +0x3b8, ProcessAnimation +0x3c8, StopSfx +0x4d8,
IsSfxPlaying +0x508), for Player_CheckCollisionPlatform 0x1dfab0 (that may move the player), the move 0x2d61d0, the
ScreenWrap check 0x1b1110 and hook 0x1b1230, and for the states and collisions not reconstructed (they only log).
Every field of the platform, the players, the children and the static and the order and arguments of all calls are
compared with the core. The executable is read locally and never committed.

    python3 diff_platform.py /path/to/SonicOrigins.exe [iterations]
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
BASE = 0x140000000
API_PTR, SCENEINFO_PTR, SCENE_PTR = 0x142e70150, 0x142e70188, 0x144000210
PLAT_PTR, ZONE_PTR, PLAYER_PTR, ITEMBOX_PTR, SPIKES_PTR, TALL_PTR = (0x143db4ee8, 0x143db5ce0, 0x143db5958,
                                                                     0x143db57e8, 0x143db5b78, 0x143db4e90)
API, STUBS, DATA, ENTS, STACK, RET, SCENE = 0x310000000, 0x320000000, 0x330000000, 0x340000000, 0x7ff00000, \
    0x370000000, 0x380000000
SINFO, PSTATIC, ZSTATIC, PLSTATIC, ISTATIC, SSTATIC, TSTATIC, HB = (DATA + 0x1000 * i for i in range(8))
STRIDE, NSLOT, SELF = 0x400, 10, 5
PLAYER_CLASS, PLAT_CLASS, ITEMBOX_CLASS, SPIKES_CLASS, TALL_CLASS = 3, 0x30, 0x11, 0x12, 0x13
HOLD_MARK = 0x5e1f
ENTRY = {'update': 0x1aebe0, 'draw': 0x1a60a0, 'create': 0x1a4d70, 'static': 0x1aeb30}
MODES = list(ENTRY)
FN = {0x18: 'active', 0x38: 'get', 0x40: 'slot', 0x108: 'sin', 0x110: 'cos', 0x158: 'sin256', 0x2b8: 'rect',
      0x2e8: 'draw', 0x388: 'anim', 0x3b0: 'hitbox', 0x3b8: 'framechar', 0x3c8: 'process', 0x4d8: 'stop',
      0x508: 'playing'}
OWN = {0x1ab8b0, 0x1acb50, 0x1a7760}
OTHER = {0x1ab630, 0x1aac50, 0x1aded0, 0x1adfe0, 0x1aced0, 0x1acd00, 0x1ad630, 0x1ae370, 0x1ae590, 0x1ad800,
         0x1aca70, 0x1ab220, 0x1aad40, 0x1aac00, 0x1ab100, 0x1aaae0, 0x1ae250, 0x1ab910, 0x1ae750, 0x1aaf50,
         0x1adc50, 0x1ab950, 0x1ab6d0, 0x1ac9c0, 0x1a78a0, 0x098b20, 0x1a8050, 0x1aa210, 0x1a7670, 0x1a9150,
         0x1a8eb0, 0x1a9420, 0x1a8680, 0x1a9850, 0x1a7de0, 0x1a9660, 0x1a8960, 0x1a8c40, 0x1a7b20, 0x1a9c30}
HOOKS = {0x1dfab0: 'platform', 0x2d61d0: 'move', 0x1b1110: 'wrap', 0x1b1230: 'drawhook'}
STATES = sorted(OWN | OTHER)
NPAR = 16   # 0 seed, 1 player mask, 2 a Player static, 3 the platform check, 4 hitbox null, 5 frame char, 6 screen
            # wrap, 7 sfx playing, 8 the wrapper's player class

TF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('vel_x', 'i', 0x18), ('vel_y', 'i', 0x1c), ('update_range_x', 'i', 0x20),
      ('update_range_y', 'i', 0x24), ('angle', 'i', 0x28), ('rotation', 'i', 0x30), ('ground_vel', 'i', 0x34),
      ('field_38', 'i', 0x38), ('class_id', 'H', 0x3e), ('active', 'B', 0x54), ('direction', 'B', 0x56),
      ('draw_group', 'B', 0x57), ('draw_fx', 'B', 0x5b), ('visible', 'B', 0x5d), ('state.callback', 'Q', 0x60),
      ('state.timer', 'i', 0x68), ('state.priority', 'B', 0x6f), ('collide.callback', 'Q', 0x70),
      ('collide.timer', 'i', 0x78), ('collide.priority', 'B', 0x7f), ('type', 'i', 0x80),
      ('amplitude_x', 'i', 0x84), ('amplitude_y', 'i', 0x88), ('speed', 'i', 0x8c), ('has_tension', 'i', 0x90),
      ('frame_id', 'B', 0x94), ('collision', 'B', 0x95), ('tile_origin_x', 'i', 0x98),
      ('tile_origin_y', 'i', 0x9c), ('center_x', 'i', 0xa0), ('center_y', 'i', 0xa4), ('draw_x', 'i', 0xa8),
      ('draw_y', 'i', 0xac), ('offset_x', 'i', 0xb0), ('offset_y', 'i', 0xb4), ('stood', 'i', 0xb8),
      ('timer', 'i', 0xbc), ('stood_angle', 'i', 0xc0), ('stood_players', 'B', 0xc4), ('push_l', 'B', 0xc5),
      ('push_r', 'B', 0xc6), ('hitbox.left', 'h', 0xc8), ('hitbox.top', 'h', 0xca), ('hitbox.right', 'h', 0xcc),
      ('hitbox.bottom', 'h', 0xce), ('anim_frame', 'i', 0xd8), ('anim_speed', 'h', 0xe0),
      ('anim_duration', 'H', 0xe4), ('anim_count', 'H', 0xe6), ('anim_loop', 'B', 0xe8), ('child_count', 'i', 0xf0),
      ('chain_dir', 'B', 0xf4)]
CF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('scale_x', 'i', 0x10), ('scale_y', 'i', 0x14), ('update_range_x', 'i', 0x20),
      ('update_range_y', 'i', 0x24), ('class_id', 'H', 0x3e), ('tile_collisions', 'i', 0x48), ('field_78', 'i', 0x78),
      ('field_7c', 'i', 0x7c), ('field_8c', 'i', 0x8c), ('center_x', 'i', 0xa0), ('center_y', 'i', 0xa4)]
PF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('vel_y', 'i', 0x1c), ('on_ground', 'i', 0x50), ('field_e8', 'b', 0xe8),
      ('state', 'Q', 0xf0), ('character', 'i', 0x1a8), ('sidekick', 'i', 0x20c)]
SF = [('class_id', 'H', 0), ('frames', 'H', 4)] + [(f'stood_x[{i}]', 'i', 8 + 8 * i) for i in range(4)] + \
     [(f'stood_y[{i}]', 'i', 0xc + 8 * i) for i in range(4)] + \
     [('sfx_pulley', 'H', 0x34), ('field_48', 'Q', 0x48), ('chain_start', 'B', 0x70), ('offset_x', 'i', 0x74),
      ('offset_y', 'i', 0x78)]
CALLBACKS = [(SELF, 0x60), (SELF, 0x70)] + [(s, 0xf0) for s in range(4)]


def io(fields, var):
    return '\n'.join(f'    F({var}, {n}, 0x{o:x});' for n, _, o in fields)


WRAP = r'''
#include "platform.hpp"
#include <cstring>
#include <initializer_list>
using namespace s3k_platform;
typedef long long i64;
#define F(s, m, off) std::memcpy(dir ? (void*)(b + (off)) : (void*)&(s).m, dir ? (const void*)&(s).m : (const void*)(b + (off)), sizeof((s).m))
static void tio(PlatformEntity& e, unsigned char* b, int dir) {
@TF@
}
static void cio(ChildEntity& e, unsigned char* b, int dir) {
@CF@
}
static void pio(PlatformPlayer& e, unsigned char* b, int dir) {
@PF@
}
static void sio(PlatformStatic& e, unsigned char* b, int dir) {
@SF@
}
static std::uint32_t mix(std::initializer_list<i64> v, int seed) {
    std::uint32_t h = (std::uint32_t)seed;
    for (i64 x : v) h = h * 31u + (std::uint32_t)x;
    return (std::uint32_t)((std::uint64_t)h * 2654435761u);
}
static unsigned char* slotp(unsigned char* ents, int s) { return ents + 0x400 * s; }
struct P { int slot; PlatformPlayer f; };
struct Eng {
    unsigned char* ents; const int* par; const short* hb; i64* log; int nlog;
    PlatformStatic* s; const PlatformContext* c;
    ChildEntity kids[16] = {}; int nkid = 0;
    void add(std::initializer_list<i64> v) { for (i64 x : v) if (nlog < 7990) log[nlog++] = x; }
    int pick(int p, int slot, int seed) { return p == 1 ? 1 : p == 2 ? 0 : p == 3 ? 2 : (int)(mix({slot}, par[0] + seed) >> 31); }
    int cnt(int anim) { return (int)(mix({anim}, par[0] + 9) % 5u); }
    void set_animation(PlatformEntity& e, std::uint16_t frames, std::uint16_t anim, bool force, std::int32_t frame) {
        add({2, frames, anim, force, frame});
        e.anim_frame = frame;
        e.anim_count = (std::uint16_t)cnt(anim);
    }
    int frame_char(PlatformEntity& e) { add({10}); return par[5] ^ (e.anim_frame & 1); }
    const Hitbox* animation_hitbox(PlatformEntity&, int id) {
        add({9, id});
        if (par[4]) return nullptr;
        return reinterpret_cast<const Hitbox*>(hb + 4 * id);
    }
    bool get_hitbox(PlatformEntity& e, int id, Hitbox& out) {
        const Hitbox* h = animation_hitbox(e, id);
        if (h) out = *h;
        return h != nullptr;
    }
    int sin1024(int a) { add({32, a}); return (int)(((unsigned)a * 37u) & 0x7ff) - 0x400; }
    int cos1024(int a) { add({33, a}); return (int)(((unsigned)a * 53u) & 0x7ff) - 0x400; }
    int sin256(int a) { add({34, a}); return (int)(((unsigned)a * 41u) & 0x1ff) - 0x100; }
    int slot_of(const PlatformEntity&) { add({35, 5}); return 5; }
    ChildEntity& child(int slot) {
        add({8, slot});
        ChildEntity& k = kids[nkid++];
        cio(k, slotp(ents, slot), 0);
        k_slot[nkid - 1] = slot;
        return k;
    }
    int k_slot[16] = {};
    void child_done(ChildEntity& k) { cio(k, slotp(ents, k_slot[&k - kids]), 1); }
    void hold_item_box(ChildEntity& k, PlatformEntity&) {
        std::uint64_t m = 0x5e1f; std::memcpy(slotp(ents, k_slot[&k - kids]) + 0x128, &m, 8);
    }
    bool screen_wrap() { add({11}); return par[6] != 0; }
    void draw_hook() { add({12}); }
    bool sfx_playing(std::uint16_t sfx) { add({13, sfx}); return par[7] != 0; }
    void stop_sfx(std::uint16_t sfx) { add({14, sfx}); }
    void process_animation(PlatformEntity&) { add({3}); }
    void draw_sprite(PlatformEntity& e, int x, int y) { add({16, e.anim_frame, x, y, e.direction, e.draw_fx, e.rotation}); }
    void draw_rect(int x, int y, int w, int h, int color, int alpha, int ink, int screen) { add({17, x, y, w, h, color, alpha, ink, screen}); }
    template <class Fn> void for_each_player(Fn f) {
        add({5, par[8]});
        for (int s = 0; s < 4; ++s) if (par[1] >> s & 1) {
            P p{s, {}}; pio(p.f, slotp(ents, s), 0); f(p); pio(p.f, slotp(ents, s), 1);
        }
    }
    PlatformPlayer& fields(P& p) { return p.f; }
    int player_slot(P& p) { add({35, p.slot}); return p.slot; }
    int check_platform(P& p, PlatformEntity& e, const Hitbox* h) {
        add({20, p.slot, h ? 1 : 0, p.f.vel_y});
        int r = pick(par[3], p.slot, 4);
        if (r == 1) p.f.y = e.y - 0x100000;
        return r;
    }
    void move_player(P& p, int dx, int dy) { add({21, p.slot, dx, dy}); p.f.x += dx; p.f.y += dy; }
    void run_state(PlatformEntity& e, std::uint64_t cb) {
        if (cb == kStateFixed) state_fixed(e, *this);
        else if (cb == kStateLinear) state_linear(e, *c, *this);
        else if (cb == kCollisionPlatform) collision_platform(e, *s, *c, *this);
        else add({99, (i64)cb});
    }
};
extern "C" int step(int mode, unsigned char* ents, unsigned char* cst, const int* ctx, const int* par, const short* hb, i64* log) {
    PlatformEntity e; tio(e, slotp(ents, 5), 0);
    PlatformStatic s; sio(s, cst, 0);
    PlatformContext c;
    c.zone_25e = (std::uint8_t)ctx[0]; c.zone_25f = (std::uint8_t)ctx[1]; c.zone_260 = (std::uint8_t)ctx[2];
    c.zone_timer = ctx[3]; c.zone_88c = ctx[4]; c.scene_4c34a8 = ctx[5]; c.floor_mode = (std::uint8_t)ctx[6];
    c.in_editor = ctx[7]; c.entity_slot = (std::uint16_t)ctx[8]; c.scene_state = (std::uint8_t)ctx[9];
    c.item_box_class = (std::uint16_t)ctx[10]; c.spikes_class = (std::uint16_t)ctx[11]; c.has_tall = ctx[12] != 0;
    c.tall_class = (std::uint16_t)ctx[13];
    Eng g{ents, par, hb, log, 0, &s, &c};
    switch (mode) {
        case 0: update(e, s, c, g); break;
        case 1: draw(e, s, c, g); break;
        case 2: create(e, s, c, g); break;
        case 3: static_update(s, c, g); break;
    }
    tio(e, slotp(ents, 5), 1);
    sio(s, cst, 1);
    return g.nlog;
}
'''


def s32(v):
    v &= 0xffffffff
    return v - (1 << 32) if v >> 31 else v


def mix(vals, seed):
    h = seed & 0xffffffff
    for v in vals:
        h = (h * 31 + v) & 0xffffffff
    return (h * 2654435761) & 0xffffffff


def unbase(buf):
    for slot, off in CALLBACKS:
        v = struct.unpack_from('<Q', buf, slot * STRIDE + off)[0]
        if BASE <= v < BASE + 0x10000000:
            struct.pack_into('<Q', buf, slot * STRIDE + off, v - BASE)


class Original:
    def __init__(self, exe):
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_64)
        load(mu, exe)
        for va, size in ((API, 0x1000), (STUBS, 0x1000), (DATA, 0x10000), (ENTS, 0x3000), (RET, 0x1000),
                         (SCENE + 0x4c3000, 0x1000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        mu.mem_map(STACK - 0x10000, 0x20000, UC_PROT_ALL)
        for ptr, va in ((API_PTR, API), (SCENEINFO_PTR, SINFO), (PLAT_PTR, PLSTATIC), (ZONE_PTR, ZSTATIC),
                        (ITEMBOX_PTR, ISTATIC), (SPIKES_PTR, SSTATIC), (SCENE_PTR, SCENE)):
            mu.mem_write(ptr, struct.pack('<Q', va))
        for off in FN:
            mu.mem_write(API + off, struct.pack('<Q', STUBS + off))
            mu.mem_write(STUBS + off, b'\xc3')
        mu.mem_write(RET, b'\xf4')
        mu.hook_add(UC_HOOK_CODE, self.stub, begin=STUBS, end=STUBS + 0xfff)
        for a in list(HOOKS) + sorted(OTHER):
            mu.hook_add(UC_HOOK_CODE, self.hook, begin=BASE + a, end=BASE + a)

    def rd(self, a, f):
        return struct.unpack('<' + f, self.mu.mem_read(a, struct.calcsize(f)))[0]

    def wr(self, a, f, v):
        self.mu.mem_write(a, struct.pack('<' + f, v))

    def ret(self, value):
        mu = self.mu
        rsp = mu.reg_read(UC_X86_REG_RSP)
        mu.reg_write(UC_X86_REG_RIP, self.rd(rsp, 'Q'))
        mu.reg_write(UC_X86_REG_RSP, rsp + 8)
        if value is not None:
            mu.reg_write(UC_X86_REG_RAX, value & 0xffffffffffffffff)

    def slot_of(self, a, limit=NSLOT):
        s = (a - ENTS) // STRIDE
        assert a == ENTS + s * STRIDE and s < limit, hex(a)
        return s

    def pick(self, p, slot, seed):
        return 1 if p == 1 else 0 if p == 2 else 2 if p == 3 else mix([slot], self.par[0] + seed) >> 31

    def hook(self, mu, address, size, _):
        a = address - BASE
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        r8 = mu.reg_read(UC_X86_REG_R8)
        rsp = mu.reg_read(UC_X86_REG_RSP)
        me = ENTS + SELF * STRIDE
        value = None
        name = HOOKS.get(a)
        if name == 'platform':
            assert rdx == me
            slot = self.slot_of(rcx, 4)
            assert r8 in (0, HB), hex(r8)
            self.log += [20, slot, 1 if r8 else 0, self.rd(rcx + 0x1c, 'i')]
            value = self.pick(self.par[3], slot, 4)
            if value == 1:
                self.wr(rcx + 0xc, 'i', s32(self.rd(me + 0xc, 'i') - 0x100000))
        elif name == 'move':
            slot = self.slot_of(rcx, 4)
            r9 = mu.reg_read(UC_X86_REG_R9)
            assert rdx == rcx + 0x138 and r8 == self.rd(rcx + 0x198, 'Q') and r9 == self.rd(rcx + 0x1a0, 'Q')
            assert self.rd(rsp + 0x28, 'Q') == rcx + 0x60
            dx, dy = self.rd(rsp + 0x30, 'i'), self.rd(rsp + 0x34, 'i')
            assert self.rd(rsp + 0x38, 'I') == 0 and self.rd(rsp + 0x40, 'B') == 0 and self.rd(rsp + 0x48, 'Q') == 0
            self.log += [21, slot, dx, dy]
            self.wr(rcx + 8, 'i', s32(self.rd(rcx + 8, 'i') + dx))
            self.wr(rcx + 0xc, 'i', s32(self.rd(rcx + 0xc, 'i') + dy))
        elif name == 'wrap':
            self.log.append(11)
            value = 1 if self.par[6] else 0
        elif name == 'drawhook':
            assert rcx == BASE + 0x1a60a0 and rdx & 0xff == 1
            self.log.append(12)
        else:
            assert rcx == me, hex(rcx)
            self.log += [99, a]
        self.ret(value)

    def stub(self, mu, address, size, _):
        name = FN[address - STUBS]
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        r8, r9 = mu.reg_read(UC_X86_REG_R8), mu.reg_read(UC_X86_REG_R9)
        rsp = mu.reg_read(UC_X86_REG_RSP)
        arg = lambda i, f='i': self.rd(rsp + 0x28 + 8 * i, f)
        par, log = self.par, self.log
        value = None
        me = ENTS + SELF * STRIDE
        if name == 'active':
            cls = rcx & 0xffff
            if self.rd(rdx, 'Q') == 0:
                log += [5, cls]
                self.it = 0
            lst = [ENTS + s * STRIDE for s in range(4) if par[1] >> s & 1] if cls == PLAYER_CLASS and par[2] else []
            if self.it < len(lst):
                self.wr(rdx, 'Q', lst[self.it])
                self.it += 1
                value = 1
            else:
                value = 0
        elif name == 'get':
            slot = rcx & 0xffff
            assert slot < NSLOT, slot
            log += [8, slot]
            value = ENTS + slot * STRIDE
        elif name == 'slot':
            log += [35, self.slot_of(rcx)]
            value = self.slot_of(rcx)
        elif name == 'sin':
            log += [32, s32(rcx)]
            value = ((s32(rcx) * 37) & 0x7ff) - 0x400
        elif name == 'cos':
            log += [33, s32(rcx)]
            value = ((s32(rcx) * 53) & 0x7ff) - 0x400
        elif name == 'sin256':
            log += [34, s32(rcx)]
            value = ((s32(rcx) * 41) & 0x1ff) - 0x100
        elif name == 'rect':
            log += [17, s32(rcx), s32(rdx), s32(r8), s32(r9), arg(0), arg(1), arg(2), arg(3)]
        elif name == 'draw':
            assert rcx == me + 0xd0 and r8 & 0xff == 0
            log += [16, self.rd(me + 0xd8, 'i'), self.rd(rdx, 'i'), self.rd(rdx + 4, 'i'), self.rd(me + 0x56, 'B'),
                    self.rd(me + 0x5b, 'B'), self.rd(me + 0x30, 'i')]
        elif name == 'anim':
            assert r8 == me + 0xd0
            anim, frame = rdx & 0xffff, arg(0)
            log += [2, rcx & 0xffff, anim, 1 if r9 & 0xff else 0, frame]
            self.wr(me + 0xd8, 'i', frame)
            self.wr(me + 0xe6, 'H', mix([anim], par[0] + 9) % 5)
        elif name == 'hitbox':
            assert rcx == me + 0xd0
            log += [9, rdx & 0xff]
            value = 0 if par[4] else HB + 8 * (rdx & 0xff)
        elif name == 'framechar':
            assert rcx == me + 0xd0
            log.append(10)
            value = par[5] ^ (self.rd(me + 0xd8, 'i') & 1)
        elif name == 'process':
            assert rcx == me + 0xd0
            log.append(3)
        elif name == 'playing':
            log += [13, rcx & 0xffff]
            value = 1 if par[7] else 0
        elif name == 'stop':
            log += [14, rcx & 0xffff]
        self.ret(value)

    def run(self, mode, ents, cst, ctx, par, hb):
        mu = self.mu
        self.par, self.log, self.it = par, [], 0
        ents = bytearray(ents)
        for slot, off in CALLBACKS:
            v = struct.unpack_from('<Q', ents, slot * STRIDE + off)[0]
            if v:
                struct.pack_into('<Q', ents, slot * STRIDE + off, v + BASE)
        mu.mem_write(ENTS, bytes(ents))
        mu.mem_write(PLSTATIC, bytes(cst))
        mu.mem_write(HB, struct.pack('<8h', *hb))
        self.wr(PLAYER_PTR, 'Q', PSTATIC if par[2] else 0)
        self.wr(PSTATIC, 'H', PLAYER_CLASS)
        self.wr(ISTATIC, 'H', ctx[10])
        self.wr(SSTATIC, 'H', ctx[11])
        self.wr(TALL_PTR, 'Q', TSTATIC if ctx[12] else 0)
        self.wr(TSTATIC, 'H', ctx[13])
        for o, f, i in ((0x25e, 'B', 0), (0x25f, 'B', 1), (0x260, 'B', 2), (0x14c, 'i', 3), (0x88c, 'i', 4)):
            self.wr(ZSTATIC + o, f, ctx[i])
        self.wr(SCENE + 0x4c34a8, 'i', ctx[5])
        self.wr(SCENE + 0x4c34ac, 'B', ctx[6])
        self.wr(SINFO + 0x2c, 'i', ctx[7])
        self.wr(SINFO + 0x26, 'H', ctx[8])
        self.wr(SINFO + 0x42, 'B', ctx[9])
        self.wr(0x14285ab3c, 'B', 0)
        sp = STACK - 0x100
        self.wr(sp, 'Q', RET)
        mu.reg_write(UC_X86_REG_RSP, sp)
        mu.reg_write(UC_X86_REG_RCX, ENTS + SELF * STRIDE)
        mu.reg_write(UC_X86_REG_RDX, 0)
        mu.emu_start(BASE + ENTRY[mode], RET, count=2000000)
        out = bytearray(mu.mem_read(ENTS, NSLOT * STRIDE))
        unbase(out)
        for s in range(6, NSLOT):
            if struct.unpack_from('<Q', out, s * STRIDE + 0x128)[0] == ENTS + SELF * STRIDE:
                struct.pack_into('<Q', out, s * STRIDE + 0x128, HOLD_MARK)
        return out, bytearray(mu.mem_read(PLSTATIC, 0x80)), self.log


def scenario(r):
    mode = r.choice(MODES + ['update'] * 12 + ['create'] * 6 + ['draw'] * 3)
    ents = bytearray(r.getrandbits(8) for _ in range(NSLOT * STRIDE))
    me = SELF * STRIDE
    put = lambda f, o, v, base=me: struct.pack_into('<' + f, ents, base + o, s32(v) if f == 'i' else v)
    state = r.choice(STATES + [0x1ab8b0, 0x1acb50] * 6 + [0x1ab630] * 3 + [0x1aac50, 0x1aded0, 0x1aad40, 0x1ab950, 0])
    put('Q', 0x60, state)
    put('i', 0x68, r.choice([0, 0, 2]))
    ents[me + 0x6f] = r.choice([0, 0, 0, 1, 0xff])
    put('Q', 0x70, r.choice([0x1a7760] * 6 + [0, 0x1a8050, 0x1a8050, 0x1a78a0]))
    put('i', 0x78, r.choice([0, 0, 2]))
    ents[me + 0x7f] = r.choice([0, 0, 0, 1, 0xff])
    put('H', 0x3e, r.choice([PLAT_CLASS] * 6 + [0]))
    t = r.choice(list(range(0, 23)) + list(range(24, 27)) + [2] * 8 + [0, -1, 0x40])
    if mode == 'draw' and r.random() < 0.3:
        t = r.choice([0x17, 12])
    put('i', 0x80, t)
    for o in (0x84, 0x88):
        put('i', o, r.choice([0, 0x10000, -0x10000, r.randint(-0x400000, 0x400000), r.getrandbits(32)]))
    if r.random() < 0.1:
        put('i', 0x88, r.choice([0x8000, 0xffff, 0x10000, -0x8000]))
    if mode == 'draw':
        put('i', 0x88, r.choice([0, 0x400, 0x800, 0x1000, r.randint(-0x1000, 0x8000)]))
    put('i', 0x8c, r.choice([0, 1, -1, 2, r.randint(-8, 8), r.getrandbits(32)]))
    put('i', 0x90, r.choice([0, 1, 1, 2]))
    put('i', 0x28, r.choice([0, 0, 0x40, -0x40, r.getrandbits(32)]))
    ents[me + 0x94] = r.choice([0, 1, 2, 3, 5, 9, r.getrandbits(8)])
    ents[me + 0x95] = r.choice(list(range(24)) + [0] * 8 + [4, 0xff])
    put('i', 0xb8, r.choice([0, 1, 1, 2]))
    put('i', 0xbc, r.choice([0, 0, 1, 30, r.randint(-5, 50)]))
    put('i', 0xc0, r.choice([0, 4, 0x3c, 0x40, 0x44, -4, r.randint(-0x100, 0x100)]))
    ents[me + 0xc4] = r.getrandbits(8)
    put('H', 0xe4, r.choice([0, 0, 1, 4, r.getrandbits(16)]))
    put('h', 0xe0, r.choice([0, 1, -1, r.randint(-0x8000, 0x7fff)]))
    put('H', 0xe6, r.choice([0, 1, 4, r.getrandbits(16)]))
    put('i', 0xf0, r.choice([0] * 6 + [1, 2, 3, 4, -1]))
    ents[me + 0xf4] = r.choice([0, 0, 1])
    x, y = r.randint(0, 0x20000000), r.randint(0, 0x20000000)
    for o, v in ((0x8, x), (0xc, y), (0xa0, x), (0xa4, y), (0xa8, x), (0xac, y)):
        if r.random() < 0.7:
            put('i', o, v + r.choice([0, 0, r.randint(-0x400000, 0x400000)]))
    for s in range(4):
        put('i', 0x8, x + r.randint(-0x200000, 0x200000), s * STRIDE)
        put('i', 0xc, y + r.randint(-0x200000, 0x200000), s * STRIDE)
        put('i', 0x50, r.choice([0, 1, 1, 1]), s * STRIDE)
        ents[s * STRIDE + 0xe8] = r.choice([0, 0, 1, 4, 5, 0x80, r.getrandbits(8)])
        put('Q', 0xf0, r.choice([0, 0x1e7c10, 0x1e7c10, 0x1e43f0]), s * STRIDE)
        put('i', 0x1a8, r.choice([0, 0x10, 0x10, 1]), s * STRIDE)
        put('i', 0x20c, r.choice([0, 0, 1]), s * STRIDE)
        put('i', 0x1c, r.choice([0, 0x10000, -0x10000, r.randint(-0x80000, 0x80000)]), s * STRIDE)
    for s in range(6, NSLOT):
        put('H', 0x3e, r.choice([ITEMBOX_CLASS, SPIKES_CLASS, PLAT_CLASS, TALL_CLASS, 0x55]), s * STRIDE)
        put('i', 0x14, r.choice([0, 0, r.getrandbits(32)]), s * STRIDE)
        put('i', 0xc, y + r.randint(-0x2000000, 0x2000000), s * STRIDE)
        put('i', 0x8c, r.choice([0, 8, r.randint(-0x100, 0x100)]), s * STRIDE)
    cst = bytearray(r.getrandbits(8) for _ in range(0x80))
    struct.pack_into('<H', cst, 0, PLAT_CLASS)
    struct.pack_into('<H', cst, 4, r.choice([0x22, 0x22, 0xffff]))
    struct.pack_into('<H', cst, 0x34, r.choice([0, 0x41]))
    for i in range(4):
        if r.random() < 0.5:
            struct.pack_into('<i', cst, 8 + 8 * i, 0)
    ctx = [r.getrandbits(8), r.getrandbits(8), r.getrandbits(8), r.choice([0, r.getrandbits(31), -r.getrandbits(31)]),
           r.choice([0, 1, 1, 2]), r.choice([0, 2, 2, 1]), r.choice([0, 0, 2]), r.choice([0, 0, 0, 1, 2]),
           5, r.choice([0, 3, 3, 1]), ITEMBOX_CLASS, SPIKES_CLASS,
           r.choice([0, 1]), TALL_CLASS]
    par = [0] * NPAR
    par[0] = r.getrandbits(31)
    par[1] = r.choice([0, 1, 3, 0xf, r.getrandbits(4)])
    par[2] = r.choice([0, 1, 1, 1])
    par[3] = r.choice([0, 1, 1, 2, 3])
    par[4] = r.choice([0, 0, 0, 1])
    par[5] = r.choice([0x31, 0x32, 0x33, 0x34, 0x30, 0x35, 0])
    par[6] = r.choice([0, 0, 1])
    par[7] = r.choice([0, 1])
    hb = [r.randint(-64, 64) for _ in range(8)]
    return mode, ents, cst, ctx, par, hb


def fields_of(buf, base, fields):
    return [struct.unpack_from('<' + f, buf, base + o)[0] for _, f, o in fields]


def main(exe, iterations=20000):
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'w.cpp'
        src.write_text(WRAP.replace('@TF@', io(TF, 'e')).replace('@CF@', io(CF, 'e')).replace('@PF@', io(PF, 'e'))
                       .replace('@SF@', io(SF, 'e')))
        lib = Path(tmp) / 'w.so'
        subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', f'-I{ROOT}',
                        str(src), '-o', str(lib)], check=True)
        dll = ctypes.CDLL(str(lib))
        orig = Original(exe)
        r = random.Random(0x504c4154)
        bad = {m: 0 for m in MODES}
        runs = {m: 0 for m in MODES}
        for it in range(iterations):
            mode, ents, cst, ctx, par, hb = scenario(r)
            runs[mode] += 1
            try:
                oe, ocs, olog = orig.run(mode, ents, cst, ctx, par, hb)
            except Exception:
                print('CRASH', it, mode, hex(orig.mu.reg_read(UC_X86_REG_RIP)), ctx, par)
                raise
            gents = bytearray(ents)
            ge = (ctypes.c_ubyte * len(gents)).from_buffer(gents)
            gc = (ctypes.c_ubyte * 0x80).from_buffer_copy(cst)
            log = (ctypes.c_longlong * 8000)()
            gpar = list(par)
            gpar[8] = PLAYER_CLASS if par[2] else 0
            if not par[2]:
                gpar[1] = 0
            nl = dll.step(MODES.index(mode), ge, gc, (ctypes.c_int * 14)(*ctx), (ctypes.c_int * NPAR)(*gpar),
                          (ctypes.c_short * 8)(*hb), log)
            glog = list(log[:nl])
            unbase(gents)
            diffs = []
            groups = [('platform', SELF, TF)] + [(f'player{s}', s, PF) for s in range(4)] + \
                     [(f'child{s}', s, CF + [('parent', 'Q', 0x128)]) for s in range(6, NSLOT)]
            for name, slot, fl in groups:
                a, b = fields_of(oe, slot * STRIDE, fl), fields_of(bytes(gents), slot * STRIDE, fl)
                if a != b:
                    diffs.append((name, [(n, x, y) for (n, _, _), x, y in zip(fl, a, b) if x != y]))
            if fields_of(ocs, 0, SF) != fields_of(bytes(gc), 0, SF):
                diffs.append(('static', [(n, x, y) for (n, _, _), x, y in zip(SF, fields_of(ocs, 0, SF),
                                                                              fields_of(bytes(gc), 0, SF)) if x != y]))
            if olog != glog:
                n = next((k for k, (x, y) in enumerate(zip(olog, glog)) if x != y), min(len(olog), len(glog)))
                diffs.append(('calls', n, olog[max(0, n - 6):n + 10], glog[max(0, n - 6):n + 10]))
            if diffs:
                bad[mode] += 1
                if sum(bad.values()) <= 10:
                    t = struct.unpack_from('<i', ents, SELF * STRIDE + 0x80)[0]
                    print('MISMATCH', it, mode, 'type', t, diffs[:3], ctx, par[:9])
        for m in MODES:
            print(f'{m}: {runs[m] - bad[m]}/{runs[m]} identical')
        total = iterations - sum(bad.values())
        print(f'{total}/{iterations} identical')
        return 0 if total == iterations else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000))
