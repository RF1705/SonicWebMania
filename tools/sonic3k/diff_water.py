#!/usr/bin/env python3
"""Differential test of water.hpp against the original Water Create, StageLoad, State_Water and State_Splash.

Runs Create 0x1b7ad0, StageLoad 0x1b9050, State_Water 0x1ba610 (with the breath bubbles 0x1b8b40 and the countdown
number 0x1b7a20 it calls) and State_Splash 0x1ba580, with the state-slot setter 0x1400ad920, of your local
SonicOrigins.exe in the Unicorn emulator. The engine API (GetEntity, GetEntitySlot, the active and all entity loops,
ResetEntity, CreateEntity, CheckSceneFolder, Sin, Rand, the palette, SetSpriteAnimation, ProcessAnimation,
LoadSpriteAnimation, GetHitbox, CheckCollisionTouchBox, GetSfx, PlaySfx) and the routines called (whether a player
can act 0x1df450, the physics state 0x1e5670, the drowning jingle 0x1d50a0, the music 0x1d6e70, the height trigger
0x1ba310) are stubbed and logged. Random water entities of every type, up to four players (in and out of the water,
in pools, with shields, on every air timer step), pools, the statics and the scene's values are compared byte by
byte with the core, with every logged call.

    python3 diff_water.py /path/to/SonicOrigins.exe [iterations]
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
                               UC_X86_REG_RIP, UC_X86_REG_RSP, UC_X86_REG_XMM1, UC_X86_REG_XMM2, UC_X86_REG_XMM3)

ROOT = Path(__file__).resolve().parent
BASE = 0x140000000
ENTRIES = [0x1b7ad0, 0x1b9050, 0x1ba610, 0x1ba580, 0x1b8d50, 0x1b93e0, 0x1b9b40, 0x1ba020, 0x1ba240, 0x1b80d0,
           0x1b82e0, 0x1bb320, 0x1b79e0, 0x1bb000, 0x1b9c60, 0x1ba550, 0x1b81a0, 0x1b73c0,
           0x1ba310, 0x1b93d0]
SCENE = 0x340000000
SCR, SCR_SIZE, FRAMES, NFRAMES = 0x370000000, 0x96030, 0x301034000, 16   # ScreenInfo (two screens), the waves' frames
API, STUBS, DONE, STACK = 0x310000000, 0x320000000, 0x360000000, 0x7ff00000
WATER_CLASS, DUST_CLASS, PLAYER_CLASS, DEBUG_CLASS = 23, 31, 7, 40
NPOOL, NNEW, ESIZE = 4, 40, 0x200
SELF_SLOT, POOL_SLOT0 = 19, 20
CALLEES = {0x1df450: 'can_act', 0x1e5670: 'physics', 0x1d50a0: 'jingle', 0x1d6e70: 'music',
           0x1deb50: 'air', 0x1ddbb0: 'jump', 0xa4c040: 'memset'}
API_STUBS = {0x18: 'active', 0x20: 'all', 0x38: 'entity', 0x40: 'slot', 0x60: 'reset', 0x70: 'create', 0xc8: 'folder',
             0x130: 'sin', 0x180: 'rand', 0x278: 'set_pal', 0x280: 'get_pal', 0x388: 'anim', 0x3c8: 'process',
             0x378: 'load', 0x3b0: 'hitbox', 0x410: 'touch', 0x4c8: 'sfx_id', 0x4d0: 'sfx', 0x80: 'screen',
             0x158: 'sin256', 0x3b8: 'frameid', 0x430: 'tile', 0x2e8: 'draw', 0x288: 'active_pal',
             0x4d8: 'stop_sfx', 0x4e8: 'channel', 0x2b8: 'rect'}
PLAYER_STATES = [0x1e89e0, 0x1ec560, 0x1b8d50, 0x1ea160, 0x1e63a0, 0x1e7ac0]
BREATH_STATES = [0x1e89e0, 0x1ec820, 0x1eaa20, 0x1e69b0, 0x1e7c10, 0x15fa20, 0x197900, 0x197820, 0x1979e0, 0x197740,
                 0x1e63a0, 0x1ea160, 0x1e7ac0]
STATE_HELD, STATE_COUNTDOWN, STATE_COUNTDOWN_END = 0x1b93c0, 0x1ba020, 0x1ba240
FOLDERS = ['CPZ', 'AIZ', '3K_HCZ1', '3K_HCZ2', 'HCZ']
LOGN = 1400

REGIONS = {'self': (0x301000000, ESIZE), 'p0': (0x301001000, 0x400), 'p1': (0x301002000, 0x400),
           'p2': (0x301003000, 0x400), 'p3': (0x301004000, 0x400), 'pools': (0x301010000, ESIZE * NPOOL),
           'new': (0x301020000, ESIZE * NNEW), 'shield': (0x301030000, 0x100), 'misc': (0x301031000, ESIZE),
           'tgt': (0x301032000, 0x100), 'hb': (0x301033000, 0x10),
           'dbge': (0x301038000, 0x100),
           'ws': (0x350000000, 0x600), 'zs': (0x350001000, 0x300), 'ps': (0x350002000, 0x1200),
           'ds': (0x350004000, 0x10), 'dbg': (0x350004800, 0x10), 'sinfo': (0x350005000, 0x100), 'scene0': (SCENE, 0x10),
           'scene4c3': (SCENE + 0x4c3000, 0x1000), 'defhb': (0x144000218, 8),
           'frames': (FRAMES, 0x52 * NFRAMES), 'scr0': (SCR + 0x96000, 0x30), 'scr1': (SCR + SCR_SIZE + 0x96000, 0x30)}
NAMES = list(REGIONS)
IDX = {n: k for k, n in enumerate(NAMES)}
PLAYER_ADDR = [REGIONS[f'p{k}'][0] for k in range(4)]
POOL_ADDR = [REGIONS['pools'][0] + ESIZE * k for k in range(NPOOL)]
NEW_ADDR = [REGIONS['new'][0] + ESIZE * k for k in range(NNEW)]
SELF, SHIELD, MISC, TGT, HB = (REGIONS[n][0] for n in ('self', 'shield', 'misc', 'tgt', 'hb'))
WS = REGIONS['ws'][0]


def entities_of(cls):
    """The entities a class loop yields: the players; for the DebugMode class player 2 and a DebugMode object (its
    slot 0, as in debug mode); else the waters."""
    if cls == PLAYER_CLASS:
        return PLAYER_ADDR
    if cls == DEBUG_CLASS:
        return [PLAYER_ADDR[1], REGIONS['dbge'][0]]
    return [SELF] + POOL_ADDR


def slot_fields(name, off):
    return [(f'{name}.callback', 'S', off), (f'{name}.timer', 'i', off + 8), (f'{name}.priority', 'B', off + 0xf)]


WATERF = [('x', 'i', 8), ('y', 'i', 0xc), ('scale_x', 'i', 0x10), ('scale_y', 'i', 0x14), ('vx', 'i', 0x18), ('vy', 'i', 0x1c),
          ('range_x', 'i', 0x20), ('range_y', 'i', 0x24), ('angle', 'i', 0x28), ('alpha', 'i', 0x2c),
          ('field_44', 'i', 0x44), ('tile_collisions', 'i', 0x48), ('active', 'B', 0x54), ('direction', 'B', 0x56), ('draw_group', 'B', 0x57),
          ('draw_fx', 'B', 0x5b), ('ink', 'B', 0x5c), ('visible', 'B', 0x5d)]
WATERF += slot_fields('state', 0x60) + slot_fields('draw', 0x70)
WATERF += [('type', 'B', 0x80), ('link', 'Q', 0x88), ('link_x', 'i', 0x90), ('number', 'i', 0x9c),
           ('size_x', 'i', 0xa4), ('size_y', 'i', 0xa8), ('button_tag', 'i', 0xb8), ('priority', 'B', 0xc4),
           ('hitbox_l', 'h', 0xcc), ('hitbox_t', 'h', 0xce), ('hitbox_r', 'h', 0xd0), ('hitbox_b', 'h', 0xd2),
           ('surface_waves', 'i', 0x100), ('flags_96', 'B', 0x96), ('breathing', 'B', 0xa0), ('speed', 'i', 0xb4),
           ('popping', 'i', 0xd4), ('pop_timer', 'i', 0xd8), ('field_dc', 'i', 0xdc), ('players', 'H', 0xe0),
           ('extra_vx', 'i', 0xe4), ('extra_vy', 'i', 0xe8), ('alt_vx', 'i', 0xec), ('alt_vy', 'i', 0xf0),
           ('frame_id', 'i', 0x110), ('animation', 'H', 0x114), ('frame_count', 'H', 0x11e),
           ('bubble_index', 'b', 0x94), ('duds_left', 'b', 0x95), ('size_offset', 'B', 0x97), ('num_duds', 'B', 0x98),
           ('loop_index', 'B', 0x120), ('color_r', 'B', 0xbc), ('color_g', 'B', 0xbd), ('color_b', 'B', 0xbe),
           ('height_left', 'i', 0xac), ('height_right', 'i', 0xb0), ('destroy_on_trigger', 'i', 0xc8),
           ('tagged_button', 'Q', 0xf8)]
PLAYERF = [('x', 'i', 8), ('y', 'i', 0xc), ('vx', 'i', 0x18), ('vy', 'i', 0x1c), ('interaction', 'i', 0x4c),
           ('direction', 'B', 0x56), ('draw_group', 'B', 0x57), ('shield', 'B', 0xe8)]
PLAYERF += slot_fields('state', 0xf0) + slot_fields('next_air_state', 0x100)
PLAYERF += [('air_timer', 'i', 0x1c0), ('invincible_timer', 'i', 0x1c4), ('underwater', 'i', 0x1dc),
            ('sidekick', 'i', 0x20c), ('death_type', 'B', 0x2fc), ('field_304', 'i', 0x304), ('field_3a4', 'i', 0x3a4)]
RUNF = [('y', 'i', 0xc), ('vx', 'i', 0x18)] + slot_fields('state', 0xf0) + [('animation', 'H', 0x144),
        ('jumping', 'i', 0x1f0), ('input_left', 'i', 0x2b0), ('input_right', 'i', 0x2b4), ('jump_press', 'i', 0x2b8)]
DUSTF = [('vy', 'i', 0x1c), ('draw_group', 'B', 0x57)] + slot_fields('state', 0x60) + [('frame', 'H', 0x92)]
SHIELDF = [('visible', 'B', 0x5d)] + slot_fields('state', 0x68)
BREATHF = [('x', 'i', 8), ('y', 'i', 0xc), ('vx', 'i', 0x18), ('vy', 'i', 0x1c), ('ground_vel', 'i', 0x34), ('shield', 'B', 0xe8)]
BREATHF += slot_fields('state', 0xf0) + [('animation', 'H', 0x144), ('ani_frames', 'H', 0x190), ('character', 'i', 0x1a8),
                                         ('air_timer', 'i', 0x1c0), ('underwater', 'i', 0x1dc), ('sidekick', 'i', 0x20c)]
WSF = [('class_id', 'H', 0), ('active', 'B', 2), ('level', 'i', 4), ('base_level', 'i', 8), ('target_level', 'i', 0xc),
       ('level_speed', 'i', 0x10), ('channel_l', 'i', 0xb8), ('channel_r', 'i', 0xbc), ('level_sounds', 'i', 0xc4),
       ('level_moving', 'i', 0xc8), ('level_volume', 'i', 0xcc), ('skim_playing', 'i', 0x514)]
WSF += [(f'breath_timer[{k}]', 'i', 0x14 + 4 * k) for k in range(4)] + [(f'bubble_timer[{k}]', 'i', 0x24 + 4 * k) for k in range(4)]
WSF += [(f'field_34[{k}]', 'i', 0x34 + 4 * k) for k in range(4)]
WSF += [(f'bubble_sizes[{k}]', 'i', 0x44 + 4 * k) for k in range(18)]
WSF += [('ani_frames', 'H', 0x8c), ('big_bubble_frames', 'H', 0x8e), ('wake_frames', 'H', 0x90)]
WSF += [(f'hitbox_bubble[{k}]', 'h', 0x92 + 2 * k) for k in range(4)] + [(f'hitbox_player[{k}]', 'h', 0x9a + 2 * k) for k in range(4)]
WSF += [(n, 'H', 0xa2 + 2 * k) for k, n in enumerate(['sfx_splash', 'sfx_breathe', 'sfx_warning', 'sfx_drown_alert',
                                                      'sfx_drown', 'sfx_skim', 'sfx_dna_grab', 'sfx_dna_burst',
                                                      'sfx_level_l', 'sfx_level_r'])]
WSF += [('palette_bank', 'B', 0xd0)] + [(f'saved_palette[{k}]', 'I', 0xd4 + 4 * k) for k in range(256)]
WSF += [('palette_flash', 'B', 0x4d4), ('no_splash', 'B', 0x4d5)]
WSF += [(f'run_x[{k}]', 'i', 0x4d8 + 4 * k) for k in range(4)] + [(f'run_direction[{k}]', 'B', 0x4e8 + k) for k in range(4)]
CTXF = [('game_mode', 'scene0', 'i', 0), ('stage_kind', 'scene4c3', 'i', 0x404), ('field_4c34dc', 'scene4c3', 'i', 0x4dc),
        ('zone_timer', 'zs', 'i', 0x14c), ('zone_group_25e', 'zs', 'B', 0x25e), ('zone_group_260', 'zs', 'B', 0x260),
        ('zone_group_261', 'zs', 'B', 0x261), ('zone_group_262', 'zs', 'B', 0x262),
        ('player_count', 'ps', 'i', 0x1170), ('shield_slot', 'ps', 'H', 0x1174), ('dust_class', 'ds', 'H', 0),
        ('zone_layers', 'zs', 'B', 0x240), ('field_4c3510', 'scene4c3', 'i', 0x510),
        ('scene_state', 'sinfo', 'B', 0x42)]
CTYPES = {'b': 'std::int8_t', 'i': 'std::int32_t', 'I': 'std::uint32_t', 'B': 'std::uint8_t', 'H': 'std::uint16_t', 'h': 'std::int16_t',
          'Q': 'std::uint64_t'}


def _io(var, fields, buf):
    load, store = [], []
    for f in fields:
        if len(f) == 4:
            name, reg, fmt, off = f
            b = f'R[{IDX[reg]}]'
        else:
            name, fmt, off = f
            b = buf
        if fmt == 'S':
            load.append(f'{{ std::uint64_t a; std::memcpy(&a, {b} + {off}, 8); {var}.{name} = a ? a - 0x{BASE:x}ull : 0; }}')
            store.append(f'{{ std::uint64_t a = {var}.{name} ? {var}.{name} + 0x{BASE:x}ull : 0; std::memcpy({b} + {off}, &a, 8); }}')
        else:
            load.append(f'std::memcpy(&{var}.{name}, {b} + {off}, sizeof({CTYPES[fmt]}));')
            store.append(f'std::memcpy({b} + {off}, &{var}.{name}, sizeof({CTYPES[fmt]}));')
    return '\n    '.join(load), '\n    '.join(store)


def _fn(name, typ, fields):
    l, s = _io('v', fields, 'b')
    return (f'static void load_{name}({typ}& v, unsigned char* b) {{\n    {l}\n}}\n'
            f'static void store_{name}(const {typ}& v, unsigned char* b) {{\n    {s}\n}}\n')


def name_hash(s):
    h = 0
    for ch in s.encode():
        h = (h * 31 + ch) & 0xffff
    return h


def _wrapper():
    wsl, wss = _io('w', WSF, f'R[{IDX["ws"]}]')
    cl, _ = _io('c', CTXF, None)
    fns = _fn('water', 'WaterEntity', WATERF) + _fn('player', 'WaterPlayer', PLAYERF) + _fn('dust', 'WaterDust', DUSTF)
    fns += _fn('shield', 'WaterShield', SHIELDF) + _fn('run', 'RunPlayer', RUNF) + _fn('breath', 'BreathPlayer', BREATHF)
    return r'''
#include <cstring>
#include <deque>
#include <vector>
#include "water.hpp"
using namespace s3k_water;
struct Log { int n; long long e[%(logn)d][6]; };
static Log* lg;
static void add(long long a, long long b = 0, long long c = 0, long long d = 0, long long e = 0, long long f = 0) {
    if (lg->n < %(logn)d) { long long* x = lg->e[lg->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; x[4]=e; x[5]=f; }
    ++lg->n;
}
static unsigned char** R;
%(fns)s
static int hash(const char* s) { int h = 0; for (; *s; ++s) h = (h * 31 + (unsigned char)*s) & 0xffff; return h; }
static long long sin256_of(long long a) { return (long long)(int)((((unsigned)a * 2246822519u) >> 9) & 0x1ff) - 256; }
static long long sin_of(long long a) { return (long long)(int)((((unsigned)a * 2654435761u) >> 7) & 0x3ff) - 512; }
static unsigned pal_of(int bank, int i) { return (unsigned)(bank * 0x10001 + i * 0x9e3779b1u); }
struct Seq { const int* v; int n, k; int next() { return k < n ? v[k++] : 0; } };
// Where each entity lives: the region and its offset, and its emulator address.
struct Ent { unsigned char* b; unsigned long long addr; long long id; };
struct Eng {
    Seq rnd, act, touch, misc;
    BreathPlayer breath[4];
    int folders;   // bit k: FOLDERS[k] matches
    int nnew = 0;
    WaterPlayer players[4];
    std::deque<WaterEntity> made_water; std::vector<Ent> made_water_at;
    std::deque<WaterDust> made_dust; std::vector<Ent> made_dust_at;
    std::deque<WaterShield> shields; std::vector<Ent> shields_at;
    std::vector<std::pair<WaterEntity*, Ent>> live;   // the entity structs in use, for reset()
    WaterEntity* self = nullptr;
    long long id_of(unsigned long long a) {
        for (int k = 0; k < 4; ++k) if (a == 0x%(p0)xull + 0x1000ull * k) return k;
        if (a == 0x%(self)xull) return %(self_slot)d;
        for (int k = 0; k < %(npool)d; ++k) if (a == 0x%(pools)xull + %(es)d * k) return %(pool0)d + k;
        for (int k = 0; k < %(nnew)d; ++k) if (a == 0x%(new)xull + %(es)d * k) return 100 + k;
        if (a == 0x%(shield)xull) return 50;
        return 60;
    }
    Ent at(unsigned long long a) {
        long long id = id_of(a);
        unsigned char* b;
        if (id < 4) b = R[%(ip0)d + id];
        else if (id == %(self_slot)d) b = R[%(iself)d];
        else if (id >= %(pool0)d && id < %(pool0)d + %(npool)d) b = R[%(ipools)d] + %(es)d * (id - %(pool0)d);
        else if (id >= 100) b = R[%(inew)d] + %(es)d * (id - 100);
        else if (id == 50) b = R[%(ishield)d];
        else b = R[%(imisc)d];
        return Ent{b, a, id};
    }
    Ent slot_entity(std::uint16_t slot) {
        if (slot < 4) return at(0x%(p0)xull + 0x1000ull * slot);
        if (slot == %(self_slot)d) return at(0x%(self)xull);
        if (slot >= %(pool0)d && slot < %(pool0)d + %(npool)d) return at(0x%(pools)xull + %(es)d * (slot - %(pool0)d));
        if (slot == shield_slot) return at(0x%(shield)xull);
        return at(0x%(misc)xull);
    }
    std::uint16_t shield_slot = 0;
    std::int32_t sin(std::int32_t a) { return (std::int32_t)sin_of(a); }
    WaterPlayer& player(std::uint16_t slot) { return players[slot]; }
    int index(const WaterPlayer& p) { return (int)(&p - players); }
    std::uint64_t handle(const WaterPlayer& p) { return 0x%(p0)xull + 0x1000ull * index(p); }
    bool fly_target(WaterPlayer& p, std::int32_t& x, std::int32_t& y) {
        std::uint64_t t; std::memcpy(&t, R[%(ip0)d + index(p)] + 0x328, 8);
        if (!t) return false;
        std::memcpy(&x, R[%(itgt)d] + 8, 4); std::memcpy(&y, R[%(itgt)d] + 0xc, 4);
        return true;
    }
    std::int32_t can_act(WaterPlayer& p) { add(15, index(p)); return act.next(); }
    template <class F> void loop(int kind, F f) {
        add(17, kind, %(wc)d);
        std::vector<Ent> list{at(0x%(self)xull)};
        for (int k = 0; k < %(npool)d; ++k) list.push_back(at(0x%(pools)xull + %(es)d * k));
        for (Ent& e : list) {
            WaterEntity tmp; WaterEntity* w = &tmp;
            if (e.id == %(self_slot)d && self) w = self; else load_water(tmp, e.b);
            live.push_back({w, e});
            f(*w, e);
            live.pop_back();
            if (w == &tmp) store_water(tmp, e.b);
        }
    }
    template <class F> void for_each_active_water(F f) { loop(0, [&](WaterEntity& w, Ent& e) { f(w, (std::uint64_t)e.addr); }); }
    template <class F> void for_each_water(F f) { loop(1, [&](WaterEntity& w, Ent&) { f(w); }); }
    int touch_pool(WaterEntity&, std::uint64_t h, WaterPlayer& p) { add(14, id_of(h), index(p)); return touch.next(); }
    std::uint16_t slot_of_entity(std::uint64_t h) { return (std::uint16_t)id_of(h); }
    std::uint16_t slot_of(WaterPlayer& p) { return (std::uint16_t)index(p); }
    void update_physics(WaterPlayer& p) { add(5, index(p)); }
    WaterEntity& create_water(int data, std::int32_t x, std::int32_t y) {
        add(1, %(wc)d, data, x, y);
        Ent e = at(0x%(new)xull + %(es)d * nnew++);
        made_water.emplace_back(); load_water(made_water.back(), e.b); made_water_at.push_back(e);
        live.push_back({&made_water.back(), e});
        return made_water.back();
    }
    WaterDust& create_dust(std::uint16_t cls, std::int32_t x, std::int32_t y) {
        add(1, cls, 0, x, y);
        Ent e = at(0x%(new)xull + %(es)d * nnew++);
        made_dust.emplace_back(); load_dust(made_dust.back(), e.b); made_dust_at.push_back(e);
        return made_dust.back();
    }
    WaterShield& entity_shield(std::uint16_t slot) {
        Ent e = slot_entity(slot);
        shields.emplace_back(); load_shield(shields.back(), e.b); shields_at.push_back(e);
        return shields.back();
    }
    PoolRef water_at(std::uint16_t slot) {
        Ent e = slot_entity(slot);
        PoolRef r; r.handle = e.addr; std::memcpy(&r.y, e.b + 0xc, 4); std::memcpy(&r.size_y, e.b + 0xa8, 4);
        if (e.id < 4) r.y = players[e.id].y;   // a player the core changed is written back at the end
        return r;
    }
    void play_sfx(std::uint16_t id) { add(3, id, 0, 0xff); }
    void reset(WaterShield& s) { for (std::size_t k = 0; k < shields.size(); ++k) if (&shields[k] == &s) add(2, shields_at[k].id, 0, 0); }
    void reset(WaterEntity& w) {
        for (auto it = live.rbegin(); it != live.rend(); ++it) if (it->first == &w) { add(2, it->second.id, 0, 0); return; }
        add(2, -1);
    }
    std::int32_t rand(std::int32_t lo, std::int32_t hi) { add(19, lo, hi); return rnd.next(); }
    std::uint32_t palette(std::uint8_t bank, std::uint8_t i) { return pal_of(bank, i); }
    void set_palette(std::uint8_t bank, std::uint8_t i, std::uint32_t c) { add(4, bank, i, c); }
    void drown_jingle(int t) { add(6, t); }
    void music(int a, int b) { add(7, a, b); }
    void air_control(RunPlayer&) { add(20); }
    int bindex(const BreathPlayer& p) { return (int)(&p - breath); }
    BreathPlayer& breath_player(std::uint64_t link) {
        for (int k = 0; k < 4; ++k) if (link == 0x%(p0)xull + 0x1000ull * k) return breath[k];
        return breath[0];
    }
    std::uint64_t handle(const BreathPlayer& p) { return 0x%(p0)xull + 0x1000ull * bindex(p); }
    std::uint16_t slot_of(BreathPlayer& p) { return (std::uint16_t)bindex(p); }
    std::int32_t can_act(BreathPlayer& p) { add(15, bindex(p)); return act.next(); }
    template <class F> void for_each_active_player(F f) { add(17, 0, %(pc)d); for (int k = 0; k < 4; ++k) f(breath[k]); }
    void set_player_animation(BreathPlayer& p, std::uint16_t frames, std::uint16_t anim, bool force, std::int32_t frame) {
        add(9, 10 + bindex(p), frames, anim, force, frame);
    }
    void player2_field_2e8(std::int32_t v) { std::memcpy(R[%(ip0)d + 1] + 0x2e8, &v, 4); }
    template <class F> void for_each_entity(int kind, F f) {
        std::uint16_t cls; std::memcpy(&cls, R[kind == 0 ? %(ips)d : %(idbg)d], 2);
        add(17, 1, cls);
        std::vector<unsigned long long> items;
        if (cls == %(pc)d) for (int k = 0; k < 4; ++k) items.push_back(0x%(p0)xull + 0x1000ull * k);
        else if (cls == %(dc)d) {   // player 2, then the DebugMode object in slot 0
            std::int32_t x, y; std::memcpy(&x, R[%(ip0)d + 1] + 8, 4); std::memcpy(&y, R[%(ip0)d + 1] + 0xc, 4);
            f(1, x, y);
            std::memcpy(&x, R[%(idbge)d] + 8, 4); std::memcpy(&y, R[%(idbge)d] + 0xc, 4);
            f(0, x, y);
            return;
        }
        else { items.push_back(0x%(self)xull); for (int k = 0; k < %(npool)d; ++k) items.push_back(0x%(pools)xull + %(es)d * k); }
        for (unsigned long long a : items) {
            Ent en = at(a);
            std::int32_t x, y; std::memcpy(&x, en.b + 8, 4); std::memcpy(&y, en.b + 0xc, 4);
            if (en.id == %(self_slot)d && self) { x = self->x; y = self->y; }
            f((std::uint16_t)en.id, x, y);
        }
    }
    int touch_water(WaterEntity&, std::uint64_t h, WaterEntity&) { add(14, id_of(h), %(self_slot)d); return touch.next(); }
    bool tile_collision(WaterEntity&, std::uint8_t layers, std::uint8_t mode, std::uint8_t plane, std::int32_t xo, std::int32_t yo) {
        add(22, layers, mode, plane, xo, yo); return misc.next() != 0;
    }
    int on_screen(WaterEntity&) { add(23, %(self_slot)d); return misc.next(); }
    void set_water_animation(WaterEntity& w, std::uint16_t frames, std::uint16_t anim, bool force, std::int32_t frame) {
        for (std::size_t k = 0; k < made_water.size(); ++k)
            if (&made_water[k] == &w) { add(9, 100 + made_water_at[k].id, frames, anim, force, frame); return; }
        add(9, -1);
    }
    void draw_rect(std::int32_t x, std::int32_t y, std::int32_t w, std::int32_t h, std::uint32_t color, std::int32_t alpha,
                   std::int32_t ink, bool screen_rel) {
        add(29, x, y, w, h, color); add(30, alpha, ink, screen_rel);
    }
    std::int16_t sprite_frame_id(WaterEntity&) { add(24); return (std::int16_t)misc.next(); }
    std::int32_t sin256(std::int32_t a) { return (std::int32_t)sin256_of(a); }
    void countdown_target(std::uint64_t link, std::int32_t& x, std::int32_t& y) {
        unsigned char* b = R[%(ip0)d + bindex(breath_player(link))];
        std::uint64_t cam; std::memcpy(&cam, b + 0x130, 8);
        if (cam) { std::memcpy(&x, R[%(itgt)d] + 8, 4); std::memcpy(&y, R[%(itgt)d] + 0xc, 4); }
        else { std::memcpy(&x, b + 8, 4); std::memcpy(&y, b + 0xc, 4); }
    }
    void draw_sprite(WaterEntity& s, std::int32_t x, std::int32_t y) { add(25, x, y, s.direction, s.draw_fx, s.ink); }
    void draw_wake(WaterEntity& s, std::int32_t x, std::int32_t y) { add(25, x, y, s.direction, s.draw_fx, 0x100 + s.ink); }
    unsigned char* scr() { std::int32_t id; std::memcpy(&id, R[%(isinfo)d] + 0x20, 4); return R[%(iscr0)d + id]; }
    WaterScreen screen() {
        WaterScreen v; unsigned char* b = scr();
        std::memcpy(&v.x, b, 4); std::memcpy(&v.y, b + 4, 4); std::memcpy(&v.width, b + 8, 4); std::memcpy(&v.height, b + 0xc, 4);
        return v;
    }
    std::int32_t frame_width(WaterEntity& s) { std::int16_t v; std::memcpy(&v, R[%(ifr)d] + 0x52 * s.frame_id + 4, 2); return v; }
    void set_active_palette(std::uint8_t bank, std::int32_t a, std::int32_t b) { add(26, bank, a, b); }
    void set_water_draw_pos(std::int32_t v) { std::memcpy(scr() + 0x2c, &v, 4); }
    std::int32_t play_sfx_loop(std::uint16_t id, std::int32_t loop) { add(3, id, loop, 0xff); return (std::int32_t)((id * 7u + (unsigned)loop) & 0xffff); }
    void stop_sfx(std::uint16_t id) { add(28, id); }
    static long long fbits(float f) { std::uint32_t u; std::memcpy(&u, &f, 4); return u; }
    void set_channel(std::uint8_t ch, float v, float pan, float speed) { add(27, ch, fbits(v), fbits(pan), fbits(speed)); }
    void process_wake() { add(10, 1); }
    void jump_start(RunPlayer&) { add(21); }
    std::int16_t hitbox_bottom(RunPlayer&) { return hitbox_bottom(players[0]); }
    std::int16_t hitbox_bottom(WaterPlayer& p) {
        unsigned char* b = R[%(ip0)d + index(p)];
        std::uint64_t cached; std::memcpy(&cached, b + 0x198, 8);
        std::int16_t v;
        if (cached) { std::memcpy(&v, R[%(ihb)d] + 6, 2); return v; }
        add(16, index(p));
        std::uint64_t got; std::memcpy(&got, R[%(ihb)d] + 8, 8);   // the scenario's GetHitbox answer
        if (got) { std::memcpy(&v, R[%(ihb)d] + 6, 2); return v; }
        std::memcpy(&v, R[%(idef)d] + 6, 2);
        return v;
    }
    void process_animation(WaterEntity&) { add(10); }
    std::int32_t pool_surface(std::uint64_t link) {
        Ent e = at(link); std::int32_t y, h; std::memcpy(&y, e.b + 0xc, 4); std::memcpy(&h, e.b + 0xa8, 4);
        return y - (h >> 1);
    }
    std::int32_t frame_id(WaterEntity&) { std::int32_t v; std::memcpy(&v, R[%(iself)d] + 0x110, 4); return v; }
    std::uint16_t frame_count(WaterEntity&) { std::uint16_t v; std::memcpy(&v, R[%(iself)d] + 0x11e, 2); return v; }
    bool check_folder(const char* s) {
        add(13, hash(s));
        const char* names[] = {"CPZ", "AIZ", "3K_HCZ1", "3K_HCZ2", "HCZ"};
        for (int k = 0; k < 5; ++k) if (!std::strcmp(s, names[k])) return (folders >> k) & 1;
        return false;
    }
    void set_animation(int which, std::uint16_t frames, std::uint16_t anim, bool force, std::int32_t frame) {
        add(9, which, frames, anim, force, frame);
    }
    void height_trigger(WaterEntity&) { add(8); }
    std::uint16_t load_sprite(const char* s) { add(11, hash(s), 2); return (std::uint16_t)(hash(s) ^ 0x5a5a); }
    std::uint16_t get_sfx(const char* s) { add(12, hash(s)); return (std::uint16_t)(hash(s) ^ 0x1234); }
};
extern "C" void run(int which, unsigned char** regions, const int* seq, int nseq, int folders, unsigned long long data,
                    Log* log) {
    lg = log; R = regions;
    WaterStatic w; WaterContext c;
    %(wsl)s
    %(cl)s
    Eng e;
    e.rnd = Seq{seq, nseq, 0}; e.act = Seq{seq + nseq, nseq, 0}; e.touch = Seq{seq + 2 * nseq, nseq, 0};
    e.misc = Seq{seq + 3 * nseq, nseq, 0};
    for (int k = 0; k < 4; ++k) load_breath(e.breath[k], R[%(ip0)d + k]);
    e.folders = folders; e.shield_slot = c.shield_slot;
    for (int k = 0; k < 4; ++k) load_player(e.players[k], R[%(ip0)d + k]);
    WaterEntity self; load_water(self, R[%(iself)d]); e.self = &self;
    e.live.push_back({&self, e.at(0x%(self)xull)});
    std::int32_t in_editor; std::memcpy(&in_editor, R[%(isinfo)d] + 0x2c, 4);
    switch (which) {
    case 0: create(self, data, in_editor, w, c, e); break;
    case 1: stage_load(w, c, e); break;
    case 2: state_water(self, w, c, e); break;
    case 3: state_splash(self, w, e); break;
    case 5: state_bubble(self, w, c, e); break;
    case 6: state_bubble_breathed(self, e); break;
    case 7: state_countdown(self, w, e); break;
    case 8: state_countdown_end(self, e); break;
    case 9: draw_countdown(self, c, e); break;
    case 10: draw_water(self, w, e); break;
    case 11: draw_hook_underwater(w, e); break;
    case 12: draw_hook_restore(e); break;
    case 13: static_update(w, c, e); break;
    case 14: state_bubbler(self, w, c, e); break;
    case 15: state_pool(self, e); break;
    case 16: draw_pool(self, e); break;
    case 17: std::memset(R[%(iws)d], 0, 0x518); static_load(w); break;
    case 18: state_height_trigger(self, w, e); break;
    case 19: break;   // 0x1b93d0, type 5's state: only its debug name
    default: {
        RunPlayer rp; load_run(rp, R[%(ip0)d]);
        state_run_on_water(rp, w, e);
        store_run(rp, R[%(ip0)d]);
        %(wss)s
        return;
    }
    }
    for (int k = 0; k < 4; ++k) store_player(e.players[k], R[%(ip0)d + k]);
    if (which >= 5) for (int k = 0; k < 4; ++k) store_breath(e.breath[k], R[%(ip0)d + k]);
    store_water(self, R[%(iself)d]);
    for (std::size_t k = 0; k < e.made_water.size(); ++k) store_water(e.made_water[k], e.made_water_at[k].b);
    for (std::size_t k = 0; k < e.made_dust.size(); ++k) store_dust(e.made_dust[k], e.made_dust_at[k].b);
    for (std::size_t k = 0; k < e.shields.size(); ++k) store_shield(e.shields[k], e.shields_at[k].b);
    %(wss)s
}
''' % dict(logn=LOGN, fns=fns, wsl=wsl, wss=wss, cl=cl, p0=PLAYER_ADDR[0], self=SELF, self_slot=SELF_SLOT,
           npool=NPOOL, pools=REGIONS['pools'][0], pool0=POOL_SLOT0, es=ESIZE, nnew=NNEW, new=REGIONS['new'][0],
           shield=SHIELD, misc=MISC, wc=WATER_CLASS, ip0=IDX['p0'], iself=IDX['self'], ipools=IDX['pools'],
           inew=IDX['new'], ishield=IDX['shield'], imisc=IDX['misc'], itgt=IDX['tgt'], ihb=IDX['hb'],
           idef=IDX['defhb'], isinfo=IDX['sinfo'], pc=PLAYER_CLASS, iscr0=IDX['scr0'], ifr=IDX['frames'], iws=IDX['ws'],
           ips=IDX['ps'], idbg=IDX['dbg'], dc=DEBUG_CLASS, idbge=IDX['dbge'])


class Log(ctypes.Structure):
    _fields_ = [('n', ctypes.c_int), ('e', (ctypes.c_longlong * 6) * LOGN)]


def build_lib(tmp, src_dir=ROOT):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(_wrapper())
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', f'-I{src_dir}',
                    str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    dll.run.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.POINTER(ctypes.c_ubyte)), ctypes.POINTER(ctypes.c_int),
                        ctypes.c_int, ctypes.c_int, ctypes.c_ulonglong, ctypes.POINTER(Log)]
    dll.run.restype = None
    return dll


def s32(x):
    x &= 0xffffffff
    return x - (1 << 32) if x >> 31 else x


def sin_of(a):
    return ((((a & 0xffffffff) * 2654435761) & 0xffffffff) >> 7 & 0x3ff) - 512


def sin256_of(a):
    return ((((a & 0xffffffff) * 2246822519) & 0xffffffff) >> 9 & 0x1ff) - 256


def pal_of(bank, i):
    return (bank * 0x10001 + i * 0x9e3779b1) & 0xffffffff


class WaterEmu:
    def __init__(self, exe):
        data = Path(exe).read_bytes()
        mu = self.mu = Uc(UC_ARCH_X86, UC_MODE_64)
        pe = struct.unpack_from('<I', data, 0x3c)[0]
        count, opt = struct.unpack_from('<H', data, pe + 6)[0], struct.unpack_from('<H', data, pe + 20)[0]
        sections = [struct.unpack_from('<IIII', data, pe + 24 + opt + 40 * k + 8) for k in range(count)]
        for vsize, sva, rsize, raw in sections:   # code and the read-only data (the names)
            va = BASE + sva
            if va >= 0x142000000:
                continue
            mu.mem_map(va, (vsize + 0xfff) & ~0xfff, UC_PROT_ALL)
            mu.mem_write(va, data[raw:raw + min(rsize, vsize)])
        for va in (0x142e70000, 0x142e8c000, 0x143db5000, 0x143db4000, 0x144000000):
            mu.mem_map(va, 0x1000, UC_PROT_ALL)
        mu.mem_map(SCENE, 0x4c4000, UC_PROT_ALL)
        mu.mem_map(SCR, 0x200000, UC_PROT_ALL)
        for va, size in ((0x301000000, 0x40000), (0x350000000, 0x10000), (API, 0x1000), (STUBS, 0x1000),
                         (DONE, 0x1000), (STACK - 0x10000, 0x20000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        for va, ptr in ((0x142e70150, API), (0x142e70188, REGIONS['sinfo'][0]), (0x142e70190, SCR), (0x144000210, SCENE),
                        (0x143db5958, REGIONS['ps'][0]), (0x143db5520, REGIONS['ds'][0]),
                        (0x143db54c8, REGIONS['dbg'][0]),
                        (0x143db5ce0, REGIONS['zs'][0]), (0x143db5258, WS)):
            mu.mem_write(va, struct.pack('<Q', ptr))
        mu.mem_write(STUBS, b'\xc3' * 0x1000)
        mu.mem_write(DONE, b'\xc3')
        for off in API_STUBS:
            mu.mem_write(API + off, struct.pack('<Q', STUBS + off))
        for rva in CALLEES:
            mu.mem_write(BASE + rva, b'\xc3')
            mu.hook_add(UC_HOOK_CODE, self.on_callee, begin=BASE + rva, end=BASE + rva)
        mu.hook_add(UC_HOOK_CODE, self.on_api, begin=STUBS, end=STUBS + 0xfff)

    def regs(self):
        mu = self.mu
        return [mu.reg_read(r) for r in (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9)]

    def id_of(self, a):
        if a in PLAYER_ADDR:
            return PLAYER_ADDR.index(a)
        if a == SELF:
            return SELF_SLOT
        if a in POOL_ADDR:
            return POOL_SLOT0 + POOL_ADDR.index(a)
        if a in NEW_ADDR:
            return 100 + NEW_ADDR.index(a)
        if a == SHIELD:
            return 50
        return 60

    def slot_entity(self, slot):
        if slot < 4:
            return PLAYER_ADDR[slot]
        if slot == SELF_SLOT:
            return SELF
        if POOL_SLOT0 <= slot < POOL_SLOT0 + NPOOL:
            return POOL_ADDR[slot - POOL_SLOT0]
        if slot == self.shield_slot:
            return SHIELD
        return MISC

    def next(self, k):
        seq = self.seq[k]
        v = seq[self.pos[k]] if self.pos[k] < len(seq) else 0
        self.pos[k] += 1
        return v

    def name(self, ptr):
        return bytes(self.mu.mem_read(ptr, 64)).split(b'\0')[0].decode()

    def on_callee(self, mu, address, size, user):
        kind = CALLEES[address - BASE]
        rcx, rdx, r8, r9 = self.regs()
        ret = 0
        if kind == 'can_act':
            self.log.append((15, self.id_of(rcx), 0, 0, 0, 0))
            ret = self.next(1)
        elif kind == 'physics':
            self.log.append((5, self.id_of(rcx), 0, 0, 0, 0))
        elif kind == 'jingle':
            self.log.append((6, s32(rcx), 0, 0, 0, 0))
        elif kind == 'music':
            self.log.append((7, s32(rcx), s32(rdx), 0, 0, 0))
        elif kind == 'air':
            assert rcx == PLAYER_ADDR[0]
            self.log.append((20, 0, 0, 0, 0, 0))
        elif kind == 'memset':
            mu.mem_write(rcx, bytes([rdx & 0xff]) * (r8 & 0xffffffff))
            ret = rcx
        elif kind == 'jump':
            assert rcx == PLAYER_ADDR[0]
            self.log.append((21, 0, 0, 0, 0, 0))
        mu.reg_write(UC_X86_REG_RAX, ret & 0xffffffffffffffff)

    def on_api(self, mu, address, size, user):
        kind = API_STUBS[address - STUBS]
        rcx, rdx, r8, r9 = self.regs()
        ret = 0
        if kind in ('active', 'all'):
            cls = rcx & 0xffff
            items = entities_of(cls)
            cur = struct.unpack('<Q', bytes(mu.mem_read(rdx, 8)))[0]
            if cur == 0:
                self.log.append((17, 0 if kind == 'active' else 1, cls, 0, 0, 0))
                nxt = 0
            else:
                nxt = items.index(cur) + 1
            if nxt < len(items):
                mu.mem_write(rdx, struct.pack('<Q', items[nxt]))
                ret = 1
        elif kind == 'entity':
            ret = self.slot_entity(rcx & 0xffff)
        elif kind == 'slot':
            ret = 0 if rcx == REGIONS['dbge'][0] else self.id_of(rcx)
        elif kind == 'reset':
            self.log.append((2, self.id_of(rcx), rdx & 0xffff, r8, 0, 0))
        elif kind == 'create':
            self.log.append((1, rcx & 0xffff, rdx, s32(r8), s32(r9), 0))
            ret = NEW_ADDR[self.nnew]
            self.nnew += 1
        elif kind == 'folder':
            n = self.name(rcx)
            self.log.append((13, name_hash(n), 0, 0, 0, 0))
            ret = (self.folders >> FOLDERS.index(n)) & 1 if n in FOLDERS else 0
        elif kind == 'sin':
            ret = sin_of(rcx & 0xffffffff)
        elif kind == 'rand':
            self.log.append((19, s32(rcx), s32(rdx), 0, 0, 0))
            ret = self.next(0)
        elif kind == 'set_pal':
            self.log.append((4, rcx & 0xff, rdx & 0xff, r8 & 0xffffffff, 0, 0))
        elif kind == 'get_pal':
            ret = pal_of(rcx & 0xff, rdx & 0xff)
        elif kind == 'anim':
            which = 0 if r8 == SELF + 0x108 else 1 if r8 == WS + 0x4f0 else 9
            if r8 - 0x138 in PLAYER_ADDR:
                which = 10 + PLAYER_ADDR.index(r8 - 0x138)
            if r8 - 0x108 in NEW_ADDR:
                which = 200 + NEW_ADDR.index(r8 - 0x108)
            rsp = mu.reg_read(UC_X86_REG_RSP)
            frame = s32(struct.unpack('<I', bytes(mu.mem_read(rsp + 0x28, 4)))[0])
            self.log.append((9, which, rcx & 0xffff, rdx & 0xffff, r9 & 0xff, frame))
        elif kind == 'process':
            assert rcx in (SELF + 0x108, WS + 0x4f0)
            self.log.append((10, 0 if rcx == SELF + 0x108 else 1, 0, 0, 0, 0))
        elif kind == 'load':
            self.log.append((11, name_hash(self.name(rcx)), rdx & 0xff, 0, 0, 0))
            ret = name_hash(self.name(rcx)) ^ 0x5a5a
        elif kind == 'sfx_id':
            self.log.append((12, name_hash(self.name(rcx)), 0, 0, 0, 0))
            ret = name_hash(self.name(rcx)) ^ 0x1234
        elif kind == 'sfx':
            self.log.append((3, rcx & 0xffff, s32(rdx), r8 & 0xff, 0, 0))
            ret = ((rcx & 0xffff) * 7 + (rdx & 0xffffffff)) & 0xffff
        elif kind == 'stop_sfx':
            self.log.append((28, rcx & 0xffff, 0, 0, 0, 0))
        elif kind == 'channel':
            xm = [mu.reg_read(r) & 0xffffffff for r in (UC_X86_REG_XMM1, UC_X86_REG_XMM2, UC_X86_REG_XMM3)]
            self.log.append((27, rcx & 0xff, xm[0], xm[1], xm[2], 0))
        elif kind == 'hitbox':
            pid = self.id_of(rcx - 0x138)
            assert pid < 4 and rdx & 0xff == 0
            self.log.append((16, pid, 0, 0, 0, 0))
            got = struct.unpack('<Q', bytes(mu.mem_read(HB + 8, 8)))[0]
            ret = HB if got else 0
        elif kind == 'touch':
            assert rdx == rcx + 0xcc and r9 == WS + 0x9a
            self.log.append((14, self.id_of(rcx), self.id_of(r8), 0, 0, 0))
            ret = self.next(2)
        elif kind == 'screen':
            assert rdx == rcx + 0x20
            self.log.append((23, self.id_of(rcx), 0, 0, 0, 0))
            ret = self.next(3)
        elif kind == 'sin256':
            ret = sin256_of(rcx & 0xffffffff)
        elif kind == 'frameid':
            assert rcx == SELF + 0x108
            self.log.append((24, 0, 0, 0, 0, 0))
            ret = self.next(3) & 0xffff
        elif kind == 'tile':
            rsp = mu.reg_read(UC_X86_REG_RSP)
            xo, yo, setpos = struct.unpack('<iiI', bytes(mu.mem_read(rsp + 0x28, 4)) + bytes(mu.mem_read(rsp + 0x30, 4))
                                           + bytes(mu.mem_read(rsp + 0x38, 4)))
            assert rcx == SELF and setpos & 0xff == 0
            self.log.append((22, rdx & 0xffff, r8 & 0xff, r9 & 0xff, xo, yo))
            ret = self.next(3)
        elif kind == 'draw':
            assert rcx in (SELF + 0x108, WS + 0x4f0) and r8 & 0xffffffff == 0
            x, y = struct.unpack('<ii', bytes(mu.mem_read(rdx, 8)))
            d, fx, ink = bytes(mu.mem_read(SELF + 0x56, 7))[0::5][:2] + bytes(mu.mem_read(SELF + 0x5c, 1))
            self.log.append((25, x, y, d, fx, (0x100 if rcx == WS + 0x4f0 else 0) + ink))
        elif kind == 'rect':
            rsp = mu.reg_read(UC_X86_REG_RSP)
            color, alpha, ink, rel = (struct.unpack('<I', bytes(mu.mem_read(rsp + off, 4)))[0] for off in (0x28, 0x30, 0x38, 0x40))
            alpha, ink, rel = s32(alpha), s32(ink), s32(rel)
            self.log.append((29, s32(rcx), s32(rdx), s32(r8), s32(r9), color))
            self.log.append((30, alpha, ink, rel, 0, 0))
        elif kind == 'active_pal':
            self.log.append((26, rcx & 0xff, s32(rdx), s32(r8), 0, 0))
        mu.reg_write(UC_X86_REG_RAX, ret & 0xffffffffffffffff)

    def run(self, which, regions, seq, folders, data):
        mu = self.mu
        self.log, self.seq, self.pos, self.folders, self.nnew = [], seq, [0, 0, 0, 0], folders, 0
        self.shield_slot = struct.unpack_from('<H', regions['ps'], 0x1174)[0]
        for name, buf in regions.items():
            mu.mem_write(REGIONS[name][0], bytes(buf))
        rsp = STACK - 0x100
        mu.mem_write(rsp, struct.pack('<Q', DONE))
        mu.reg_write(UC_X86_REG_RSP, rsp)
        mu.reg_write(UC_X86_REG_RCX, WS if ENTRIES[which] == 0x1b73c0 else SELF)
        mu.reg_write(UC_X86_REG_RDX, data)
        entry = BASE + ENTRIES[which]
        mu.reg_write(UC_X86_REG_RIP, entry)
        mu.emu_start(entry, DONE, count=400000)
        return {name: bytes(mu.mem_read(REGIONS[name][0], REGIONS[name][1])) for name in regions}, self.log


def put(buf, fmt, off, v):
    struct.pack_into('<' + fmt, buf, off, v)


AIR_STEPS = [0, 359, 360, 659, 660, 959, 960, 1079, 1080, 1139, 1140, 1199, 1200, 1259, 1260, 1319, 1320, 1379,
             1380, 1439, 1440, 1499, 1500, 1559, 1560, 1619, 1620, 1679, 1680, 1739, 1740, 1799, 1800, 1801, 2000]


ENTRY_MIX = [0, 0, 0, 1, 2, 2, 2, 2, 2, 2, 3, 4, 4, 5, 5, 5, 5, 6, 6, 7, 7, 8, 8, 9, 10, 10, 10, 11, 11, 12,
             13, 13, 13, 14, 14, 14, 14, 15, 16, 16, 17, 18, 18, 18, 18, 19]
if os.environ.get('WATER_ENTRIES'):   # e.g. WATER_ENTRIES=0,1 runs only those entry points
    ENTRY_MIX = [int(x) for x in os.environ['WATER_ENTRIES'].split(',')]


def scenario(r):
    """A random water: the entity, the players and pools, the statics and the scene's values."""
    regions = {n: bytearray(r.getrandbits(8) for _ in range(size)) for n, (_, size) in REGIONS.items()}
    which = r.choice(ENTRY_MIX)
    s = regions['self']
    put(s, 'B', 0x80, r.choice([0, 0, 1, 2, 3, 4, 5, 6, 7, 8, r.getrandbits(8)]))
    put(s, 'B', 0xc4, r.choice([0, 1, 2, 3, r.getrandbits(8)]))
    put(s, 'i', 0x100, r.choice([0, 0, 1, s32(r.getrandbits(32))]))
    put(s, 'i', 0xb8, r.choice([0, 0, 1, -1, s32(r.getrandbits(32))]))
    put(s, 'Q', 0x88, r.choice([0, 1, POOL_ADDR[r.randrange(NPOOL)]]))
    if r.random() < 0.5:   # the splash's last frame
        put(s, 'H', 0x11e, r.choice([0, 1, 5, 0xffff]))
        put(s, 'i', 0x110, struct.unpack_from('<H', s, 0x11e)[0] - 1 + r.choice([0, 0, 1, -1]))
    for off in (0x60, 0x70):
        put(s, 'B', off + 0xf, r.choice([0, 0, 0, 1, 0xff]))
    put(regions['sinfo'], 'i', 0x2c, r.choice([0, 0, 0, 1, 2]))
    level = r.randint(0x1000000, 0x8000000)
    ws = regions['ws']
    put(ws, 'H', 0, WATER_CLASS)
    put(ws, 'i', 4, level)
    put(ws, 'i', 8, level)
    if r.random() < 0.6:
        put(s, 'i', 0xa4, r.choice([0, 0, 1, -1]))
    put(ws, 'B', 0x4d5, r.choice([0, 0, 1]))
    for k in range(4):   # the breath timers near their ends
        if r.random() < 0.5:
            put(ws, 'i', 0x14 + 4 * k, r.choice([-1, 0, 1, 2, 0x3c]))
            put(ws, 'i', 0x24 + 4 * k, r.choice([-1, 0, 1, 2, 0x200]))
    ps = regions['ps']
    count = r.choice([0, 1, 1, 2, 2, 4])
    put(ps, 'i', 0x1170, count)
    put(ps, 'H', 0x1174, r.choice([8, 0x20, 0x30]))
    put(regions['ds'], 'H', 0, DUST_CLASS)
    put(regions['scene0'], 'i', 0, r.choice([0, 0, 1, 2, 3, r.randint(-1, 5)]))
    put(regions['scene4c3'], 'i', 0x404, r.choice([0, 4, 5, 6, 7, 3, r.randint(-2, 9)]))
    put(regions['scene4c3'], 'i', 0x4dc, r.choice([0, 0, 1, r.randint(-2, 3)]))
    for k in range(4):
        p = regions[f'p{k}']
        put(p, 'i', 0x4c, r.choice([1, 1, 1, 0, r.randint(-2, 3)]))
        put(p, 'Q', 0xf0, BASE + r.choice(PLAYER_STATES))
        for off in (0xf0, 0x100):
            put(p, 'B', off + 0xf, r.choice([0, 0, 0, 1, 0xff]))
        put(p, 'Q', 0x328, r.choice([0, TGT]))
        put(p, 'B', 0xe8, r.choice([0, 0, 2, 3, 4, r.getrandbits(8)]))
        put(p, 'i', 0x1c0, r.choice(AIR_STEPS) - 1 if r.random() < 0.7 else s32(r.getrandbits(32)))
        put(p, 'i', 0x1c4, r.choice([0, 0, 0, 1, -1, r.randint(-5, 50)]))
        put(p, 'i', 0x1dc, r.choice([0, 0, 1, 1, POOL_SLOT0 + r.randrange(NPOOL), 2, 60, r.randint(-1, 3)]))
        put(p, 'i', 0x20c, r.choice([0, 0, 1, r.randint(-1, 2)]))
        put(p, 'i', 0x304, r.choice([0, 0, 0, 1, r.randint(-1, 2)]))
        put(p, 'i', 0x3a4, r.choice([0, 0, 0, 1, r.randint(-1, 2)]))
        put(p, 'i', 0xc, level + r.choice([-0x10000, 0, 1, 0x10000, r.randint(-0x400000, 0x400000)]))
        put(p, 'i', 0x1c, r.choice([0, 0, 0x40000, -0x40000, -0x3ffff, -0x80001, -0x100000, r.randint(-0x200000, 0x200000),
                                    s32(r.getrandbits(32))]))
        put(p, 'i', 0x18, r.choice([0, 0x70000, -0x70000, 0x6ffff, -0x6ffff, -0x80000000, r.randint(-0x100000, 0x100000)]))
        put(p, 'B', 0x56, r.choice([0, 0, 1, r.getrandbits(8)]))
        put(p, 'Q', 0x198, r.choice([0, 0, HB]))
    hb = regions['hb']
    put(hb, 'Q', 8, r.choice([0, HB]))
    if r.random() < 0.5:   # a player on the surface, running on it
        p = regions[f'p{r.randrange(4)}']
        if r.random() < 0.7:
            put(hb, 'h', 6, r.randint(0, 24))
        put(p, 'Q', 0x198, HB)
        bottom = struct.unpack_from('<h', hb, 6)[0]
        put(p, 'i', 0xc, s32(level - (bottom << 16) + r.choice([0, 0xffff, -0xffff, 0x10000, -0x10000])))
        put(p, 'i', 0x1c, 0)
        put(p, 'i', 0x1dc, 0)
        put(p, 'i', 0x4c, 1)
        put(p, 'i', 0x18, r.choice([0x70000, -0x70000, 0x80000, -0x90000, 0x6ffff]))
        put(p, 'Q', 0xf0, BASE + r.choice([0x1ea160, 0x1e63a0, 0x1b8d50]))
    for k in range(NPOOL):
        put(regions['pools'], 'B', ESIZE * k + 0x80, r.choice([1, 1, 0, 3, 8, 8]))
        put(regions['pools'], 'Q', ESIZE * k + 0x88, r.choice([0, PLAYER_ADDR[r.randrange(4)], 1]))
    for k in range(NNEW):
        put(regions['new'], 'B', ESIZE * k + 0x80, r.choice([8, 7, 0]))
    n = 64
    seq = [r.choice([0, 1, 1, 2, 3, r.randint(-3, 20)]) for _ in range(n)]
    seq += [r.choice([1, 1, 1, 0, 2]) for _ in range(n)]
    seq += [r.choice([0, 0, 1, 2]) for _ in range(n)]
    seq += [r.choice([0, 0, 1, 1, 0x39, r.randint(-2, 0x40)]) for _ in range(n)]
    folders = r.getrandbits(5)
    data = r.choice([0, 0, 0, 1, 6, 7, 8, 3, r.getrandbits(8), r.getrandbits(64)])
    if which == 4:   # running on the water: player 1 is SceneInfo's entity
        put(regions['sinfo'], 'Q', 0, PLAYER_ADDR[0])
        p = regions['p0']
        put(p, 'H', 0x144, r.choice([15, 15, 0, 14, r.getrandbits(16)]))
        for off in (0x1f0, 0x2b0, 0x2b4, 0x2b8):
            put(p, 'i', off, r.choice([0, 0, 0, 1, r.randint(-2, 2)]))
        put(p, 'i', 0x18, r.choice([0x70000, -0x70000, 0x6ffff, -0x6ffff, 0x70c00, -0x70c00, 0xbff, -0xbff, 0xc00,
                                    0, -0x80000000, r.randint(-0x100000, 0x100000)]))
    put(ps, 'H', 0, PLAYER_CLASS)
    if 5 <= which <= 9:
        bubbles(r, which, regions, level)
    if 10 <= which <= 12 or which == 16:
        draw(r, regions)
    if which == 14:
        bubbler(r, regions, level, seq, n)
    if which == 16:
        s = regions['self']
        put(s, 'i', 0xa4, r.choice([0x400000, 0x800000, 0x100000, 0x10000, -0x400000, 0, r.randint(-0x2000000, 0x2000000)]))
    if which == 13:
        static_update(r, regions)
    if which == 18 or (which == 0 and r.random() < 0.3):
        height_trigger(r, regions, which)
    return which, regions, seq, folders, data


