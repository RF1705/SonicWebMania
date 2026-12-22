#!/usr/bin/env python3
"""Differential check of starpost.hpp against the StarPost object of SonicOrigins.exe.

Runs every function of the object in the Unicorn emulator: Create 0x1f9b80, the Update 0x108c90 (State_Idle 0x1fb370,
State_Spinning 0x1fb3d0), Draw 0x1f9d40, StaticUpdate 0x1fb520, StageLoad 0x1fa7a0, the static's initialiser 0x1f9990,
ResetStarPosts 0x1fa650, CheckCollisions 0x1f9fc0, CheckBonusStageEntry 0x1f9a10 and Serialize 0x1fa720, on random
players (slots 0..3) and posts (slots 4..23), a random static, SaveGame slot, scene, SceneInfo, Zone, Player, AIZSetup
and SPZSetup statics. Stubs: the engine calls (the active iterator +0x18, the all-entities iterator +0x20,
SetEditableVar +0x30, GetEntity +0x38, GetEntitySlot +0x40, ResetEntityPtr +0x60, SetScene +0xa8, +0xb0, LoadScene
+0xd0, Sin1024/Cos1024 +0x108/+0x110, Sin512/Cos512 +0x130/+0x138, DrawSprite +0x2e8, LoadSpriteAnimation +0x378,
SetSpriteAnimation +0x388, ProcessAnimation +0x3c8, GetSfx +0x4c8, PlaySfx +0x4d0, the statistics callback +0x608) and
the routines of other objects (Player_CheckCollisionTouch 0x1dff50, DebugMode_AddObject 0x1c6c70, the SaveGame's
0x1f1320, 0x1f1170, 0x1f27a0, 0x1f08b0 and 0x1400f0ca0, the bonus stages' entries 0x1fd400, 0x1fd300, 0x1fd2a0).
Every field of the players, the posts, the statics, the save slot and the scene and the order and arguments of all
calls are compared with the core. The executable is read locally and never committed.

    python3 diff_starpost.py /path/to/SonicOrigins.exe [iterations]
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
STATIC_PTR, SAVEGAME_PTR, PLAYER_PTR, ZONE_PTR, AIZ_PTR, SPZ_PTR = (0x143db5c28, 0x143db5a10, 0x143db5958,
                                                                  0x143db5ce0, 0x143db7990, 0x143db8908)
ENTRY = {'create': 0x1f9b80, 'update': 0x108c90, 'draw': 0x1f9d40, 'static_update': 0x1fb520, 'load': 0x1fa7a0,
         'init': 0x1f9980, 'reset': 0x1fa650, 'collisions': 0x1f9fc0, 'bonus': 0x1f9a10, 'serialize': 0x1fa720}
MODES = list(ENTRY)
API, STUBS, DATA, ENTS, STACK, RET = 0x310000000, 0x320000000, 0x330000000, 0x340000000, 0x7ff00000, 0x370000000
SINFO, XSTATIC, SAVEGAME, SAVE, PSTATIC, ZSTATIC, AIZ, SPZ = (DATA, DATA + 0x1000, DATA + 0x2000, DATA + 0x3000,
                                                             DATA + 0x4000, DATA + 0x6000, DATA + 0x7000,
                                                             DATA + 0x8000)
SCENE = 0x380000000
NSLOT, STRIDE = 24, 0x400
PLAYERS, POSTS = range(0, 4), range(4, 24)
FN = {0x18: 'active', 0x20: 'all', 0x30: 'var', 0x38: 'get', 0x40: 'slot', 0x60: 'reset', 0xa8: 'set_scene',
      0xb0: 'b0', 0xd0: 'load_scene', 0x108: 'sin1024', 0x110: 'cos1024', 0x130: 'sin512', 0x138: 'cos512',
      0x2e8: 'draw', 0x378: 'frames', 0x388: 'anim', 0x3c8: 'process', 0x4c8: 'sfx', 0x4d0: 'play', 0x608: 'stat'}
HOOKS = {0x1dff50: 'touch', 0x1c6c70: 'debug_add', 0x1f1320: 'save_progress', 0x1f1170: 'load_progress',
         0x1f27a0: 'store_for_bonus', 0x1f08b0: 'store_globals', 0xf0ca0: 'save_check', 0x1fd400: 'bonus',
         0x1fd300: 'bonus', 0x1fd2a0: 'bonus'}
STATES = [0x1fb370, 0x1fb3d0]
ANIMATORS = {0xa0: 0, 0xc0: 1, 0xe0: 2}

EF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('range_x', 'i', 0x20), ('range_y', 'i', 0x24), ('angle', 'i', 0x28),
      ('active', 'B', 0x54), ('direction', 'B', 0x56), ('draw_group', 'B', 0x57), ('visible', 'B', 0x5d),
      ('state.callback', 'Q', 0x60), ('state.timer', 'i', 0x68), ('state.priority', 'B', 0x6f), ('id', 'i', 0x70),
      ('vs_remove', 'i', 0x74), ('ball_speed', 'i', 0x78), ('turns', 'i', 0x7c), ('star_timer', 'i', 0x80),
      ('bonus_stage', 'i', 0x84), ('star_angle_x', 'i', 0x88), ('star_angle_y', 'i', 0x8c),
      ('star_radius', 'i', 0x90), ('ball_x', 'i', 0x94), ('ball_y', 'i', 0x98), ('ball_anim_speed', 'h', 0xd0),
      ('star_frame', 'i', 0xe8), ('bonus_left', 'h', 0x100), ('bonus_top', 'h', 0x102), ('bonus_right', 'h', 0x104),
      ('bonus_bottom', 'h', 0x106), ('interactions', 'B', 0x108)]
PF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('velocity_x', 'i', 0x18), ('ground_vel', 'i', 0x34),
      ('on_ground', 'i', 0x50), ('direction', 'B', 0x56), ('rings', 'i', 0xd0), ('sidekick', 'i', 0x20c),
      ('stat_390', 'i', 0x390), ('stat_394', 'i', 0x394), ('stat_398', 'i', 0x398), ('stat_39c', 'B', 0x39c),
      ('stat_39d', 'B', 0x39d), ('stat_39e', 'B', 0x39e), ('stat_39f', 'B', 0x39f), ('stat_3a0', 'B', 0x3a0),
      ('stat_3a1', 'B', 0x3a1)]
VF = [('lives', 'i', 0xc8), ('post_id', 'B', 0x174), ('aiz_flag', 'B', 0x178), ('minutes', 'B', 0x198),
      ('seconds', 'B', 0x199), ('rings', 'i', 0x19c), ('field_1a0', 'i', 0x1a0), ('shield', 'B', 0x1a4),
      ('direction', 'B', 0x1a5)]
ZF = [('f18d', 'B', 0x18d), ('f1ba', 'B', 0x1ba), ('f1be', 'B', 0x1be), ('f1c2', 'B', 0x1c2), ('f1b8', 'H', 0x1b8),
      ('f1c0', 'H', 0x1c0)]
# The scene's fields: (name, where, offset, format).
CF = [('in_editor', 'si', 0x2c, 'i'), ('entity_slot', 'si', 0x26, 'H'), ('list_pos', 'si', 0x24, 'H'),
      ('category', 'si', 0x40, 'B'), ('ms', 'si', 0x44, 'B'), ('seconds', 'si', 0x45, 'B'),
      ('minutes', 'si', 0x46, 'B'), ('game_mode', 'sc', 0, 'i'), ('field_0c', 'sc', 0xc, 'i'),
      ('ring_style', 'sc', 0x4c3404, 'i'), ('bonus_kind', 'sc', 0x4c340c, 'i'), ('aiz_flag', 'sc', 0x4c3418, 'i'),
      ('aiz_start', 'sc', 0x4c34a0, 'H'), ('competition', 'sc', 0x4c34dc, 'i'), ('mode_3510', 'sc', 0x4c3510, 'i'),
      ('suppress_music', 'sc', 0xb2cb0, 'i'), ('bonus_taken', 'sc', 0xc32d0, 'i'), ('field_c3348', 'sc', 0xc3348, 'i'),
      ('time_capped', 'sc', 0xc3350, 'i'), ('restart_minutes', 'sc', 0xc33a8, 'i'), ('restart_seconds', 'sc', 0xc33ac, 'i'),
      ('restart_ms', 'sc', 0xc33b0, 'i'), ('zone_draw_group', 'zs', 0x25e, 'B'), ('zone_4', 'zs', 4, 'i'),
      ('player_count', 'ps', 0x1170, 'i'), ('saved_rings', 'ps', 0x1224, 'i'), ('saved_1228', 'ps', 0x1228, 'i'),
      ('saved_flags', 'ps', 0x122c, 'i'), ('saved_lives', 'ps', 0x1234, 'i')]
CF += [(f'leader_x[{i}]', 'ps', 0x118c + 8 * i, 'i') for i in range(16)]
CF += [(f'leader_y[{i}]', 'ps', 0x1190 + 8 * i, 'i') for i in range(16)]
WHERE = {'si': SINFO, 'sc': SCENE, 'zs': ZSTATIC, 'ps': PSTATIC}
NPAR = 48
# par: 0 self slot, 1 p0 null, 2 save_check, 3 stat callback, 4 aiz, 5 spz, 6..9 trig keys, 10 touch count,
# 11..18 touch results, 19 active count, 20..23 active players, 24 post count, 25..44 posts


def io(fields, var):
    return '\n'.join(f'    F({var}, {n}, 0x{o:x});' for n, f, o in fields)


WRAP = r'''
#include "starpost.hpp"
#include <cstring>
#include <initializer_list>
using namespace s3k_starpost;
typedef long long i64;
#define F(s, m, off) std::memcpy(dir ? (void*)(b + (off)) : (void*)&(s).m, dir ? (const void*)&(s).m : (const void*)(b + (off)), sizeof((s).m))
static void eio(StarPostEntity& e, unsigned char* b, int dir) {
%s
}
static void pio(StarPostPlayer& e, unsigned char* b, int dir) {
%s
}
static void vio(StarPostSave& e, unsigned char* b, int dir) {
%s
}
static void zio(StarPostSpz& e, unsigned char* b, int dir) {
%s
}
static void sio(StarPostStatic& e, unsigned char* b, int dir) {
    F(e, class_id, 0); F(e, loaded, 2); F(e, hitbox.left, 4); F(e, hitbox.top, 6); F(e, hitbox.right, 8);
    F(e, hitbox.bottom, 0xa); F(e, spun_ten, 0xc);
    for (int i = 0; i < 4; ++i) { F(e, pos_x[i], 0x10 + 8 * i); F(e, pos_y[i], 0x14 + 8 * i); F(e, dirs[i], 0x30 + i);
                                  F(e, post_ids[i], 0x34 + 2 * i); }
    F(e, stored_minutes, 0x3c); F(e, stored_seconds, 0x3d); F(e, stored_ms, 0x3e); F(e, interactable, 0x3f);
    F(e, frames, 0x40); F(e, sfx_starpost, 0x42); F(e, sfx_warp, 0x44); F(e, frame_count, 0x48);
    for (int i = 0; i < 9; ++i) F(e, stats[i], 0x4c + 4 * i);
}
static std::uint32_t U(std::int32_t v) { return (std::uint32_t)v; }
static int trig(int a, int k) { return (int)((U(a) * 7u + U(k)) %% 2001u) - 1000; }
struct Eng {
    StarPostEntity* posts; StarPostPlayer* players; StarPostSave* save_; StarPostSpz* spz_; const int* par;
    i64* log; int nlog; int touches;
    void add(std::initializer_list<i64> v) { for (i64 x : v) log[nlog++] = x; }
    int slot(const StarPostEntity& e) { return (int)(&e - posts); }
    int pslot(const StarPostPlayer* p) { return p ? (int)(p - players) : -1; }
    void reset_self(StarPostEntity& e) { add({1, slot(e)}); }
    void set_animation(StarPostEntity& e, int which, std::uint16_t frames, std::uint16_t anim, bool force, std::int32_t frame) {
        add({2, slot(e), which, frames, anim, force, frame});
        if (which == kBall) e.ball_anim_speed = (std::int16_t)(anim * 7 + (frames & 0xff));
        if (which == kStars) e.star_frame = frame;
    }
    void process_animation(StarPostEntity& e, int which) { add({3, slot(e), which}); }
    void draw_sprite(StarPostEntity& e, int which, std::int32_t x, std::int32_t y) { add({4, slot(e), which, x, y}); }
    std::int32_t sin1024(std::int32_t a) { return trig(a, par[6]); }
    std::int32_t cos1024(std::int32_t a) { return trig(a, par[7]); }
    std::int32_t sin512(std::int32_t a) { return trig(a, par[8]); }
    std::int32_t cos512(std::int32_t a) { return trig(a, par[9]); }
    template <class Fn> void for_each_player(Fn f) {
        add({5});
        for (int i = 0; i < par[19]; ++i) f(players[par[20 + i]]);
    }
    template <class Fn> void for_each_post(Fn f) {
        add({6});
        for (int i = 0; i < par[24]; ++i) f(posts[par[25 + i]]);
    }
    std::uint16_t slot_of(const StarPostPlayer& p) { return (std::uint16_t)pslot(&p); }
    std::uint16_t post_slot(const StarPostEntity& e) { return (std::uint16_t)slot(e); }
    StarPostPlayer* player(std::uint16_t s) { return (s == 0 && par[1]) ? nullptr : &players[s]; }
    StarPostEntity& post(std::uint16_t s) { return posts[s]; }
    int touch(StarPostPlayer* p, StarPostEntity& e, const Hitbox& h) {
        add({7, pslot(p), slot(e), h.left, h.top, h.right, h.bottom});
        return par[11 + (touches++ %% 8)];
    }
    void store_for_bonus() { add({8}); }
    void play_sfx(std::uint16_t sfx, int loop, int prio) { add({9, sfx, loop, prio}); }
    void api_b0(int v) { add({10, v}); }
    void bonus_stage(std::uint64_t entry) { add({11, (i64)entry}); }
    void stat(int code) { if (par[3]) add({12, code}); }
    StarPostSpz* spz() { return par[5] ? spz_ : nullptr; }
    StarPostSave& save() { return *save_; }
    void save_progress() { add({13}); }
    bool save_check() { add({14}); return par[2] != 0; }
    void store_globals() { add({15}); }
    void load_progress() { add({16}); }
    bool aiz_setup() { return par[4] != 0; }
    void set_scene(const char* cat, const char* name) { add({17, (i64)std::strlen(cat), (i64)std::strlen(name)}); }
    void load_scene() { add({18}); }
    std::uint16_t load_frames(const char* path) { add({19, (i64)std::strlen(path), path[0]}); return 0x77; }
    void debug_add(std::uint16_t cls) { add({20, cls}); }
    std::uint16_t get_sfx(const char* path) { add({21, (i64)std::strlen(path)}); return (std::uint16_t)(0x30 + std::strlen(path)); }
};
extern "C" int step(int mode, unsigned char* ents, unsigned char* st, unsigned char* save, unsigned char* spz,
                    int* sc, const int* par, i64* log) {
    static StarPostEntity posts[%d];
    static StarPostPlayer players[%d];
    for (int i = 0; i < %d; ++i) { posts[i] = StarPostEntity{}; players[i] = StarPostPlayer{};
        if (i >= 4) eio(posts[i], ents + i * 0x400, 0); else pio(players[i], ents + i * 0x400, 0); }
    StarPostStatic s; sio(s, st, 0);
    StarPostSave v; vio(v, save, 0);
    StarPostSpz z; zio(z, spz, 0);
    StarPostScene c;
%s
    Eng g{ posts, players, &v, &z, par, log, 0, 0 };
    StarPostEntity& self = posts[par[0]];
    switch (mode) {
        case 0: create(self, s, c, g); break;
        case 1: update(self, s, c, g); break;
        case 2: draw(self, g); break;
        case 3: static_update(s, c, g); break;
        case 4: stage_load(s, c, g); break;
        case 5: std::memset(st, 0, 0x70); static_init(s); break;
        case 6: reset_star_posts(s, c); break;
        case 7: check_collisions(self, s, c, g); break;
        case 8: check_bonus_stage_entry(self, s, c, g); break;
        case 9: g.add({22, 5, 2, s.class_id, 0x70}); g.add({22, 0, 9, s.class_id, 0x56}); g.add({22, 7, 8, s.class_id, 0x74}); break;
    }
    for (int i = 0; i < %d; ++i) { if (i >= 4) eio(posts[i], ents + i * 0x400, 1); else pio(players[i], ents + i * 0x400, 1); }
    sio(s, st, 1); vio(v, save, 1); zio(z, spz, 1);
%s
    return g.nlog;
}
'''


def scene_io():
    rd, wr = [], []
    for i, (name, _, _, _) in enumerate(CF):
        rd.append(f'    c.{name} = sc[{i}];')
        wr.append(f'    sc[{i}] = (int)c.{name};')
    return '\n'.join(rd), '\n'.join(wr)


def wrap():
    rd, wr = scene_io()
    return WRAP % (io(EF, 'e'), io(PF, 'e'), io(VF, 'e'), io(ZF, 'e'), NSLOT, NSLOT, NSLOT, rd, NSLOT, wr)


def s32(v):
    v &= 0xffffffff
    return v - (1 << 32) if v >> 31 else v


def s16(v):
    v &= 0xffff
    return v - (1 << 16) if v >> 15 else v


def trig(a, k):
    return ((a * 7 + k) & 0xffffffff) % 2001 - 1000


class Original:
    def __init__(self, exe):
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_64)
        load(mu, exe)
        for va, size in ((API, 0x1000), (STUBS, 0x1000), (DATA, 0x9000), (ENTS, NSLOT * STRIDE), (RET, 0x1000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        mu.mem_map(STACK - 0x10000, 0x20000, UC_PROT_ALL)
        mu.mem_map(SCENE, 0x4c4000, UC_PROT_ALL)
        for ptr, va in ((API_PTR, API), (SCENEINFO_PTR, SINFO), (STATIC_PTR, XSTATIC), (SCENE_PTR, SCENE),
                        (SAVEGAME_PTR, SAVEGAME), (PLAYER_PTR, PSTATIC), (ZONE_PTR, ZSTATIC)):
            mu.mem_write(ptr, struct.pack('<Q', va))
        self.wr(SAVEGAME + 0x28, 'Q', SAVE)
        for off in FN:
            mu.mem_write(API + off, struct.pack('<Q', STUBS + off))
            mu.mem_write(STUBS + off, b'\xc3')
        mu.mem_write(RET, b'\xf4')
        mu.hook_add(UC_HOOK_CODE, self.stub, begin=STUBS, end=STUBS + 0xfff)
        for rva in HOOKS:
            mu.hook_add(UC_HOOK_CODE, self.hook, begin=BASE + rva, end=BASE + rva)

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

    def slot(self, a, base=0):
        a -= base
        assert ENTS <= a < ENTS + NSLOT * STRIDE and (a - ENTS) % STRIDE == 0, hex(a)
        return (a - ENTS) // STRIDE

    def animator(self, a):
        off = (a - ENTS) % STRIDE
        return (a - ENTS) // STRIDE, ANIMATORS[off]

    def string(self, a):
        return bytes(self.mu.mem_read(a, 64)).split(b'\0')[0]

    def hook(self, mu, address, size, _):
        name = HOOKS[address - BASE]
        rcx, rdx, r8 = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX), mu.reg_read(UC_X86_REG_R8)
        log, par = self.log, self.par
        value = None
        if name == 'touch':
            p = -1 if rcx == 0 else self.slot(rcx)
            log += [7, p, self.slot(rdx)] + [s16(self.rd(r8 + 2 * i, 'H')) for i in range(4)]
            value = par[11 + self.touches % 8]
            self.touches += 1
        elif name == 'debug_add':
            log += [20, rcx & 0xffff]
        elif name == 'save_progress':
            log.append(13)
        elif name == 'load_progress':
            log.append(16)
        elif name == 'store_for_bonus':
            log.append(8)
        elif name == 'store_globals':
            log.append(15)
        elif name == 'save_check':
            assert rcx == SAVE
            log.append(14)
            value = 1 if par[2] else 0
        elif name == 'bonus':
            log += [11, address - BASE]
        self.ret(value)

    def stub(self, mu, address, size, _):
        name = FN[address - STUBS]
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        r8, r9 = mu.reg_read(UC_X86_REG_R8), mu.reg_read(UC_X86_REG_R9)
        rsp = mu.reg_read(UC_X86_REG_RSP)
        par, log = self.par, self.log
        value = None
        if name in ('active', 'all'):
            it = self.rd(rdx, 'Q')
            if it == 0:
                log.append(5 if name == 'active' else 6)
                self.iters[rdx] = 0
            i = self.iters[rdx]
            if name == 'active':
                count, base = par[19], 20
            else:
                count, base = par[24], 25
            if i < count:
                self.wr(rdx, 'Q', ENTS + par[base + i] * STRIDE)
                self.iters[rdx] = i + 1
                value = 1
            else:
                value = 0
        elif name == 'get':
            s = rcx & 0xffff
            value = 0 if (s == 0 and par[1]) else ENTS + s * STRIDE
        elif name == 'slot':
            value = self.slot(rcx)
        elif name == 'reset':
            assert rdx & 0xffff == 0 and r8 == 0
            log += [1, self.slot(rcx)]
        elif name in ('sin1024', 'cos1024', 'sin512', 'cos512'):
            k = par[6 + ['sin1024', 'cos1024', 'sin512', 'cos512'].index(name)]
            value = trig(s32(rcx), k)
        elif name == 'draw':
            assert r8 & 0xff == 0
            s, w = self.animator(rcx)
            log += [4, s, w, self.rd(rdx, 'i'), self.rd(rdx + 4, 'i')]
        elif name == 'anim':
            s, w = self.animator(r8)
            frame = self.rd(rsp + 0x28, 'i')
            log += [2, s, w, rcx & 0xffff, rdx & 0xffff, 1 if r9 & 0xff else 0, frame]
            if w == 1:
                self.wr(r8 + 0x10, 'h', s16((rdx & 0xffff) * 7 + (rcx & 0xff)))
            if w == 2:
                self.wr(r8 + 8, 'i', frame)
        elif name == 'process':
            s, w = self.animator(rcx)
            log += [3, s, w]
        elif name == 'frames':
            assert rdx & 0xff == 2
            p = self.string(rcx)
            log += [19, len(p), p[0]]
            value = 0x77
        elif name == 'sfx':
            p = self.string(rcx)
            log += [21, len(p)]
            value = 0x30 + len(p)
        elif name == 'play':
            log += [9, rcx & 0xffff, s32(rdx), r8 & 0xff]
        elif name == 'b0':
            log += [10, rcx & 0xff]
        elif name == 'stat':
            assert par[3]
            log += [12, s32(rcx)]
        elif name == 'set_scene':
            log += [17, len(self.string(rcx)), len(self.string(rdx))]
        elif name == 'load_scene':
            log.append(18)
        elif name == 'var':
            log += [22, rcx & 0xff, len(self.string(rdx)), r8 & 0xffff, r9 & 0xffffffff]
        self.ret(value)

    def run(self, mode, ents, st, save, spz, sc, par):
        mu = self.mu
        self.par, self.log, self.touches, self.iters = par, [], 0, {}
        mu.mem_write(ENTS, bytes(ents))
        mu.mem_write(XSTATIC, bytes(st))
        mu.mem_write(SAVE, bytes(save))
        mu.mem_write(SPZ, bytes(spz))
        for (name, where, off, f), v in zip(CF, sc):
            self.wr(WHERE[where] + off, f, v & ((1 << (8 * struct.calcsize(f))) - 1) if f in 'BH' else v)
        self.wr(API + 0x608, 'Q', STUBS + 0x608 if par[3] else 0)
        self.wr(AIZ_PTR, 'Q', AIZ if par[4] else 0)
        self.wr(SPZ_PTR, 'Q', SPZ if par[5] else 0)
        self_ptr = ENTS + par[0] * STRIDE
        self.wr(SINFO, 'Q', self_ptr)
        sp = STACK - 0x100
        self.wr(sp, 'Q', RET)
        mu.reg_write(UC_X86_REG_RSP, sp)
        mu.reg_write(UC_X86_REG_RCX, XSTATIC if mode == 'init' else self_ptr)
        mu.emu_start(BASE + ENTRY[mode], RET, count=2000000)
        out_sc = []
        for name, where, off, f in CF:
            v = self.rd(WHERE[where] + off, f)
            out_sc.append(s32(v) if f == 'i' else v)
        return (bytearray(mu.mem_read(ENTS, NSLOT * STRIDE)), bytearray(mu.mem_read(XSTATIC, 0x70)),
                bytearray(mu.mem_read(SAVE, 0x200)), bytearray(mu.mem_read(SPZ, 0x200)), out_sc, self.log)


def scenario(r):
    mode = r.choice(MODES + ['update', 'collisions', 'load', 'bonus'] * 4 + ['draw', 'create', 'static_update'] * 2)
    ents = bytearray(r.getrandbits(8) for _ in range(NSLOT * STRIDE))
    ids = r.choice([[0, 1, 2, 3, 4, 5], [1, 2, 3], [0, 7, -1, 300]])
    for slot in POSTS:
        b = slot * STRIDE
        struct.pack_into('<Q', ents, b + 0x60, r.choice([0] + STATES * 3))
        struct.pack_into('<i', ents, b + 0x68, r.choice([0, 0, 1, 3]))
        ents[b + 0x6f] = r.choice([0, 0, 0, 1, 0xff])
        struct.pack_into('<i', ents, b + 0x70, r.choice(ids))
        struct.pack_into('<i', ents, b + 0x74, r.choice([0, 1]))
        struct.pack_into('<i', ents, b + 0x78, r.choice([0, 0x40, -0x40, 0x20, -0x20, 0x28, -0x28, 0x21, -0x21,
                                                         r.randint(-0x300, 0x300)]))
        struct.pack_into('<i', ents, b + 0x28, r.choice([0x100, 0x4f0, 0x500, 0x4c0, -0x2f0, -0x300, -0x2c0,
                                                         r.randint(-0x800, 0x800)]))
        if r.random() < 0.3:
            # The angle the ball speed brings to a turn exactly.
            speed = struct.unpack_from('<i', ents, b + 0x78)[0]
            target = r.choice([0x500, -0x300]) + r.choice([0, 0, 1, -1])
            struct.pack_into('<i', ents, b + 0x28, target - speed)
        struct.pack_into('<i', ents, b + 0x7c, r.choice([0, 1, 2, 9, 10, 11]))
        struct.pack_into('<i', ents, b + 0x80, r.choice([0, 0x3b, 0x3c, 0x3d, 0x7f, 0x80, 0x1d8, 0x1d9, 0x257, 0x258,
                                                         r.randint(-5, 0x300)]))
        struct.pack_into('<i', ents, b + 0x84, r.choice([0, 0, 1, 2, 3, 4, -1]))
        struct.pack_into('<i', ents, b + 0x88, r.randint(-0x400, 0x400))
        struct.pack_into('<i', ents, b + 0x8c, r.randint(-0x400, 0x400))
        struct.pack_into('<i', ents, b + 0x90, r.choice([0, 1, 40, 0x7f, r.randint(-0x100, 0x100)]))
        ents[b + 0x108] = r.choice([0, 0, 1, 2, 3, 7, 0xf, 0xff])
    for slot in PLAYERS:
        b = slot * STRIDE
        struct.pack_into('<i', ents, b + 0x20c, r.choice([0, 0, 0, 1, 2]))
        struct.pack_into('<i', ents, b + 0x50, r.choice([0, 1, 1, 2]))
        for o in (0x18, 0x34):
            struct.pack_into('<i', ents, b + o, r.choice([0, 0x10000, -0x10000, 0x60000, -0x60000, 0x20000,
                                                          -0x20000, r.randint(-0x200000, 0x200000)]))
        struct.pack_into('<i', ents, b + 0xd0, r.choice([0, 19, 20, 24, 25, 34, 35, 49, 50, 64, 65, 80, 95, 200, -5]))
        ents[b + 0x56] = r.choice([0, 0, 1, 2, 3])
    st = bytearray(r.getrandbits(8) for _ in range(0x70))
    for i in range(4):
        struct.pack_into('<H', st, 0x34 + 2 * i, r.choice([0, 0] + list(POSTS)))
    st[0x3f] = r.choice([1, 3, 7, 0xf, 0, 0xff])
    struct.pack_into('<i', st, 0x48, r.choice([0, 0, 1, 1, 2, 3, -1]))
    struct.pack_into('<i', st, 0xc, r.choice([0, 1, 2, r.randint(-5, 5)]))
    save = bytearray(r.getrandbits(8) for _ in range(0x200))
    save[0x174] = r.choice([0, 0] + ids[:3] + [r.randint(0, 255)]) & 0xff
    save[0x178] = r.choice([0, 1])
    save[0x198] = r.choice([0, 9, 10, 59])
    spz = bytearray(r.getrandbits(8) for _ in range(0x200))
    restart = r.choice([[r.randint(0, 99), r.randint(0, 59), r.randint(0, 99)], [0, 0, 0]])
    time = r.choice([restart, [0, 0, 0], [r.randint(0, 99), r.randint(0, 59), r.randint(0, 99)],
                     [restart[0], restart[1], restart[2] ^ 1], [restart[0], restart[1] ^ 1, restart[2]],
                     [restart[0] ^ 1, restart[1], restart[2]]])
    count = r.choice([0, 1, 1, 2, 2, 3, 4])
    game_mode = r.choice([0, 0, 1, 2, 3, 4, -1])
    sc = {'in_editor': r.choice([0, 0, 1]), 'entity_slot': r.choice(list(POSTS)), 'list_pos': r.randint(0, 50),
          'category': r.randint(0, 6), 'ms': time[2], 'seconds': time[1], 'minutes': time[0],
          'game_mode': game_mode, 'field_0c': r.choice([0, 0, 1]), 'ring_style': r.choice([0, 1, 2, 3, 4, 5, 6, 4]),
          'bonus_kind': r.randint(0, 7), 'aiz_flag': r.choice([0, 0, 1]), 'aiz_start': r.randint(0, 0xffff),
          'competition': r.choice([0, 0, 1]), 'mode_3510': r.choice([0, 0, 1, 2, 4]),
          'suppress_music': r.choice([0, 1]), 'bonus_taken': r.choice([0, 0, 1, 2]),
          'field_c3348': r.choice([0, 4]), 'time_capped': r.choice([0, 1, 5]), 'restart_minutes': restart[0],
          'restart_seconds': restart[1], 'restart_ms': restart[2], 'zone_draw_group': r.randint(0, 15),
          'zone_4': r.choice([0, 0, 1]), 'player_count': count, 'saved_rings': r.randint(0, 99),
          'saved_1228': r.randint(0, 99), 'saved_flags': r.randint(0, 99), 'saved_lives': r.randint(0, 99)}
    for i in range(16):
        sc[f'leader_x[{i}]'] = r.randint(-2**31, 2**31 - 1)
        sc[f'leader_y[{i}]'] = r.randint(-2**31, 2**31 - 1)
    par = [0] * NPAR
    par[0] = r.choice(list(POSTS))
    par[1] = r.choice([0, 0, 0, 1])
    par[2] = r.choice([0, 0, 1])
    par[3] = r.choice([0, 1])
    par[4] = r.choice([0, 1, 1])
    par[5] = r.choice([0, 1])
    for i in range(6, 10):
        par[i] = r.randint(0, 5000)
    for i in range(11, 19):
        par[i] = r.choice([0, 1, 1, 2])
    active = r.sample(list(PLAYERS), r.randint(0, 4))
    par[19] = len(active)
    par[20:20 + len(active)] = active
    posts = sorted(r.sample(list(POSTS), r.randint(0, 20)))
    if r.random() < 0.8 and par[0] not in posts:
        posts = sorted(posts + [par[0]])
    par[24] = len(posts)
    par[25:25 + len(posts)] = posts
    if par[1] and mode == 'load':
        # A missing player 1 is only looked at where the executable checks it.
        if sc['game_mode'] in (1, 3):
            sc['game_mode'] = 0
        struct.pack_into('<H', st, 0x34, 0)
        save[0x174] = 0
    if mode == 'update' and r.random() < 0.9:
        struct.pack_into('<Q', ents, par[0] * STRIDE + 0x60, r.choice(STATES))
    return mode, ents, st, save, spz, [sc[n] for n, _, _, _ in CF], par


def convert(ents, delta):
    out = bytearray(ents)
    for slot in POSTS:
        o = slot * STRIDE + 0x60
        v = struct.unpack_from('<Q', out, o)[0]
        if (v - (0 if delta > 0 else BASE)) in STATES:
            struct.pack_into('<Q', out, o, v + delta)
    return out


def main(exe, iterations=20000):
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'w.cpp'
        src.write_text(wrap())
        lib = Path(tmp) / 'w.so'
        subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', f'-I{ROOT}',
                        str(src), '-o', str(lib)], check=True)
        dll = ctypes.CDLL(str(lib))
        orig = Original(exe)
        r = random.Random(0x53545250)
        bad = {m: 0 for m in MODES}
        runs = {m: 0 for m in MODES}
        for it in range(iterations):
            mode, ents, st, save, spz, sc, par = scenario(r)
            runs[mode] += 1
            we, ws, wv, wz, wsc, wlog = orig.run(mode, convert(ents, BASE), st, save, spz, sc, par)
            we = convert(we, -BASE)
            ge = (ctypes.c_ubyte * len(ents)).from_buffer_copy(ents)
            gs = (ctypes.c_ubyte * len(st)).from_buffer_copy(st)
            gv = (ctypes.c_ubyte * len(save)).from_buffer_copy(save)
            gz = (ctypes.c_ubyte * len(spz)).from_buffer_copy(spz)
            gsc = (ctypes.c_int * len(sc))(*sc)
            log = (ctypes.c_longlong * 8000)()
            nl = dll.step(MODES.index(mode), ge, gs, gv, gz, gsc, (ctypes.c_int * NPAR)(*par), log)
            glog = list(log[:nl])
            diffs = []
            gb = bytes(ge)
            for slot in range(NSLOT):
                for name, f, o in (EF if slot in POSTS else PF):
                    a = struct.unpack_from('<' + f, we, slot * STRIDE + o)[0]
                    b = struct.unpack_from('<' + f, gb, slot * STRIDE + o)[0]
                    if a != b:
                        diffs.append((slot, name, a, b))
            if bytes(ws) != bytes(gs):
                diffs.append(('static', [(i, ws[i], gs[i]) for i in range(0x70) if ws[i] != gs[i]][:8]))
            for name, f, o in VF:
                a, b = struct.unpack_from('<' + f, wv, o)[0], struct.unpack_from('<' + f, bytes(gv), o)[0]
                if a != b:
                    diffs.append(('save', name, a, b))
            for name, f, o in ZF:
                a, b = struct.unpack_from('<' + f, wz, o)[0], struct.unpack_from('<' + f, bytes(gz), o)[0]
                if a != b:
                    diffs.append(('spz', name, a, b))
            for (name, _, _, f), a, b in zip(CF, wsc, list(gsc)):
                if f in 'BH':
                    b &= (1 << (8 * struct.calcsize(f))) - 1
                if a != b:
                    diffs.append(('scene', name, a, b))
            if wlog != glog:
                n = next((i for i, (x, y) in enumerate(zip(wlog, glog)) if x != y), min(len(wlog), len(glog)))
                diffs.append(('calls', n, wlog[max(0, n - 8):n + 16], glog[max(0, n - 8):n + 16]))
            if diffs:
                bad[mode] += 1
                if sum(bad.values()) <= 4:
                    print('MISMATCH', it, mode, diffs[:6])
        for m in MODES:
            print(f'{m}: {runs[m] - bad[m]}/{runs[m]} identical')
        print(f'{sum(runs.values()) - sum(bad.values())}/{iterations} identical')
        return 1 if any(bad.values()) else 0


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000))
