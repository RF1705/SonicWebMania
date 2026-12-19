#!/usr/bin/env python3
"""Differential test of player_abilities.hpp against the original routines.

Action_DblJumpSonic (RVA 0x1dbdc0), Action_DblJumpTails (0x1dc370), Action_DblJumpKnux
(0x1dbb80) and Action_DblJumpAmy (0x1db9d0) run in the Unicorn emulator with the original slot
setter and Amy's helper 0x1e36b0. Logging stubs replace the super dash 0x1dd9f0 and the
transformation 0x1de520; engine stubs stand in for GetEntity (+0x38), GetEntitySlot (+0x40),
ResetEntity (+0x60), the optional stats hook (+0x608), SetSpriteAnimation (+0x388), PlaySfx
(+0x4d0) and StopSfx (+0x4d8). The controller table (0x142e70198) and the Shield static
(0x143db5a70) point at test memory.

    python3 diff_player_abilities.py /path/to/SonicOrigins.exe [iterations]
"""
import ctypes
import os
import random
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from unicorn import UC_HOOK_CODE, UC_PROT_ALL
from unicorn.unicorn import UcError
from unicorn.x86_const import UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX

from diff_player_ground import BASE, CODE_FILE, CODE_VA, ROOT
from diff_player_jump import LINK, STATIC
from diff_player_roll_spindash import RollEmu, compare, run_emu, slot, slot_values
from diff_player_state_air import Log

ROUTINES = {'sonic': 0x1401dbdc0, 'tails': 0x1401dc370, 'knux': 0x1401dbb80, 'amy': 0x1401db9d0}
STUBS = {0x1401dd9f0: 30, 0x1401de520: 31, 0x1401f0f40: 0}
SHIELD, P1, CTRL, SHIELD_STATIC = 0x3b0000000, 0x3b0001000, 0x3b0002000, 0x3b0003000
AI_FOLLOW = 0x1e3a90
STATES = [0, 0x1e63a0, 0x1ea160, 0x123450]
CTYPE = {'i': 'std::int32_t', 'B': 'std::uint8_t', 'H': 'std::uint16_t', 'Q': 'std::uint64_t'}
LAYOUT = [('vx', 'i', 0x18), ('vy', 'i', 0x1c), ('flags', 'B', 0x56), ('shield', 'B', 0xe8),
          *slot('state', 0xf0), *slot('air_state', 0x100), *slot('landing_state', 0x110), *slot('gravity_state', 0x120),
          ('frame_id', 'i', 0x140), ('animation', 'H', 0x144), ('anim_speed', 'H', 0x148), ('ani_frames', 'H', 0x190),
          ('field_1ac', 'i', 0x1ac), ('field_1b0', 'i', 0x1b0), ('invincibility', 'i', 0x1c4), ('camera_lag', 'i', 0x1d0),
          ('field_1dc', 'i', 0x1dc), ('swap_inputs', 'i', 0x1e4), ('field_1f4', 'i', 0x1f4), ('field_20c', 'i', 0x20c),
          ('ability_speed', 'i', 0x244), ('input_callback', 'Q', 0x290), ('input_up', 'i', 0x2a8),
          ('jump_press', 'i', 0x2b8), ('jump_hold', 'i', 0x2bc), ('ability_timer', 'i', 0x2c4), ('field_36c', 'i', 0x36c),
          ('field_3a4', 'i', 0x3a4), ('hammer_timer', 'i', 0x3b4), ('hammer_flag', 'B', 0x3b8)]
SHIELD_LAYOUT = [('field_2c', 'i', 0x2c), ('class_id', 'H', 0x3e), ('flags', 'B', 0x56), ('field_5c', 'B', 0x5c),
                 ('state.callback', 'Q', 0x68), ('state.timer', 'i', 0x70), ('state.priority', 'B', 0x77),
                 ('anim.frame_id', 'i', 0x90), ('anim.animation', 'H', 0x94), ('anim.anim_speed', 'H', 0x98),
                 ('anim2.frame_id', 'i', 0xb0), ('anim2.animation', 'H', 0xb4), ('anim2.anim_speed', 'H', 0xb8)]