def height_trigger(r, regions, which):
    """A height trigger with player 1 (or the DebugMode object, players 2 and 1) about its box's edges."""
    s = regions['self']
    if which == 0:
        put(s, 'B', 0x80, 3)
        put(s, 'i', 0xa4, r.choice([0x400000, 0x200000, 1, 0, r.randint(-0x1000000, 0x1000000)]))
        put(s, 'i', 0xa8, r.choice([0x400000, 0x200000, 1, 0, r.randint(-0x1000000, 0x1000000)]))
        hx, hy = struct.unpack_from('<i', s, 0xa4)[0] >> 1, struct.unpack_from('<i', s, 0xa8)[0] >> 1
    else:
        hx = r.choice([0x200000, 0x100000, 1, 0, -1, r.randint(-0x1000000, 0x1000000)])
        hy = r.choice([0x200000, 0x100000, 1, 0, -1, r.randint(-0x1000000, 0x1000000)])
        put(s, 'i', 0x20, hx)
        put(s, 'i', 0x24, hy)
    sx, sy = r.choice([0, 0x10000000, -0x7fff0000, s32(r.getrandbits(32))]), r.choice([0, 0x4000000, s32(r.getrandbits(32))])
    put(s, 'i', 8, sx)
    put(s, 'i', 0xc, sy)
    put(s, 'Q', 0xf8, r.choice([0, 0, 0, 0, 1, TGT]))
    put(s, 'i', 0xb4, r.choice([-1, -1, -2, 0, 1, 2, 0x10000, -0x80000000, s32(r.getrandbits(32))]))
    put(s, 'i', 0xc8, r.choice([0, 0, 1, s32(r.getrandbits(32))]))
    put(regions['dbg'], 'H', 0, r.choice([DEBUG_CLASS, DEBUG_CLASS, 0, PLAYER_CLASS, WATER_CLASS, r.getrandbits(16)]))
    if r.random() < 0.1:
        put(regions['ps'], 'H', 0, r.choice([0, WATER_CLASS, DEBUG_CLASS]))
    for name in ('p0', 'p1', 'p2', 'p3', 'dbge'):
        p = regions[name]
        for off, base, h in ((8, sx, hx), (0xc, sy, hy)):
            put(p, 'i', off, s32(base + r.choice([0, h - 1, -(h - 1), h, -h, h + 1, -h - 1, 1, -1,
                                                   r.randint(-0x400000, 0x400000), r.getrandbits(32)])))


