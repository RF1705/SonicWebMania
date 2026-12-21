#!/usr/bin/env python3
"""Differential test of player_death.hpp against the original death states, the death handling and the Zone fade.

Runs Player State_Death 0x1e7ac0, State_Drown 0x1e7f80, State_DeathHold 0x1e7bf0, the death handling 0x1dc4f0, Zone_StartFadeOut
0x1fcde0, Zone State_Fade 0x1ff640 and Draw_Fade 0x1fcd50 (with the state-slot setter 0x1400ad920 and the bit
index 0x1cf6c0) of your local SonicOrigins.exe in the Unicorn emulator. The engine API they use (GetEntity,
GetEntitySlot, ResetEntity, ResetEntitySlot, CreateEntity, the active entity loop, SetSpriteAnimation, the stats
callback +0x608, +0xb0, SetScene, LoadScene, FillScreen) and the routines they call (the mission failure
0x1fd360, SaveGame 0x1f0f40, the save file 0x1f1f50, Music_FadeOut 0x1d4e30, the act restart 0x1fded0, the
competition hooks 0x1de2c0 and 0x313310, the BoundsMarkers 0x1bfb40, the Water reset 0x1ba310) are stubbed and
logged. Random players (leader or sidekick, lives, modes, options, cameras), the scene's values, the statics,
a save RAM or none, Water entities, the leader's state and the Zone entity are compared byte by byte with the
core, with every logged call.

    python3 diff_player_death.py /path/to/SonicOrigins.exe [iterations]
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
                               UC_X86_REG_RIP, UC_X86_REG_RSP, UC_X86_REG_XMM0)

ROOT = Path(__file__).resolve().parent
BASE = 0x140000000
ENTRIES = [0x1dc4f0, 0x1fcde0, 0x1ff640, 0x1fcd50, 0x1e7ac0, 0x1e7bf0, 0x1e7f80]
SCENE = 0x340000000
API, STUBS, DONE, STACK = 0x310000000, 0x320000000, 0x360000000, 0x7ff00000
PLAYER_CLASS, WATER_CLASS = 7, 23
STATES = [0x1e7ac0, 0x1e7bf0, 0x1e7f80, 0x1ea160, 0x1e63a0, 0x1ea790, 0x1e2a80]
CALLEES = {0x1fd360: 'mission', 0x1f0f40: 'save_ram', 0x1f1f50: 'save_file', 0x1d4e30: 'music', 0x1fded0: 'restart',
           0x1de2c0: 'competition', 0x313310: 'vs_lost', 0x1bfb40: 'bounds', 0x1ba310: 'water_reset'}
API_STUBS = {0x18: 'active', 0x38: 'entity', 0x40: 'slot', 0x60: 'reset', 0x68: 'reset_slot', 0x70: 'create',
             0x388: 'anim', 0x608: 'stats', 0xb0: 'b0', 0xa8: 'set_scene', 0xd0: 'load_scene', 0x320: 'fill'}

# name: (emulator address, size)
REGIONS = {
    'player': (0x301000000, 0x400), 'leader': (0x301001000, 0x400), 'cam': (0x301002000, 0x100),
    'ent1': (0x301003000, 0x100), 'go': (0x301004000, 0x100), 'dust': (0x301005000, 0x100),
    'save': (0x301006000, 0x200), 'zent': (0x301007000, 0x100), 'water': (0x301008000, 0x400),
    'scene0': (SCENE, 0x100), 'scenea2': (SCENE + 0xa2000, 0x1000), 'scenec2': (SCENE + 0xc2000, 0x2000),
    'scene4c3': (SCENE + 0x4c3000, 0x1000), 'ps': (0x350000000, 0x2000), 'gos': (0x350002000, 0x100),
    'zones': (0x350003000, 0x300), 'dusts': (0x350004000, 0x100), 'wats': (0x350005000, 0x100),
    'sinfo': (0x350006000, 0x100), 'screen': (0x350010000 + 0x96000, 0x100), 'hold': (0x143db5908, 4),
}
NAMES = list(REGIONS)
IDX = {n: k for k, n in enumerate(NAMES)}
BMS = 0x350007000
CAM, DUST = REGIONS['cam'][0], REGIONS['dust'][0]
ENTITY_OF = {0: 'leader', 1: 'ent1', 12: 'zent', 16: 'go'}


def slot_fields(name, off):
    return [(f'{name}.callback', 'S', off), (f'{name}.timer', 'i', off + 8), (f'{name}.priority', 'B', off + 0xf)]


PLAYERF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('vx', 'i', 0x18), ('vy', 'i', 0x1c), ('draw_fx', 'i', 0x28),
           ('ground_vel', 'i', 0x34), ('class_id', 'H', 0x3e), ('field_48', 'Q', 0x48), ('active', 'B', 0x54),
           ('draw_group', 'B', 0x57), ('visible', 'B', 0x5d), ('rings', 'i', 0xd0), ('lives', 'i', 0xd4),
           ('score', 'i', 0xd8), ('ring_extra_life', 'i', 0xdc), ('score_extra_life', 'i', 0xe0)]
PLAYERF += slot_fields('state', 0xf0) + slot_fields('next_air_state', 0x100) + slot_fields('next_ground_state', 0x110)
PLAYERF += [('ani_frames', 'H', 0x190), ('player_id', 'H', 0x196), ('character', 'i', 0x1a8),
            ('field_1c0', 'i', 0x1c0), ('blink_timer', 'i', 0x1cc), ('camera_lock', 'i', 0x1d0),
            ('super_state', 'i', 0x1f4), ('sidekick', 'i', 0x20c), ('gravity', 'i', 0x240)]
PLAYERF += slot_fields('state_input', 0x290)
PLAYERF += [('death_type', 'B', 0x2fc), ('field_308', 'i', 0x308), ('dust', 'Q', 0x328), ('field_390', 'Q', 0x390),
            ('field_398', 'Q', 0x398), ('field_3a0', 'i', 0x3a0)]
CAMF = [('y', 'i', 0xc), ('screen', 'i', 0x78), ('offset_y', 'i', 0x88)]
SAVEF = [('lives', 'i', 0xc4), ('score', 'i', 0xc8), ('score_extra_life', 'i', 0xcc), ('continues', 'i', 0xd4),
         ('character_bit', 'B', 0x168), ('character_queue', 'i', 0x16c), ('characters', 'i', 0x170)]
DUSTF = [('y', 'i', 0xc), ('field_44', 'i', 0x44), ('active', 'B', 0x54), ('visible', 'B', 0x5d)]
ZFADEF = slot_fields('state', 0x60) + slot_fields('draw', 0x70) + [
    ('timer', 'i', 0x80), ('fade', 'i', 0x84), ('speed', 'i', 0x88), ('colour', 'i', 0x8c),
    ('draw_group', 'B', 0x57), ('visible', 'B', 0x5d)]
# context fields: (name, region, format, offset)
CTXF = [('game_mode', 'scene0', 'i', 0), ('characters', 'scene0', 'i', 4), ('options', 'scenec2', 'B', 0xcb4),
        ('ring_bonus', 'scenec2', 'i', 0x12d4), ('ring_bonus_next', 'scenec2', 'i', 0x12d8)]
CTXF += [(f'lives_of[{k}]', 'scenec2', 'i', 0x1334 + 4 * k) for k in range(4)]
CTXF += [('continues', 'scenec2', 'i', 0x13bc)] + [(f'cool_bonus[{k}]', 'scenec2', 'i', 0x13c4 + 4 * k) for k in range(4)]
CTXF += [('save_slot', 'scenea2', 'i', 0x8a4), ('character_queue', 'scene4c3', 'i', 0x3e4),
         ('character_flags', 'scene4c3', 'i', 0x3e8), ('floor_mode', 'scene4c3', 'B', 0x4ac),
         ('field_4c34dc', 'scene4c3', 'i', 0x4dc), ('field_4c3510', 'scene4c3', 'i', 0x510),
         ('field_4c3554', 'scene4c3', 'i', 0x554), ('field_4c355c', 'scene4c3', 'i', 0x55c),
         ('player_class', 'ps', 'H', 0), ('field_1218', 'ps', 'i', 0x1218), ('saved_lives', 'ps', 'i', 0x1230),
         ('saved_score', 'ps', 'i', 0x1234), ('saved_score_extra_life', 'ps', 'i', 0x1238),
         ('game_over_class', 'gos', 'H', 0), ('game_over_mask', 'gos', 'I', 4), ('zone_228', 'zones', 'i', 0x228),
         ('zone_draw_group', 'zones', 'B', 0x261), ('dust_class', 'dusts', 'H', 0), ('list_pos', 'sinfo', 'H', 0x24),
         ('scene_info_3c', 'sinfo', 'i', 0x3c), ('screen_y', 'screen', 'i', 4), ('screen_h', 'screen', 'i', 0xc),
         ('water_level_init', 'wats', 'i', 0xc), ('global_hold', 'hold', 'i', 0)]
FADESF = [('field_18', 'scene0', 'i', 0x18), ('field_4c3410', 'scene4c3', 'i', 0x410),
          ('field_4c34f8', 'scene4c3', 'i', 0x4f8), ('field_4c34fd', 'scene4c3', 'B', 0x4fd),
          ('field_4c34fe', 'scene4c3', 'B', 0x4fe), ('field_4c34ff', 'scene4c3', 'B', 0x4ff),
          ('field_4c3500', 'scene4c3', 'i', 0x500), ('field_4c3504', 'scene4c3', 'B', 0x504),
          ('field_4c3505', 'scene4c3', 'B', 0x505), ('field_4c3508', 'scene4c3', 'i', 0x508)]
CTYPES = {'i': 'std::int32_t', 'I': 'std::uint32_t', 'B': 'std::uint8_t', 'H': 'std::uint16_t', 'Q': 'std::uint64_t'}


def _io(var, fields, buf=None):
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


def _wrapper():
    io = {}
    for key, var, fields, buf in (('p', 'p', PLAYERF, 'R[%d]' % IDX['player']), ('cam', 'cam', CAMF, 'R[%d]' % IDX['cam']),
                                  ('sv', 'sv', SAVEF, 'R[%d]' % IDX['save']), ('du', 'du', DUSTF, 'R[%d]' % IDX['dust']),
                                  ('zf', 'zf', ZFADEF, 'R[%d]' % IDX['zent']), ('c', 'c', CTXF, None),
                                  ('fs', 'fs', FADESF, None)):
        io[key + 'l'], io[key + 's'] = _io(var, fields, buf)
    io.update(cam=CAM, dust=DUST, player=IDX['player'], leader=IDX['leader'], ent1=IDX['ent1'], go=IDX['go'],
              water=IDX['water'], wats=IDX['wats'], wc=WATER_CLASS, base=BASE)
    return r'''
#include <cstring>
#include "player_death.hpp"
using namespace s3k_player_death;
struct Log { int n; long long e[48][5]; };
static Log* lg;
static void add(long long a, long long b = 0, long long c = 0, long long d = 0, long long e = 0) {
    if (lg->n < 48) { long long* x = lg->e[lg->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; x[4]=e; }
    ++lg->n;
}
static unsigned char** R;
struct Flags { int has_stats, has_save, slot, nwater; };
struct Eng {
    Flags f; DeathDust* dust; DeathSave* save;
    bool has_stats() { return f.has_stats != 0; }
    void stats(int a, int b, int c, int d) { add(1, a, b, c, d); }
    void mission_failed() { add(2); }
    DeathDust& create_dust(std::uint16_t cls, int data, std::int32_t x, std::int32_t y) { add(3, cls, data, x, y); return *dust; }
    std::uint64_t dust_ref(DeathDust&) { return 0x%(dust)xull; }
    std::uint64_t leader_state() { std::uint64_t a; std::memcpy(&a, R[%(leader)d] + 0xf0, 8); return a ? a - 0x%(base)xull : 0; }
    void leader_position(std::int32_t& x, std::int32_t& y) { std::memcpy(&x, R[%(leader)d] + 8, 4); std::memcpy(&y, R[%(leader)d] + 0xc, 4); }
    void remove_entity_class(int slot) { std::uint16_t z = 0; (void)slot; std::memcpy(R[%(ent1)d] + 0x3e, &z, 2); }
    void camera_follow_self(DeathCamera&) { std::uint64_t a = 0x%(cam)xull; std::memcpy(R[%(cam_i)d] + 0x70, &a, 8); }
    void reset_entity(std::uint16_t slot, std::uint16_t cls, int data) { add(4, slot, cls, data); }
    void reset_entity_slot(std::uint16_t slot, std::uint16_t cls, int data) { add(5, slot, cls, data); }
    std::uint16_t entity_slot(DeathPlayer&) { add(6); return (std::uint16_t)f.slot; }
    void set_game_over_player(std::uint32_t v) { std::memcpy(R[%(go)d] + 0x74, &v, 4); }
    DeathSave* save_ram() { add(7); return f.has_save ? save : nullptr; }
    void save_file() { add(8); }
    void music_fade_out(float s) { std::uint32_t b; std::memcpy(&b, &s, 4); add(9, b); }
    void restart_fade() { add(10); }
    void api_b0(int v) { add(11, v); }
    void competition_reset(DeathPlayer&) { add(12); }
    void vs_lost(std::uint16_t id) { add(13, id); }
    void bounds_apply_all(DeathPlayer&) { add(14); }
    template <class F> void for_each_water(F fn) {
        add(15, %(wc)d);
        for (int k = 0; k < f.nwater; ++k) fn(R[%(water)d][0x100 * k + 0x80], k);
    }
    void water_reset(int k) { add(16, k); }
    void set_animation(DeathPlayer&, std::uint16_t af, std::uint16_t a, bool force, std::int32_t frame) { add(17, af, a, force, frame); }
    void set_scene(const char*, const char*) { add(18); }
    void load_scene() { add(19); }
    void fill_screen(std::int32_t c, std::int32_t a, std::int32_t b, std::int32_t d) { add(20, c, a, b, d); }
};
extern "C" void run(int which, unsigned char** regions, int* fl, int vs_hook, int bounds, int water, int speed, int colour, Log* log) {
    lg = log; R = regions;
    DeathPlayer p; DeathCamera cam; DeathSave sv; DeathDust du; ZoneFade zf; DeathContext c; FadeScene fs;
    %(pl)s
    %(caml)s
    %(svl)s
    %(dul)s
    %(zfl)s
    %(cl)s
    %(fsl)s
    std::uint64_t camptr; std::memcpy(&camptr, R[%(player)d] + 0x130, 8);
    p.camera = camptr ? &cam : nullptr;
    std::int32_t wl = 0;
    if (water) { std::memcpy(&wl, R[%(wats)d] + 4, 4); c.water_level = &wl; }
    c.vs_hook = vs_hook != 0; c.bounds_markers = bounds != 0;
    Eng e; e.f.has_stats = fl[0]; e.f.has_save = fl[1]; e.f.slot = fl[2]; e.f.nwater = fl[3]; e.dust = &du; e.save = &sv;
    switch (which) {
    case 0: handle_death(p, c, e); break;
    case 1: start_fade_out(zf, fs, speed, colour); break;
    case 2: state_fade(zf, fs, e); break;
    case 3: draw_fade(zf, e); break;
    case 4: state_death(p, c, e); break;
    case 5: state_death_hold(c); break;
    default: state_drown(p, c, e); break;
    }
    %(ps)s
    %(cams)s
    %(svs)s
    %(dus)s
    %(zfs)s
    %(cs)s
    %(fss)s
    if (water) std::memcpy(R[%(wats)d] + 4, &wl, 4);
}
''' % dict(io, cam_i=IDX['cam'])


class Log(ctypes.Structure):
    _fields_ = [('n', ctypes.c_int), ('e', (ctypes.c_longlong * 5) * 48)]


def build_lib(tmp, src_dir=ROOT):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(_wrapper())
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', f'-I{src_dir}',
                    str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    dll.run.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.POINTER(ctypes.c_ubyte)), ctypes.POINTER(ctypes.c_int)]
    dll.run.argtypes += [ctypes.c_int] * 5 + [ctypes.POINTER(Log)]
    dll.run.restype = None
    return dll


def s32(x):
    x &= 0xffffffff
    return x - (1 << 32) if x >> 31 else x


class DeathEmu:
    def __init__(self, exe):
        data = Path(exe).read_bytes()
        mu = self.mu = Uc(UC_ARCH_X86, UC_MODE_64)
        pe = struct.unpack_from('<I', data, 0x3c)[0]
        count, opt = struct.unpack_from('<H', data, pe + 6)[0], struct.unpack_from('<H', data, pe + 20)[0]
        sections = [struct.unpack_from('<IIII', data, pe + 24 + opt + 40 * k + 8) for k in range(count)]
        for vsize, sva, rsize, raw in sections:   # code and the read-only data (strings, the fade speed)
            va = BASE + sva
            if va >= 0x142000000:
                continue
            size = (vsize + 0xfff) & ~0xfff
            mu.mem_map(va, size, UC_PROT_ALL)
            mu.mem_write(va, data[raw:raw + min(rsize, vsize)])
        for va in (0x142e70000, 0x142e8c000, 0x143db5000, 0x143fba000, 0x144000000):
            mu.mem_map(va, 0x1000, UC_PROT_ALL)
        mu.mem_map(SCENE, 0x4c4000, UC_PROT_ALL)
        for va, size in ((0x301000000, 0x10000), (0x350000000, 0x10000), (0x350010000, 0x97000), (API, 0x1000),
                         (STUBS, 0x1000), (DONE, 0x1000), (STACK - 0x10000, 0x20000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        for va, ptr in ((0x142e70150, API), (0x142e70188, REGIONS['sinfo'][0]), (0x142e70190, 0x350010000),
                        (0x144000210, SCENE), (0x143db5958, REGIONS['ps'][0]), (0x143db5628, REGIONS['gos'][0]),
                        (0x143db5520, REGIONS['dusts'][0]), (0x143db5ce0, REGIONS['zones'][0])):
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

    def on_callee(self, mu, address, size, user):
        kind = CALLEES[address - BASE]
        rcx, rdx, r8, r9 = self.regs()
        ret = 0
        if kind == 'mission':
            self.log.append((2, 0, 0, 0, 0))
        elif kind == 'save_ram':
            self.log.append((7, 0, 0, 0, 0))
            ret = REGIONS['save'][0] if self.flags[1] else 0
        elif kind == 'save_file':
            assert rcx & 0xffffffff == 0
            self.log.append((8, 0, 0, 0, 0))
        elif kind == 'music':
            self.log.append((9, mu.reg_read(UC_X86_REG_XMM0) & 0xffffffff, 0, 0, 0))
        elif kind == 'restart':
            self.log.append((10, 0, 0, 0, 0))
        elif kind == 'competition':
            assert rcx == REGIONS['player'][0]
            self.log.append((12, 0, 0, 0, 0))
        elif kind == 'vs_lost':
            self.log.append((13, rcx & 0xffff, 0, 0, 0))
        elif kind == 'bounds':
            assert rcx == REGIONS['player'][0] and rdx & 0xffffffff == 1
            self.log.append((14, 0, 0, 0, 0))
        elif kind == 'water_reset':
            self.log.append((16, (rcx - REGIONS['water'][0]) // 0x100, 0, 0, 0))
        mu.reg_write(UC_X86_REG_RAX, ret)

    def on_api(self, mu, address, size, user):
        kind = API_STUBS[address - STUBS]
        rcx, rdx, r8, r9 = self.regs()
        ret = 0
        if kind == 'active':
            cls = rcx & 0xffff
            assert cls == WATER_CLASS
            items = [REGIONS['water'][0] + 0x100 * k for k in range(self.flags[3])]
            cur = struct.unpack('<Q', bytes(mu.mem_read(rdx, 8)))[0]
            if cur == 0:
                self.log.append((15, cls, 0, 0, 0))
                nxt = 0
            else:
                nxt = items.index(cur) + 1
            if nxt < len(items):
                mu.mem_write(rdx, struct.pack('<Q', items[nxt]))
                ret = 1
        elif kind == 'entity':
            ret = REGIONS[ENTITY_OF[rcx & 0xffff]][0]
        elif kind == 'slot':
            assert rcx == REGIONS['player'][0]
            self.log.append((6, 0, 0, 0, 0))
            ret = self.flags[2]
        elif kind == 'reset':
            slot = {REGIONS[v][0]: k for k, v in ENTITY_OF.items()}[rcx]
            self.log.append((4, slot, rdx & 0xffff, r8, 0))
        elif kind == 'reset_slot':
            self.log.append((5, rcx & 0xffff, rdx & 0xffff, r8, 0))
        elif kind == 'create':
            self.log.append((3, rcx & 0xffff, rdx, s32(r8), s32(r9)))
            ret = DUST
        elif kind == 'anim':
            assert r8 == REGIONS['player'][0] + 0x138
            rsp = mu.reg_read(UC_X86_REG_RSP)
            frame = s32(struct.unpack('<I', bytes(mu.mem_read(rsp + 0x28, 4)))[0])
            self.log.append((17, rcx & 0xffff, rdx & 0xffff, r9 & 0xff, frame))
        elif kind == 'stats':
            self.log.append((1, s32(rcx), s32(rdx), s32(r8), s32(r9)))
        elif kind == 'b0':
            self.log.append((11, rcx & 0xff, 0, 0, 0))
        elif kind == 'set_scene':
            assert bytes(mu.mem_read(rcx, 12)) == b'Boss Attack\0' and mu.mem_read(rdx, 1)[0] == 0
            self.log.append((18, 0, 0, 0, 0))
        elif kind == 'load_scene':
            self.log.append((19, 0, 0, 0, 0))
        elif kind == 'fill':
            self.log.append((20, s32(rcx), s32(rdx), s32(r8), s32(r9)))
        mu.reg_write(UC_X86_REG_RAX, ret & 0xffffffffffffffff)

    def run(self, which, regions, flags, vs_hook, bounds, water, speed, colour):
        mu = self.mu
        self.log, self.flags = [], flags
        for name, buf in regions.items():
            mu.mem_write(REGIONS[name][0], bytes(buf))
        mu.mem_write(API + 0x608, struct.pack('<Q', STUBS + 0x608 if flags[0] else 0))
        mu.mem_write(0x143fba480, struct.pack('<Q', vs_hook))
        mu.mem_write(0x143db5368, struct.pack('<Q', BMS if bounds else 0))
        mu.mem_write(0x143db5258, struct.pack('<Q', REGIONS['wats'][0] if water else 0))
        rsp = STACK - 0x100
        mu.mem_write(rsp, struct.pack('<Q', DONE))
        mu.reg_write(UC_X86_REG_RSP, rsp)
        entry = BASE + ENTRIES[which]
        arg = {0: REGIONS['player'][0], 4: REGIONS['player'][0], 6: REGIONS['player'][0], 2: REGIONS['zent'][0], 3: REGIONS['zent'][0]}
        if which == 1:
            mu.reg_write(UC_X86_REG_RCX, speed & 0xffffffff)
            mu.reg_write(UC_X86_REG_RDX, colour & 0xffffffff)
        elif which in arg:
            mu.reg_write(UC_X86_REG_RCX, arg[which])
        mu.reg_write(UC_X86_REG_RIP, entry)
        mu.emu_start(entry, DONE, count=200000)
        return {name: bytes(mu.mem_read(REGIONS[name][0], REGIONS[name][1])) for name in regions}, self.log


def put(buf, fmt, off, v):
    struct.pack_into('<' + fmt, buf, off, v)


def scenario(r):
    """A random death: the player, the scene's values and the statics, mostly on the values the routines test."""
    regions = {n: bytearray(r.getrandbits(8) for _ in range(size)) for n, (_, size) in REGIONS.items()}
    which = r.choice([0, 0, 0, 0, 0, 0, 4, 4, 4, 4, 6, 6, 6, 6, 1, 2, 2, 3, 5])
    p = regions['player']
    for off in (0x3e,):
        put(p, 'H', off, r.choice([PLAYER_CLASS] * 6 + [r.getrandbits(16)]))
    for off in (0xf0, 0x100, 0x110, 0x290):
        put(p, 'Q', off, BASE + r.choice(STATES))
        put(p, 'B', off + 0xf, r.choice([0, 0, 0, 1, 0xff, r.getrandbits(8)]))
    put(p, 'Q', 0x130, r.choice([CAM, CAM, 0]))
    put(p, 'H', 0x196, r.randrange(4))
    put(p, 'i', 0xd4, r.choice([0, 0, 1, 1, 2, 3, -1, r.randint(-5, 99)]))
    put(p, 'i', 0x1a8, r.choice([0, 1, 2, 4, 8, 3, -1, r.getrandbits(8), s32(r.getrandbits(32))]))
    put(p, 'i', 0x1cc, r.choice([0, 0, r.randint(1, 120)]))
    put(p, 'i', 0x1f4, r.choice([0, 1, 2, 2, 3]))
    put(p, 'i', 0x20c, r.choice([0, 0, 0, 1, r.randint(-2, 3)]))
    put(p, 'i', 0x240, r.choice([0x3800, 0x3800, -0x3800, r.randint(-0x10000, 0x10000)]))
    put(p, 'i', 0x1c, r.choice([0x100000 + r.randint(-0x4000, 0x4000), -0x100000 + r.randint(-0x4000, 0x4000),
                                0x100000 - 0x3800, 0x100000 - 0x37ff, -0x100000 + 0x3800, r.randint(-0x200000, 0x200000)]))
    cam = regions['cam']
    put(cam, 'i', 0xc, r.randint(0, 0x8000000))
    put(cam, 'i', 0x88, r.choice([0, r.randint(-0x100000, 0x100000)]))
    put(cam, 'i', 0x78, r.choice([0, 0, 1, 2, 3, r.randint(-40, 40)]))
    if r.random() < 0.4:   # the leader's fall on its limit
        cy, co = struct.unpack_from('<i', cam, 0xc)[0], struct.unpack_from('<i', cam, 0x88)[0]
        reach = 0x1000000 if which == 6 else 0x1800000
        put(p, 'i', 0xc, s32(cy - co + r.choice([reach, -reach]) + r.choice([-1, 0, 1])))
    leader = regions['leader']
    put(leader, 'Q', 0xf0, BASE + r.choice(STATES))
    s0, sa, sc, s4 = regions['scene0'], regions['scenea2'], regions['scenec2'], regions['scene4c3']
    put(s0, 'i', 0, r.choice([0, 0, 1, 1, 2, 3, 3, r.randint(-1, 5)]))
    put(s0, 'i', 4, r.choice([0, 1, 2, 0x102, 0x10203, s32(r.getrandbits(32))]))
    put(sc, 'B', 0xcb4, r.choice([0, 0, 0x40, r.getrandbits(8)]))
    put(sa, 'i', 0x8a4, r.choice([-1, -1, 0, 1, r.randint(-3, 8)]))
    put(s4, 'i', 0x3e4, r.choice([0, 0, 0x100, 0x302, s32(r.getrandbits(32))]))
    put(s4, 'i', 0x3e8, r.choice([0, 1, 2, 3, 4, 6, 0xf, s32(r.getrandbits(32))]))
    put(s4, 'B', 0x4ac, r.choice([0, 0, 0, 2, 2, 1, r.getrandbits(8)]))
    put(s4, 'i', 0x4dc, r.choice([0, 0, 0, 1, r.randint(-2, 3)]))
    put(s4, 'i', 0x510, r.choice([0, 0, 0, 2, 4, r.randint(-1, 5)]))
    put(s4, 'i', 0x55c, r.choice([0, 0, 0, 1, r.randint(-2, 3)]))
    put(s4, 'i', 0x4f8, r.choice([0, 0, 1, r.randint(-2, 3)]))
    put(regions['ps'], 'H', 0, PLAYER_CLASS)
    put(regions['zones'], 'i', 0x228, r.choice([0, 0, 1, 1, r.randint(-1, 3)]))
    put(regions['wats'], 'H', 0, WATER_CLASS)
    nwater = r.choice([0, 1, 2, 4])
    for k in range(4):
        put(regions['water'], 'B', 0x100 * k + 0x80, r.choice([3, 3, 0, 1, r.getrandbits(8)]))
    z = regions['zent']
    for off in (0x60, 0x70):
        put(z, 'Q', off, BASE + r.choice([0x1ff640, 0x1fcd50, 0x1fd520]))
        put(z, 'B', off + 0xf, r.choice([0, 0, 0, 1, 0xff]))
    put(z, 'i', 0x84, r.choice([0x400 - 16, 0x400 - 15, 0x400, 0x3f0, r.randint(-0x100, 0x500), s32(r.getrandbits(32))]))
    put(z, 'i', 0x88, r.choice([16, 16, r.randint(-0x40, 0x40), s32(r.getrandbits(32))]))
    flags = [r.choice([0, 1]), r.choice([0, 1, 1]), r.getrandbits(16), nwater]
    speed, colour = r.choice([16, r.randint(-0x100, 0x100), s32(r.getrandbits(32))]), r.choice([0, s32(r.getrandbits(32))])
    return which, regions, flags, r.choice([0, 0, 1]), r.choice([0, 1]), r.choice([0, 1, 1]), speed, colour