N, NS = len(LAYOUT), len(SHIELD_LAYOUT)
GET = '\n'.join(f'    p.{n} = ({CTYPE[f]})v[{i}];' for i, (n, f, _) in enumerate(LAYOUT))
PUT = '\n'.join(f'    v[{i}] = (long long)p.{n};' for i, (n, _, _) in enumerate(LAYOUT))
SGET = '\n'.join(f'    e.shield.{n} = ({CTYPE[f]})v[{N + 2 + i}];' for i, (n, f, _) in enumerate(SHIELD_LAYOUT))
SPUT = '\n'.join(f'    v[{N + 2 + i}] = (long long)e.shield.{n};' for i, (n, _, _) in enumerate(SHIELD_LAYOUT))
WRAPPER = r'''
#include "player_abilities.hpp"
using namespace s3k_player;
struct Log { int n; long long e[16][5]; };
static void add(Log* l, long long a, long long b, long long c, long long d, long long e) {
    if (l->n < 16) { long long* x = l->e[l->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; x[4]=e; }
    ++l->n;
}
struct Eng {
    Log* log; int p1_character; int slot; ShieldEntity shield;
    template <class P> void set_animation(P& p, std::uint16_t af, std::uint16_t a, bool force, std::int32_t frame) {
        add(log, 1, af, a, force, frame);
        if (p.animation != a || force) {
            p.animation = a; p.frame_id = frame; p.anim_speed = (std::uint16_t)((a * 37 + 5) & 0xff);
        }
    }
    std::int32_t play_sfx(std::uint16_t sfx) { add(log, 3, sfx, 0, 0xff, 0); return 0; }
    void stop_sfx(std::uint16_t sfx) { add(log, 8, sfx, 0, 0, 0); }
    std::uint16_t entity_slot(AbilityPlayer&) { add(log, 23, 0, 0, 0, 0); return (std::uint16_t)slot; }
    std::int32_t character_at(std::uint16_t s) { add(log, 21, s, 0, 0, 0); return p1_character; }
    ShieldEntity& shield_at(std::uint16_t s) { add(log, 21, s, 0, 0, 0); return shield; }
    void reset_entity(ShieldEntity&, std::uint16_t cls, AbilityPlayer&) { add(log, 22, cls, 1, 0, 0); }
    void report_stat(std::int32_t id, std::int32_t a, std::int32_t b, std::int32_t c) { add(log, 24, id, a, b, c); }
    void super_dash(AbilityPlayer&) { add(log, 30, 0, 0, 0, 0); }
    void try_transform(AbilityPlayer&) { add(log, 31, 0, 0, 0, 0); }
};
extern "C" void step(int which, long long* v, const int* sc, Log* log) {
    AbilityPlayer p;
%s
    p.has_linked = v[%d] != 0;
    Eng e{log, sc[17], sc[18], {}};
%s
    p.linked_state.callback = (std::uint64_t)v[%d]; p.linked_state.timer = (int)v[%d]; p.linked_state.priority = (unsigned char)v[%d];
    AbilityScene s;
    s.floor_mode = (unsigned char)sc[0]; s.scene_0 = sc[1]; s.flags_c2cb4 = (unsigned)sc[2]; s.scene_4c34dc = sc[3];
    s.zone_220 = sc[4]; s.stat_hook = sc[5] != 0; s.transform_button = sc[6]; s.shield_slot_base = (unsigned short)sc[7];
    s.sfx_drop_dash = (unsigned short)sc[8]; s.sfx_hammer = (unsigned short)sc[9]; s.shield_class = (unsigned short)sc[10];
    s.shield_frames = (unsigned short)sc[11]; s.sfx_insta = (unsigned short)sc[12]; s.sfx_bubble = (unsigned short)sc[13];
    s.sfx_fire = (unsigned short)sc[14]; s.sfx_lightning = (unsigned short)sc[15];
    if (which == 0) action_dbljump_sonic(p, s, e);
    else if (which == 1) action_dbljump_tails(p, s, e);
    else if (which == 2) action_dbljump_knux(p, s, e);
    else action_dbljump_amy(p, s, e);
%s
%s
    v[%d] = (long long)p.linked_state.callback; v[%d] = p.linked_state.timer; v[%d] = p.linked_state.priority;
}
''' % (GET, N, SGET, N + 2 + NS, N + 3 + NS, N + 4 + NS, PUT, SPUT, N + 2 + NS, N + 3 + NS, N + 4 + NS)