def bubbles(r, which, regions, level):
    """A breath bubble, a bubbler's bubble or a countdown number, with players about it."""
    s = regions['self']
    x, y = r.randint(0x1000000, 0x8000000), level + r.choice([-0x10000, -1, 0, 1, 0x10000, r.randint(-0x400000, 0x400000)])
    put(s, 'i', 8, x)
    put(s, 'i', 0xc, s32(y))
    put(s, 'Q', 0x88, r.choice(([0] if which == 5 else []) + PLAYER_ADDR))
    put(s, 'H', 0x114, r.choice([3, 4, 5, 6, 7, 7, 8, 5, r.getrandbits(16)]))
    count = r.choice([0, 1, 6, 14, 16])
    put(s, 'H', 0x11e, count)
    put(s, 'i', 0x110, r.choice([0, 2, 3, 3, 4, 4, 11, 12, 12, 13, count - 1, count - 1, r.randint(-1, 20)]))
    put(s, 'i', 0xb4, r.choice([-1, 0, 0, 0x100, -0x80, s32(r.getrandbits(32))]))
    put(s, 'i', 0x48, r.choice([1, 1, 0, 2]))
    put(s, 'i', 0xd4, r.choice([0, 0, 0, 1]))
    put(s, 'i', 0xd8, r.choice([16, 0, 1, 5, -1, 17]))
    put(s, 'i', 0xdc, r.choice([0, 0, 1, -1]))
    put(s, 'H', 0xe0, r.choice([0, 0, 1, 2, 0xf, r.getrandbits(16)]))
    put(s, 'B', 0x96, r.choice([0, 1, 2]))
    put(s, 'B', 0xa0, r.choice([0, 1, 2]))
    for off in (0xe4, 0xe8, 0xec, 0xf0):
        put(s, 'i', off, r.choice([0, 0, 0, 0x10000, s32(r.getrandbits(32))]))
    put(s, 'i', 0x28, r.choice([0, 4, 0x1fe, 0x27b, 0x27f, 0x280, 0x300, s32(r.getrandbits(32))]))
    put(s, 'i', 0x10, r.choice([8, 9, 0x18, 0x19, 0x100, 0, -1]))
    put(s, 'i', 0x9c, r.choice([0, 1, 5, r.getrandbits(16)]))
    if which == 9:
        put(s, 'Q', 0x60, BASE + r.choice([STATE_COUNTDOWN, STATE_COUNTDOWN_END, 0x1b93e0]))
    put(regions['scene4c3'], 'i', 0x510, r.choice([3, 3, 0, r.randint(-1, 5)]))
    for k in range(4):
        p = regions[f'p{k}']
        put(p, 'Q', 0xf0, BASE + r.choice(BREATH_STATES))
        put(p, 'H', 0x144, r.choice([0x1e, 0x2f, 0x32, 0x30, 0x52, 0x50, 0x4e, 0x4d, 0x4c, 0x4b, 0x4a, 0x47, 0x46, 5,
                                     r.getrandbits(16)]))
        put(p, 'i', 0x1a8, r.choice([1, 2, 2, 4, 4, 8]))
        put(p, 'Q', 0x130, r.choice([0, TGT]))
        put(p, 'i', 0x1dc, r.choice([0, 1, 1, 2]))
        put(p, 'B', 0xe8, r.choice([0, 0, 2, 3]))
        put(p, 'i', 0x8, s32(x + r.choice([-0x100001, -0x100000, 0, 0x100000, 0x100001, r.randint(-0x200000, 0x200000)])))
        put(p, 'i', 0xc, s32(y + r.choice([-0x100001, -0x100000, 0, 1, 0x100000, 0x100001, r.randint(-0x200000, 0x200000)])))
    if r.random() < 0.7:   # a player at the bubble, under water, that can breathe it
        p = regions[f'p{r.randrange(4)}']
        put(p, 'i', 0x1dc, 1)
        put(p, 'B', 0xe8, r.choice([0, 0, 0, 2]))
        put(p, 'i', 0x8, s32(x + r.choice([-0x100000, 0, 0x10000, 0x100000, 0x100001])))
        anim = r.choice([0x1e, 0x1e, 0x2f, 0x30, 0x32, 0x52, 0x50, 0x4e, 0x4d, 0x4c, 0x4b, 0x4a, 0x47, 0x46, 5, 5])
        put(p, 'H', 0x144, anim)
        put(p, 'i', 0x1a8, r.choice([1, 2, 4]))
        if r.random() < 0.7:   # the bubble ready to breathe
            put(s, 'i', 0xd4, 0)
            put(s, 'i', 0x110, r.choice([4, 5, 13]))
            put(s, 'H', 0x114, r.choice([5, 7, 3]))
        put(p, 'i', 0xc, s32(y + r.choice([1, 0x80000, 0x100000, 0x100001, 0, -0x100000, -0x100001])))
        if r.random() < 0.3:
            put(p, 'Q', 0xf0, BASE + 0x15fa20)
            put(p, 'H', 0x144, 0x2f)
    for k in range(NPOOL):
        if r.random() < 0.4:
            put(regions['pools'], 'Q', ESIZE * k + 0x60, BASE + STATE_HELD)
            put(regions['pools'], 'B', ESIZE * k + 0x6f, 0)
        put(regions['pools'], 'H', ESIZE * k + 0xe0, r.choice([0, 1, 2, 4, 8, r.getrandbits(16)]))
    if r.random() < 0.15:   # a big bubble with its players, popping out of the water
        put(s, 'H', 0x114, 7)
        put(s, 'i', 0xc, s32(level - 0x10000))
        for off in (0x1c, 0xe4, 0xe8, 0xec, 0xf0, 0xdc):
            put(s, 'i', off, 0)
        put(s, 'H', 0xe0, 0xf)
        put(s, 'i', 0xb4, 0)
        for k in range(4):
            if r.random() < 0.6:
                put(regions[f'p{k}'], 'Q', 0xf0, BASE + 0x15fa20)
                put(regions[f'p{k}'], 'H', 0x144, r.choice([0x2f, 0x2f, 0x2e]))


