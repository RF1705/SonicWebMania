#!/usr/bin/env python3
"""Differential check of collapsing_platform.hpp against SonicOrigins.exe's CollapsingPlatform and BreakableWall pieces.

Runs in the Unicorn emulator CollapsingPlatform's Update 0x194600 (with State_Left 0x193430, State_Right 0x1936b0, the
setup 0x193ef0, its pieces made by CreateEntity), Create 0x192870 (with the tile read 0x193a20), Draw 0x193b30,
StaticLoad 0x192780 and StageLoad 0x194570, and BreakableWall's Create 0x18a570 (data 1 and 2), Update 0x108c90 (with
the wait 0x18cc50, the fall 0x18cbb0 and the tile draw 0x18c890) and Draw 0x18a990: four players in slots 0..3, the
platform (or the piece) in slot 5, four switches (Button or TurretSwitch) in slots 6..9, the pieces it makes from slot
10 on; the statics (CollapsingPlatform, BreakableWall, Player, Button, TurretSwitch, DebugMode, ScreenWrap and its
entity, the Zone), the scene's and SceneInfo's values. Stubs for the engine calls (GetActiveEntities +0x18,
GetAllEntities +0x20, BreakForeachLoop +0x28, ResetEntity +0x60, CreateEntity +0x70, CheckOnScreen +0x80,
CheckSceneFolder +0xc8, Rand +0x180, DrawLine +0x2c0, DrawSprite +0x2e8, DrawTile +0x300, LoadSpriteAnimation
+0x378, SetSpriteAnimation +0x388, GetTileLayer +0x3d8, GetTile +0x3e8, SetTile +0x3f0, GetSfx +0x4c8, PlaySfx
+0x4d0), for Player_CheckCollisionPlatform 0x1dff50, and for the states not reconstructed (they only log). Every
field of the platform or piece, the pieces made, the players, the statics, the linked switches and the order and
arguments of all calls are compared with the core. The executable is read locally and never committed.

    python3 diff_collapsing_platform.py /path/to/SonicOrigins.exe [iterations]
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
CP_PTR, BW_PTR, PLAYER_PTR, BUTTON_PTR, TURRET_PTR, DEBUG_PTR, WRAP_PTR, ZONE_PTR = (
    0x143db4b20, 0x143db4910, 0x143db5958, 0x143db4a18, 0x143db4158, 0x143db54c8, 0x143db5048, 0x143db5ce0)
API, STUBS, DATA, ENTS, STACK, RET, SCENE = 0x310000000, 0x320000000, 0x330000000, 0x340000000, 0x7ff00000, \
    0x370000000, 0x380000000
SINFO, CSTATIC, BSTATIC, PSTATIC, BTSTATIC, TSSTATIC, WSTATIC, WENT, ZSTATIC, VEC, VDATA, LAYER, STR = (
    DATA + 0x400 * i for i in range(13))
DSTATIC = DATA + 0x8000
STRIDE, SELF, FIRST_SWITCH, FIRST_PIECE, MAXPIECE = 0x400, 5, 6, 10, 256
NSLOT = FIRST_PIECE + MAXPIECE
PLAYER_CLASS, CP_CLASS, BW_CLASS, BUTTON_CLASS, TURRET_CLASS = 3, 0x30, 0x31, 0x40, 0x41
MODES = ['update', 'create', 'draw', 'static_load', 'stage_load', 'piece_create', 'piece_update', 'piece_draw']
ENTRY = {'update': 0x194600, 'create': 0x192870, 'draw': 0x193b30, 'static_load': 0x192780, 'stage_load': 0x194570,
         'piece_create': 0x18a570, 'piece_update': 0x108c90, 'piece_draw': 0x18a990}
FN = {0x18: 'active', 0x20: 'all', 0x28: 'break', 0x60: 'reset', 0x70: 'create', 0x80: 'onscreen', 0xc8: 'folder',
      0x180: 'rand', 0x2c0: 'line', 0x2e8: 'sprite', 0x300: 'tile', 0x378: 'loadanim', 0x388: 'setanim',
      0x3d8: 'layer', 0x3e8: 'gettile', 0x3f0: 'settile', 0x4c8: 'getsfx', 0x4d0: 'playsfx'}
FOLDERS = ['3K_ICZ1', '3K_ICZ2', '3K_HPZ', 'BR5_3K_ICZ2', '3K_LBZ1', '3K_LBZ2', 'BR6_3K_LBZ2', '3K_AIZ1', '3K_AIZ2',
           'BR1_3K_AIZ2', 'Global/TicMark.bin', 'Stage/LedgeBreak3.wav', 'Stage/LedgeBreak.wav']
OTHER = [0x1931d0, 0x1935e0, 0x193610, 0x193660, 0x192d20, 0x192d30, 0x193870,   # the other collapse types
         0x18ce70, 0x18c8e0, 0x18c5f0, 0x18cb80, 0x18c110, 0x18c140, 0x18c2f0, 0x18c320, 0x18c350]   # the wall's
HOOKS = {0x1dff50: 'platform', 0x149f00: 'grow'}
NPAR = 16   # 0 seed, 1 player mask, 2 Player static, 3 the platform check, 4 on screen, 5 folder, 6 rand

CF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('update_range_x', 'i', 0x20), ('update_range_y', 'i', 0x24),
      ('active', 'B', 0x54), ('direction', 'B', 0x56), ('draw_group', 'B', 0x57), ('draw_fx', 'B', 0x5b),
      ('visible', 'B', 0x5d), ('state.callback', 'Q', 0x60), ('state.timer', 'i', 0x68), ('state.priority', 'B', 0x6f),
      ('size_x', 'i', 0x70), ('size_y', 'i', 0x74), ('respawn', 'i', 0x78), ('target_layer', 'H', 0x7c),
      ('type', 'B', 0x7e), ('delay', 'i', 0x80), ('event_only', 'i', 0x84), ('mighty_only', 'i', 0x88),
      ('button_tag', 'i', 0x8c), ('shift', 'B', 0x90), ('timer', 'i', 0x98)] + \
     [(f'tiles[{i}]', 'H', 0x9c + 2 * i) for i in range(256)] + \
     [('hitbox.left', 'h', 0x29c), ('hitbox.top', 'h', 0x29e), ('hitbox.right', 'h', 0x2a0),
      ('hitbox.bottom', 'h', 0x2a2), ('stood_pos', 'i', 0x2a4), ('origin_x', 'i', 0x2a8), ('origin_y', 'i', 0x2ac),
      ('wrap_flag', 'i', 0x2b0), ('setup_done', 'i', 0x2b4), ('fall_factor', 'f', 0x2d0)]
BF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('vel_x', 'i', 0x18), ('vel_y', 'i', 0x1c), ('update_range_x', 'i', 0x20),
      ('update_range_y', 'i', 0x24), ('angle', 'i', 0x28), ('rotation', 'i', 0x30), ('active', 'B', 0x54),
      ('draw_group', 'B', 0x57), ('draw_fx', 'B', 0x5b), ('visible', 'B', 0x5d), ('state.callback', 'Q', 0x60),
      ('state.timer', 'i', 0x68), ('state.priority', 'B', 0x6f), ('draw_state.callback', 'Q', 0x70),
      ('draw_state.timer', 'i', 0x78), ('draw_state.priority', 'B', 0x7f), ('size_x', 'i', 0x8c),
      ('size_y', 'i', 0x90), ('tile', 'H', 0x98), ('layer', 'H', 0x9a), ('timer', 'i', 0x9c), ('tile_x', 'i', 0xa0),
      ('tile_y', 'i', 0xa4), ('spin', 'i', 0xa8), ('gravity', 'i', 0xac), ('start_x', 'i', 0xb8),
      ('start_y', 'i', 0xbc), ('wrap_flag', 'i', 0xc0)]
PF = [('x', 'i', 0x8), ('on_ground', 'i', 0x50), ('collision_mode', 'B', 0x5a), ('state', 'Q', 0xf0),
      ('character', 'i', 0x1a8), ('sidekick', 'i', 0x20c), ('field_2c4', 'i', 0x2c4)]
SF = [('class_id', 'H', 0), ('frames', 'H', 0x28), ('sfx', 'H', 0x2a)] + \
     [(f'table[{i}]', 'i', 0x2c + 4 * i) for i in range(8)]
WF = [('class_id', 'H', 0), ('far_plane', 'H', 0x12e)]


def io(fields, var):
    return '\n'.join(f'    F({var}, {n}, 0x{o:x});' for n, _, o in fields)


WRAP = r'''
#include "collapsing_platform.hpp"
#include <cstring>
#include <initializer_list>
using namespace s3k_collapsing_platform;
typedef long long i64;
#define F(s, m, off) std::memcpy(dir ? (void*)(b + (off)) : (void*)&(s).m, dir ? (const void*)&(s).m : (const void*)(b + (off)), sizeof((s).m))
static void cio(CollapsingEntity& e, unsigned char* b, int dir) {
@CF@
}
static void bio(PieceEntity& e, unsigned char* b, int dir) {
@BF@
}
static void pio(CollapsingPlayer& e, unsigned char* b, int dir) {
@PF@
}
static void sio(CollapsingStatic& e, unsigned char* b, int dir) {
@SF@
}
static void wio(PieceStatic& e, unsigned char* b, int dir) {
@WF@
}
static std::uint32_t mix(std::initializer_list<i64> v, int seed) {
    std::uint32_t h = (std::uint32_t)seed;
    for (i64 x : v) h = h * 31u + (std::uint32_t)x;
    return (std::uint32_t)((std::uint64_t)h * 2654435761u);
}
static const char* kFolders[] = {"3K_ICZ1", "3K_ICZ2", "3K_HPZ", "BR5_3K_ICZ2", "3K_LBZ1", "3K_LBZ2", "BR6_3K_LBZ2",
                                 "3K_AIZ1", "3K_AIZ2", "BR1_3K_AIZ2", "Global/TicMark.bin", "Stage/LedgeBreak3.wav",
                                 "Stage/LedgeBreak.wav"};
static int sid(const char* s) { for (int i = 0; i < 13; ++i) if (!std::strcmp(s, kFolders[i])) return i; return -1; }
static unsigned char* slotp(unsigned char* ents, int s) { return ents + 0x400 * s; }
struct P { int slot; CollapsingPlayer f; };
struct Eng {
    unsigned char* ents; const int* par; i64* log; int nlog; int* vec; int nvec;
    const CollapsingContext* c; const PieceStatic* ws; int npiece = 0;
    PieceEntity pieces[256];
    void add(std::initializer_list<i64> v) { for (i64 x : v) if (nlog < 15990) log[nlog++] = x; }
    int pick(int p, int slot, int seed) { return p == 1 ? 1 : p == 2 ? 0 : p == 3 ? 2 : (int)(mix({slot}, par[0] + seed) >> 31); }
    std::uint16_t get_tile(std::uint16_t layer, int x, int y) { add({0x3e8, layer, x, y}); return (std::uint16_t)mix({layer, x, y}, par[0] + 3); }
    void set_tile(std::uint16_t layer, int x, int y, std::uint16_t t) { add({0x3f0, layer, x, y, t}); }
    std::uint8_t layer_draw_group(std::uint16_t id) { add({0x3d8, id}); return (std::uint8_t)mix({id}, par[0] + 5); }
    bool in_folder(const char* s) { add({0xc8, sid(s)}); return sid(s) == par[5]; }
    template <class Fn> void for_each_switch(int kind, Fn f) {
        int cls = kind ? 0x41 : 0x40;
        add({0x20, cls});
        for (int s = 6; s < 10; ++s) {
            unsigned char* b = slotp(ents, s);
            if (*(std::uint16_t*)(b + 0x3e) != cls) continue;
            SwitchRef r; std::memcpy(&r.x, b + 8, 4); std::memcpy(&r.y, b + 0xc, 4); r.tag = b[0x68];
            cur = s; f(r);
        }
    }
    int cur = 0;
    void link_switch(CollapsingEntity&, SwitchRef&) { vec[nvec++] = cur; }
    int switch_count(CollapsingEntity&) { return nvec; }
    int switch_value(CollapsingEntity&, int i) { int v; std::memcpy(&v, slotp(ents, vec[i]) + 0x78, 4); return v; }
    bool check_on_screen(CollapsingEntity& e) { add({0x80, 5, e.update_range_x, e.update_range_y}); return pick(par[4], 5, 7) != 0; }
    bool piece_on_screen(PieceEntity& p) { add({0x80, 5, p.update_range_x, p.update_range_y}); return pick(par[4], 5, 7) != 0; }
    template <class Fn> void for_each_player(Fn f) {
        if (!par[2]) return;
        add({0x18, 3});
        for (int s = 0; s < 4; ++s) if (par[1] >> s & 1) {
            P p{s, {}}; pio(p.f, slotp(ents, s), 0);
            bool go = f(p);
            pio(p.f, slotp(ents, s), 1);
            if (!go) return;
        }
    }
    CollapsingPlayer& fields(P& p) { return p.f; }
    int check_platform(P& p, CollapsingEntity&, const Hitbox* h) {
        add({20, p.slot, h ? 1 : 0});
        return pick(par[3], p.slot, 4);
    }
    void break_loop() { add({0x28}); }
    void play_sfx(std::uint16_t sfx) { add({0x4d0, sfx, 0, 0xff}); }
    void destroy(CollapsingEntity& e) { add({0x60, 5}); e = CollapsingEntity{}; nvec = 0; }
    void piece_destroy(PieceEntity& p) { add({0x60, 5}); p = PieceEntity{}; }
    PieceEntity& create_piece(CollapsingEntity&, int x, int y) {
        add({0x70, 0x31, 2, x, y});
        int s = 10 + npiece;
        std::memset(slotp(ents, s), 0, 0x148);
        std::memcpy(slotp(ents, s) + 8, &x, 4); std::memcpy(slotp(ents, s) + 0xc, &y, 4);
        PieceEntity& p = pieces[npiece++];
        bio(p, slotp(ents, s), 0);
        return p;
    }
    void piece_done(PieceEntity& p) { bio(p, slotp(ents, 10 + (int)(&p - pieces)), 1); }
    void draw_line(int x1, int y1, int x2, int y2, int color, int alpha, int ink, bool screen) { add({0x2c0, x1, y1, x2, y2, color, alpha, ink, screen}); }
    void draw_tic(const CollapsingStatic&, CollapsingEntity& e, int x, int y) { add({0x2e8, 0, e.direction, x, y}); }
    void draw_wall_tic(PieceEntity&, int x, int y) { add({0x2e8, 1, x, y}); }
    void draw_tile(PieceEntity& p, std::uint16_t t, const std::int32_t* pos) {
        add({0x300, t, pos ? 1 : 0, pos ? pos[0] : p.x, pos ? pos[1] : p.y, p.angle});
    }
    int rand(int lo, int hi) { add({0x180, lo, hi}); return lo + (int)(mix({lo}, par[0] + par[6]) % (unsigned)(hi - lo + 1)); }
    std::uint16_t load_frames(const char* s) { add({0x378, sid(s), 2}); return 0x33; }
    void set_tic_animation(std::uint16_t f) { add({0x388, f, 0, 1, 0}); }
    std::uint16_t get_sfx(const char* s) { add({0x4c8, sid(s)}); return (std::uint16_t)(0x50 + sid(s)); }
    void run_state(CollapsingEntity& e, std::uint64_t cb) {
        if (cb == kStateLeft) collapse(e, *c, *this, false);
        else if (cb == kStateRight) collapse(e, *c, *this, true);
        else add({99, (i64)cb});
    }
    void run_state(PieceEntity& p, std::uint64_t cb) {
        if (cb == kPieceWait) piece_wait(p, *ws, *c, *this);
        else if (cb == kPieceFall) piece_fall(p, *c, *this);
        else if (cb == kPieceDraw) piece_draw_tile(p, *this);
        else add({99, (i64)cb});
    }
};
extern "C" int step(int mode, unsigned char* ents, unsigned char* cst, unsigned char* wst, const int* ctx, const int* par,
                    int* vec, int* nvec, i64* log, int* npiece) {
    CollapsingContext c;
    c.zone_25e = (std::uint8_t)ctx[0]; c.zone_25f = (std::uint8_t)ctx[1]; c.zone_242 = (std::uint16_t)ctx[2];
    c.zone_244 = (std::uint16_t)ctx[3]; c.in_editor = ctx[4]; c.scene_4c34dc = ctx[5]; c.scene_4c3404 = ctx[6];
    c.has_debug = ctx[7] != 0; c.debug_flag = (std::uint8_t)ctx[8]; c.has_wrap = ctx[9] != 0; c.wrap_74 = ctx[10];
    c.wrap_78 = ctx[11]; c.has_button = ctx[12] != 0; c.has_turret = ctx[13] != 0;
    PieceStatic ws; wio(ws, wst, 0);
    CollapsingStatic s; sio(s, cst, 0);
    static Eng g;
    g.ents = ents; g.par = par; g.log = log; g.nlog = 0; g.vec = vec; g.nvec = *nvec; g.c = &c; g.ws = &ws; g.npiece = 0;
    if (mode < 5) {
        CollapsingEntity e; cio(e, slotp(ents, 5), 0);
        int v[2] = {ctx[14], ctx[15]};
        switch (mode) {
            case 0: update(e, s, c, g); break;
            case 1: create(e, ctx[16] ? v : nullptr, s, c, g); break;
            case 2: draw(e, s, g); break;
            case 3: static_load(s); break;
            case 4: stage_load(s, c, g); break;
        }
        cio(e, slotp(ents, 5), 1);
    } else {
        PieceEntity p; bio(p, slotp(ents, 5), 0);
        switch (mode) {
            case 5: piece_create(p, ctx[17], c, g); break;
            case 6: piece_update(p, g); break;
            case 7: piece_draw(p, c, g); break;
        }
        bio(p, slotp(ents, 5), 1);
    }
    sio(s, cst, 1);
    *nvec = g.nvec;
    *npiece = g.npiece;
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


CALLBACKS = [(SELF, 0x60), (SELF, 0x70)]


def unbase(buf, mode):
    for slot, off in CALLBACKS + [(s, o) for s in range(FIRST_PIECE, NSLOT) for o in (0x60, 0x70)] + \
            [(s, 0xf0) for s in range(4)]:
        if mode.startswith('piece') or off != 0x70 or slot != SELF:
            v = struct.unpack_from('<Q', buf, slot * STRIDE + off)[0]
            if BASE <= v < BASE + 0x10000000:
                struct.pack_into('<Q', buf, slot * STRIDE + off, v - BASE)


class Original:
    def __init__(self, exe):
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_64)
        load(mu, exe)
        for va, size in ((API, 0x1000), (STUBS, 0x1000), (DATA, 0x10000), (ENTS, NSLOT * STRIDE), (RET, 0x1000),
                         (SCENE + 0x4c3000, 0x1000)):
            mu.mem_map(va, (size + 0xfff) & ~0xfff, UC_PROT_ALL)
        mu.mem_map(STACK - 0x10000, 0x20000, UC_PROT_ALL)
        for ptr, va in ((API_PTR, API), (SCENEINFO_PTR, SINFO), (CP_PTR, CSTATIC), (BW_PTR, BSTATIC),
                        (ZONE_PTR, ZSTATIC), (SCENE_PTR, SCENE)):
            mu.mem_write(ptr, struct.pack('<Q', va))
        for off in FN:
            mu.mem_write(API + off, struct.pack('<Q', STUBS + off))
            mu.mem_write(STUBS + off, b'\xc3')
        mu.mem_write(RET, b'\xf4')
        mu.hook_add(UC_HOOK_CODE, self.stub, begin=STUBS, end=STUBS + 0xfff)
        for a in list(HOOKS) + OTHER:
            mu.hook_add(UC_HOOK_CODE, self.hook, begin=BASE + a, end=BASE + a)

    def rd(self, a, f):
        return struct.unpack('<' + f, self.mu.mem_read(a, struct.calcsize(f)))[0]

    def wr(self, a, f, v):
        self.mu.mem_write(a, struct.pack('<' + f, v))

    def cstr(self, a):
        b = bytes(self.mu.mem_read(a, 64))
        return b[:b.index(0)].decode()

    def sid(self, a):
        s = self.cstr(a)
        return FOLDERS.index(s) if s in FOLDERS else -1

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
        rcx, rdx, r8 = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX), mu.reg_read(UC_X86_REG_R8)
        me = ENTS + SELF * STRIDE
        value = None
        name = HOOKS.get(a)
        if name == 'platform':
            assert rdx == me
            slot = self.slot_of(rcx, 4)
            self.log += [20, slot, 1 if r8 == me + 0x29c else 0]
            value = self.pick(self.par[3], slot, 4)
        elif name == 'grow':
            raise AssertionError('vector grown')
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
        me = ENTS + SELF * STRIDE
        value = None
        if name == 'active':
            cls = rcx & 0xffff
            if self.rd(rdx, 'Q') == 0:
                log += [0x18, cls]
                self.it = 0
            lst = [ENTS + s * STRIDE for s in range(4) if par[1] >> s & 1] if cls == PLAYER_CLASS else []
            if self.it < len(lst):
                self.wr(rdx, 'Q', lst[self.it])
                self.it += 1
                value = 1
            else:
                value = 0
        elif name == 'all':
            cls = rcx & 0xffff
            if self.rd(rdx, 'Q') == 0:
                log += [0x20, cls]
                self.it = 0
            lst = [ENTS + s * STRIDE for s in range(FIRST_SWITCH, FIRST_PIECE) if self.rd(ENTS + s * STRIDE + 0x3e, 'H') == cls]
            if self.it < len(lst):
                self.wr(rdx, 'Q', lst[self.it])
                self.it += 1
                value = 1
            else:
                value = 0
        elif name == 'break':
            log.append(0x28)
        elif name == 'reset':
            assert rcx == me and rdx & 0xffff == 0 and r8 == 0
            log += [0x60, 5]
            self.mu.mem_write(me, bytes(0x2d8))
        elif name == 'create':
            assert rcx & 0xffff == BW_CLASS and rdx & 0xffffffff == 2
            s = FIRST_PIECE + self.npiece
            self.npiece += 1
            assert s < NSLOT
            log += [0x70, BW_CLASS, 2, s32(r8), s32(r9)]
            a = ENTS + s * STRIDE
            self.mu.mem_write(a, bytes(0x148))
            self.wr(a + 8, 'i', s32(r8))
            self.wr(a + 0xc, 'i', s32(r9))
            value = a
        elif name == 'onscreen':
            assert rcx == me and rdx == me + 0x20
            log += [0x80, 5, self.rd(rdx, 'i'), self.rd(rdx + 4, 'i')]
            value = 1 if self.pick(par[4], 5, 7) else 0
        elif name == 'folder':
            i = self.sid(rcx)
            log += [0xc8, i]
            value = 1 if i == par[5] else 0
        elif name == 'rand':
            lo, hi = s32(rcx), s32(rdx)
            log += [0x180, lo, hi]
            value = lo + mix([lo & 0xffffffff], par[0] + par[6]) % (hi - lo + 1)
        elif name == 'line':
            log += [0x2c0, s32(rcx), s32(rdx), s32(r8), s32(r9), arg(0), arg(1), arg(2), arg(3) & 0xff]
        elif name == 'sprite':
            assert r8 & 0xff == 0
            if rcx == CSTATIC + 8:
                log += [0x2e8, 0, self.rd(me + 0x56, 'B'), self.rd(rdx, 'i'), self.rd(rdx + 4, 'i')]
            else:
                assert rcx == BSTATIC + 8, hex(rcx)
                log += [0x2e8, 1, self.rd(rdx, 'i'), self.rd(rdx + 4, 'i')]
        elif name == 'tile':
            assert rdx & 0xffff == 1 and r8 & 0xffff == 1 and self.rd(rsp + 0x28, 'Q') == 0 and arg(1) & 0xff == 0
            if r9:
                log += [0x300, self.rd(rcx, 'H'), 1, self.rd(r9, 'i'), self.rd(r9 + 4, 'i'), self.rd(me + 0x28, 'i')]
            else:
                assert rcx == me + 0x98
                log += [0x300, self.rd(rcx, 'H'), 0, self.rd(me + 8, 'i'), self.rd(me + 0xc, 'i'), self.rd(me + 0x28, 'i')]
        elif name == 'loadanim':
            log += [0x378, self.sid(rcx), rdx & 0xff]
            value = 0x33
        elif name == 'setanim':
            assert r8 == CSTATIC + 8
            log += [0x388, rcx & 0xffff, rdx & 0xffff, r9 & 0xff, arg(0)]
        elif name == 'layer':
            log += [0x3d8, rcx & 0xffff]
            self.wr(LAYER + 1, 'B', mix([rcx & 0xffff], par[0] + 5) & 0xff)
            value = LAYER
        elif name == 'gettile':
            l, x, y = rcx & 0xffff, s32(rdx), s32(r8)
            log += [0x3e8, l, x, y]
            value = mix([l, x & 0xffffffff, y & 0xffffffff], par[0] + 3) & 0xffff
        elif name == 'settile':
            log += [0x3f0, rcx & 0xffff, s32(rdx), s32(r8), r9 & 0xffff]
        elif name == 'getsfx':
            i = self.sid(rcx)
            log += [0x4c8, i]
            value = 0x50 + i
        elif name == 'playsfx':
            log += [0x4d0, rcx & 0xffff, rdx & 0xffffffff, r8 & 0xff]
        self.ret(value)

    def run(self, mode, ents, cst, wst, ctx, par, vec):
        mu = self.mu
        self.par, self.log, self.it, self.npiece = par, [], 0, 0
        ents = bytearray(ents)
        for off in (0x60, 0x70):
            if off == 0x60 or mode.startswith('piece'):
                v = struct.unpack_from('<Q', ents, SELF * STRIDE + off)[0]
                if v:
                    struct.pack_into('<Q', ents, SELF * STRIDE + off, v + BASE)
        me = SELF * STRIDE
        for slot in range(4):   # the players' states, as addresses
            v = struct.unpack_from('<Q', ents, slot * STRIDE + 0xf0)[0]
            if 0 < v < 0x10000000:
                struct.pack_into('<Q', ents, slot * STRIDE + 0xf0, v + BASE)
        if not mode.startswith('piece'):
            struct.pack_into('<QQQ', ents, me + 0x2b8, VEC, VEC + 8 * len(vec), VEC + 8 * 16)
            mu.mem_write(VEC, b''.join(struct.pack('<Q', ENTS + s * STRIDE + 0x78) for s in vec) + bytes(8 * (16 - len(vec))))
        mu.mem_write(ENTS, bytes(ents))
        mu.mem_write(CSTATIC, bytes(cst))
        mu.mem_write(BSTATIC, bytes(wst))
        self.wr(PSTATIC, 'H', PLAYER_CLASS)
        self.wr(PLAYER_PTR, 'Q', PSTATIC if par[2] else 0)
        self.wr(BTSTATIC, 'H', BUTTON_CLASS)
        self.wr(TSSTATIC, 'H', TURRET_CLASS)
        self.wr(BUTTON_PTR, 'Q', BTSTATIC if ctx[12] else 0)
        self.wr(TURRET_PTR, 'Q', TSSTATIC if ctx[13] else 0)
        self.wr(DEBUG_PTR, 'Q', DSTATIC if ctx[7] else 0)
        self.wr(DSTATIC + 0x2230, 'B', ctx[8])
        self.wr(WRAP_PTR, 'Q', WSTATIC if ctx[9] in (1, 2) else 0)
        self.wr(WSTATIC + 0x28, 'Q', WENT if ctx[9] == 1 else 0)
        self.wr(WENT + 0x74, 'i', ctx[10])
        self.wr(WENT + 0x78, 'i', ctx[11])
        self.wr(ZSTATIC + 0x25e, 'B', ctx[0])
        self.wr(ZSTATIC + 0x25f, 'B', ctx[1])
        self.wr(ZSTATIC + 0x242, 'H', ctx[2])
        self.wr(ZSTATIC + 0x244, 'H', ctx[3])
        self.wr(SINFO + 0x2c, 'i', ctx[4])
        self.wr(SINFO, 'Q', ENTS + me)
        self.wr(SCENE + 0x4c34dc, 'i', ctx[5])
        self.wr(SCENE + 0x4c3404, 'i', ctx[6])
        mu.mem_write(VDATA, struct.pack('<ii', ctx[14], ctx[15]))
        sp = STACK - 0x100
        self.wr(sp, 'Q', RET)
        mu.reg_write(UC_X86_REG_RSP, sp)
        mu.reg_write(UC_X86_REG_RCX, CSTATIC if mode == 'static_load' else ENTS + me)
        mu.reg_write(UC_X86_REG_RDX, (VDATA if ctx[16] else 0) if mode == 'create' else ctx[17] if mode == 'piece_create' else 0)
        mu.emu_start(BASE + ENTRY[mode], RET, count=5000000)
        out = bytearray(mu.mem_read(ENTS, NSLOT * STRIDE))
        unbase(out, mode)
        nv = []
        if not mode.startswith('piece'):
            b, e = struct.unpack_from('<QQ', out, me + 0x2b8)
            if b == VEC:
                for a in range(b, e, 8):
                    nv.append(self.slot_of(self.rd(a, 'Q') - 0x78))
        return out, bytearray(mu.mem_read(CSTATIC, 0x58)), self.log, nv, self.npiece


def scenario(r):
    mode = r.choice(MODES + ['update'] * 14 + ['create'] * 6 + ['piece_update'] * 6 + ['piece_create'] * 2 +
                    ['piece_draw'] * 2 + ['draw'])
    ents = bytearray(r.randbytes(FIRST_PIECE * STRIDE)) + bytearray((NSLOT - FIRST_PIECE) * STRIDE)
    me = SELF * STRIDE
    put = lambda f, o, v, base=me: struct.pack_into('<' + f, ents, base + o, s32(v) if f == 'i' else v)
    x, y = r.randint(0, 0x20000000), r.randint(0, 0x20000000)
    put('i', 0x8, x)
    put('i', 0xc, y)
    small = lambda: r.choice([0, 0x100000, 0x200000, 0x300000, 0x400000, 0x600000, r.randint(0, 0x500000),
                              -0x100000, r.choice([0x1000000, 0x800000])])
    if mode.startswith('piece'):
        if r.random() < 0.3:   # near the ScreenWrap's rows (+0x76, +0x7a are whole pixels against the fixed y)
            put('i', 0xc, r.randint(-0x8000, 0x8000))
        put('Q', 0x60, r.choice([0x18cc50] * 4 + [0x18cbb0] * 4 + [0x18c890, 0] + OTHER[7:]))
        put('Q', 0x70, r.choice([0x18c890] * 4 + [0, 0, 0x18cc50] + OTHER[7:]))
        for o in (0x68, 0x78):
            put('i', o, r.choice([0, 0, 1, 3]))
        for o in (0x6f, 0x7f):
            ents[me + o] = r.choice([0, 0, 0, 1, 0xff])
        put('i', 0x9c, r.choice([0, 1, 2, 5, 0x77, 0x78, -1, r.randint(-5, 200)]))
        put('i', 0x18, r.choice([0, 0, r.randint(-0x40000, 0x40000)]))
        put('i', 0x1c, r.randint(-0x80000, 0x80000))
        put('i', 0x8c, r.choice([0, 0, 1, 2, 3, -1]))
        put('i', 0x90, r.choice([0, 0, 1, 2, 3, -1]))
        put('i', 0xc0, r.choice([0, 0, 1, 2]))
        put('i', 0xa0, r.choice([r.randint(-0x100, 0x1000), r.getrandbits(32)]))
        put('i', 0xa4, r.choice([r.randint(-0x100, 0x1000), r.getrandbits(32)]))
        put('i', 0xb8, x + r.randint(-0x100000, 0x100000))
        put('i', 0xbc, y + r.randint(-0x100000, 0x100000))
    else:
        put('Q', 0x60, r.choice([0x193430] * 5 + [0x1936b0] * 5 + OTHER[:7] + [0]))
        put('i', 0x68, r.choice([0, 0, 2]))
        ents[me + 0x6f] = r.choice([0, 0, 0, 1, 0xff])
        put('i', 0x70, small())
        put('i', 0x74, small())
        if r.random() < 0.1:
            put('i', 0x70, r.choice([0x100000, 0x200000, 0x400000]))
            put('i', 0x74, r.choice([0x100000, 0x200000, 0x400000]))
        put('i', 0x78, r.choice([0, 1, 1]))
        put('H', 0x7c, r.choice([0, 1, 2, 3, r.getrandbits(16)]))
        ents[me + 0x7e] = r.choice([0, 1, 0, 1, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 0xff])
        put('i', 0x80, r.choice([0, 0, 1, 10, 0xfffe, 0xffff, -1, r.randint(-3, 30)]))
        put('i', 0x84, r.choice([0, 0, 0, 1]))
        put('i', 0x88, r.choice([0, 0, 0, 1]))
        put('i', 0x8c, r.choice([0, 0, 1, 2, -1, r.getrandbits(8)]))
        ents[me + 0x90] = r.choice([0, 0, 1, 2, 3, 0x21, r.getrandbits(8)])
        put('i', 0x98, r.choice([0, 0, 0, 1, 2, 10, -1]))
        ents[me + 0x54] = r.choice([4, 4, 2, 2, 0])
        put('i', 0x2a4, r.choice([0, 0, x, r.getrandbits(32)]))
        put('i', 0x2a8, x + r.choice([0, r.randint(-0x80000, 0x80000)]))
        put('i', 0x2ac, y + r.choice([0, r.randint(-0x80000, 0x80000)]))
        put('i', 0x2b0, r.choice([0, 0, 1]))
        put('i', 0x2b4, r.choice([0, 1, 1, 1]))
        struct.pack_into('<f', ents, me + 0x2d0, r.choice([1.0, 0.75, 1.25, 0.5, 1.5]))
        for s in range(4):
            b = s * STRIDE
            put('i', 0x50, r.choice([0, 1, 1, 1, 2]), b)
            ents[b + 0x5a] = r.choice([0, 0, 0, 1])
            put('Q', 0xf0, r.choice([0, 0x1e7c10, 0x1e7c10, 0x1e43f0]), b)
            put('i', 0x1a8, r.choice([0, 0x10, 0x10, 1]), b)
            put('i', 0x20c, r.choice([0, 0, 1]), b)
            put('i', 0x2c4, r.choice([0, 1, 2, 3]), b)
        for s in range(FIRST_SWITCH, FIRST_PIECE):
            b = s * STRIDE
            put('H', 0x3e, r.choice([BUTTON_CLASS, TURRET_CLASS, 0x55]), b)
            ents[b + 0x68] = r.choice([0, 1, 2, r.getrandbits(8)])
            put('i', 0x8, x + r.randint(-0x4000000, 0x4000000), b)
            put('i', 0xc, y + r.randint(-0x4000000, 0x4000000), b)
            put('i', 0x78, r.choice([0, 0, 1]), b)
    vec = [r.randrange(FIRST_SWITCH, FIRST_PIECE) for _ in range(r.choice([0, 0, 1, 2]))]
    cst = bytearray(r.randbytes(0x58))
    struct.pack_into('<H', cst, 0, CP_CLASS)
    struct.pack_into('<H', cst, 0x2a, r.choice([0x51, 0xffff]))
    wst = bytearray(r.randbytes(0x148))
    struct.pack_into('<H', wst, 0, BW_CLASS)
    struct.pack_into('<H', wst, 0x12e, r.choice([0xffff, 0xffff, 2]))
    ctx = [r.getrandbits(8), r.getrandbits(8), r.getrandbits(16), r.getrandbits(16), r.choice([0, 0, 0, 1, 2]),
           r.choice([0, 0, 1]), r.choice([0, 3, 4, 5]), r.choice([0, 1, 1]), r.choice([0, 0, 1, 2]),
           r.choice([0, 0, 1, 1, 2]), r.choice([0, r.randint(-0x8000000, 0x8000000), r.getrandbits(32) - (1 << 31)]),
           r.choice([0, y, y // 2, r.randint(-0x20000000, 0x20000000)]), r.choice([0, 1, 1]), r.choice([0, 1, 1]),
           0, 0, r.choice([0, 0, 1]), r.choice([0, 1, 2, 2, 2, 3])]
    if ctx[9] != 1:   # the original reads the ScreenWrap's entity unchecked for a wrapped platform or piece
        put('i', 0xc0 if mode.startswith('piece') else 0x2b0, 0)
    ctx[14], ctx[15] = small(), small()
    if ctx[4] != 1 and ctx[17] == 0:
        ctx[17] = 2   # the wall (data 0) is not reconstructed
    if mode == 'piece_draw' and r.random() < 0.5:
        put('i', 0xc0, 1)   # its draw checks the ScreenWrap, the wait does not
        if ctx[9] != 1 and struct.unpack_from('<Q', ents, me + 0x70)[0] == 0x18cc50:
            put('Q', 0x70, 0x18c890)
    # Boundaries the random values rarely hit.
    if mode.startswith('piece') and r.random() < 0.2:
        ents[me + 0x57] = ctx[0]   # the draw group equal to the Zone's +0x25e
    if mode.startswith('piece') and ctx[9] == 1 and r.random() < 0.2:
        # y at a ScreenWrap row (the 16-bit halves +0x76 and +0x7a read as signed words), a waiting wrapped piece
        put('i', 0xc, struct.unpack('<h', struct.pack('<H', (ctx[r.choice([10, 11])] >> 16) & 0xffff))[0])
        put('i', 0xc0, 1)
        put('Q', 0x60, 0x18cc50)
    if mode == 'create' and ctx[9] == 1 and r.random() < 0.3:
        # y exactly at the wrap's bound (half plus whole, truncated toward zero), after the 8px snap
        ctx[11] = r.choice([0x100000 * r.randint(-8, 8), -699051])
        bound = int(ctx[11] / 2) + ctx[11]
        put('i', 0xc, bound if r.random() < 0.7 else bound + 0x80000)
    if mode in ('update', 'create') and r.random() < 0.2:
        tag = r.randint(0x80, 0xff)   # a switch tag past 127 against the platform's 32-bit buttonTag
        put('i', 0x8c, tag)
        for s in range(FIRST_SWITCH, FIRST_PIECE):
            ents[s * STRIDE + 0x68] = tag
    par = [0] * NPAR
    par[0] = r.getrandbits(31)
    par[1] = r.choice([0, 1, 3, 0xf, r.getrandbits(4)])
    par[2] = r.choice([0, 1, 1, 1])
    par[3] = r.choice([0, 1, 1, 2, 3])
    par[4] = r.choice([0, 1, 1, 2])
    par[5] = r.choice(list(range(10)) + [-1, -1, 7, 7])
    par[6] = r.getrandbits(8)
    return mode, ents, cst, wst, ctx, par, vec


def fields_of(buf, base, fields):
    return [struct.unpack_from('<' + f, buf, base + o)[0] for _, f, o in fields]


def main(exe, iterations=20000):
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'w.cpp'
        src.write_text(WRAP.replace('@CF@', io(CF, 'e')).replace('@BF@', io(BF, 'e')).replace('@PF@', io(PF, 'e'))
                       .replace('@SF@', io(SF, 'e')).replace('@WF@', io(WF, 'e')))
        lib = Path(tmp) / 'w.so'
        subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', f'-I{ROOT}',
                        str(src), '-o', str(lib)], check=True)
        dll = ctypes.CDLL(str(lib))
        orig = Original(exe)
        r = random.Random(0x434f4c4c)
        bad = {m: 0 for m in MODES}
        runs = {m: 0 for m in MODES}
        for it in range(iterations):
            mode, ents, cst, wst, ctx, par, vec = scenario(r)
            runs[mode] += 1
            # The wrap: 1 a ScreenWrap with an entity, 2 one without; the core sees the entity only.
            gctx = list(ctx)
            gctx[9] = 1 if ctx[9] == 1 else 0
            try:
                oe, ocs, olog, ovec, onp = orig.run(mode, ents, cst, wst, ctx, par, vec)
            except Exception:
                print('CRASH', it, mode, hex(orig.mu.reg_read(UC_X86_REG_RIP)), ctx, par)
                raise
            gents = bytearray(ents)
            ge = (ctypes.c_ubyte * len(gents)).from_buffer(gents)
            gc = (ctypes.c_ubyte * 0x58).from_buffer_copy(cst)
            gw = (ctypes.c_ubyte * 0x148).from_buffer_copy(wst)
            gvec = (ctypes.c_int * 32)(*vec)
            gnv = ctypes.c_int(len(vec))
            gnp = ctypes.c_int(0)
            log = (ctypes.c_longlong * 16000)()
            gpar = list(par)
            if not par[2]:
                gpar[1] = 0
            nl = dll.step(MODES.index(mode), ge, gc, gw, (ctypes.c_int * 18)(*[s32(v) for v in gctx]),
                          (ctypes.c_int * NPAR)(*gpar), gvec, ctypes.byref(gnv), log, ctypes.byref(gnp))
            glog = list(log[:nl])
            unbase(gents, mode)
            diffs = []
            groups = [('self', SELF, BF if mode.startswith('piece') else CF)] + \
                     [(f'player{s}', s, PF) for s in range(4)] + \
                     [(f'piece{s}', s, BF) for s in range(FIRST_PIECE, FIRST_PIECE + max(onp, gnp.value))]
            for name, slot, fl in groups:
                a, b = fields_of(oe, slot * STRIDE, fl), fields_of(bytes(gents), slot * STRIDE, fl)
                if a != b:
                    diffs.append((name, [(n, x, y) for (n, _, _), x, y in zip(fl, a, b) if x != y][:6]))
            if fields_of(ocs, 0, SF) != fields_of(bytes(gc), 0, SF):
                diffs.append(('static', [(n, x, y) for (n, _, _), x, y in zip(SF, fields_of(ocs, 0, SF),
                                                                              fields_of(bytes(gc), 0, SF)) if x != y]))
            if not mode.startswith('piece') and ovec != list(gvec[:gnv.value]):
                diffs.append(('switches', ovec, list(gvec[:gnv.value])))
            if olog != glog:
                n = next((k for k, (x, y) in enumerate(zip(olog, glog)) if x != y), min(len(olog), len(glog)))
                diffs.append(('calls', n, olog[max(0, n - 6):n + 10], glog[max(0, n - 6):n + 10]))
            if diffs:
                bad[mode] += 1
                if sum(bad.values()) <= 10:
                    print('MISMATCH', it, mode, diffs[:3], ctx, par[:7])
        for m in MODES:
            print(f'{m}: {runs[m] - bad[m]}/{runs[m]} identical')
        total = iterations - sum(bad.values())
        print(f'{total}/{iterations} identical')
        return 0 if total == iterations else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000))
