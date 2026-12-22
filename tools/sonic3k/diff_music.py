#!/usr/bin/env python3
"""Differential check of music.hpp against the Music object of SonicOrigins.exe.

Runs every function of the object in the Unicorn emulator: Create 0x1d4a60, the Update 0x108c90 in each state (play on
load, jingle, jingle fade, play on fade, fade the track in, stop on fade), StageLoad 0x1d5dd0 (every game mode), the
static's initialiser 0x1d49d0, SetMusicTrack 0x1d5d50 and 0x1d6f30, PlayJingle 0x1d50a0, PlayTrack 0x1d5590,
PlayTrackPtr 0x1d5720, TransitionTrack 0x1d4ec0, FadeOut 0x1d4e30, the music after a power up 0x1d4d00 and 0x1d54b0,
FinishJingle 0x1d5870, JingleFadeOut 0x1d6e70, the stack's track 0x1d5010 and its clearing 0x1d5820, on random music
slots (9 and the stack 40..47), a random static and scene. Stubs: the engine calls (the active iterator +0x18,
GetEntity +0x38, ResetEntity +0x60, ResetEntitySlot +0x68, the string calls +0x1f0 and +0x228, LoadSpriteAnimation
+0x378, PlayStream +0x4e0, SetChannelAttributes +0x4e8, StopChannel +0x4f0, GetChannelPos +0x518). Every field of
the music slots, of the static (the track names byte for byte) and of the scene, the result and the order and
arguments of all calls are compared with the core. The executable is read locally and never committed.

    python3 diff_music.py /path/to/SonicOrigins.exe [iterations]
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
                               UC_X86_REG_RIP, UC_X86_REG_RSP, UC_X86_REG_XMM0, UC_X86_REG_XMM1, UC_X86_REG_XMM2,
                               UC_X86_REG_XMM3)

from diff_item_box import load

ROOT = Path(__file__).resolve().parent
BASE = 0x140000000
API_PTR, SCENEINFO_PTR, SCENE_PTR, STATIC_PTR, STARS_PTR = 0x142e70150, 0x142e70188, 0x144000210, 0x143db5848, \
    0x143db5738
ENTRY = {'create': 0x1d4a60, 'update': 0x108c90, 'load': 0x1d5dd0, 'init': 0x1d49d0, 'set': 0x1d5d50,
         'set_restart': 0x1d6f30, 'jingle': 0x1d50a0, 'track': 0x1d5590, 'track_ptr': 0x1d5720,
         'transition': 0x1d4ec0, 'fade_out': 0x1d4e30, 'restore_fade': 0x1d4d00, 'restore_now': 0x1d54b0,
         'finish': 0x1d5870, 'jingle_fade_out': 0x1d6e70, 'stack_track': 0x1d5010, 'clear': 0x1d5820}
MODES = list(ENTRY)
API, STUBS, DATA, ENTS, PLAYER, STACK, RET = (0x310000000, 0x320000000, 0x330000000, 0x340000000, 0x348000000,
                                             0x7ff00000, 0x370000000)
SINFO, XSTATIC, STARS, PATH, TEXT = DATA, DATA + 0x1000, DATA + 0x2000, DATA + 0x2100, DATA + 0x2200
SCENE = 0x380000000
NSLOT, STRIDE = 128, 0x100
FN = {0x18: 'iter', 0x38: 'get', 0x60: 'reset', 0x68: 'reset_slot', 0x1f0: 'init_string', 0x228: 'cstring',
      0x378: 'frames', 0x4e0: 'play', 0x4e8: 'channel', 0x4f0: 'stop', 0x518: 'pos'}
STATES = [0x1d6ae0, 0x1d67d0, 0x1d68c0, 0x1d6960, 0x1d6700, 0x1d6dd0]
SLOTS = [9] + list(range(40, 48)) + [100]

EF = [('class_id', 'H', 0x3e), ('active', 'B', 0x54), ('state', 'Q', 0x60), ('state_timer', 'i', 0x68),
      ('state_priority', 'B', 0x6f), ('track_file_length', 'H', 0x78), ('track_id', 'i', 0x90),
      ('track_loop', 'I', 0x94), ('play_on_load', 'i', 0x98), ('restart_track', 'i', 0x9c), ('timer', 'i', 0xa0),
      ('priority', 'i', 0xa4), ('start_pos', 'I', 0xa8), ('volume', 'f', 0xac), ('fade_speed', 'f', 0xb0)]
SF = [('class_id', 'H', 0), ('start_pos', 'I', 0x244), ('channel', 'i', 0x248), ('active_track', 'i', 0x24c),
      ('next_track', 'i', 0x250), ('prev_track', 'i', 0x254), ('restart_track', 'i', 0x258), ('frames', 'H', 0x25c),
      ('override_length', 'H', 0x268), ('keep_next', 'i', 0x270), ('state_a', 'Q', 0x278),
      ('state_a_timer', 'i', 0x280), ('state_a_priority', 'B', 0x287), ('state_b', 'Q', 0x288),
      ('state_b_timer', 'i', 0x290), ('state_b_priority', 'B', 0x297), ('field_298', 'i', 0x298)]
CF = [('in_editor', 0), ('engine_state', 1), ('game_mode', 2), ('medallions', 3), ('vape_mode', 4),
      ('suppress_auto', 5), ('restart_music', 6), ('stars_class', 7)]
# par: 8 stars count, 9 channel base, 10 position base, 11 position step, 12 string length, 13 override length,
# 14 track, 15 stop/transition, 16 float bits, 17 loop, 18 self slot, 19 finish with null, 20 player invincibility,
# 21 player super, 22 the text's seed


def io(fields, var):
    out = []
    for n, f, o in fields:
        out.append(f'    F({var}, {n}, 0x{o:x});')
    return '\n'.join(out)


WRAP = r'''
#include "music.hpp"
#include <cstring>
#include <initializer_list>
using namespace s3k_music;
typedef long long i64;
#define F(s, m, off) std::memcpy(dir ? (void*)(b + (off)) : (void*)&(s).m, dir ? (const void*)&(s).m : (const void*)(b + (off)), sizeof((s).m))
static void eio(MusicEntity& e, unsigned char* b, int dir) {
%s
}
static void sio(MusicStatic& e, unsigned char* b, int dir) {
%s
    F(e, track_names, 0x4);
    F(e, track_loops, 0x204);
}
static i64 fbits(float f) { unsigned u; std::memcpy(&u, &f, 4); return u; }
static void text(char* d, const int* par) {
    int n = par[12];
    for (int i = 0; i < n; ++i) d[i] = (char)('A' + (par[22] + i * 7) %% 26);
    d[n] = 0;
}
struct Eng {
    MusicEntity* ents; MusicStatic* s; const int* par; i64* log; int nlog; int plays; int pos; int iter;
    void add(std::initializer_list<i64> v) { for (i64 x : v) log[nlog++] = x; }
    int slot(const MusicEntity& e) { return (int)(&e - ents); }
    MusicEntity& entity(std::uint16_t slot) { return ents[slot]; }
    void reset(MusicEntity& e, std::uint16_t cls) { add({14, slot(e), cls}); e = MusicEntity{}; e.class_id = cls; }
    void reset_slot(std::uint16_t slot) { add({15, slot, 0}); ents[slot] = MusicEntity{}; }
    MusicPlayer player() { add({13}); MusicPlayer p; p.invincibility = par[20]; p.super_state = par[21]; return p; }
    bool stars_active(std::uint16_t cls) { add({50, cls}); return par[8] > 0; }
    void stop_channel(std::int32_t ch) { add({20, ch}); }
    std::int32_t play_stream(const char* name, std::uint32_t start, std::uint32_t loop) {
        add({21, (i64)(name - s->track_names[0]), 0, start, loop, 1});
        return par[9] + plays++;
    }
    void set_channel(std::int32_t ch, float v, float p, float sp) { add({22, ch, fbits(v), fbits(p), fbits(sp)}); }
    std::uint32_t channel_pos(std::int32_t ch) { add({23, ch}); return (std::uint32_t)(par[10] + par[11] * pos++); }
    void get_cstring(char* d, const MusicEntity& e) { add({24, (i64)(d - s->track_names[0]), slot(e)}); text(d, par); }
    void take_override(MusicEntity& e) { add({25}); add({26, slot(e), 0x100}); e.track_file_length = (std::uint16_t)par[13]; }
    std::uint16_t load_frames(const char* path) { add({30, (i64)std::strlen(path)}); return 0x77; }
};
extern "C" int step(int mode, unsigned char* ents, unsigned char* st, int* scene, const int* par, const char* path, i64* log, int* result) {
    static MusicEntity cache[128];
    for (int i = 0; i < 128; ++i) { cache[i] = MusicEntity{}; eio(cache[i], ents + i * 0x100, 0); }
    MusicStatic s; sio(s, st, 0);
    MusicScene c; c.in_editor = scene[0]; c.engine_state = (std::uint8_t)scene[1]; c.game_mode = scene[2];
    c.medallions = scene[3]; c.vape_mode = scene[4]; c.suppress_auto = scene[5]; c.restart_music = scene[6];
    c.stars_class = (std::uint16_t)scene[7];
    Eng g{ cache, &s, par, log, 0, 0, 0, 0 };
    float f; std::memcpy(&f, &par[16], 4);
    MusicEntity& self = cache[par[18]];
    *result = 0;
    switch (mode) {
        case 0: create(s, c, self, g); break;
        case 1: update(s, c, self, g); break;
        case 2: stage_load(s, c, g); break;
        case 3: static_init(s); break;
        case 4: set_track(s, par[14], path, (std::uint32_t)par[17]); break;
        case 5: set_track_restart(s, par[14], path, (std::uint32_t)par[17], f, g); break;
        case 6: play_jingle(s, c, par[14], g); break;
        case 7: play_track(s, c, par[14], par[15] != 0, g); break;
        case 8: play_track_ptr(s, c, self, g); break;
        case 9: transition_track(s, par[14], f, g); break;
        case 10: fade_out(s, f, g); break;
        case 11: restore_fade(s, c, f, g); break;
        case 12: restore_now(s, c, g); break;
        case 13: finish_jingle(s, c, par[19] ? nullptr : &self, g); break;
        case 14: jingle_fade_out(s, par[14], par[15], g); break;
        case 15: *result = stack_track(s, g); break;
        case 16: clear_stack(g); break;
    }
    for (int i = 0; i < 128; ++i) eio(cache[i], ents + i * 0x100, 1);
    sio(s, st, 1);
    scene[5] = c.suppress_auto; scene[6] = c.restart_music;
    return g.nlog;
}
''' % (io(EF, 'e'), io(SF, 'e'))


def s32(v):
    v &= 0xffffffff
    return v - (1 << 32) if v >> 31 else v


def fbits(f):
    return struct.unpack('<I', struct.pack('<f', f))[0]


def text(par):
    return bytes(ord('A') + (par[22] + i * 7) % 26 for i in range(par[12])) + b'\0'


class Original:
    def __init__(self, exe):
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_64)
        load(mu, exe)
        for va, size in ((API, 0x1000), (STUBS, 0x1000), (DATA, 0x4000), (ENTS, NSLOT * STRIDE),
                         (PLAYER, 0x1000), (RET, 0x1000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        mu.mem_map(STACK - 0x10000, 0x20000, UC_PROT_ALL)
        mu.mem_map(SCENE, 0x4c4000, UC_PROT_ALL)
        for ptr, va in ((API_PTR, API), (SCENEINFO_PTR, SINFO), (STATIC_PTR, XSTATIC), (SCENE_PTR, SCENE)):
            mu.mem_write(ptr, struct.pack('<Q', va))
        for off in FN:
            mu.mem_write(API + off, struct.pack('<Q', STUBS + off))
            mu.mem_write(STUBS + off, b'\xc3')
        mu.mem_write(RET, b'\xf4')
        mu.hook_add(UC_HOOK_CODE, self.stub, begin=STUBS, end=STUBS + 0xfff)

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

    def slot(self, a):
        assert ENTS <= a < ENTS + NSLOT * STRIDE and (a - ENTS) % STRIDE == 0, hex(a)
        return (a - ENTS) // STRIDE

    def xmm(self, reg):
        return self.mu.reg_read(reg) & 0xffffffff

    def stub(self, mu, address, size, _):
        name = FN[address - STUBS]
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        r8, r9 = mu.reg_read(UC_X86_REG_R8), mu.reg_read(UC_X86_REG_R9)
        rsp = mu.reg_read(UC_X86_REG_RSP)
        par, log = self.par, self.log
        value = None
        names = XSTATIC + 4
        if name == 'get':
            slot = rcx & 0xffff
            if slot == 0:
                log.append(13)
                value = PLAYER
            else:
                assert slot < NSLOT
                value = ENTS + slot * STRIDE
        elif name == 'reset':
            assert r8 == 0
            log += [14, self.slot(rcx), rdx & 0xffff]
            mu.mem_write(rcx, bytes(0xd8))
            self.wr(rcx + 0x3e, 'H', rdx & 0xffff)
        elif name == 'reset_slot':
            assert r8 == 0
            log += [15, rcx & 0xffff, rdx & 0xffff]
            mu.mem_write(ENTS + (rcx & 0xffff) * STRIDE, bytes(0xd8))
        elif name == 'iter':
            it = self.rd(rdx, 'Q')
            if it == 0:
                log += [50, rcx & 0xffff]
                self.left = par[8]
            if self.left > 0:
                self.left -= 1
                self.wr(rdx, 'Q', PLAYER)
                value = 1
            else:
                value = 0
        elif name == 'stop':
            log += [20, s32(rcx)]
        elif name == 'play':
            assert self.rd(rsp + 0x28, 'i') == 1
            log += [21, rcx - names, rdx & 0xffffffff, r8 & 0xffffffff, r9 & 0xffffffff, 1]
            value = par[9] + self.plays
            self.plays += 1
        elif name == 'channel':
            log += [22, s32(rcx), self.xmm(UC_X86_REG_XMM1), self.xmm(UC_X86_REG_XMM2), self.xmm(UC_X86_REG_XMM3)]
        elif name == 'pos':
            log += [23, s32(rcx)]
            value = (par[10] + par[11] * self.pos) & 0xffffffff
            self.pos += 1
        elif name == 'cstring':
            if rcx == 0:
                assert rdx == XSTATIC + 0x260
                log.append(25)
                value = TEXT
            else:
                log += [24, rcx - names, self.slot(rdx - 0x70)]
                mu.mem_write(rcx, text(par))
                value = rcx
        elif name == 'init_string':
            assert rdx == TEXT
            log += [26, self.slot(rcx - 0x70), r8 & 0xffffffff]
            self.wr(rcx + 8, 'H', par[13])
        elif name == 'frames':
            p = bytes(mu.mem_read(rcx, 64))
            assert rdx & 0xff == 2
            log += [30, p.index(0)]
            value = 0x77
        self.ret(value)

    def run(self, mode, ents, st, scene, par, path):
        mu = self.mu
        self.par, self.log, self.plays, self.pos, self.left = par, [], 0, 0, 0
        mu.mem_write(ENTS, bytes(ents))
        mu.mem_write(XSTATIC, bytes(st))
        mu.mem_write(PATH, path + b'\0')
        mu.mem_write(TEXT, b'override\0')
        self.wr(PLAYER + 0x1c4, 'i', par[20])
        self.wr(PLAYER + 0x1f4, 'i', par[21])
        self_ptr = ENTS + par[18] * STRIDE
        self.wr(SINFO, 'Q', self_ptr)
        self.wr(SINFO + 0x2c, 'i', scene[0])
        self.wr(SINFO + 0x42, 'B', scene[1])
        for off, v in ((0x4c3408, scene[2]), (0x4c34d4, scene[3]), (0x4c33ec, scene[4]), (0xb2cb0, scene[5]),
                       (0xc3344, scene[6])):
            self.wr(SCENE + off, 'i', v)
        if scene[7]:
            self.wr(STARS, 'H', scene[7])
            self.wr(STARS_PTR, 'Q', STARS)
        else:
            self.wr(STARS_PTR, 'Q', 0)
        sp = STACK - 0x100
        self.wr(sp, 'Q', RET)
        mu.reg_write(UC_X86_REG_RSP, sp)
        f = struct.pack('<I', par[16] & 0xffffffff) + bytes(12)
        fv = int.from_bytes(f, 'little')
        track = par[14] & 0xffffffff
        regs = {'rcx': 0, 'rdx': 0, 'r8': 0, 'xmm0': 0, 'xmm1': 0, 'xmm3': 0}
        if mode == 'create':
            regs.update(rcx=self_ptr)
        elif mode == 'init':
            regs.update(rcx=XSTATIC)
        elif mode in ('set', 'set_restart'):
            regs.update(rcx=track, rdx=PATH, r8=par[17] & 0xffffffff, xmm3=fv)
        elif mode == 'jingle':
            regs.update(rcx=track)
        elif mode == 'track':
            regs.update(rcx=track, rdx=par[15] & 0xff)
        elif mode == 'track_ptr':
            regs.update(rcx=self_ptr)
        elif mode == 'transition':
            regs.update(rcx=track, xmm1=fv)
        elif mode in ('fade_out', 'restore_fade'):
            regs.update(xmm0=fv)
        elif mode == 'finish':
            regs.update(rcx=0 if par[19] else self_ptr)
        elif mode == 'jingle_fade_out':
            regs.update(rcx=track, rdx=par[15] & 0xffffffff)
        mu.reg_write(UC_X86_REG_RCX, regs['rcx'])
        mu.reg_write(UC_X86_REG_RDX, regs['rdx'])
        mu.reg_write(UC_X86_REG_R8, regs['r8'])
        mu.reg_write(UC_X86_REG_XMM0, regs['xmm0'])
        mu.reg_write(UC_X86_REG_XMM1, regs['xmm1'])
        mu.reg_write(UC_X86_REG_XMM3, regs['xmm3'])
        mu.emu_start(BASE + ENTRY[mode], RET, count=2000000)
        result = s32(mu.reg_read(UC_X86_REG_RAX))
        return (bytearray(mu.mem_read(ENTS, NSLOT * STRIDE)), bytearray(mu.mem_read(XSTATIC, 0x2a0)),
                [self.rd(SCENE + 0xb2cb0, 'i'), self.rd(SCENE + 0xc3344, 'i')], self.log, result)


VOLUMES = [-0.6, -0.5, -0.45, 0.0, 0.08, 0.5, 0.95, 1.0, 1.2, -2.0]
SPEEDS = [0.025, 0.05, 0.08, 0.5, 0.0, 1.5]


def scenario(r):
    mode = r.choice(MODES + ['update'] * 8 + ['jingle', 'finish', 'transition', 'track', 'restore_fade',
                                              'restore_now', 'create', 'load'] * 2)
    cls = r.randint(1, 0xffff)
    ents = bytearray(r.getrandbits(8) for _ in range(NSLOT * STRIDE))
    tracks = r.choice([[0, 1, 2, 7, 9, 11], list(range(16)), [1, 1, 2, 9]])
    stack = r.random()
    for slot in range(NSLOT):
        b = slot * STRIDE
        if stack < 0.15 and 40 <= slot < 48:
            c = cls   # a full stack
        elif stack < 0.35 and 40 <= slot < 48:
            c = 0     # an empty one
        else:
            c = r.choice([cls, cls, 0, cls ^ 0x55])
        struct.pack_into('<H', ents, b + 0x3e, c)
        struct.pack_into('<Q', ents, b + 0x60, r.choice([0] + STATES))
        struct.pack_into('<i', ents, b + 0x68, r.choice([0, 0, 1, 5]))
        ents[b + 0x6f] = r.choice([0, 0, 0, 0, 1, 0xff])
        struct.pack_into('<H', ents, b + 0x78, r.choice([0, 5, 5]))
        struct.pack_into('<i', ents, b + 0x90, r.choice(tracks))
        struct.pack_into('<i', ents, b + 0x98, r.choice([0, 1, 1, 2]))
        struct.pack_into('<i', ents, b + 0x9c, r.choice([0, 1]))
        struct.pack_into('<i', ents, b + 0xa0, r.choice([0, 0, 1, 2, -1, 960]))
        struct.pack_into('<i', ents, b + 0xa4, r.choice([0, 0, 10, 100, 1000, 10000, 100000, -5]))
        struct.pack_into('<I', ents, b + 0xa8, r.choice([0, 0, 7, 1000, 0xffffffff]))
        struct.pack_into('<f', ents, b + 0xac, r.choice(VOLUMES))
        struct.pack_into('<f', ents, b + 0xb0, r.choice(SPEEDS))
    st = bytearray(r.getrandbits(8) for _ in range(0x2a0))
    struct.pack_into('<H', st, 0, cls)
    struct.pack_into('<I', st, 0x244, r.choice([0, 0, 5, 3000, 0xfffffff0]))
    struct.pack_into('<i', st, 0x248, r.randint(-3, 20))
    struct.pack_into('<i', st, 0x24c, r.choice([-1, 0, 1, 2, 3, 5, 6, 7, 9, 9, 11, 12]))
    struct.pack_into('<i', st, 0x250, r.choice([-1, -1, 0, 1, 5, 9, 11]))
    struct.pack_into('<i', st, 0x254, r.choice([-1, 0, 4]))
    struct.pack_into('<i', st, 0x258, r.choice([-1, -1, 0, 3, 4, 5]))
    struct.pack_into('<H', st, 0x268, r.choice([0, 0, 0, 3]))
    struct.pack_into('<i', st, 0x270, r.choice([0, 0, 1]))
    st[0x287] = r.choice([0, 0, 1, 0xff])
    st[0x297] = r.choice([0, 0, 1, 0xff])
    scene = [r.choice([0, 0, 0, 1]), r.getrandbits(8), r.choice([4, 4, 5, 5, 6, 0, 3, 7]), r.choice([0, 1]),
             r.choice([0, 0, 1, 2]), r.choice([0, 0, 1, 2]), r.choice([-1, 0, 0, 3, 9]),
             r.choice([0, cls, r.randint(1, 0xffff)])]
    par = [0] * 24
    par[8] = r.choice([0, 0, 1, 3])
    par[9] = r.randint(0, 40)
    par[10] = r.choice([0, 0, 6, 1000, 0xfffffff0 - (1 << 32)])
    par[11] = r.choice([0, 1, 500])
    par[12] = r.randint(0, 31)
    par[13] = r.choice([0, 0, 4])
    par[14] = r.choice(list(range(-1, 18)) + [0x31, 0x39, 0x3b])
    par[15] = r.choice([0, 1, 1, 2])
    par[16] = fbits(r.choice(SPEEDS + [0.5, 2.0, 1e9, -3.0, 0.0]))
    par[17] = r.randint(-2**31, 2**31 - 1)
    par[18] = r.choice(SLOTS)
    par[19] = r.choice([0, 0, 0, 1])
    par[20] = r.choice([0, 0, 1, -1])
    par[21] = r.choice([0, 1, 2, 2])
    par[22] = r.randint(0, 25)
    if mode == 'create':
        # The executable indexes the track names by the entity's trackID unchecked.
        struct.pack_into('<i', ents, par[18] * STRIDE + 0x90, r.randint(0, 15))
    if mode == 'update' and r.random() < 0.9:
        struct.pack_into('<Q', ents, par[18] * STRIDE + 0x60, r.choice(STATES))
    if mode == 'update' and r.random() < 0.4:
        # The jingle states fade only the track that plays.
        struct.pack_into('<i', ents, par[18] * STRIDE + 0x90, struct.unpack_from('<i', st, 0x24c)[0])
    path = bytes(r.choice(b'abcdefgh/.0123456789') for _ in range(r.choice([0, 1, 5, 20, 31, 32, 33, 40])))
    return mode, ents, st, scene, par, path


def to_orig(ents):
    """The states as the executable's addresses."""
    out = bytearray(ents)
    for slot in range(NSLOT):
        o = slot * STRIDE + 0x60
        v = struct.unpack_from('<Q', out, o)[0]
        if v in STATES:
            struct.pack_into('<Q', out, o, v + BASE)
    return out