def draw(r, regions):
    """Draw_Water and the palette hooks: the screen, the waves' frame, the wakes."""
    s, ws = regions['self'], regions['ws']
    put(regions['sinfo'], 'i', 0x20, r.choice([0, 0, 1]))
    for nm in ('scr0', 'scr1'):
        b = regions[nm]
        put(b, 'i', 0, r.choice([0, 1, 15, 16, -1, -16, -17, r.randint(-0x8000, 0x8000), s32(r.getrandbits(32))]))
        put(b, 'i', 4, r.choice([0, 1, -1, r.randint(-0x400, 0x2000), s32(r.getrandbits(32))]))
        put(b, 'i', 8, r.choice([424, 424, 320, 0, 1, -5, r.randint(-100, 1000)]))
        put(b, 'i', 0xc, r.choice([240, 240, 224, 0, -1, r.randint(-10, 400), s32(r.getrandbits(32))]))
    put(s, 'Q', 0x108, FRAMES)
    put(s, 'i', 0x110, r.randrange(NFRAMES))
    for k in range(NFRAMES):
        put(regions['frames'], 'h', 0x52 * k + 4, r.choice([32, 32, 16, 48, 1, 2, 3, -16, -32, r.randint(1, 0x7fff)]))
    put(s, 'i', 0x100, r.choice([0, 1, 1, -1, s32(r.getrandbits(32))]))
    level = struct.unpack_from('<i', ws, 4)[0]
    y = struct.unpack_from('<i', regions['scr' + str(struct.unpack_from('<i', regions['sinfo'], 0x20)[0])], 4)[0]
    put(ws, 'i', 4, r.choice([level, s32((y + r.randint(-20, 300)) << 16) + r.randint(0, 0xffff), s32(r.getrandbits(32))]))
    for k in range(4):
        put(ws, 'i', 0x4d8 + 4 * k, r.choice([0, 0, 1, -1, 0x1000000, s32(r.getrandbits(32))]))