def build_lib(tmp):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(WRAPPER)
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-fwrapv', '-Wall', '-Wextra', '-Werror', '-shared',
                    '-fPIC', f'-I{ROOT}', str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    dll.step.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.c_longlong), ctypes.POINTER(ctypes.c_int), ctypes.POINTER(Log)]
    return dll


class AbilityEmu(RollEmu):
    def __init__(self, exe):
        super().__init__(exe, {})
        mu = self.mu
        data = Path(exe).read_bytes()
        for lo in (0x1401db000, 0x1401dc000, 0x1401f0000):
            try:
                mu.mem_map(lo, 0x1000, UC_PROT_ALL)
                mu.mem_write(lo, data[CODE_FILE + lo - CODE_VA:CODE_FILE + lo + 0x1000 - CODE_VA])
            except UcError:
                pass   # already mapped by a base class
        mu.mem_map(SHIELD, 0x4000, UC_PROT_ALL)
        mu.mem_write(0x142e70198, struct.pack('<Q', CTRL))
        mu.mem_write(0x143db5a70, struct.pack('<Q', SHIELD_STATIC))
        self.stubs = STUBS
        for va in STUBS:
            mu.mem_write(va, b'\xc3')
            mu.hook_add(UC_HOOK_CODE, self.on_callee, begin=va, end=va)
        self.get, self.slot_of, self.reset, self.stat = (self.STUBS + 0x100, self.STUBS + 0x108,
                                                         self.STUBS + 0x110, self.STUBS + 0x118)
        for va, off in ((self.get, 0x38), (self.slot_of, 0x40), (self.reset, 0x60)):
            mu.mem_write(self.API + off, struct.pack('<Q', va))
        for va in (self.get, self.slot_of, self.reset, self.stat):
            mu.mem_write(va, b'\xc3')
        mu.hook_add(UC_HOOK_CODE, self.on_entity, begin=self.get, end=self.stat)
        self.slot = 0

    def on_callee(self, mu, address, size, _):
        kind = self.stubs[address]
        if kind == 31:
            assert mu.reg_read(UC_X86_REG_RCX) == self.PLAYER
            assert mu.reg_read(UC_X86_REG_RDX) & 0xffffffff == 0 and mu.reg_read(UC_X86_REG_R8) & 0xff == 0
        if kind:
            self.log.append((kind, 0, 0, 0, 0))

    def on_entity(self, mu, address, size, _):
        rcx = mu.reg_read(UC_X86_REG_RCX)
        if address == self.get:
            s = rcx & 0xffff
            self.log.append((21, s, 0, 0, 0))
            mu.reg_write(UC_X86_REG_RAX, P1 if s == 0 else SHIELD)
        elif address == self.slot_of:
            assert rcx == self.PLAYER
            self.log.append((23, 0, 0, 0, 0))
            mu.reg_write(UC_X86_REG_RAX, self.slot)
        elif address == self.reset:
            assert rcx == SHIELD
            self.log.append((22, mu.reg_read(UC_X86_REG_RDX) & 0xffff, int(mu.reg_read(UC_X86_REG_R8) == self.PLAYER), 0, 0))
        else:
            self.log.append((24, rcx & 0xffffffff, mu.reg_read(UC_X86_REG_RDX) & 0xffffffff,
                             mu.reg_read(UC_X86_REG_R8) & 0xffffffff, mu.reg_read(UC_X86_REG_R9) & 0xffffffff))


