#!/usr/bin/env python3
"""Differential check of breakable_wall.hpp against SonicOrigins.exe's BreakableWall as a wall (data 0).

Runs in the Unicorn emulator BreakableWall's Create 0x18a570 (data 0 in game), Update 0x108c90 (with State_Floor
0x18cb80, the floor 0x18bbb0, the break 0x189b80 and the pieces 0x189d50), the pieces 0x189d50 directly in every mode,
Draw 0x18a990 (with its draw 0x18c5f0), StaticUpdate 0x18ceb0, StageLoad 0x18c020 and StaticLoad 0x189b10: four
players in slots 0..3, the wall in slot 5, a thrown hammer in slot 6, the pieces it makes from slot 10 on; the statics
(BreakableWall, Player, DebugMode, ScreenWrap and its entity, the Zone), the scene's and SceneInfo's values. Stubs for
the engine calls (GetActiveEntities +0x18, GetEntity +0x38, ResetEntity +0x60, CreateEntity +0x70, CheckSceneFolder
+0xc8, Sin256 +0x158, Cos256 +0x160, ATan2 +0x198, DrawLine +0x2c0, DrawSprite +0x2e8, DrawTile +0x300,
LoadSpriteAnimation +0x378, SetSpriteAnimation +0x388, GetTileLayerID +0x3d0, GetTileLayer +0x3d8, GetTile +0x3e8,
SetTile +0x3f0, GetSfx +0x4c8, PlaySfx +0x4d0), for Player_CheckCollisionBox 0x1dfe20 (a fixed function of its
arguments that moves the player), the hammer check 0x9d600, the combo score 0x1e1ba0, and for the wall states not
reconstructed (they only log). Every field of the wall, the pieces made, the players, the static and the order and
arguments of all calls are compared with the core. The executable is read locally and never committed.

    python3 diff_breakable_wall.py /path/to/SonicOrigins.exe [iterations]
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
BW_PTR, PLAYER_PTR, DEBUG_PTR, WRAP_PTR, ZONE_PTR = 0x143db4910, 0x143db5958, 0x143db54c8, 0x143db5048, 0x143db5ce0
API, STUBS, DATA, ENTS, STACK, RET, SCENE = 0x310000000, 0x320000000, 0x330000000, 0x340000000, 0x7ff00000, \
    0x370000000, 0x380000000
SINFO, BSTATIC, PSTATIC, WSTATIC, WENT, ZSTATIC, LAYER, STR = (DATA + 0x400 * i for i in range(8))
DSTATIC = DATA + 0x8000
STRIDE, SELF, HAMMER, FIRST_PIECE, MAXPIECE = 0x400, 5, 6, 10, 200
NSLOT = FIRST_PIECE + MAXPIECE
PLAYER_CLASS, BW_CLASS = 3, 0x31
MODES = ['create', 'update', 'pieces', 'draw', 'static_update', 'stage_load', 'static_load']
ENTRY = {'create': 0x18a570, 'update': 0x108c90, 'pieces': 0x189d50, 'draw': 0x18a990, 'static_update': 0x18ceb0,
         'stage_load': 0x18c020, 'static_load': 0x189b10}
FN = {0x18: 'active', 0x28: 'stop', 0x38: 'entity', 0x40: 'slot', 0x60: 'reset', 0x70: 'create', 0xc8: 'folder', 0x158: 'sin', 0x160: 'cos',
      0x198: 'atan2', 0x2c0: 'line', 0x2e8: 'sprite', 0x300: 'tile', 0x378: 'loadanim', 0x388: 'setanim',
      0x3d0: 'layerid', 0x3d8: 'layer', 0x3e8: 'gettile', 0x3f0: 'settile', 0x3f8: 'copytile', 0x4c8: 'getsfx', 0x4d0: 'playsfx'}
FOLDERS = ['3K_CNZ', '3K_AIZ1', '3K_AIZ2', '3K_LBZ1', '3K_LBZ2', '3K_MGZ', '3K_ICZ1', '3K_ICZ2', 'Global/TicMark.bin',
           'Stage/LedgeBreak3.wav', 'Stage/LedgeBreak.wav', 'Far Plane', 'Scratch']
STATES = [0x18c110, 0x18c140, 0x18c2f0, 0x18c320]   # BurrowFloor, BurrowFloorUp, Ceiling, CorkFloor
OTHER = [0x18cc50, 0x18cbb0, 0x18c890]
HOOKS = {0x1dfe20: 'box', 0x1dff50: 'touch', 0x9d600: 'hammer', 0x1e1ba0: 'score'}
NPAR = 16   # 0 seed, 1 player mask, 2 Player static, 3 the box, 4 the hammer, 5 folder, 6 the thrower, 7 trig seed,
            # 8 the hammer's x, 9 the touch, 10 a side the box mostly gives, 11 a touch mostly made

WF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('update_range_x', 'i', 0x20), ('update_range_y', 'i', 0x24),
      ('active', 'B', 0x54), ('direction', 'B', 0x56), ('draw_group', 'B', 0x57), ('draw_fx', 'B', 0x5b),
      ('visible', 'B', 0x5d), ('state.callback', 'Q', 0x60), ('state.timer', 'i', 0x68), ('state.priority', 'B', 0x6f),
      ('draw_state.callback', 'Q', 0x70), ('draw_state.timer', 'i', 0x78), ('draw_state.priority', 'B', 0x7f),
      ('type', 'B', 0x80), ('only_knux', 'i', 0x84), ('only_mighty', 'i', 0x88), ('size_x', 'i', 0x8c),
      ('size_y', 'i', 0x90), ('no_hammer', 'i', 0x94), ('layer', 'H', 0x9a), ('gravity', 'i', 0xac),
      ('hitbox.left', 'h', 0xb0), ('hitbox.top', 'h', 0xb2), ('hitbox.right', 'h', 0xb4), ('hitbox.bottom', 'h', 0xb6),
      ('start_x', 'i', 0xb8), ('start_y', 'i', 0xbc), ('wrap_flag', 'i', 0xc0), ('layer_group', 'B', 0xc4),
      ('reverse_x', 'i', 0xc8), ('reverse_y', 'i', 0xcc), ('repeat', 'B', 0xd0), ('top_offset', 'b', 0xd1),
      ('layers_broken', 'i', 0x38)]
BF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('vel_x', 'i', 0x18), ('vel_y', 'i', 0x1c), ('update_range_x', 'i', 0x20),
      ('update_range_y', 'i', 0x24), ('angle', 'i', 0x28), ('rotation', 'i', 0x30), ('active', 'B', 0x54),
      ('draw_group', 'B', 0x57), ('draw_fx', 'B', 0x5b), ('visible', 'B', 0x5d), ('state.callback', 'Q', 0x60),
      ('state.timer', 'i', 0x68), ('state.priority', 'B', 0x6f), ('draw_state.callback', 'Q', 0x70),
      ('draw_state.timer', 'i', 0x78), ('draw_state.priority', 'B', 0x7f), ('size_x', 'i', 0x8c),
      ('size_y', 'i', 0x90), ('tile', 'H', 0x98), ('layer', 'H', 0x9a), ('timer', 'i', 0x9c), ('tile_x', 'i', 0xa0),
      ('tile_y', 'i', 0xa4), ('spin', 'i', 0xa8), ('gravity', 'i', 0xac), ('start_x', 'i', 0xb8),
      ('start_y', 'i', 0xbc), ('wrap_flag', 'i', 0xc0)]
PF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('vel_x', 'i', 0x18), ('vel_y', 'i', 0x1c), ('ground_vel', 'i', 0x34),
      ('on_ground', 'i', 0x50), ('collision_plane', 'B', 0x59), ('collision_mode', 'B', 0x5a), ('shield', 'b', 0xe8), ('state.callback', 'Q', 0xf0), ('state.timer', 'i', 0xf8),
      ('state.priority', 'B', 0xff), ('state_100.callback', 'Q', 0x100), ('state_100.timer', 'i', 0x108),
      ('state_100.priority', 'B', 0x10f), ('state_110.callback', 'Q', 0x110), ('state_110.timer', 'i', 0x118),
      ('state_110.priority', 'B', 0x11f), ('animation', 'H', 0x144), ('ani_frames', 'H', 0x190),
      ('player_id', 'H', 0x196), ('character', 'i', 0x1a8), ('field_1d8', 'i', 0x1d8), ('field_1e0', 'i', 0x1e0), ('super_state', 'i', 0x1f4), ('sidekick', 'i', 0x20c), ('jump_offset', 'i', 0x214), ('pushing', 'i', 0x218),
      ('standing', 'i', 0x21c), ('ability_speed', 'i', 0x244)]
SF = [('class_id', 'H', 0), ('frames', 'H', 0x28), ('sfx', 'H', 0x12c), ('far_plane', 'H', 0x12e),
      ('scratch', 'H', 0x130), ('no_score', 'i', 0x134), ('floors', 'i', 0x138), ('kind', 'i', 0x13c),
      ('zone_set', 'i', 0x140)]


def io(fields, var):
    return '\n'.join(f'    F({var}, {n}, 0x{o:x});' for n, _, o in fields)


WRAP = r'''
#include "breakable_wall.hpp"
#include <cmath>
#include <cstring>
#include <initializer_list>
using namespace s3k_breakable_wall;
namespace cp = s3k_collapsing_platform;
typedef long long i64;
#define F(s, m, off) std::memcpy(dir ? (void*)(b + (off)) : (void*)&(s).m, dir ? (const void*)&(s).m : (const void*)(b + (off)), sizeof((s).m))
static void wio(WallEntity& e, unsigned char* b, int dir) {
@WF@
}
static void bio(PieceEntity& e, unsigned char* b, int dir) {
@BF@
}
static void pio(WallPlayer& e, unsigned char* b, int dir) {
@PF@
}
static void sio(WallStatic& e, unsigned char* b, int dir) {
@SF@
}
static std::uint32_t mix(std::initializer_list<i64> v, int seed) {
    std::uint32_t h = (std::uint32_t)seed;
    for (i64 x : v) h = h * 31u + (std::uint32_t)x;
    return (std::uint32_t)((std::uint64_t)h * 2654435761u);
}
static const char* kNames[] = {"3K_CNZ", "3K_AIZ1", "3K_AIZ2", "3K_LBZ1", "3K_LBZ2", "3K_MGZ", "3K_ICZ1", "3K_ICZ2",
                               "Global/TicMark.bin", "Stage/LedgeBreak3.wav", "Stage/LedgeBreak.wav", "Far Plane",
                               "Scratch"};
static int sid(const char* s) { for (int i = 0; i < 13; ++i) if (!std::strcmp(s, kNames[i])) return i; return -1; }
static unsigned char* slotp(unsigned char* ents, int s) { return ents + 0x400 * s; }
struct P { int slot; WallPlayer f; };
struct Eng {
    unsigned char* ents; const int* par; i64* log; int nlog; int npiece = 0; int nbox = 0;
    const WallContext* c; const cp::CollapsingContext* cc;
    PieceEntity pieces[256];
    void add(std::initializer_list<i64> v) { for (i64 x : v) if (nlog < 15990) log[nlog++] = x; }
    int pick(int p, int slot, int seed) { return p == 1 ? 1 : p == 2 ? 0 : (int)(mix({slot}, par[0] + seed) >> 31); }
    std::uint16_t get_tile(std::uint16_t layer, int x, int y) { add({0x3e8, layer, x, y}); return (std::uint16_t)mix({layer, x, y}, par[0] + 3); }
    void set_tile(std::uint16_t layer, int x, int y, std::uint16_t t) { add({0x3f0, layer, x, y, t}); }
    void copy_tile_layer(std::uint16_t dl, int dx, int dy, std::uint16_t sl, int sx, int sy, int w, int h) {
        add({0x3f8, dl, dx, dy, sl, sx, sy, w, h});
    }
    void break_loop() { add({0x28}); }
    std::uint8_t layer_draw_group(std::uint16_t id) { add({0x3d8, id}); return (std::uint8_t)mix({id}, par[0] + 5); }
    std::uint16_t layer_id(const char* s) { add({0x3d0, sid(s)}); return (std::uint16_t)(0x20 + sid(s)); }
    bool in_folder(const char* s) { add({0xc8, sid(s)}); return sid(s) == par[5]; }
    template <class Fn> void for_each_player(Fn f) {
        add({0x18, par[2] ? 3 : 0});   // without the Player static the original walks class 0 (none here)
        if (!par[2]) return;
        for (int s = 0; s < 4; ++s) if (par[1] >> s & 1) {
            P p{s, {}}; pio(p.f, slotp(ents, s), 0);
            bool go = f(p);
            pio(p.f, slotp(ents, s), 1);
            if (!go) return;
        }
    }
    WallPlayer& fields(P& p) { return p.f; }
    int box(P& p, WallEntity& e, const Hitbox* h) {
        pio(p.f, slotp(ents, p.slot), 1);
        unsigned char* b = slotp(ents, p.slot);
        static const int kSide[8] = {1, 1, 1, 1, 0, 2, 3, 4};
        std::uint32_t m = mix({p.slot, nbox, h->left, h->top}, par[0] + par[3]);
        int side = par[10] && (m >> 3 & 3) ? par[10] : kSide[m % 8];
        ++nbox;
        add({21, p.slot, h == &e.hitbox ? 1 : 0, side});
        int vy; std::memcpy(&vy, b + 0x1c, 4); vy += side * 0x1000 - 0x1800; std::memcpy(b + 0x1c, &vy, 4);
        b[0x5a] = (unsigned char)((b[0x5a] + side) & 3);
        pio(p.f, b, 0);
        return side;
    }
    bool hammer_check(WallEntity& e, int& thrower, std::int32_t& hx) {
        add({0x9d600, e.hitbox.left, 1});
        if (!pick(par[4], 5, 9)) return false;
        thrower = par[6];
        hx = par[8];
        return true;
    }
    bool hammer_check(WallEntity& e) {
        add({0x9d600, e.hitbox.left, 0});
        return pick(par[4], 5, 9) != 0;
    }
    bool touch(P& p, WallEntity& e, const Hitbox* h) {
        std::uint32_t m = mix({p.slot, h->left}, par[0] + par[9]);
        int t = par[11] && (m >> 2 & 3) ? 1 : (int)(m % 3);
        add({22, p.slot, h == &e.hitbox ? 1 : 0, t});
        return t == 1;
    }
    int slot(P& p) { add({0x40, p.slot}); return p.slot; }
    std::uint16_t shield_animation(std::uint16_t s) {
        add({0x38, s});
        std::uint16_t v; std::memcpy(&v, slotp(ents, s) + 0x94, 2); return v;
    }
    void set_animation(P& p, std::uint16_t frames, int anim) { add({0x389, p.slot, frames, anim, 0, 0}); }
    P entity(int slot) { add({0x38, slot}); P p{slot, {}}; pio(p.f, slotp(ents, slot), 0); return p; }
    void combo_score(P& p, int x, int y) { add({0x1e1ba0, p.slot, x, y}); }
    void play_sfx(std::uint16_t sfx) { add({0x4d0, sfx, 0, 0xff}); }
    void destroy(WallEntity& e) { add({0x60, 5}); e = WallEntity{}; }
    PieceEntity& create_piece(WallEntity&, int x, int y) {
        add({0x70, 0x31, 1, x, y});
        int s = 10 + npiece;
        std::memset(slotp(ents, s), 0, 0x400);
        std::memcpy(slotp(ents, s) + 8, &x, 4); std::memcpy(slotp(ents, s) + 0xc, &y, 4);
        int rx = (int)(mix({s}, par[0] + 7) & 0xffffff), ry = (int)(mix({s}, par[0] + 8) & 0xffffff);
        std::memcpy(slotp(ents, s) + 0x20, &rx, 4); std::memcpy(slotp(ents, s) + 0x24, &ry, 4);
        PieceEntity& p = pieces[npiece++];
        bio(p, slotp(ents, s), 0);
        return p;
    }
    void piece_done(PieceEntity& p) { bio(p, slotp(ents, 10 + (int)(&p - pieces)), 1); }
    int atan2(int x, int y) { add({0x198, x, y}); return (int)(mix({x, y}, par[7]) & 0xff); }
    int sin256(int a) { add({0x158, a}); return (int)(mix({a}, par[7] + 1) % 513) - 256; }
    int cos256(int a) { add({0x160, a}); return (int)(mix({a}, par[7] + 2) % 513) - 256; }
    void draw_line(int x1, int y1, int x2, int y2, int color, int alpha, int ink, bool screen) { add({0x2c0, x1, y1, x2, y2, color, alpha, ink, screen}); }
    void draw_tic(WallEntity& e, int x, int y) { add({0x2e8, e.direction, x, y}); }
    void draw_wall_tic(WallEntity& e, int x, int y) { add({0x2e8, e.direction, x, y}); }
    void draw_tile(WallEntity&, std::uint16_t t, const std::int32_t* pos) { add({0x300, t, pos[0], pos[1]}); }
    std::uint16_t load_frames(const char* s) { add({0x378, sid(s), 2}); return 0x33; }
    void set_tic_animation(std::uint16_t f) { add({0x388, f, 0, 1, 0}); }
    std::uint16_t get_sfx(const char* s) { add({0x4c8, sid(s)}); return (std::uint16_t)(0x50 + sid(s)); }
    WallStatic* s = nullptr;
    void run_state(WallEntity& e, std::uint64_t cb) {
        if (cb == kStateFloor) state_floor(e, *s, *c, *this);
        else if (cb == kStateWall) state_wall(e, *s, *c, *this);
        else if (cb == kStateBurrow) state_burrow(e, *s, *c, *this);
        else if (cb == kStateBurrowUp) burrow_floor_up(e, *s, *c, *this);
        else if (cb == kStateCeiling) state_ceiling(e, *s, *c, *this);
        else if (cb == kStateCork) state_cork(e, *s, *c, *this);
        else if (cb == kDrawFloor || cb == kDrawWall || cb == kDrawCork) draw_floor(e, *c, *this);
        else add({99, (i64)cb});
    }
};
extern "C" int step(int mode, unsigned char* ents, unsigned char* st, const int* ctx, const int* par, i64* log,
                    int* npiece) {
    WallContext c;
    c.zone_25e = (std::uint8_t)ctx[0]; c.zone_25f = (std::uint8_t)ctx[1]; c.zone_261 = (std::uint8_t)ctx[2];
    c.zone_242 = (std::uint16_t)ctx[3]; c.zone_244 = (std::uint16_t)ctx[4]; c.zone_248 = (std::uint16_t)ctx[5];
    c.zone_timer = ctx[6]; c.scene_4c3404 = ctx[7]; c.debug_flag = (std::uint8_t)ctx[8]; c.has_wrap = ctx[9] != 0;
    c.wrap_78 = ctx[11]; c.shield_slot_base = (std::uint16_t)ctx[13]; c.sfx_roll = (std::uint16_t)ctx[14];
    cp::CollapsingContext cc;
    cc.has_wrap = ctx[9] != 0; cc.wrap_74 = ctx[10]; cc.wrap_78 = ctx[11];
    WallStatic s; sio(s, st, 0);
    static Eng g;
    g.ents = ents; g.par = par; g.log = log; g.nlog = 0; g.npiece = 0; g.nbox = 0; g.c = &c; g.cc = &cc; g.s = &s;
    WallEntity e; wio(e, slotp(ents, 5), 0);
    switch (mode) {
        case 0: create(e, c, g); break;
        case 1: state_run(e.state, e, g); break;
        case 2: make_pieces(e, s, c, g, ctx[12]); break;
        case 3: cp::piece_draw(e, cc, g); break;
        case 4: static_update(s, c, g); break;
        case 5: stage_load(s, c, g); break;
        case 6: static_load(s); break;
    }
    wio(e, slotp(ents, 5), 1);
    sio(s, st, 1);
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


def unbase(buf):
    for slot, off in [(SELF, 0x60), (SELF, 0x70)] + [(s, o) for s in range(4) for o in (0xf0, 0x100, 0x110)]:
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
        for ptr, va in ((API_PTR, API), (SCENEINFO_PTR, SINFO), (BW_PTR, BSTATIC), (ZONE_PTR, ZSTATIC),
                        (SCENE_PTR, SCENE), (DEBUG_PTR, DSTATIC)):
            mu.mem_write(ptr, struct.pack('<Q', va))
        for off in FN:
            mu.mem_write(API + off, struct.pack('<Q', STUBS + off))
            mu.mem_write(STUBS + off, b'\xc3')
        mu.mem_write(RET, b'\xf4')
        mu.hook_add(UC_HOOK_CODE, self.stub, begin=STUBS, end=STUBS + 0xfff)
        for a in list(HOOKS) + OTHER:   # (the reconstructed states run as they are)
            mu.hook_add(UC_HOOK_CODE, self.hook, begin=BASE + a, end=BASE + a)

    def rd(self, a, f):
        return struct.unpack('<' + f, self.mu.mem_read(a, struct.calcsize(f)))[0]

    def wr(self, a, f, v):
        self.mu.mem_write(a, struct.pack('<' + f, v))

    def sid(self, a):
        b = bytes(self.mu.mem_read(a, 64))
        s = b[:b.index(0)].decode()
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
        return 1 if p == 1 else 0 if p == 2 else mix([slot], self.par[0] + seed) >> 31

    def hook(self, mu, address, size, _):
        a = address - BASE
        rcx, rdx, r8 = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX), mu.reg_read(UC_X86_REG_R8)
        me = ENTS + SELF * STRIDE
        value = None
        name = HOOKS.get(a)
        if name == 'box':
            assert rdx == me
            slot = self.slot_of(rcx, 4)
            left, top = self.rd(r8, 'h'), self.rd(r8 + 2, 'h')
            m = mix([slot, self.nbox, left & 0xffffffff, top & 0xffffffff], self.par[0] + self.par[3])
            side = self.par[10] if self.par[10] and m >> 3 & 3 else [1, 1, 1, 1, 0, 2, 3, 4][m % 8]
            self.nbox += 1
            self.log += [21, slot, 1 if r8 == me + 0xb0 else 0, side]
            vy = self.rd(rcx + 0x1c, 'i')
            self.wr(rcx + 0x1c, 'i', s32(vy + side * 0x1000 - 0x1800))
            self.wr(rcx + 0x5a, 'B', (self.rd(rcx + 0x5a, 'B') + side) & 3)   # the box can change the mode
            value = side
        elif name == 'touch':
            assert rdx == me
            slot = self.slot_of(rcx, 4)
            m = mix([slot, self.rd(r8, 'h') & 0xffffffff], self.par[0] + self.par[9])
            t = 1 if self.par[11] and m >> 2 & 3 else m % 3
            self.log += [22, slot, 1 if r8 == me + 0xb0 else 0, t]
            value = t
        elif name == 'hammer':
            assert rcx == me and rdx == me + 0xb0
            self.log += [0x9d600, self.rd(rdx, 'h'), 1 if r8 else 0]
            if self.pick(self.par[4], 5, 9):
                h = ENTS + HAMMER * STRIDE
                self.wr(h + 0x90, 'H', self.par[6])
                self.wr(h + 0x8, 'i', s32(self.par[8]))
                if r8:   # the ceiling asks without a thrower
                    self.wr(r8, 'Q', h)
                value = 1
            else:
                value = 0
        elif name == 'score':
            slot = self.slot_of(rcx, 4)
            self.log += [0x1e1ba0, slot, s32(rdx), s32(rdx >> 32)]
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
        elif name == 'slot':
            slot = self.slot_of(rcx, 4)
            log += [0x40, slot]
            value = slot
        elif name == 'entity':
            log += [0x38, rcx & 0xffff]
            value = ENTS + (rcx & 0xffff) * STRIDE
        elif name == 'reset':
            assert rcx == me and rdx & 0xffff == 0 and r8 == 0
            log += [0x60, 5]
            self.mu.mem_write(me, bytes(STRIDE))
        elif name == 'create':
            assert rcx & 0xffff == BW_CLASS and rdx & 0xffffffff == 1
            s = FIRST_PIECE + self.npiece
            self.npiece += 1
            assert s < NSLOT
            log += [0x70, BW_CLASS, 1, s32(r8), s32(r9)]
            a = ENTS + s * STRIDE
            self.mu.mem_write(a, bytes(STRIDE))
            self.wr(a + 8, 'i', s32(r8))
            self.wr(a + 0xc, 'i', s32(r9))
            self.wr(a + 0x20, 'i', mix([s], par[0] + 7) & 0xffffff)   # as its Create would set them
            self.wr(a + 0x24, 'i', mix([s], par[0] + 8) & 0xffffff)
            value = a
        elif name == 'folder':
            i = self.sid(rcx)
            log += [0xc8, i]
            value = 1 if i == par[5] else 0
        elif name == 'atan2':
            x, y = s32(rcx), s32(rdx)
            log += [0x198, x, y]
            value = mix([x & 0xffffffff, y & 0xffffffff], par[7]) & 0xff
        elif name == 'sin':
            a = s32(rcx)
            log += [0x158, a]
            value = s32(mix([a & 0xffffffff], par[7] + 1) % 513 - 256)
        elif name == 'cos':
            a = s32(rcx)
            log += [0x160, a]
            value = s32(mix([a & 0xffffffff], par[7] + 2) % 513 - 256)
        elif name == 'line':
            log += [0x2c0, s32(rcx), s32(rdx), s32(r8), s32(r9), arg(0), arg(1), arg(2), arg(3) & 0xff]
        elif name == 'sprite':
            assert rcx == BSTATIC + 8 and r8 & 0xff == 0
            log += [0x2e8, self.rd(me + 0x56, 'B'), self.rd(rdx, 'i'), self.rd(rdx + 4, 'i')]
        elif name == 'tile':
            assert rdx & 0xffff == 1 and r8 & 0xffff == 1 and self.rd(rsp + 0x28, 'Q') == 0 and arg(1) & 0xff == 0
            assert r9
            log += [0x300, self.rd(rcx, 'H'), self.rd(r9, 'i'), self.rd(r9 + 4, 'i')]
        elif name == 'loadanim':
            log += [0x378, self.sid(rcx), rdx & 0xff]
            value = 0x33
        elif name == 'setanim':
            if r8 == BSTATIC + 8:
                log += [0x388, rcx & 0xffff, rdx & 0xffff, r9 & 0xff, arg(0)]
            else:   # a player's animator (+0x138)
                log += [0x389, self.slot_of(r8 - 0x138, 4), rcx & 0xffff, rdx & 0xffff, r9 & 0xff, arg(0)]
        elif name == 'layerid':
            i = self.sid(rcx)
            log += [0x3d0, i]
            value = 0x20 + i
        elif name == 'layer':
            log += [0x3d8, rcx & 0xffff]
            self.wr(LAYER + 1, 'B', mix([rcx & 0xffff], par[0] + 5) & 0xff)
            value = LAYER
        elif name == 'gettile':
            l, x, y = rcx & 0xffff, s32(rdx), s32(r8)
            log += [0x3e8, l, x, y]
            value = mix([l, x & 0xffffffff, y & 0xffffffff], par[0] + 3) & 0xffff
        elif name == 'stop':
            log += [0x28]
        elif name == 'copytile':
            log += [0x3f8, rcx & 0xffff, s32(rdx), s32(r8), r9 & 0xffff, arg(0), arg(1), arg(2), arg(3)]
        elif name == 'settile':
            log += [0x3f0, rcx & 0xffff, s32(rdx), s32(r8), r9 & 0xffff]
        elif name == 'getsfx':
            i = self.sid(rcx)
            log += [0x4c8, i]
            value = 0x50 + i
        elif name == 'playsfx':
            log += [0x4d0, rcx & 0xffff, rdx & 0xffffffff, r8 & 0xff]
        self.ret(value)

    def run(self, mode, ents, st, ctx, par):
        mu = self.mu
        self.par, self.log, self.it, self.npiece, self.nbox = par, [], 0, 0, 0
        ents = bytearray(ents)
        me = SELF * STRIDE
        for off in (0x60, 0x70):
            v = struct.unpack_from('<Q', ents, me + off)[0]
            if v:
                struct.pack_into('<Q', ents, me + off, v + BASE)
        for slot in range(4):   # the players' states, as addresses
            v = struct.unpack_from('<Q', ents, slot * STRIDE + 0xf0)[0]
            if 0 < v < 0x10000000:
                struct.pack_into('<Q', ents, slot * STRIDE + 0xf0, v + BASE)
        mu.mem_write(ENTS, bytes(ents))
        mu.mem_write(BSTATIC, bytes(st))
        self.wr(PSTATIC, 'H', PLAYER_CLASS)
        self.wr(PLAYER_PTR, 'Q', PSTATIC if par[2] else 0)
        self.wr(PSTATIC + 0x1174, 'H', ctx[13])
        self.wr(PSTATIC + 0x124e, 'H', ctx[14])
        self.wr(DSTATIC + 0x2230, 'B', ctx[8])
        self.wr(WRAP_PTR, 'Q', WSTATIC if ctx[9] in (1, 2) else 0)
        self.wr(WSTATIC + 0x28, 'Q', WENT if ctx[9] == 1 else 0)
        self.wr(WENT + 0x74, 'i', ctx[10])
        self.wr(WENT + 0x78, 'i', ctx[11])
        self.wr(ZSTATIC + 0x25e, 'B', ctx[0])
        self.wr(ZSTATIC + 0x25f, 'B', ctx[1])
        self.wr(ZSTATIC + 0x261, 'B', ctx[2])
        self.wr(ZSTATIC + 0x242, 'H', ctx[3])
        self.wr(ZSTATIC + 0x244, 'H', ctx[4])
        self.wr(ZSTATIC + 0x248, 'H', ctx[5])
        self.wr(ZSTATIC + 0x14c, 'i', ctx[6])
        self.wr(SCENE + 0x4c3404, 'i', ctx[7])
        self.wr(SINFO + 0x2c, 'i', 0)
        self.wr(SINFO, 'Q', ENTS + me)
        sp = STACK - 0x100
        self.wr(sp, 'Q', RET)
        mu.reg_write(UC_X86_REG_RSP, sp)
        mu.reg_write(UC_X86_REG_RCX, BSTATIC if mode == 'static_load' else ENTS + me)
        mu.reg_write(UC_X86_REG_RDX, ctx[12] & 0xffffffff if mode == 'pieces' else 0)
        mu.emu_start(BASE + ENTRY[mode], RET, count=5000000)
        out = bytearray(mu.mem_read(ENTS, NSLOT * STRIDE))
        unbase(out)
        return out, bytearray(mu.mem_read(BSTATIC, 0x148)), self.log, self.npiece


def scenario(r):
    mode = r.choice(MODES + ['update'] * 12 + ['create'] * 4 + ['pieces'] * 6 + ['draw'] * 2 + ['static_update'] * 2)
    ents = bytearray(r.randbytes(FIRST_PIECE * STRIDE)) + bytearray((NSLOT - FIRST_PIECE) * STRIDE)
    me = SELF * STRIDE
    put = lambda f, o, v, base=me: struct.pack_into('<' + f, ents, base + o, s32(v) if f == 'i' else v)
    x, y = r.randint(0, 0x20000000), r.randint(0, 0x20000000)
    put('i', 0x8, x)
    put('i', 0xc, y)
    put('i', 0xb8, r.choice([x, x + r.randint(-0x400000, 0x400000)]))
    put('i', 0xbc, r.choice([y, y + r.randint(-0x400000, 0x400000)]))
    put('Q', 0x60, r.choice([0x18cb80] * 8 + [0x18ce70] * 8 + STATES * 6 + OTHER + [0]))
    put('Q', 0x70, r.choice([0x18c5f0] * 6 + [0x18c8e0] * 6 + [0x18c350] * 6 + [0]))
    put('i', 0x38, r.choice([0, 0, 1, 3]))
    ents[me + 0xd0] = r.choice([0, 0, 1, 2, 0xff])
    for o in (0x68, 0x78):
        put('i', o, r.choice([0, 0, 1]))
    for o in (0x6f, 0x7f):
        ents[me + o] = r.choice([0, 0, 0, 1, 0xff])
    ents[me + 0x80] = r.choice([0, 1, 1, 1, 2, 3, 4, 5, 5, 6, 7, 0xff])
    put('i', 0x84, r.choice([0, 0, 0, 1, 2]))
    put('i', 0x88, r.choice([0, 0, 0, 1, 2]))
    if mode == 'create':
        put('i', 0x8c, r.choice([0, 0x20000, 0x10000, 0x40000, 0x28000, r.getrandbits(32), r.getrandbits(32)]))
        put('i', 0x90, r.choice([0, 0x70000, 0x20000, 0x80000, r.getrandbits(32), r.getrandbits(32)]))
        put('H', 0x9a, r.choice([0, 1, 2, 2, 3, r.getrandbits(16)]))
    else:
        put('i', 0x8c, r.choice([0, 1, 2, 2, 3, 4, r.randint(-2, 9)]))
        put('i', 0x90, r.choice([0, 1, 2, 4, 7, 7, 8, r.randint(-2, 12)]))
    put('i', 0x94, r.choice([0, 0, 0, 1]))
    put('i', 0xc0, r.choice([0, 0, 0, 1]))
    put('i', 0xc8, r.choice([0, 0, 1, 2]))
    put('i', 0xcc, r.choice([0, 0, 1, 2]))
    ents[me + 0xd1] = r.choice([0, 14, 18, 24, 28, 0x80, r.getrandbits(8)])
    for s in range(4):
        b = s * STRIDE
        put('i', 0x18, r.randint(-0x80000, 0x80000), b)
        put('i', 0x1c, r.choice([0, r.randint(-0x80000, 0x80000), 0x1800, 0x800, 0x1000, 0x1000]), b)
        put('i', 0x50, r.choice([0, 1, 1]), b)
        ents[b + 0x5a] = r.choice([0, 0, 1, 2, 3])
        ents[b + 0xe8] = r.choice([0, 0, 1, 4, 5, 6, 0x80, 0xff])
        put('i', 0x8, r.choice([x, x + 1, x - 1, r.randint(0, 0x20000000)]), b)
        put('i', 0x34, r.choice([0, 0x48000, -0x48000, 0x47fff, -0x47fff, r.randint(-0xc0000, 0xc0000)]), b)
        put('Q', 0xf0, r.choice([0, 0x1e7c10, 0x1e7c10, 0x1e43f0, 0x1ec680, 0x1ec590]), b)
        put('i', 0xf8, r.choice([0, 0, 3]), b)
        ents[b + 0xff] = r.choice([0, 0, 0, 1, 0xff])
        put('H', 0x144, r.choice([0xf, 0xf, 0x46, 0x46, 0x47, 0x47, 0x4a, 0, 5, 0x10, 0x11, 0x1c, 0x38, 0x40, 0xe, 0x12]), b)
        ents[b + 0x59] = r.choice([0, 1, 1, 2, 4, 5])
        put('H', 0x196, r.choice([0, 0, 1]), b)
        put('i', 0x214, r.choice([0, 0x50000, -0x50000]), b)
        put('Q', 0x100, r.choice([0, 0x1e7c10, 0x1234]), b)
        put('Q', 0x110, r.choice([0, 0x1e43f0, 0x5678]), b)
        for o in (0x10f, 0x11f):
            ents[b + o] = r.choice([0, 0, 0, 1, 0xff])
        put('i', 0x18, r.choice([r.randint(-0x80000, 0x80000), 0x30000, -0x30000, 0x40000, 0x40004, -0x40004]), b)
        put('i', 0x1f4, r.choice([0, 0, 2, 1]), b)
        put('i', 0x244, r.randint(-0x80000, 0x80000), b)
        if r.random() < 0.3:
            ents[b + 0xe8] = 3
        put('i', 0x1a8, r.choice([1, 1, 2, 4, 4, 8, 0x10, 0x10, 0]), b)
        put('i', 0x1e0, r.choice([0, 0, 1]), b)
        put('i', 0x20c, r.choice([0, 0, 0, 1]), b)
    st = bytearray(r.randbytes(0x148))
    struct.pack_into('<H', st, 0, BW_CLASS)
    struct.pack_into('<H', st, 0x130, r.choice([0, 0x21, r.getrandbits(16)]))
    struct.pack_into('<i', st, 0x134, r.choice([0, 0, 1, 2]))
    struct.pack_into('<i', st, 0x138, r.choice([0, 1, 1, 1]))
    struct.pack_into('<i', st, 0x13c, r.choice([0, 1, 1, 2, 3, 4, 5, -1]))
    struct.pack_into('<i', st, 0x140, r.choice([0, 0, 1]))
    ctx = [r.getrandbits(8), r.getrandbits(8), r.getrandbits(8), r.getrandbits(16), r.getrandbits(16),
           r.getrandbits(16), r.choice([0, 1, 2, 3, 100]), r.choice([0, 3, 4, 5]), r.choice([0, 1, 1, 2]),
           r.choice([0, 0, 1, 1, 2]), r.choice([0, r.randint(-0x8000000, 0x8000000)]),
           r.choice([0, y, y // 2, r.randint(-0x20000000, 0x20000000)]), r.choice([0, 1, 2, 2, 2, 3, 4, -1]),
           r.choice([0, 6, 6]), r.getrandbits(16)]
    if mode == 'create' and ctx[9] == 1 and r.random() < 0.3:
        ctx[11] = r.choice([0x100000 * r.randint(-8, 8), -699051])
        put('i', 0xc, int(ctx[11] / 2) + ctx[11] + r.choice([0, 0, 1]))
    if ctx[9] != 1:   # the draw reads the ScreenWrap's entity only through its checks; keep the flag meaningful
        pass
    par = [0] * NPAR
    par[0] = r.getrandbits(31)
    par[1] = r.choice([0, 1, 3, 0xf, r.getrandbits(4)])
    par[2] = r.choice([0, 1, 1, 1])
    par[3] = r.getrandbits(16)
    par[4] = r.choice([0, 2, 2, 2, 1])
    par[5] = r.choice(list(range(8)) + [-1, -1, 1, 1])
    par[6] = r.randrange(4)
    par[7] = r.getrandbits(16)
    par[8] = s32(r.choice([x, x + 1, x - 1, r.randint(0, 0x20000000)]))
    par[9] = r.getrandbits(16)
    if r.random() < 0.6:
        par[10] = r.choice([1, 4, 4])
    par[11] = r.choice([0, 1, 1])
    state = struct.unpack_from('<Q', ents, me + 0x60)[0]
    if state in (0x18c2f0, 0x18c320) and r.random() < 0.5:   # the ceiling and the cork floor, from below
        for s in range(4):
            put('i', 0x1c, r.randint(-0x80000, 0), s * STRIDE)
            put('H', 0x144, r.choice([0xf, 0x10, 0x11, 0x1c, 0x38, 0x40, 0x46, 0x47]), s * STRIDE)
            ents[s * STRIDE + 0x59] = r.choice([1, 4, 5])
        par[10] = 4
    elif state == 0x18c320 and r.random() < 0.6:   # the cork floor, from above
        for s in range(4):
            put('i', 0x1c, r.randint(0, 0x80000), s * STRIDE)
            put('H', 0x144, r.choice([0xf, 0xf, 0x46, 0x47]), s * STRIDE)
            ents[s * STRIDE + 0x59] = r.choice([1, 4, 5])
        par[11] = 1
    if state == 0x18c320 and r.random() < 0.3:
        put('i', 0x8c, r.randint(-3, 3))
    for slot in range(6, 10):   # the shields' animations (not the wall's slot 5)
        struct.pack_into('<H', ents, slot * STRIDE + 0x94, r.choice([2, 2, 0, 1]))
    return mode, ents, st, ctx, par


def fields_of(buf, base, fields):
    return [struct.unpack_from('<' + f, buf, base + o)[0] for _, f, o in fields]


def main(exe, iterations=20000):
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'w.cpp'
        src.write_text(WRAP.replace('@WF@', io(WF, 'e')).replace('@BF@', io(BF, 'e')).replace('@PF@', io(PF, 'e'))
                       .replace('@SF@', io(SF, 'e')))
        lib = Path(tmp) / 'w.so'
        subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', f'-I{ROOT}',
                        str(src), '-o', str(lib)], check=True)
        dll = ctypes.CDLL(str(lib))
        orig = Original(exe)
        r = random.Random(0x5741_4c4c)
        bad = {m: 0 for m in MODES}
        runs = {m: 0 for m in MODES}
        for it in range(iterations):
            mode, ents, st, ctx, par = scenario(r)
            runs[mode] += 1
            gctx = list(ctx)
            gctx[9] = 1 if ctx[9] == 1 else 0
            try:
                oe, ost, olog, onp = orig.run(mode, ents, st, ctx, par)
            except Exception:
                print('CRASH', it, mode, hex(orig.mu.reg_read(UC_X86_REG_RIP)), ctx, par)
                raise
            gents = bytearray(ents)
            ge = (ctypes.c_ubyte * len(gents)).from_buffer(gents)
            gs = (ctypes.c_ubyte * 0x148).from_buffer_copy(st)
            gnp = ctypes.c_int(0)
            log = (ctypes.c_longlong * 16000)()
            gpar = list(par)
            if not par[2]:
                gpar[1] = 0
            nl = dll.step(MODES.index(mode), ge, gs, (ctypes.c_int * 15)(*[s32(v) for v in gctx]),
                          (ctypes.c_int * NPAR)(*gpar), log, ctypes.byref(gnp))
            glog = list(log[:nl])
            unbase(gents)
            diffs = []
            groups = [('self', SELF, WF)] + [(f'player{s}', s, PF) for s in range(4)] + \
                     [(f'piece{s}', s, BF) for s in range(FIRST_PIECE, FIRST_PIECE + max(onp, gnp.value))]
            for name, slot, fl in groups:
                a, b = fields_of(oe, slot * STRIDE, fl), fields_of(bytes(gents), slot * STRIDE, fl)
                if a != b:
                    diffs.append((name, [(n, x, y) for (n, _, _), x, y in zip(fl, a, b) if x != y][:6]))
            if fields_of(ost, 0, SF) != fields_of(bytes(gs), 0, SF):
                diffs.append(('static', [(n, x, y) for (n, _, _), x, y in zip(SF, fields_of(ost, 0, SF),
                                                                              fields_of(bytes(gs), 0, SF)) if x != y]))
            if olog != glog:
                n = next((k for k, (x, y) in enumerate(zip(olog, glog)) if x != y), min(len(olog), len(glog)))
                diffs.append(('calls', n, olog[max(0, n - 6):n + 10], glog[max(0, n - 6):n + 10]))
            if diffs:
                bad[mode] += 1
                if sum(bad.values()) <= 10:
                    print('MISMATCH', it, mode, diffs[:3], ctx, par[:8])
        for m in MODES:
            print(f'{m}: {runs[m] - bad[m]}/{runs[m]} identical')
        total = iterations - sum(bad.values())
        print(f'{total}/{iterations} identical')
        return 0 if total == iterations else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000))
