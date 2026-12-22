#!/usr/bin/env python3
"""Differential check of title_card.hpp against the TitleCard and FXFade objects of SonicOrigins.exe.

Runs the objects' functions in the Unicorn emulator: TitleCard Create 0x1fb950, Draw 0x1fbc80, StageLoad 0x1fc010,
Serialize 0x1fbf90, the static's initialiser 0x1fb8f0 and the Update 0x108c90 (its states State_Init 0x1fc0e0,
State_MoveIn 0x1fc2b0, State_Wait 0x1fc7d0, State_WaitFade 0x1fc850, State_MoveOut 0x1fc410); FXFade Create
0x188100, Draw 0x1881f0, Serialize 0x1882c0, the static's initialiser 0x1171d0 and the Update (State_FadeIn
0x188410, State_FadeInBlack 0x188460, State_FadeOut 0x1884f0, State_Wait 0x1885a0). Random players (slots 0..3), the
card (slot 4), the fade (slot 5), cameras (slots 6..9 and 60), statics, scene, SceneInfo, the first screen and the
Zone's fields. Stubs: the engine calls (the iterator +0x18, SetEditableVar +0x30, GetEntity +0x38, ResetEntity
+0x60, CreateEntity +0x70, SetEngineState +0xb0, CheckSceneFolder +0xc8, LoadScene +0xd0, InitString +0x1f0,
DrawRect +0x2b8, DrawSprite +0x2e8, DrawText +0x2f8, FillScreen +0x320, LoadSpriteAnimation +0x378,
SetSpriteAnimation +0x388, SetSpriteString +0x398, GetStringWidth +0x3c0, GetTileLayer +0x3d8, the statistics
callback +0x608). Every field of the card, the fade, the players and cameras, both statics, the scene and the order
and arguments of all calls are compared with the core. The executable is read locally and never committed.

    python3 diff_title_card.py /path/to/SonicOrigins.exe [iterations]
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
API_PTR, SCENEINFO_PTR, SCENE_PTR, SCREEN_PTR = 0x142e70150, 0x142e70188, 0x144000210, 0x142e70190
CARD_PTR, FADE_PTR, PLAYER_PTR, ZONE_PTR, CAMERA_PTR = 0x143db5c88, 0x143db4808, 0x143db5958, 0x143db5ce0, 0x143db53c0
ENTRY = {'create': 0x1fb950, 'draw': 0x1fbc80, 'load': 0x1fc010, 'serialize': 0x1fbf90, 'init': 0x1fb8f0,
         'update': 0x108c90, 'fade_create': 0x188100, 'fade_draw': 0x1881f0, 'fade_update': 0x108c90,
         'fade_serialize': 0x1882c0, 'fade_init': 0x1171d0}
MODES = list(ENTRY)
API, STUBS, DATA, ENTS, STACK, RET = 0x310000000, 0x320000000, 0x330000000, 0x340000000, 0x7ff00000, 0x370000000
SINFO, CSTATIC, FSTATIC, PSTATIC, ZSTATIC, MSTATIC, LAYER, STRS = (DATA + 0x1000 * i for i in range(8))
SCREENS = 0x360000000
SCENE = 0x380000000
NSLOT, STRIDE, CARD, FADE = 61, 0x400, 4, 5
CAMERAS = (6, 7, 8, 9, 60)
FN = {0x18: 'active', 0x30: 'editable', 0x38: 'get', 0x60: 'reset', 0x70: 'create', 0xb0: 'engine', 0xc8: 'folder',
      0xd0: 'load_scene', 0x1f0: 'init_string', 0x2b8: 'rect', 0x2e8: 'sprite', 0x2f8: 'text', 0x320: 'fill',
      0x378: 'frames', 0x388: 'anim', 0x398: 'sprite_string', 0x3c0: 'width', 0x3d8: 'layer', 0x608: 'stat'}
CARD_STATES = [0, 0x1fc0e0, 0x1fc2b0, 0x1fc7d0, 0x1fc850, 0x1fc410]
FADE_STATES = [0, 0x188410, 0x188460, 0x1884f0, 0x1885a0]
CAMERA_STATES = [0, 0x1c2170, 0x1c2280]
NPAR = 32
# par: 0 has_zone, 1 menu folder, 2 stat callback present, 3 string width seed, 4 layer width, 5 player count,
# 6..9 the iterator's players, 10 data (fade create)

CF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('active', 'B', 0x54), ('draw_group', 'B', 0x57), ('visible', 'B', 0x5d),
      ('state.callback', 'Q', 0x60), ('state.timer', 'i', 0x68), ('state.priority', 'B', 0x6f),
      ('name.chars', 'Q', 0x70), ('name.length', 'H', 0x78), ('name.size', 'H', 0x7a), ('name_width', 'i', 0x80),
      ('act_id', 'B', 0x84)]
for pn, po in (('banner', 0x88), ('name_part', 0x9c), ('zone', 0xb0), ('act', 0xc4)):
    CF += [(f'{pn}.x', 'i', po), (f'{pn}.y', 'i', po + 4), (f'{pn}.target', 'i', po + 8),
           (f'{pn}.delay', 'H', po + 0xc), (f'{pn}.speed', 'i', po + 0x10)]
CF += [('wait_timer', 'b', 0xd8), ('out_timer', 'B', 0xd9), ('flags', 'B', 0xda), ('fade', 'Q', 0xe0),
       ('banner_frame', 'i', 0xf0), ('no_banner', 'i', 0x148)]
FF = [('class_id', 'H', 0x3e), ('active', 'B', 0x54), ('draw_group', 'B', 0x57), ('visible', 'B', 0x5d),
      ('state.callback', 'Q', 0x60), ('state.timer', 'i', 0x68), ('state.priority', 'B', 0x6f)]
FF += [(n, 'i', 0x70 + 4 * i) for i, n in enumerate(('timer', 'speed_in', 'wait', 'speed_out', 'color', 'one_way',
                                                       'event_only', 'over_hud', 'fade_out_black', 'transition_scene',
                                                       'offset_r', 'offset_g', 'offset_b'))]
PF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('field_20c', 'i', 0x20c), ('camera', 'Q', 0x130), ('player_id', 'H', 0x196)]
MF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('field_18', 'i', 0x18), ('field_1c', 'i', 0x1c),
      ('state.callback', 'Q', 0x60), ('state.timer', 'i', 0x68), ('state.priority', 'B', 0x6f),
      ('target', 'Q', 0x70), ('field_e4', 'i', 0xe4), ('field_e8', 'i', 0xe8), ('field_f0', 'i', 0xf0),
      ('bound_l', 'i', 0xf4)]
SC = [('in_editor', 'si', 0x2c, 'i'), ('time_enabled', 'si', 0x3c, 'i'), ('scene_18', 'sc', 0x18, 'i'),
      ('ring_style', 'sc', 0x4c3404, 'i'), ('card_mode', 'sc', 0x4c3410, 'i'), ('act_reset', 'sc', 0x4c3414, 'i'),
      ('mode_3510', 'sc', 0x4c3510, 'i'), ('screen_x', 'scr', 0x96000, 'i'), ('screen_width', 'scr', 0x96008, 'i'),
      ('screen_height', 'scr', 0x9600c, 'i'), ('zone_draw_group', 'zs', 0x262, 'B'), ('zone_18', 'zs', 0x18, 'i'),
      ('zone_224', 'zs', 0x224, 'i'), ('fg_layer', 'zs', 0x244, 'H')]
for n, o in (('camera_bounds_l', 0x150), ('camera_bounds_r', 0x160), ('player_bounds_l', 0x190),
             ('player_bounds_r', 0x1a0), ('bound_active_l', 0x1e0), ('bound_active_r', 0x1f0)):
    SC += [(f'{n}[{i}]', 'zs', o + 4 * i, 'i') for i in range(4)]
SC += [('player_class', 'ps', 0, 'H'), ('camera_static_4', 'ms', 4, 'i'),
       ('camera_static_8', 'ms', 8, 'i')]
WHERE = {'si': SINFO, 'sc': SCENE, 'scr': SCREENS, 'zs': ZSTATIC, 'ps': PSTATIC, 'ms': MSTATIC}
STRING_IDS = {ENTS + CARD * STRIDE + 0x70: 0, CSTATIC + 8: 1, CSTATIC + 0x18: 2}


def io(fields, var):
    return '\n'.join(f'    F({var}, {n}, 0x{o:x});' for n, f, o in fields)


WRAP = r'''
#include "title_card.hpp"
#include <cstring>
#include <initializer_list>
using namespace s3k_title_card;
typedef long long i64;
#define F(s, m, off) std::memcpy(dir ? (void*)(b + (off)) : (void*)&(s).m, dir ? (const void*)&(s).m : (const void*)(b + (off)), sizeof((s).m))
static void cio(TitleCardEntity& e, unsigned char* b, int dir) {
%s
}
static void fio(FadeEntity& e, unsigned char* b, int dir) {
%s
}
static void pio(TcPlayer& e, unsigned char* b, int dir) {
%s
}
static void mio(TcCamera& e, unsigned char* b, int dir) {
%s
}
static const unsigned long long ENTS = 0x%xULL, CSTATIC = 0x%xULL;
static const int CAMS[5] = {6, 7, 8, 9, 60};
struct Eng {
    TitleCardEntity* card; FadeEntity* fadee; TcPlayer* players; TcCamera* cams; const TitleCardStatic* st;
    const int* par; i64* log; int nlog;
    void add(std::initializer_list<i64> v) { for (i64 x : v) log[nlog++] = x; }
    static TcString mk(const char* text, std::uint32_t size) {
        TcString s;
        const std::uint32_t n = static_cast<std::uint32_t>(std::strlen(text));
        s.length = static_cast<std::uint16_t>(n);
        s.size = static_cast<std::uint16_t>(size>n ? size : n);
        s.chars = 0x50000000ULL+n*16+size;
        return s;
    }
    i64 sid(const TcString& s) {
        if (&s==&card->name) return 0;
        if (&s==&st->zone) return 1;
        if (&s==&st->zoo) return 2;
        return -1;
    }
    void reset_self(TitleCardEntity&) { add({11, 4, 0, 0}); }
    void reset_fade(FadeEntity&) { add({11, 5, 0, 0}); }
    void set_animation(TitleCardEntity& e, int which, std::uint16_t frames, std::uint16_t anim, bool force, std::int32_t frame) {
        add({2, which, frames, anim, force, frame});
        if (which==kBanner) e.banner_frame = frame;
    }
    TcString init_string(const char* text, std::uint32_t size) { add({20, (i64)std::strlen(text), size}); return mk(text, size); }
    void set_sprite_string(std::uint16_t frames, int anim, const TcString& s) { add({21, frames, anim, sid(s), (i64)s.chars, s.length}); }
    std::int32_t string_width(std::uint16_t frames, int anim, const TcString& s, int start, int length, int spacing) {
        add({22, frames, anim, sid(s), start, length, spacing});
        return length*7+par[3];
    }
    std::uint16_t load_frames(const char* p) { add({16, (i64)std::strlen(p), 2}); return (std::uint16_t)(0x70+std::strlen(p)); }
    void editable(int type, const char* name, std::uint8_t id, int off) { add({19, type, (i64)std::strlen(name), id, off}); }
    void draw_rect(std::int32_t x, std::int32_t y, std::int32_t w, std::int32_t h, std::uint32_t color, int alpha, int ink, bool rel) {
        add({6, x, y, w, h, color, alpha, ink, rel});
    }
    void draw_sprite(TitleCardEntity&, int which, std::int32_t x, std::int32_t y, bool rel) { add({4, which, x, y, rel}); }
    void draw_text(TitleCardEntity&, int which, std::int32_t x, std::int32_t y, int string, int start, int length, int align, int spacing, bool rel) {
        add({7, which, x, y, string, start, length, align, spacing, 0, 0, rel});
    }
    void fill_screen(std::int32_t color, std::int32_t r, std::int32_t g, std::int32_t b) { add({9, (std::uint32_t)color, r, g, b}); }
    bool check_scene_folder(const char* name) { add({13, (i64)std::strlen(name)}); return par[1]!=0; }
    void load_scene() { add({14}); }
    void stat(int id) { if (par[2]) add({15, id, 0, 0, 0}); }
    std::uint64_t create_fade(std::uint16_t cls, std::int32_t x, std::int32_t y) { add({10, cls, 0, x, y}); return ENTS+5*0x400; }
    FadeEntity& fade(std::uint64_t) { return *fadee; }
    void set_engine_state(int s) { add({12, s}); }
    std::uint64_t camera_in_slot(int slot) { add({18, slot}); return ENTS+(std::uint64_t)slot*0x400; }
    TcCamera& camera(std::uint64_t p) {
        const int slot = (int)((p-ENTS)/0x400);
        for (int i = 0; i<5; ++i) if (CAMS[i]==slot) return cams[i];
        return cams[0];
    }
    std::uint64_t player_pointer(const TcPlayer& p) { return ENTS+(std::uint64_t)(&p-players)*0x400; }
    template <class Fn> void for_each_player(std::uint16_t cls, Fn f) {
        add({5, cls});
        for (int i = 0; i<par[5]; ++i) f(players[par[6+i]]);
    }
    std::uint16_t layer_width(std::uint16_t id) { add({17, id}); return (std::uint16_t)par[4]; }
    void run_state(std::uint64_t) { add({99}); }
};
extern "C" int step(int mode, unsigned char* ents, unsigned char* cst, unsigned char* fst, int* sc, const int* par, i64* log) {
    static TcPlayer players[4];
    static TcCamera cams[5];
    for (int i = 0; i<4; ++i) { players[i] = TcPlayer{}; pio(players[i], ents+i*0x400, 0); }
    for (int i = 0; i<5; ++i) { cams[i] = TcCamera{}; mio(cams[i], ents+CAMS[i]*0x400, 0); }
    TitleCardEntity e; cio(e, ents+4*0x400, 0);
    FadeEntity f; fio(f, ents+5*0x400, 0);
    TitleCardStatic s; std::memcpy(&s.class_id, cst, 2); std::memcpy(&s.field_2, cst+2, 2); std::memcpy(&s.frames, cst+4, 2);
    std::memcpy(&s.field_6, cst+6, 2); std::memcpy(&s.zone.chars, cst+8, 8); std::memcpy(&s.zone.length, cst+0x10, 2);
    std::memcpy(&s.zone.size, cst+0x12, 2); std::memcpy(&s.pad_14, cst+0x14, 4); std::memcpy(&s.zoo.chars, cst+0x18, 8);
    std::memcpy(&s.zoo.length, cst+0x20, 2); std::memcpy(&s.zoo.size, cst+0x22, 2); std::memcpy(&s.pad_24, cst+0x24, 4);
    std::memcpy(s.rest, cst+0x28, 0x20);
    FadeStatic fs; std::memcpy(&fs.class_id, fst, 2); std::memcpy(&fs.field_2, fst+2, 2); std::memcpy(&fs.frames, fst+4, 2);
    TcScene c;
%s
    Eng g{ &e, &f, players, cams, &s, par, log, 0 };
    switch (mode) {
        case 0: create(e, s, c, g); break;
        case 1: draw(e, s, g); break;
        case 2: stage_load(s, g); break;
        case 3: serialize(s, g); break;
        case 4: static_init(s); break;
        case 5: update(e, s, c, g); break;
        case 6: fade_create(f, (std::uint64_t)(unsigned)par[10], c, g); break;
        case 7: fade_draw(f, g); break;
        case 8: fade_update(f, g); break;
        case 9: fade_serialize(fs, g); break;
        case 10: fade_static_init(fs); break;
    }
    for (int i = 0; i<4; ++i) pio(players[i], ents+i*0x400, 1);
    for (int i = 0; i<5; ++i) mio(cams[i], ents+CAMS[i]*0x400, 1);
    cio(e, ents+4*0x400, 1);
    fio(f, ents+5*0x400, 1);
    std::memcpy(cst, &s.class_id, 2); std::memcpy(cst+2, &s.field_2, 2); std::memcpy(cst+4, &s.frames, 2);
    std::memcpy(cst+6, &s.field_6, 2); std::memcpy(cst+8, &s.zone.chars, 8); std::memcpy(cst+0x10, &s.zone.length, 2);
    std::memcpy(cst+0x12, &s.zone.size, 2); std::memcpy(cst+0x14, &s.pad_14, 4); std::memcpy(cst+0x18, &s.zoo.chars, 8);
    std::memcpy(cst+0x20, &s.zoo.length, 2); std::memcpy(cst+0x22, &s.zoo.size, 2); std::memcpy(cst+0x24, &s.pad_24, 4);
    std::memcpy(cst+0x28, s.rest, 0x20);
    std::memcpy(fst, &fs.class_id, 2); std::memcpy(fst+2, &fs.field_2, 2); std::memcpy(fst+4, &fs.frames, 2);
%s
    return g.nlog;
}
'''


def scene_io():
    rd, wr = [], []
    for i, (name, _, _, _) in enumerate(SC):
        rd.append(f'    c.{name} = sc[{i}];')
        wr.append(f'    sc[{i}] = (int)c.{name};')
    rd.append('    c.has_zone = par[0]!=0;')
    rd.append('    c.fade_class = fs.class_id;')
    return '\n'.join(rd), '\n'.join(wr)


def wrap():
    rd, wr = scene_io()
    return WRAP % (io(CF, 'e'), io(FF, 'e'), io(PF, 'e'), io(MF, 'e'), ENTS, CSTATIC, rd, wr)


def s32(v):
    v &= 0xffffffff
    return v - (1 << 32) if v >> 31 else v


def state_slots():
    """(entity offset, ...) of every state callback in the entity memory."""
    return [CARD * STRIDE + 0x60, FADE * STRIDE + 0x60] + [s * STRIDE + 0x60 for s in CAMERAS]


class Original:
    def __init__(self, exe):
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_64)
        load(mu, exe)
        for va, size in ((API, 0x1000), (STUBS, 0x1000), (DATA, 0x8000), (ENTS, 0x10000), (RET, 0x1000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        mu.mem_map(STACK - 0x10000, 0x20000, UC_PROT_ALL)
        mu.mem_map(SCENE, 0x4c4000, UC_PROT_ALL)
        mu.mem_map(SCREENS, 0x97000, UC_PROT_ALL)
        for ptr, va in ((API_PTR, API), (SCENEINFO_PTR, SINFO), (CARD_PTR, CSTATIC), (SCENE_PTR, SCENE),
                        (FADE_PTR, FSTATIC), (PLAYER_PTR, PSTATIC), (SCREEN_PTR, SCREENS), (CAMERA_PTR, MSTATIC)):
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

    def animator(self, a):
        off = a - (ENTS + CARD * STRIDE) - 0xe8
        assert 0 <= off < 0x60 and off % 0x20 == 0, hex(a)
        return off // 0x20

    def string(self, a):
        return bytes(self.mu.mem_read(a, 64)).split(b'\0')[0]

    def stub(self, mu, address, size, _):
        name = FN[address - STUBS]
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        r8, r9 = mu.reg_read(UC_X86_REG_R8), mu.reg_read(UC_X86_REG_R9)
        rsp = mu.reg_read(UC_X86_REG_RSP)
        arg = lambda i, f='i': self.rd(rsp + 0x28 + 8 * i, f)
        par, log = self.par, self.log
        value = None
        if name == 'active':
            if self.rd(rdx, 'Q') == 0:
                log += [5, rcx & 0xffff]
                self.it = 0
            if self.it < par[5]:
                self.wr(rdx, 'Q', ENTS + par[6 + self.it] * STRIDE)
                self.it += 1
                value = 1
            else:
                value = 0
        elif name == 'editable':
            log += [19, rcx & 0xff, len(self.string(rdx)), r8 & 0xff, r9 & 0xffffffff]
        elif name == 'get':
            log += [18, rcx & 0xffff]
            value = ENTS + (rcx & 0xffff) * STRIDE
        elif name == 'reset':
            log += [11, (rcx - ENTS) // STRIDE, rdx & 0xffff, r8 & 0xffffffff]
        elif name == 'create':
            log += [10, rcx & 0xffff, rdx, s32(r8), s32(r9)]
            value = ENTS + FADE * STRIDE
        elif name == 'engine':
            log += [12, rcx & 0xff]
        elif name == 'folder':
            log += [13, len(self.string(rcx))]
            value = 1 if par[1] else 0
        elif name == 'load_scene':
            log.append(14)
        elif name == 'init_string':
            text = self.string(rdx)
            size = r8 & 0xffffffff
            n = len(text)
            log += [20, n, size]
            self.wr(rcx, 'Q', 0x50000000 + n * 16 + size)
            self.wr(rcx + 8, 'H', n)
            self.wr(rcx + 10, 'H', max(size, n) & 0xffff)
            if STACK - 0x10000 <= rcx < STACK + 0x10000:
                self.wr(rcx + 12, 'I', 0)
        elif name == 'rect':
            log += [6, s32(rcx), s32(rdx), s32(r8), s32(r9), arg(0, 'I'), arg(1), arg(2), arg(3) & 0xff and 1]
        elif name == 'sprite':
            log += [4, self.animator(rcx), self.rd(rdx, 'i'), self.rd(rdx + 4, 'i'), 1 if r8 & 0xff else 0]
        elif name == 'text':
            log += [7, self.animator(rcx), self.rd(rdx, 'i'), self.rd(rdx + 4, 'i'), STRING_IDS.get(r8, -1), s32(r9),
                    arg(0), arg(1), arg(2), arg(3), arg(4, 'Q'), arg(5) & 0xff and 1]
        elif name == 'fill':
            log += [9, rcx & 0xffffffff, s32(rdx), s32(r8), s32(r9)]
        elif name == 'frames':
            p = self.string(rcx)
            log += [16, len(p), rdx & 0xff]
            value = 0x70 + len(p)
        elif name == 'anim':
            w = self.animator(r8)
            frame = arg(0)
            log += [2, w, rcx & 0xffff, rdx & 0xffff, 1 if r9 & 0xff else 0, frame]
            self.wr(r8 + 8, 'i', frame)
            self.wr(r8 + 0xc, 'H', rdx & 0xffff)
        elif name == 'sprite_string':
            log += [21, rcx & 0xffff, rdx & 0xffff, STRING_IDS.get(r8, -1), self.rd(r8, 'Q'), self.rd(r8 + 8, 'H')]
        elif name == 'width':
            log += [22, rcx & 0xffff, rdx & 0xffff, STRING_IDS.get(r8, -1), s32(r9), arg(0), arg(1)]
            value = arg(0) * 7 + par[3]
        elif name == 'layer':
            log += [17, rcx & 0xffff]
            self.wr(LAYER + 8, 'H', par[4] & 0xffff)
            value = LAYER
        elif name == 'stat':
            log += [15, rcx & 0xffffffff, rdx & 0xffffffff, r8 & 0xffffffff, r9 & 0xffffffff]
        self.ret(value)

    def run(self, mode, ents, cst, fst, sc, par):
        mu = self.mu
        self.par, self.log, self.it = par, [], 0
        ents = bytearray(ents)
        for off in state_slots():
            v = struct.unpack_from('<Q', ents, off)[0]
            if v:
                struct.pack_into('<Q', ents, off, v + BASE)
        mu.mem_write(ENTS, bytes(ents))
        mu.mem_write(CSTATIC, bytes(cst))
        mu.mem_write(FSTATIC, bytes(fst))
        for (name, where, off, f), v in zip(SC, sc):
            self.wr(WHERE[where] + off, f, v & ((1 << (8 * struct.calcsize(f))) - 1) if f in 'BH' else v)
        self.wr(ZONE_PTR, 'Q', ZSTATIC if par[0] else 0)
        self.wr(API + 0x608, 'Q', STUBS + 0x608 if par[2] else 0)
        self_slot = FADE if mode.startswith('fade') else CARD
        self_ptr = ENTS + self_slot * STRIDE
        self.wr(SINFO, 'Q', self_ptr)
        sp = STACK - 0x100
        self.wr(sp, 'Q', RET)
        mu.reg_write(UC_X86_REG_RSP, sp)
        mu.reg_write(UC_X86_REG_RCX, CSTATIC if mode == 'init' else FSTATIC if mode == 'fade_init' else self_ptr)
        mu.reg_write(UC_X86_REG_RDX, par[10] & 0xffffffff)
        mu.emu_start(BASE + ENTRY[mode], RET, count=2000000)
        out_sc = []
        for name, where, off, f in SC:
            v = self.rd(WHERE[where] + off, f)
            out_sc.append(s32(v) if f == 'i' else v)
        out = bytearray(mu.mem_read(ENTS, NSLOT * STRIDE))
        for off in state_slots():
            v = struct.unpack_from('<Q', out, off)[0]
            if v:
                struct.pack_into('<Q', out, off, v - BASE)
        return out, bytearray(mu.mem_read(CSTATIC, 0x48)), bytearray(mu.mem_read(FSTATIC, 6)), out_sc, self.log


def scenario(r):
    mode = r.choice(MODES + ['update'] * 10 + ['fade_update'] * 5 + ['create', 'draw', 'fade_create'] * 2)
    ents = bytearray(r.getrandbits(8) for _ in range(NSLOT * STRIDE))
    cam_ptrs = [0, 0] + [ENTS + s * STRIDE for s in CAMERAS]
    for i in range(4):
        b = i * STRIDE
        struct.pack_into('<i', ents, b + 0x20c, r.choice([0, 0, 1, r.randint(-5, 5)]))
        struct.pack_into('<Q', ents, b + 0x130, r.choice(cam_ptrs))
        struct.pack_into('<H', ents, b + 0x196, r.randint(0, 3))
    for s in CAMERAS:
        b = s * STRIDE
        struct.pack_into('<Q', ents, b + 0x60, r.choice(CAMERA_STATES))
        ents[b + 0x6f] = r.choice([0, 0, 1, 0xff])
    b = CARD * STRIDE
    struct.pack_into('<Q', ents, b + 0x60, r.choice(CARD_STATES + [0x1fc2b0, 0x1fc410] * 3))
    ents[b + 0x6f] = r.choice([0, 0, 0, 1, 0xff])
    struct.pack_into('<i', ents, b + 0x68, r.choice([0, 0, 1, 5]))
    struct.pack_into('<Q', ents, b + 0x70, r.choice([0, 0x123456789a]))
    struct.pack_into('<H', ents, b + 0x78, r.randint(0, 20))
    ents[b + 0x84] = r.choice([0, 1, 1, 2, 3, 4, 5, 6, 7, r.randint(0, 255)])
    sw = r.choice([320, 424, 400, 384])
    for i, po in enumerate((0x88, 0x9c, 0xb0, 0xc4)):
        tgt = r.choice([0x1000000, 0x800000, 0xb00000, r.randint(-0x2000000, 0x2000000)])
        struct.pack_into('<i', ents, b + po + 8, tgt)
        x = r.choice([tgt, tgt + r.randint(-0x200000, 0x200000), r.randint(-0x3000000, 0x3000000),
                      r.randint(-2 ** 31, 2 ** 31 - 1)])
        struct.pack_into('<i', ents, b + po + (4 if i == 0 else 0), x)
        struct.pack_into('<H', ents, b + po + 0xc, r.choice([0, 1, 3, 5, 7, r.randint(0, 300)]))
        struct.pack_into('<i', ents, b + po + 0x10, r.choice([0x100000, 0x2a6666, 0x10000, r.randint(-0x400000, 0x400000)]))
        if r.random() < 0.3:
            struct.pack_into('<i', ents, b + po + (4 if i == 0 else 0), r.choice([-1, 0, sw << 16, (sw + 1) << 16,
                                                                                  -0x10000, 0x7fff0000]))
        if r.random() < 0.15:   # one step short of the target, exactly
            speed = struct.unpack_from('<i', ents, b + po + 0x10)[0]
            pos = tgt - speed if i == 0 else tgt + speed
            if -2 ** 31 <= pos < 2 ** 31:
                struct.pack_into('<i', ents, b + po + (4 if i == 0 else 0), pos)
    ents[b + 0xd8] = r.choice([0, 1, 0x5a, 0x80, 0xff, r.randint(0, 255)])
    ents[b + 0xd9] = r.choice([0, 1, 4, 6, 0xff, r.randint(0, 255)])
    ents[b + 0xda] = r.choice([0, 0, 0xf, 0xf, 1, 2, 4, 8, 0x1f, 0xff, r.randint(0, 15), r.randint(0, 255)])
    struct.pack_into('<Q', ents, b + 0xe0, r.choice([0, ENTS + FADE * STRIDE]))
    struct.pack_into('<i', ents, b + 0x148, r.choice([0, 0, 1, 2]))
    b = FADE * STRIDE
    struct.pack_into('<H', ents, b + 0x3e, r.choice([0, 0, 3, r.randint(0, 0xffff)]))
    struct.pack_into('<Q', ents, b + 0x60, r.choice(FADE_STATES))
    ents[b + 0x6f] = r.choice([0, 0, 0, 1, 0xff])
    struct.pack_into('<i', ents, b + 0x68, r.choice([0, 0, 2]))
    vals = {0x70: [0, 0x200, 0x200, 0x200, 0x1ff, 0x1e0, 0x20, 1, -1, r.randint(-0x400, 0x400)],
            0x74: [0, 0x20, 8, 0x200, -3, r.randint(-0x100, 0x100)], 0x78: [0, 0, 0, 1, 2, 30, -1],
            0x7c: [0, 0x20, 0x10, 0x200, r.randint(-0x100, 0x100)],
            0x80: [0, 0, 0xffffff, 0x010101, 0x00ff00, 0x0000ff, 0x100000, 0x7f000000, 1, 2, r.randint(0, 0x1ff),
                   r.randint(-2 ** 31, 2 ** 31 - 1)],
            0x84: [0, 0, 0, 1, 2], 0x88: [0, 0, 1, 2], 0x8c: [0, 0, 1], 0x90: [0, 1, 1, 2], 0x94: [0, 1, 2],
            0x98: [0, 0x40, r.randint(-0x200, 0x200)], 0x9c: [0, 0x80], 0xa0: [0, 0x100]}
    for o, ch in vals.items():
        struct.pack_into('<i', ents, b + o, r.choice(ch))
    cst = bytearray(r.getrandbits(8) for _ in range(0x48))
    fst = bytearray(r.getrandbits(8) for _ in range(6))
    w = r.choice([sw, sw, r.randint(0, 2000), r.randint(-2 ** 31, 2 ** 31 - 1)])
    h = r.choice([240, 224, r.randint(0, 1000), r.randint(-2 ** 31, 2 ** 31 - 1)])
    scene = {'in_editor': r.choice([0, 0, 0, 0, 1, 2]), 'time_enabled': r.choice([0, 1]),
             'scene_18': r.choice([0, 0, 1, 1, 5]), 'ring_style': r.choice([4, 5, 6, 0, 7, -1]),
             'card_mode': r.choice([0, 0, 0, 1, 2, 3]), 'act_reset': r.choice([0, 0, 1]),
             'mode_3510': r.choice([0, 0, 0, 1, 2, 3, 4, 6]), 'screen_x': r.randint(-0x10000, 0x10000),
             'screen_width': w, 'screen_height': h, 'zone_draw_group': r.randint(0, 255), 'zone_18': r.randint(-9, 9),
             'zone_224': r.randint(-9, 9), 'fg_layer': r.randint(0, 9), 'player_class': r.randint(0, 50),
             'camera_static_4': r.randint(-9, 9), 'camera_static_8': r.randint(-9, 9)}
    for n in ('camera_bounds_l', 'camera_bounds_r', 'player_bounds_l', 'player_bounds_r', 'bound_active_l',
              'bound_active_r'):
        for i in range(4):
            scene[f'{n}[{i}]'] = r.randint(-0x1000, 0x1000)
    par = [0] * NPAR
    par[0] = r.choice([1, 1, 1, 0]) if mode == 'fade_create' else 1   # the others read the Zone unchecked
    par[1] = r.choice([0, 0, 1])
    par[2] = r.choice([0, 1, 1])
    par[3] = r.randint(-100, 300)
    par[4] = r.randint(0, 0xffff)
    active = r.sample(range(4), r.randint(0, 4))
    par[5] = len(active)
    par[6:6 + len(active)] = active
    par[10] = r.choice([0, 0, 0xffffff, r.randint(-2 ** 31, 2 ** 31 - 1)])
    return mode, ents, cst, fst, [scene[n] for n, _, _, _ in SC], par


def compare(we, ge, ws, gs, wf, gf, wsc, gsc, wlog, glog):
    diffs = []
    for slot, fields in [(CARD, CF), (FADE, FF)] + [(i, PF) for i in range(4)] + [(s, MF) for s in CAMERAS]:
        for name, f, o in fields:
            a = struct.unpack_from('<' + f, we, slot * STRIDE + o)[0]
            b = struct.unpack_from('<' + f, ge, slot * STRIDE + o)[0]
            if a != b:
                diffs.append((slot, name, a, b))
    if bytes(ws) != bytes(gs):
        diffs.append(('card static', [(i, ws[i], gs[i]) for i in range(0x48) if ws[i] != gs[i]][:8]))
    if bytes(wf) != bytes(gf):
        diffs.append(('fade static', list(wf), list(gf)))
    for (name, _, _, _), a, b in zip(SC, wsc, gsc):
        if a != b:
            diffs.append(('scene', name, a, b))
    if wlog != glog:
        n = next((i for i, (a, b) in enumerate(zip(wlog, glog)) if a != b), min(len(wlog), len(glog)))
        diffs.append(('calls', n, wlog[max(0, n - 6):n + 12], glog[max(0, n - 6):n + 12]))
    return diffs


def main(exe, iterations=20000):
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'w.cpp'
        src.write_text(wrap())
        lib = Path(tmp) / 'w.so'
        subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', f'-I{ROOT}',
                        str(src), '-o', str(lib)], check=True)
        dll = ctypes.CDLL(str(lib))
        orig = Original(exe)
        r = random.Random(0x54434152)
        bad = {m: 0 for m in MODES}
        runs = {m: 0 for m in MODES}
        for it in range(iterations):
            mode, ents, cst, fst, sc, par = scenario(r)
            runs[mode] += 1
            try:
                we, ws, wf, wsc, wlog = orig.run(mode, ents, cst, fst, sc, par)
            except Exception:
                print('CRASH', it, mode, hex(orig.mu.reg_read(UC_X86_REG_RIP)), sc, par)
                raise
            ge = (ctypes.c_ubyte * len(ents)).from_buffer_copy(ents)
            gs = (ctypes.c_ubyte * len(cst)).from_buffer_copy(cst)
            gf = (ctypes.c_ubyte * len(fst)).from_buffer_copy(fst)
            gsc = (ctypes.c_int * len(sc))(*sc)
            log = (ctypes.c_longlong * 4000)()
            nl = dll.step(MODES.index(mode), ge, gs, gf, gsc, (ctypes.c_int * NPAR)(*par), log)
            diffs = compare(we, bytes(ge), ws, bytes(gs), wf, bytes(gf), wsc, list(gsc), wlog, list(log[:nl]))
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