def rnd_player(r, which):
    timer = [r.choice([1, 1, 1, 0, 2, 0x14, 0x15, 0x16, -1, r.randint(-3, 30)]), r.choice([1, 1, 0, 2]),
             r.choice([1, 1, 0, 2]), r.choice([1, 1, 0, 2])][which]
    v = dict(vx=r.choice([0, 0x40000, -0x40000, r.randint(-0x100000, 0x100000)]),
             vy=r.choice([0, -0x20000, 0x20000, -0x1ffff, 0x1ffff, r.randint(-0x100000, 0x100000)]),
             flags=r.randint(0, 255), shield=r.choice([0, 0, 1, 2, 3, 4, 5, 0xff, 4 | 0x80]),
             frame_id=r.randint(-2, 9), animation=r.choice([0x46, 0x47, 0x4b, 0x50, r.randint(0, 0x60)]),
             anim_speed=r.randint(0, 0xffff), ani_frames=r.randint(0, 0xffff), field_1ac=r.randint(-9, 0x200),
             field_1b0=r.randint(-9, 9), invincibility=r.choice([0, 0, 0, -1, 1, 7, 8, 9, -8, r.randint(-200, 200)]),
             camera_lag=r.randint(-3, 30), field_1dc=r.choice([0, 0, 1]), swap_inputs=r.choice([0, 0, 0, 1, 2]),
             field_1f4=r.choice([0, 0, 2, 1]), field_20c=r.choice([0, 0, 1]), ability_speed=r.randint(-9, 0x50000),
             input_callback=r.choice([0, 0x123450, AI_FOLLOW, AI_FOLLOW]), input_up=r.choice([0, 0, 1, 2]),
             jump_press=r.choice([1, 1, 1, 0, 2]), jump_hold=r.choice([1, 1, 0, 2]), ability_timer=timer,
             field_36c=r.choice([0, 0, 1]), field_3a4=r.choice([0, 0, 0, 1]), hammer_timer=r.randint(-5, 30),
             hammer_flag=r.randint(0, 255),
             **slot_values(r, 'state', STATES), **slot_values(r, 'air_state', [0, 0x1e63a0, 0x123450]),
             **slot_values(r, 'landing_state', [0, 0x1ea160]), **slot_values(r, 'gravity_state', [0, 0x1e31a0, 0x1e31e0]))
    if which == 0 and r.random() < 0.3:   # directed: Sonic's shield move actually triggers
        v.update(ability_timer=1, jump_press=1, field_3a4=0, input_callback=0, invincibility=r.choice([0, 0, 0, 5]),
                 input_up=r.choice([0, 1]), shield=r.choice([0, 1, 2, 3, 4]))
    return v