def compare(dll, emu, inputs):
    which, regions, flags, vs_hook, bounds, water, speed, colour = inputs
    want, want_log = emu.run(*inputs)
    bufs = [(ctypes.c_ubyte * len(regions[n])).from_buffer_copy(regions[n]) for n in NAMES]
    ptrs = (ctypes.POINTER(ctypes.c_ubyte) * len(NAMES))(*[ctypes.cast(b, ctypes.POINTER(ctypes.c_ubyte)) for b in bufs])
    fl = (ctypes.c_int * 4)(*[s32(v) for v in flags])
    log = Log()
    dll.run(which, ptrs, fl, vs_hook, bounds, water, speed, colour, ctypes.byref(log))
    got_log = [tuple(log.e[k][j] for j in range(5)) for k in range(min(log.n, 48))]
    diffs = []
    for k, n in enumerate(NAMES):
        a, b = want[n], bytes(bufs[k])
        if a != b:
            diffs.append(f'{n} bytes {[hex(i) for i in range(len(a)) if a[i] != b[i]][:12]}')
    if [tuple(x) for x in want_log[:48]] != got_log or len(want_log) != log.n:
        diffs.append(f'calls: original {want_log} core {got_log}')
    return diffs


def main(exe, iterations=20000, src_dir=ROOT, quiet=False, seed=1):
    r = random.Random(seed)
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp, src_dir)
        emu = DeathEmu(exe)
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
