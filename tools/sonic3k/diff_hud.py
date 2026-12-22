#!/usr/bin/env python3
"""Differential check of hud.hpp against the HUD object of SonicOrigins.exe.

Runs the object's functions in the Unicorn emulator: Create 0x1ce310, Update 0x1ce0d0, LateUpdate 0x1cf730,
Draw 0x1ce730, StageLoad 0x1cf940, the static's initialiser 0x10d9e0, the super buttons 0x1ce110 and DrawNumbers
0x10e170, on random players (slots 0..3), the HUD (slot 4), cameras (slots 5..8), a random static, scene,
SceneInfo, screens and globals. Stubs: the engine calls (the active iterator +0x18, GetEntity +0x38, the screen
count +0xf0, DrawSprite +0x2e8, LoadSpriteAnimation +0x378, SetSpriteAnimation +0x388, ProcessAnimation +0x3c8,
GetSfx +0x4c8, the device +0x530, the viewable variable +0x600) and the routines of others (the state runner
0x1400ad8f0, the save RAM 0x1f0f40, the input type 0x1400ddde0, the key's button 0x1400f0ca0, Player static
+0x12b8). The animators' frames point at a random frame table. Every field of the HUD, the players, the static and
the scene and the order and arguments of all calls are compared with the core. The executable is read locally and
never committed.

    python3 diff_hud.py /path/to/SonicOrigins.exe [iterations]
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
API_PTR, SCENEINFO_PTR, SCENE_PTR, SCREEN_PTR, KEYS_PTR = 0x142e70150, 0x142e70188, 0x144000210, 0x142e70190, 0x142e70198
STATIC_PTR, PLAYER_PTR, ZONE_PTR, GAME_PTR = 0x143db5688, 0x143db5958, 0x143db5ce0, 0x143db52b0
INPUT_PTR, LIFE_ICONS = 0x142e70160, 0x14285ab3c
ENTRY = {'create': 0x1ce310, 'update': 0x1ce0d0, 'late': 0x1cf730, 'draw': 0x1ce730, 'load': 0x1cf940,
         'init': 0x10d9e0, 'buttons': 0x1ce110, 'numbers': 0x10e170}
MODES = list(ENTRY)
API, STUBS, DATA, ENTS, STACK, RET = 0x310000000, 0x320000000, 0x330000000, 0x340000000, 0x7ff00000, 0x370000000
SINFO, XSTATIC, PSTATIC, ZSTATIC, GSTATIC, SAVE, POS, FRAMES = (DATA + 0x1000 * i for i in range(8))
INPUT = POS + 0x100
KEYS = 0x350000000
SCREENS = 0x360000000
SCENE = 0x380000000
NSLOT, STRIDE, SELF = 9, 0x400, 4
FN = {0x18: 'active', 0x38: 'get', 0xf0: 'screens', 0x2e8: 'draw', 0x378: 'frames', 0x388: 'anim',
      0x3c8: 'process', 0x4c8: 'sfx', 0x530: 'device', 0x600: 'viewable'}
HOOKS = {0xad8f0: 'state', 0x1f0f40: 'save', 0xddde0: 'input', 0xf0ca0: 'button'}
CAN_SUPER = STUBS + 0x800
PLAYER_STATES = [0, 0x1e63a0, 0x1e7ac0, 0x1e7f80, 0x1e7bf0, 0x1e1234]
NFRAME = 48   # the frame table: frames -16..31

EF = [('active', 'B', 0x54), ('draw_group', 'B', 0x57), ('ink', 'B', 0x5c), ('visible', 'B', 0x5d),
      ('state', 'Q', 0x60), ('score_x', 'i', 0x70), ('score_y', 'i', 0x74), ('time_x', 'i', 0x78),
      ('time_y', 'i', 0x7c), ('rings_x', 'i', 0x80), ('rings_y', 'i', 0x84), ('lives_x', 'i', 0x88),
      ('lives_y', 'i', 0x8c), ('super_offset', 'i', 0xb4), ('screen_index', 'i', 0x188),
      ('time_flash', 'i', 0x18c), ('ring_flash', 'i', 0x190), ('hide_time', 'B', 0x194), ('hide_rings', 'B', 0x195),
      ('show_ms', 'B', 0x338)]
EF += [(f'life_frames[{i}]', 'i', 0x90 + 4 * i) for i in range(4)]
EF += [(f'lives[{i}]', 'i', 0xa0 + 4 * i) for i in range(4)]
EF += [(f'screen_states[{i}]', 'Q', 0xb8 + 16 * i) for i in range(4)]
for n, o in (('screen_score', 0xf8), ('screen_time', 0x118), ('screen_rings', 0x138), ('screen_lives', 0x158)):
    EF += [(f'{n}[{i}][{k}]', 'i', o + 8 * i + 4 * k) for i in range(4) for k in range(2)]
EF += [(f'frame[{i}]', 'i', 0x1a0 + 0x20 * i) for i in range(13)]
EF += [(f'anim[{i}]', 'h', 0x1a4 + 0x20 * i) for i in range(13)]
EF += [(f'frame_count[{i}]', 'H', 0x1ae + 0x20 * i) for i in range(13)]
PF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('class_id', 'H', 0x3e), ('rings', 'i', 0xd0), ('lives', 'i', 0xd4),
      ('score', 'i', 0xd8), ('hyper_ring', 'i', 0xe4), ('state', 'Q', 0xf0), ('camera', 'Q', 0x130),
      ('player_id', 'H', 0x196), ('character', 'i', 0x1a8), ('super_state', 'i', 0x1f4), ('controller', 'B', 0x2a0),
      ('field_2c4', 'i', 0x2c4), ('field_308', 'i', 0x308)]
SF = [('class_id', 'H', 0), ('field_2', 'H', 2), ('frames', 'H', 4), ('button_frames', 'H', 6), ('sfx_click', 'H', 8),
      ('sfx_starpost', 'H', 0xa), ('show_prompt', 'B', 0xc), ('marker_timer', 'i', 0x20)]
SF += [(f'swap_timers[{i}]', 'i', 0x24 + 4 * i) for i in range(4)]
CF = [('in_editor', 'si', 0x2c, 'i'), ('screen_id', 'si', 0x20, 'i'), ('debug_mode', 'si', 0x34, 'i'),
      ('time_enabled', 'si', 0x3c, 'i'), ('ms', 'si', 0x44, 'B'), ('seconds', 'si', 0x45, 'B'),
      ('minutes', 'si', 0x46, 'B'), ('game_mode', 'sc', 0, 'i'), ('scene_4', 'sc', 4, 'B'),
      ('swap_queue', 'sc', 0x4c33e4, 'i'), ('field_4c33f0', 'sc', 0x4c33f0, 'i'), ('ring_style', 'sc', 0x4c3404, 'i'),
      ('competition', 'sc', 0x4c34dc, 'i'), ('lives_override', 'sc', 0x4c34e0, 'i'),
      ('hud_visible', 'sc', 0x4c34e4, 'i'), ('lives_visible', 'sc', 0x4c34e8, 'i'), ('mode_3510', 'sc', 0x4c3510, 'i'),
      ('field_4c3524', 'sc', 0x4c3524, 'i'), ('field_4c3528', 'sc', 0x4c3528, 'i'), ('options', 'sc', 0xc2cb4, 'i'),
      ('time_capped', 'sc', 0xc3350, 'i'), ('timer', 'sc', 0xc33b4, 'i'), ('zone_draw_group', 'zs', 0x262, 'B'),
      ('player_class', 'ps', 0, 'H'), ('game_flag_39', 'gs', 0x39, 'B'), ('input_global', 'abs', INPUT, 'i'),
      ('life_icons', 'abs', LIFE_ICONS, 'B')]
for i in range(4):
    CF += [(f'screens[{i}].{n}', 'scr', i * 0x96030 + 0x96000 + 4 * k, 'i') for k, n in
           enumerate(('x', 'y', 'width', 'height'))]
WHERE = {'si': SINFO, 'sc': SCENE, 'zs': ZSTATIC, 'ps': PSTATIC, 'gs': GSTATIC, 'abs': 0, 'scr': SCREENS}
NPAR = 160
# par: 1..3 input types, 4 device, 5 button key, 6 screen count, 7 can_super present, 8 its value, 9 emeralds,
# 10 digits, 11 value, 12 animator, 13 key map seed, 14 x for numbers, 15 y, 19 active count, 20..23 active players,
# 64..111 frame widths, 112..159 frame heights


def io(fields, var):
    return '\n'.join(f'    F({var}, {n}, 0x{o:x});' for n, f, o in fields)


WRAP = r'''
#include "hud.hpp"
#include <cstring>
#include <initializer_list>
using namespace s3k_hud;
typedef long long i64;
#define F(s, m, off) std::memcpy(dir ? (void*)(b + (off)) : (void*)&(s).m, dir ? (const void*)&(s).m : (const void*)(b + (off)), sizeof((s).m))
static void hio(HudEntity& e, unsigned char* b, int dir) {
%s
}
static void pio(HudPlayer& e, unsigned char* b, int dir) {
%s
}
static void sio(HudStatic& e, unsigned char* b, int dir) {
%s
}
struct Eng {
    HudEntity* self; HudPlayer* players; unsigned char* ents; const int* par; i64* log; int nlog; int inputs;
    void add(std::initializer_list<i64> v) { for (i64 x : v) log[nlog++] = x; }
    void set_animation(HudEntity& e, int which, std::uint16_t frames, std::uint16_t anim, bool force, std::int32_t frame) {
        add({2, which, frames, anim, force, frame});
        e.frame[which] = frame; e.anim[which] = (std::int16_t)anim;
        e.frame_count[which] = (std::uint16_t)((anim * 3 + frames) & 0x1f);
    }
    void process_animation(HudEntity&, int which) { add({3, which}); }
    void draw_sprite(HudEntity& e, int which, std::int32_t x, std::int32_t y, bool rel) { add({4, which, x, y, rel, e.ink, e.frame[which]}); }
    std::int16_t frame_width(HudEntity&, int, std::int32_t f) { return (std::int16_t)par[64 + f + 16]; }
    std::int16_t frame_height(HudEntity&, int, std::int32_t f) { return (std::int16_t)par[112 + f + 16]; }
    HudPlayer& player(std::uint16_t s) { return players[s]; }
    template <class Fn> void for_each_player(std::uint16_t cls, Fn f) {
        add({5, cls});
        for (int i = 0; i < par[19]; ++i) f(players[par[20 + i]]);
    }
    std::int32_t camera_screen(std::uint64_t cam) {
        std::int32_t v; std::memcpy(&v, ents + (cam - 0x%xULL) + 0x78, 4); return v;
    }
    std::int32_t can_super() { if (!par[7]) return -1; add({35}); return par[8] & 0xff; }
    std::int32_t screen_count() { add({34}); return par[6]; }
    void run_state(HudEntity&, int i) { add({30, i}); }
    std::int32_t save_emeralds() { add({36}); return par[9]; }
    std::int32_t input_type() { add({32}); return par[1 + (inputs++ %% 3)]; }
    std::int32_t device(std::uint8_t c) { add({31, c}); return par[4]; }
    std::int32_t key_map(std::uint8_t c, int off) { return (std::int32_t)(c * 31 + off * 7 + par[13]); }
    std::uint8_t button_frame(std::int32_t key) { add({33, key}); return (std::uint8_t)(key * 5 + par[5]); }
    std::uint16_t load_frames(const char* p) { add({19, (i64)std::strlen(p), p[0]}); return (std::uint16_t)(0x70 + std::strlen(p)); }
    std::uint16_t get_sfx(const char* p) { add({21, (i64)std::strlen(p)}); return (std::uint16_t)(0x30 + std::strlen(p)); }
    void add_viewable(const char* name, HudEntity&) { add({23, (i64)std::strlen(name), 0, 0, 1}); }
};
extern "C" int step(int mode, unsigned char* ents, unsigned char* st, int* sc, const int* par, i64* log) {
    static HudPlayer players[4];
    for (int i = 0; i < 4; ++i) { players[i] = HudPlayer{}; pio(players[i], ents + i * 0x400, 0); }
    HudEntity e; hio(e, ents + %d * 0x400, 0);
    HudStatic s; sio(s, st, 0);
    HudScene c;
%s
    Eng g{ &e, players, ents, par, log, 0, 0 };
    switch (mode) {
        case 0: create(e, s, c, g); break;
        case 1: update(e, g); break;
        case 2: late_update(e, s, c, g); break;
        case 3: draw(e, s, c, g); break;
        case 4: stage_load(s, c, g); break;
        case 5: std::memset(st, 0, 0x34); static_init(s); break;
        case 6: update_buttons(e, s, g); break;
        case 7: { std::int32_t x = par[14]; draw_numbers(e, par[12], x, par[15], par[11], par[10], g); g.add({99, x}); break; }
    }
    for (int i = 0; i < 4; ++i) pio(players[i], ents + i * 0x400, 1);
    hio(e, ents + %d * 0x400, 1);
    sio(s, st, 1);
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
    return WRAP % (io(EF, 'e'), io(PF, 'e'), io(SF, 'e'), ENTS, SELF, rd, SELF, wr)


def s32(v):
    v &= 0xffffffff
    return v - (1 << 32) if v >> 31 else v


def s16(v):
    v &= 0xffff
    return v - (1 << 16) if v >> 15 else v


class Original:
    def __init__(self, exe):
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_64)
        load(mu, exe)
        for va, size in ((API, 0x1000), (STUBS, 0x1000), (DATA, 0x8000), (ENTS, 0x3000), (RET, 0x1000),
                         (KEYS, 0x10000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        mu.mem_map(STACK - 0x10000, 0x20000, UC_PROT_ALL)
        mu.mem_map(SCENE, 0x4c4000, UC_PROT_ALL)
        mu.mem_map(SCREENS, 0x259000, UC_PROT_ALL)
        for ptr, va in ((API_PTR, API), (SCENEINFO_PTR, SINFO), (STATIC_PTR, XSTATIC), (SCENE_PTR, SCENE),
                        (PLAYER_PTR, PSTATIC), (ZONE_PTR, ZSTATIC), (GAME_PTR, GSTATIC), (SCREEN_PTR, SCREENS),
                        (KEYS_PTR, KEYS), (INPUT_PTR, INPUT)):
            mu.mem_write(ptr, struct.pack('<Q', va))
        for off in FN:
            mu.mem_write(API + off, struct.pack('<Q', STUBS + off))
            mu.mem_write(STUBS + off, b'\xc3')
        mu.mem_write(CAN_SUPER, b'\xc3')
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

    def animator(self, a):
        off = a - (ENTS + SELF * STRIDE) - 0x198
        assert 0 <= off < 13 * 0x20 and off % 0x20 == 0, hex(a)
        return off // 0x20

    def string(self, a):
        return bytes(self.mu.mem_read(a, 64)).split(b'\0')[0]

    def hook(self, mu, address, size, _):
        name = HOOKS[address - BASE]
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        log, par = self.log, self.par
        value = None
        if name == 'state':
            self_ptr = ENTS + SELF * STRIDE
            assert rdx == self_ptr
            off = rcx - self_ptr
            log += [30, -1 if off == 0x60 else (off - 0xb8) // 16]
        elif name == 'save':
            log.append(36)
            value = SAVE
        elif name == 'input':
            log.append(32)
            value = par[1 + self.inputs % 3]
            self.inputs += 1
        elif name == 'button':
            key = s32(rcx)
            log += [33, key]
            value = (key * 5 + par[5]) & 0xff
        self.ret(value)

    def stub(self, mu, address, size, _):
        if address == CAN_SUPER:
            self.log.append(35)
            self.ret(self.par[8] & 0xff)
            return
        name = FN[address - STUBS]
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        r8, r9 = mu.reg_read(UC_X86_REG_R8), mu.reg_read(UC_X86_REG_R9)
        rsp = mu.reg_read(UC_X86_REG_RSP)
        par, log = self.par, self.log
        value = None
        if name == 'active':
            if self.rd(rdx, 'Q') == 0:
                log += [5, rcx & 0xffff]
                self.it = 0
            if self.it < par[19]:
                self.wr(rdx, 'Q', ENTS + par[20 + self.it] * STRIDE)
                self.it += 1
                value = 1
            else:
                value = 0
        elif name == 'get':
            value = ENTS + (rcx & 0xffff) * STRIDE
        elif name == 'screens':
            assert rcx & 0xffffffff == 0xc
            log.append(34)
            value = par[6]
        elif name == 'draw':
            w = self.animator(rcx)
            ink = self.rd(ENTS + SELF * STRIDE + 0x5c, 'B')
            log += [4, w, self.rd(rdx, 'i'), self.rd(rdx + 4, 'i'), 1 if r8 & 0xff else 0, ink, self.rd(rcx + 8, 'i')]
        elif name == 'anim':
            w = self.animator(r8)
            frame = self.rd(rsp + 0x28, 'i')
            frames, anim = rcx & 0xffff, rdx & 0xffff
            log += [2, w, frames, anim, 1 if r9 & 0xff else 0, frame]
            self.wr(r8 + 8, 'i', frame)
            self.wr(r8 + 0xc, 'h', s16(anim))
            self.wr(r8 + 0x16, 'H', (anim * 3 + frames) & 0x1f)
        elif name == 'process':
            log += [3, self.animator(rcx)]
        elif name == 'frames':
            assert rdx & 0xff == 2
            p = self.string(rcx)
            log += [19, len(p), p[0]]
            value = 0x70 + len(p)
        elif name == 'sfx':
            p = self.string(rcx)
            log += [21, len(p)]
            value = 0x30 + len(p)
        elif name == 'device':
            log += [31, rcx & 0xff]
            value = par[4]
        elif name == 'viewable':
            assert rdx == ENTS + SELF * STRIDE + 0x5d
            log += [23, len(self.string(rcx)), r8 & 0xffffffff, r9 & 0xffffffff, self.rd(rsp + 0x28, 'i')]
        self.ret(value)

    def run(self, mode, ents, st, sc, par):
        mu = self.mu
        self.par, self.log, self.inputs, self.it = par, [], 0, 0
        ents = bytearray(ents)
        for i in range(4):
            v = struct.unpack_from('<Q', ents, i * STRIDE + 0xf0)[0]
            if v:
                struct.pack_into('<Q', ents, i * STRIDE + 0xf0, v + BASE)
        for k in range(13):
            struct.pack_into('<Q', ents, SELF * STRIDE + 0x198 + 0x20 * k, FRAMES + 16 * 0x52)
        mu.mem_write(ENTS, bytes(ents))
        mu.mem_write(XSTATIC, bytes(st))
        table = bytearray(NFRAME * 0x52)
        for i in range(NFRAME):
            struct.pack_into('<hh', table, i * 0x52 + 4, par[64 + i], par[112 + i])
        mu.mem_write(FRAMES, bytes(table))
        keys = bytearray(0x10000)
        for c in range(256):
            for off in (0x68, 0x80):
                struct.pack_into('<i', keys, c * 0x90 + off, s32(c * 31 + off * 7 + par[13]))
        mu.mem_write(KEYS, bytes(keys))
        for (name, where, off, f), v in zip(CF, sc):
            self.wr(WHERE[where] + off, f, v & ((1 << (8 * struct.calcsize(f))) - 1) if f in 'BH' else v)
        self.wr(PSTATIC + 0x12b8, 'Q', CAN_SUPER if par[7] else 0)
        self.wr(SAVE + 0xd0, 'i', par[9])
        self_ptr = ENTS + SELF * STRIDE
        self.wr(SINFO, 'Q', self_ptr)
        sp = STACK - 0x100
        self.wr(sp, 'Q', RET)
        if mode == 'numbers':
            self.wr(POS, 'i', par[14])
            self.wr(POS + 4, 'i', par[15])
            self.wr(sp + 0x28, 'i', par[10])
            mu.reg_write(UC_X86_REG_RDX, self_ptr + 0x198 + 0x20 * par[12])
            mu.reg_write(UC_X86_REG_R8, POS)
            mu.reg_write(UC_X86_REG_R9, par[11] & 0xffffffff)
        mu.reg_write(UC_X86_REG_RSP, sp)
        mu.reg_write(UC_X86_REG_RCX, XSTATIC if mode == 'init' else self_ptr)
        mu.emu_start(BASE + ENTRY[mode], RET, count=2000000)
        if mode == 'numbers':
            self.log += [99, self.rd(POS, 'i')]
        out_sc = []
        for name, where, off, f in CF:
            v = self.rd(WHERE[where] + off, f)
            out_sc.append(s32(v) if f == 'i' else v)
        out = bytearray(mu.mem_read(ENTS, NSLOT * STRIDE))
        for i in range(4):
            v = struct.unpack_from('<Q', out, i * STRIDE + 0xf0)[0]
            if v:
                struct.pack_into('<Q', out, i * STRIDE + 0xf0, v - BASE)
        return out, bytearray(mu.mem_read(XSTATIC, 0x34)), out_sc, self.log


def scenario(r):
    mode = r.choice(MODES + ['draw'] * 8 + ['late'] * 3 + ['create', 'buttons', 'numbers'] * 2)
    ents = bytearray(r.getrandbits(8) for _ in range(NSLOT * STRIDE))
    for i in range(4):
        b = i * STRIDE
        struct.pack_into('<Q', ents, b + 0xf0, r.choice(PLAYER_STATES + PLAYER_STATES[2:5]))
        struct.pack_into('<Q', ents, b + 0x130, r.choice([0, 0, ENTS + r.randint(5, 8) * STRIDE]))
        struct.pack_into('<H', ents, b + 0x196, r.randint(0, 3))
        struct.pack_into('<H', ents, b + 0x3e, r.choice([0, 0, 7, r.randint(0, 0xffff)]))
        struct.pack_into('<i', ents, b + 0xd0, r.choice([0, 0, 1, 49, 50, 51, 999, r.randint(-5, 1000)]))
        struct.pack_into('<i', ents, b + 0xd4, r.choice([0, 1, 3, 9, 10, 11, 99, -1, r.randint(-100, 1000)]))
        struct.pack_into('<i', ents, b + 0xd8, r.choice([0, 5, 100, 99999, 999999, -7, r.randint(-2**31, 2**31 - 1)]))
        struct.pack_into('<i', ents, b + 0xe4, r.choice([0, 0, 1, 2]))
        struct.pack_into('<i', ents, b + 0x1a8, r.choice([0, 1, 2, 4, 8, 16, 3, -1, r.randint(-5, 300)]))
        struct.pack_into('<i', ents, b + 0x1f4, r.choice([0, 1, 2, 3]))
        struct.pack_into('<i', ents, b + 0x2c4, r.choice([0, 1, 1, 2]))
        struct.pack_into('<i', ents, b + 0x308, r.choice([0, 1, 1, 2]))
    for i in range(5, 9):
        struct.pack_into('<i', ents, i * STRIDE + 0x78, r.randint(0, 3))
    b = SELF * STRIDE
    struct.pack_into('<Q', ents, b + 0x60, r.choice([0, 0, 0x1cfe40 + BASE]))
    for i in range(4):
        struct.pack_into('<Q', ents, b + 0xb8 + 16 * i, r.choice([0, 0x1d00c0 + BASE]))
        struct.pack_into('<i', ents, b + 0x90 + 4 * i, r.choice([0, 1, 2, 5, -1]))
        struct.pack_into('<i', ents, b + 0xa0 + 4 * i, r.choice([0, 1, 3, 10, 99, -1]))
    struct.pack_into('<i', ents, b + 0xb4, r.choice([-0x200000, -0x400000, -0x3f0000, -0x1f0000, -0x1f8000, 0x180000,
                                                     0x178000, 0x100000, -0x410000, r.randint(-0x500000, 0x200000)]))
    ents[b + 0x194] = r.choice([0, 0, 1])
    ents[b + 0x195] = r.choice([0, 0, 1])
    ents[b + 0x338] = r.choice([0, 0, 1])
    ents[b + 0x5c] = r.choice([0, 0, 1])
    for k in range(13):
        struct.pack_into('<h', ents, b + 0x198 + 0x20 * k + 0xc, r.choice([0, 0xb, 0xb, 0xa, r.randint(-5, 20)]))
        struct.pack_into('<H', ents, b + 0x198 + 0x20 * k + 0x16, r.choice([0, 1, 2, 5, 8, r.randint(0, 40)]))
    st = bytearray(r.getrandbits(8) for _ in range(0x34))
    st[0xc] = r.choice([0, 0, 1])
    struct.pack_into('<i', st, 0x20, r.choice([0, 0, 1, 5, -1]))
    for i in range(4):
        struct.pack_into('<i', st, 0x24 + 4 * i, r.choice([0, 0, 1, 4, 5, 8, 12, -3]))
    sc = {'in_editor': r.choice([0, 0, 0, 1]), 'screen_id': r.randint(0, 3), 'debug_mode': r.choice([0, 0, 0, 1, 2]),
          'time_enabled': r.choice([0, 1, 1, 2]), 'ms': r.randint(0, 99), 'seconds': r.randint(0, 59),
          'minutes': r.choice([0, 1, 8, 9, 9, 10, 11, 59, 99, r.randint(0, 255)]),
          'game_mode': r.choice([0, 0, 0, 1, 1, 2, 3, 3, 4, -1]), 'scene_4': r.choice([0, 1, 2, 2, 3]),
          'swap_queue': r.choice([0, 0x020401, 0x01, 0x8000, 0x80ff00, r.randint(-2**31, 2**31 - 1)]),
          'field_4c33f0': r.choice([0, 0x10, 0x1f, r.randint(0, 255)]),
          'ring_style': r.choice([-1, 0, 1, 2, 3, 4, 5, 6, 7, 4, 4]), 'competition': r.choice([0, 1]),
          'lives_override': r.choice([0, 3, 10, -1, r.randint(-5, 200)]), 'hud_visible': r.choice([0, 1, 1, 1, 1]),
          'lives_visible': r.choice([0, 1, 1, 1]), 'mode_3510': r.choice([0, 0, 0, 2, 4, 1]),
          'field_4c3524': r.choice([0, 1, 7]), 'field_4c3528': r.choice([0, 0, 1, 7]),
          'options': r.choice([0, 0x20, 0x40, 0x60, r.randint(0, 255)]), 'time_capped': r.choice([0, 0, 0, 1]),
          'timer': r.randint(0, 0xffff), 'zone_draw_group': r.randint(0, 15),
          'player_class': r.choice([0, 7, r.randint(0, 50)]), 'game_flag_39': r.choice([0, 0, 1, 2]),
          'input_global': r.choice([0, 3, 0xff, 1, 2, 9]), 'life_icons': r.choice([0, 1, 1])}
    for i in range(4):
        sc[f'screens[{i}].x'] = r.choice([0, r.randint(-0x8000, 0x8000), r.randint(-2**31, 2**31 - 1)])
        sc[f'screens[{i}].y'] = r.choice([0, r.randint(-0x8000, 0x8000), r.randint(-2**31, 2**31 - 1)])
        sc[f'screens[{i}].width'] = r.choice([424, 320, 400, r.randint(0, 1000)])
        sc[f'screens[{i}].height'] = r.choice([240, 224, r.randint(0, 600)])
    par = [0] * NPAR
    for i in (1, 2, 3):
        par[i] = r.choice([0, 1, 2, 3, 8, 9, 10, 12, 13, 0xffff, -1])
    par[4] = r.choice([-2, -2, 0, 1, -1])
    par[5] = r.randint(0, 255)
    par[6] = r.choice([0, 1, 2, 4])
    par[7] = r.choice([0, 1])
    par[8] = r.choice([0, 1, 0x100, 2])
    par[9] = r.choice([0x7f, 0x7f, 0x3f, 0xff, 0])
    par[10] = r.choice([0, 0, 0, 1, 2, 3, 7, -1])
    par[11] = r.choice([0, 1, 9, 10, 99, 100, 12345, -1, -10, 2**31 - 1, -2**31, r.randint(-2**31, 2**31 - 1)])
    par[12] = r.choice([1, 2, 4])
    par[13] = r.randint(-1000, 1000)
    par[14] = r.randint(-0x1000000, 0x1000000)
    par[15] = r.randint(-0x1000000, 0x1000000)
    active = r.sample(range(4), r.randint(0, 4))
    par[19] = len(active)
    par[20:20 + len(active)] = active
    for i in range(NFRAME):
        par[64 + i] = r.randint(0, 16)
        par[112 + i] = r.randint(-4, 16)
    return mode, ents, st, [sc[n] for n, _, _, _ in CF], par


def main(exe, iterations=20000):
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'w.cpp'
        src.write_text(wrap())
        lib = Path(tmp) / 'w.so'
        subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', f'-I{ROOT}',
                        str(src), '-o', str(lib)], check=True)
        dll = ctypes.CDLL(str(lib))
        orig = Original(exe)
        r = random.Random(0x48554430)
        bad = {m: 0 for m in MODES}
        runs = {m: 0 for m in MODES}
        for it in range(iterations):
            mode, ents, st, sc, par = scenario(r)
            runs[mode] += 1
            try:
                we, ws, wsc, wlog = orig.run(mode, ents, st, sc, par)
            except Exception:
                from unicorn.x86_const import UC_X86_REG_RIP as RIP
                print('CRASH', it, mode, hex(orig.mu.reg_read(RIP)), sc, par[:20])
                raise
            ge = (ctypes.c_ubyte * len(ents)).from_buffer_copy(ents)
            gs = (ctypes.c_ubyte * len(st)).from_buffer_copy(st)
            gsc = (ctypes.c_int * len(sc))(*sc)
            log = (ctypes.c_longlong * 8000)()
            nl = dll.step(MODES.index(mode), ge, gs, gsc, (ctypes.c_int * NPAR)(*par), log)
            glog = list(log[:nl])
            diffs = []
            gb = bytes(ge)
            for slot in range(5):
                for name, f, o in (EF if slot == SELF else PF):
                    a = struct.unpack_from('<' + f, we, slot * STRIDE + o)[0]
                    b = struct.unpack_from('<' + f, gb, slot * STRIDE + o)[0]
                    if a != b:
                        diffs.append((slot, name, a, b))
            if bytes(ws) != bytes(gs):
                diffs.append(('static', [(i, ws[i], gs[i]) for i in range(0x34) if ws[i] != gs[i]][:8]))
            for (name, _, _, _), a, b in zip(CF, wsc, list(gsc)):
                if a != b:
                    diffs.append(('scene', name, a, b))
            if wlog != glog:
                n = next((i for i, (a, b) in enumerate(zip(wlog, glog)) if a != b), min(len(wlog), len(glog)))
                diffs.append(('calls', n, wlog[max(0, n - 6):n + 10], glog[max(0, n - 6):n + 10]))
            if diffs:
                bad[mode] += 1
                if sum(bad.values()) <= 12:
                    print('MISMATCH', it, mode, diffs[:4])
        for m in MODES:
            print(f'{m}: {runs[m] - bad[m]}/{runs[m]} identical')
        total = iterations - sum(bad.values())
        print(f'{total}/{iterations} identical')
        return 0 if total == iterations else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000))