def main(exe, iterations):
    r = random.Random(0x41424c54)
    emu = AbilityEmu(exe)
    names = list(ROUTINES)
    bad = {n: 0 for n in names}
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        for i in range(4 * iterations):
            which = i % 4
            v = rnd_player(r, which)
            fm = r.choice([0, 0, 1, 2, 2, 3])
            ctrl = r.randint(0, 7)
            sv = dict(field_2c=r.randint(-9, 0x200), class_id=r.choice([5, 5, 6]), flags=r.randint(0, 255),
                      field_5c=r.randint(0, 255), **{'state.callback': r.choice([0, 0x123450]), 'state.timer': r.randint(-2, 2),
                                                    'state.priority': r.choice([0, 0, 1, 0xff])},
                      **{'anim.frame_id': r.randint(-2, 9), 'anim.animation': r.choice([0xb, 0xb, 2, 8, r.randint(0, 20)]),
                         'anim.anim_speed': r.randint(0, 0xffff), 'anim2.frame_id': r.randint(-2, 9),
                         'anim2.animation': r.choice([7, r.randint(0, 20)]), 'anim2.anim_speed': r.randint(0, 0xffff)})
            sc = [fm, r.choice([0, 1, 1, 2]), r.choice([0, 8, 0x10, 0x18, r.randint(0, 0xff)]), r.choice([0, 0, 1, 2]),
                  r.choice([0, 0, 1]), r.choice([0, 1]), r.choice([0, 0, 1, 2]), r.randint(1, 0x40),
                  *[r.randint(0, 0xffff) for _ in range(2)], 5, r.randint(0, 0xffff), *[r.randint(0, 0xffff) for _ in range(4)],
                  0, r.choice([1, 2, 4, 8, 8, 3]), r.randint(0, 0x20)]
            linked = r.random() < 0.6
            link_slot = (r.choice([0, 0x123450]), r.randint(-2, 2), r.choice([0, 0, 1, 0xff]))
            emu.slot = sc[18]

            def pre(mu):
                mu.mem_write(emu.PLAYER + 0x130, struct.pack('<Q', LINK if linked else 0))
                mu.mem_write(LINK + 0x60, struct.pack('<QiBBBB', link_slot[0] + BASE if link_slot[0] else 0, link_slot[1], 0, 0, 0, link_slot[2]))
                mu.mem_write(emu.SCENE, struct.pack('<i', sc[1]))
                mu.mem_write(emu.SCENE + 0xc2cb4, struct.pack('<I', sc[2]))
                mu.mem_write(emu.SCENE + 0x4c34dc, struct.pack('<i', sc[3]))
                mu.mem_write(emu.API + 0x608, struct.pack('<Q', emu.stat if sc[5] else 0))
                mu.mem_write(CTRL, bytes(0x90 * 8))
                mu.mem_write(CTRL + 0x90 * ctrl + 0x64, struct.pack('<i', sc[6]))
                mu.mem_write(emu.PLAYER + 0x2a0, bytes([ctrl]))
                mu.mem_write(STATIC + 0x1174, struct.pack('<H', sc[7]))
                mu.mem_write(STATIC + 0x1258, struct.pack('<H', sc[8]))
                mu.mem_write(STATIC + 0x128a, struct.pack('<H', sc[9]))
                mu.mem_write(SHIELD_STATIC, struct.pack('<HHH', sc[10], 0, sc[11]))
                mu.mem_write(SHIELD_STATIC + 0xe, struct.pack('<4H', *sc[12:16]))
                mu.mem_write(P1 + 0x1a8, struct.pack('<i', sc[17]))
                raw = bytearray(0x100)
                for n, f, off in SHIELD_LAYOUT:
                    x = sv[n] + BASE if n == 'state.callback' and sv[n] else sv[n]
                    struct.pack_into('<' + f, raw, off, x)
                mu.mem_write(SHIELD, bytes(raw))
            extra = {}

            def post(mu):
                raw = bytes(mu.mem_read(SHIELD, 0x100))
                out = {n: struct.unpack_from('<' + f, raw, off)[0] for n, f, off in SHIELD_LAYOUT}
                if out['state.callback']:
                    out['state.callback'] -= BASE
                extra['shield'] = out
                cb, t, _, _, _, pr = struct.unpack('<QiBBBB', bytes(mu.mem_read(LINK + 0x60, 16)))
                extra['link'] = (cb - BASE if cb else 0, t, pr) if linked else link_slot
            want = run_emu(emu, ROUTINES[names[which]], LAYOUT, v, fm, sc[4], pre=pre, post=post)
            want['shield'], want['link'] = extra['shield'], extra['link']
            log = Log()
            arr = (ctypes.c_longlong * (N + NS + 5))(*[v[n] for n, _, _ in LAYOUT], int(linked), 0,
                                                     *[sv[n] for n, _, _ in SHIELD_LAYOUT], *link_slot)
            dll.step(which, arr, (ctypes.c_int * 19)(*sc), ctypes.byref(log))
            got = {n: arr[k] & ((1 << 64) - 1) if f == 'Q' else arr[k] for k, (n, f, _) in enumerate(LAYOUT)}
            got['calls'] = [tuple(log.e[k]) for k in range(min(log.n, 16))]
            got['shield'] = {n: arr[N + 2 + k] & ((1 << 64) - 1) if f == 'Q' else arr[N + 2 + k]
                             for k, (n, f, _) in enumerate(SHIELD_LAYOUT)}
            got['link'] = (arr[N + 2 + NS] & ((1 << 64) - 1), arr[N + 3 + NS], arr[N + 4 + NS])
            compare(bad, names[which], v, want, got)
        for name, b in bad.items():
            print(f'routine action_dbljump_{name}: {iterations - b}/{iterations} identical')
        return 1 if any(bad.values()) else 0


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 50000))