def static_update(r, regions):
    """StaticUpdate: the base level at or off its target, the level sounds' volume, the wakes."""
    ws = regions['ws']
    base = s32(r.getrandbits(32)) if r.random() < 0.2 else r.randint(0x1000000, 0x8000000)
    put(ws, 'i', 8, base)
    put(ws, 'i', 0xc, r.choice([base, base, base + 1, base - 1, base + 0x10000, base - 0x10000, 0x7fffffff, -0x80000000,
                                s32(r.getrandbits(32))]))
    put(ws, 'i', 0x10, r.choice([0x10000, 0x8000, 1, 0, 2, -1, s32(r.getrandbits(32))]))
    put(ws, 'i', 0xc4, r.choice([0, 0, 1, 1, 2]))
    put(ws, 'i', 0xc8, r.choice([0, 1, 1, 2]))
    put(ws, 'i', 0xcc, r.choice([0, 0, 1, 2, 29, 30, 31, 40, -1, 0x7fffffff, s32(r.getrandbits(32))]))
    put(ws, 'i', 0x514, r.choice([0, 0, 1, 1, 2]))
    for k in range(4):
        put(ws, 'i', 0x4d8 + 4 * k, r.choice([0, 0, 0, 0, 1, -1, 0x1000000, s32(r.getrandbits(32))]))
    put(regions['sinfo'], 'B', 0x42, r.choice([1, 1, 3, 2, 0]))