def from_orig(ents):
    out = bytearray(ents)
    for slot in range(NSLOT):
        o = slot * STRIDE + 0x60
        v = struct.unpack_from('<Q', out, o)[0]
        if v - BASE in STATES:
            struct.pack_into('<Q', out, o, v - BASE)
    return out


def main(exe, iterations=20000):
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'w.cpp'
        src.write_text(WRAP)
        lib = Path(tmp) / 'w.so'
        subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', f'-I{ROOT}',
                        str(src), '-o', str(lib)], check=True)
        dll = ctypes.CDLL(str(lib))
        orig = Original(exe)
        r = random.Random(0x4d555349)
        bad = {m: 0 for m in MODES}
        runs = {m: 0 for m in MODES}
        for it in range(iterations):
            mode, ents, st, scene, par, path = scenario(r)
            runs[mode] += 1
            we, ws, wscene, wlog, wres = orig.run(mode, to_orig(ents), st, scene, par, path)
            we = from_orig(we)
            ge = (ctypes.c_ubyte * len(ents)).from_buffer_copy(ents)
            gs = (ctypes.c_ubyte * len(st)).from_buffer_copy(st)
            gscene = (ctypes.c_int * 8)(*scene)
            log = (ctypes.c_longlong * 4000)()
            res = ctypes.c_int()
            nl = dll.step(MODES.index(mode), ge, gs, gscene, (ctypes.c_int * len(par))(*par),
                          ctypes.c_char_p(path), log, ctypes.byref(res))
            glog = list(log[:nl])
            diffs = []
            gb = bytes(ge)
            for slot in range(NSLOT):
                for name, f, o in EF:
                    a = struct.unpack_from('<' + f, we, slot * STRIDE + o)[0]
                    b = struct.unpack_from('<' + f, gb, slot * STRIDE + o)[0]
                    if f == 'f':
                        a, b = fbits(a), fbits(b)
                    if a != b:
                        diffs.append((slot, name, a, b))
            gsb = bytes(gs)
            for name, f, o in SF:
                a, b = struct.unpack_from('<' + f, ws, o)[0], struct.unpack_from('<' + f, gsb, o)[0]
                if a != b:
                    diffs.append(('static', name, a, b))
            if ws[4:0x244] != gsb[4:0x244]:
                diffs.append(('names', ws[4:0x244].hex(), gsb[4:0x244].hex()))
            if wscene != list(gscene)[5:7]:
                diffs.append(('scene', wscene, list(gscene)[5:7]))
            if mode == 'stack_track' and wres != res.value:
                diffs.append(('result', wres, res.value))
            if wlog != glog:
                diffs.append(('calls', wlog[:80], glog[:80]))
            if diffs:
                bad[mode] += 1
                if sum(bad.values()) <= 4:
                    print('MISMATCH', it, mode, par[14], par[18], diffs[:6])
        for m in MODES:
            print(f'{m}: {runs[m] - bad[m]}/{runs[m]} identical')
        print(f'{sum(runs.values()) - sum(bad.values())}/{iterations} identical')
        return 1 if any(bad.values()) else 0


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000))