def bubbler(r, regions, level, seq, n):
    """A bubbler below or above the level, in or out of a pool, in or between its rounds."""
    s = regions['self']
    put(s, 'i', 0xc, s32(level + r.choice([-1, 0, 1, 0x100000, -0x100000])))
    put(s, 'i', 0x9c, r.choice([0, 0, 1, 2, -1, 5, s32(r.getrandbits(32))]))
    if r.random() < 0.6:   # seen, on the screen and due: a bubble now, the round's Rand any 16 bits
        put(s, 'i', 0xc, s32(level + 0x100000))
        put(s, 'i', 0x9c, 0)
        seq[3 * n] = 1
        seq[0] = r.randint(0, 0xffff)
    put(s, 'B', 0x80, r.choice([2, 4]))
    flags = r.choice([0, 0, 0, 1, 3, 5, 7, 2, r.getrandbits(8)])
    put(s, 'B', 0x96, flags)
    put(s, 'b', 0x94, r.choice([-5, 0, 0, 1, 5, r.randint(-5, 5)]))
    put(s, 'B', 0x97, r.choice([0, 4, 8, 12]))
    put(s, 'b', 0x95, r.choice([0, 0, 1, -1, 127, -128, r.randint(-128, 127)]))
    put(s, 'B', 0x98, r.getrandbits(8))
    for k in range(NPOOL):
        put(regions['pools'], 'B', ESIZE * k + 0x80, r.choice([1, 1, 0, 2]))


def compare(dll, emu, inputs):
    which, regions, seq, folders, data = inputs
    n = len(seq) // 4
    want, want_log = emu.run(which, regions, [seq[:n], seq[n:2 * n], seq[2 * n:3 * n], seq[3 * n:]], folders, data)
    bufs = [(ctypes.c_ubyte * len(regions[nm])).from_buffer_copy(regions[nm]) for nm in NAMES]
    ptrs = (ctypes.POINTER(ctypes.c_ubyte) * len(NAMES))(*[ctypes.cast(b, ctypes.POINTER(ctypes.c_ubyte)) for b in bufs])
    sq = (ctypes.c_int * len(seq))(*[s32(v) for v in seq])
    log = Log()
    dll.run(which, ptrs, sq, n, folders, data, ctypes.byref(log))
    got_log = [tuple(log.e[k][j] for j in range(6)) for k in range(min(log.n, LOGN))]
    diffs = []
    for k, nm in enumerate(NAMES):
        a, b = want[nm], bytes(bufs[k])
        if a != b:
            diffs.append(f'{nm} bytes {[hex(i) for i in range(len(a)) if a[i] != b[i]][:12]}')
    if [tuple(x) for x in want_log[:LOGN]] != got_log or len(want_log) != log.n:
        first = next((k for k in range(min(len(want_log), len(got_log))) if tuple(want_log[k]) != got_log[k]),
                     min(len(want_log), len(got_log)))
        diffs.append(f'calls differ at {first}: original {want_log[first:first + 4]} core {got_log[first:first + 4]} '
                     f'({len(want_log)} vs {log.n})')
    return diffs


def main(exe, iterations=20000, src_dir=ROOT, quiet=False, seed=1):
    r = random.Random(seed)
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp, src_dir)
        emu = WaterEmu(exe)
        bad = 0
        for it in range(iterations):
            inputs = scenario(r)
            diffs = compare(dll, emu, inputs)
            if diffs:
                bad += 1
                if not quiet and bad <= 8:
                    print(f'#{it} (which {inputs[0]}):', '; '.join(diffs))
        if not quiet:
            print(f'{iterations - bad}/{iterations} identical')
        return bad


if __name__ == '__main__':
    sys.exit(1 if main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000) else 0)
