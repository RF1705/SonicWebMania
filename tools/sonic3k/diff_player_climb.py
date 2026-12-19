#!/usr/bin/env python3
"""Differential test of player_climb.hpp against the original routines.

State_Climb (RVA 0x1e6c50) and State_LedgePullup (0x1eaba0) run in the Unicorn emulator with the
original slot setter. A logging stub replaces the hitbox movement helper 0x2d61d0 (it logs both
hitboxes and the velocity and moves the player by it); engine stubs stand in for GetHitbox
(+0x3b0, the test's own hitboxes), ObjectTileGrip (+0x438) and ObjectTileCollision (+0x430)
(both move the player by a chosen amount and return a chosen result), ProcessAnimation (+0x3c8,
writes a chosen frame and changes the rest of the animator), SetSpriteAnimation (+0x388) and PlaySfx (+0x4d0).

    python3 diff_player_climb.py /path/to/SonicOrigins.exe [iterations]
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
from unicorn.x86_const import UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_RSP

from diff_player_ground import BASE, CODE_FILE, CODE_VA, ROOT
from diff_player_glide import INFO, GlideEmu
from diff_player_jump import LINK, STATIC
from diff_player_roll_spindash import compare, run_emu, slot
from diff_player_state_air import Log

ROUTINES = {'climb': 0x1401e6c50, 'ledge_pullup': 0x1401eaba0}
MOVE = 0x1402d61d0
HB = 0x3d0000000
STATES = [0x1e6c50, 0x1eaba0, 0x1e8fc0, 0x1ea160, 0]
CTYPE = {'i': 'std::int32_t', 'B': 'std::uint8_t', 'H': 'std::uint16_t', 'Q': 'std::uint64_t'}
LAYOUT = [('x', 'i', 0x8), ('y', 'i', 0xc), ('vx', 'i', 0x18), ('vy', 'i', 0x1c), ('ground_speed', 'i', 0x34),
          ('field_48', 'i', 0x48), ('on_ground', 'i', 0x50), ('flags', 'B', 0x56), ('collision_layers', 'B', 0x58),
          ('collision_plane', 'B', 0x59), *slot('state', 0xf0), ('anim_138', 'Q', 0x138), ('frame_id', 'i', 0x140),
          ('animation', 'H', 0x144), ('anim_146', 'H', 0x146), ('anim_speed', 'H', 0x148), ('anim_14a', 'H', 0x14a),
          ('anim_14c', 'H', 0x14c), ('frame_count', 'H', 0x14e), ('anim_150', 'Q', 0x150), ('ani_frames', 'H', 0x190),
          ('climb_timer', 'i', 0x1ac), ('field_1b0', 'i', 0x1b0), ('field_1dc', 'i', 0x1dc), ('field_1e8', 'i', 0x1e8),
          ('field_1f4', 'i', 0x1f4), ('input_up', 'i', 0x2a8), ('input_down', 'i', 0x2ac), ('input_left', 'i', 0x2b0),
          ('input_right', 'i', 0x2b4), ('jump_press', 'i', 0x2b8), ('apply_jump_cap', 'i', 0x2c0),
          ('ability_timer', 'i', 0x2c4), ('field_36c', 'i', 0x36c)]
N = len(LAYOUT)
GET = '\n'.join(f'    p.{n} = ({CTYPE[f]})v[{i}];' for i, (n, f, _) in enumerate(LAYOUT))
PUT = '\n'.join(f'    v[{i}] = (long long)p.{n};' for i, (n, _, _) in enumerate(LAYOUT))
WRAPPER = r'''
#include "player_climb.hpp"
using namespace s3k_player;
struct Log { int n; long long e[16][5]; };
static void add(Log* l, long long a, long long b, long long c, long long d, long long e) {
    if (l->n < 16) { long long* x = l->e[l->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; x[4]=e; }
    ++l->n;
}
static long long pack(const Hitbox& h) {
    return (long long)((unsigned long long)(std::uint16_t)h.left | (unsigned long long)(std::uint16_t)h.top << 16 |
                       (unsigned long long)(std::uint16_t)h.right << 32 | (unsigned long long)(std::uint16_t)h.bottom << 48);
}
static std::int32_t wrap(long long v) { return (std::int32_t)(std::uint32_t)(unsigned long long)v; }
struct Eng {
    Log* log; const int* sc; const int* grips; const int* gmoves; int ng;
    void set_animation(ClimbPlayer& p, std::uint16_t af, std::uint16_t a, bool force, std::int32_t frame) {
        add(log, 1, af, a, force, frame);
        if (p.animation != a || force) {
            p.animation = a; p.frame_id = frame; p.anim_speed = (std::uint16_t)((a * 37 + 5) & 0xff);
        }
    }
    std::int32_t play_sfx(std::uint16_t sfx) { add(log, 3, sfx, 0, 0xff, 0); return 0; }
    Hitbox get_hitbox(ClimbPlayer&, std::uint8_t id) {
        add(log, 30, id, 0, 0, 0);
        const int* h = sc + 10 + 4 * id;
        Hitbox b; b.left = (std::int16_t)h[0]; b.top = (std::int16_t)h[1]; b.right = (std::int16_t)h[2]; b.bottom = (std::int16_t)h[3];
        return b;
    }
    void process_animation(ClimbPlayer& p) {   // advances the frame and changes the rest of the animator
        add(log, 6, 0, 0, 0, 0); p.frame_id = sc[7];
        p.anim_138 ^= 0x1111; p.animation ^= 0x100; p.anim_146 ^= 0x2222; p.anim_speed ^= 0x3333;
        p.anim_14a ^= 0x4444; p.anim_14c ^= 0x5555; p.anim_150 ^= 0x6666;
    }
    std::int32_t tile_grip(ClimbPlayer& p, std::uint8_t l, std::uint8_t m, std::uint8_t pl, std::int32_t xo, std::int32_t yo, std::int32_t tol) {
        add(log, 5, l | (m << 8) | (pl << 16), xo, yo, tol);
        p.x = wrap((long long)p.x + gmoves[ng]);
        return grips[ng++];
    }
    std::int32_t tile_collision(ClimbPlayer& p, std::uint8_t l, std::uint8_t m, std::uint8_t pl, std::int32_t xo, std::int32_t yo, bool set) {
        add(log, 25, l | (m << 8) | (pl << 16), xo, yo, set);
        p.x = wrap((long long)p.x + sc[9]);
        return sc[8];
    }
    void move_with_hitbox(ClimbPlayer& p, const Hitbox& outer, const Hitbox& inner, std::int32_t vx, std::int32_t vy) {
        add(log, 31, pack(outer), pack(inner), vx, vy);
        p.x = wrap((long long)p.x + vx); p.y = wrap((long long)p.y + vy);
    }
};
extern "C" void step(int which, long long* v, const int* sc, const int* grips, const int* gmoves, Log* log) {
    ClimbPlayer p;
%s
    p.has_linked = v[%d] != 0; p.camera_bc = (int)v[%d]; p.has_hitbox = v[%d] != 0;
    p.hitbox.left = (std::int16_t)sc[18]; p.hitbox.top = (std::int16_t)sc[19];
    p.hitbox.right = (std::int16_t)sc[20]; p.hitbox.bottom = (std::int16_t)sc[21];
    Eng e{log, sc, grips, gmoves, 0};
    ClimbScene s;
    s.floor_mode = (unsigned char)sc[0]; s.scene_4c34a8 = sc[1]; s.bounds_top = sc[2]; s.bounds_bottom = sc[3];
    s.sfx_jump = (unsigned short)sc[4];
    if (which == 0) state_climb(p, s, e);
    else state_ledge_pullup(p, s, e);
%s
    v[%d] = p.camera_bc;
}
''' % (GET, N, N + 1, N + 2, PUT, N + 1)


def build_lib(tmp):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(WRAPPER)
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-fwrapv', '-Wall', '-Wextra', '-Werror', '-shared',
                    '-fPIC', f'-I{ROOT}', str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    ip = ctypes.POINTER(ctypes.c_int)
    dll.step.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.c_longlong), ip, ip, ip, ctypes.POINTER(Log)]
    return dll


def s32(v):
    return (v + 2**31) % 2**32 - 2**31


def pack(h):
    u = (h[0] & 0xffff) | (h[1] & 0xffff) << 16 | (h[2] & 0xffff) << 32 | (h[3] & 0xffff) << 48
    return u - 2**64 if u >= 2**63 else u


class ClimbEmu(GlideEmu):
    def __init__(self, exe):
        super().__init__(exe)
        mu = self.mu
        data = Path(exe).read_bytes()
        for lo in (0x1401e6000, 0x1401e7000, 0x1401ea000, 0x1401eb000, 0x1402d6000):
            try:
                mu.mem_map(lo, 0x1000, UC_PROT_ALL)
                mu.mem_write(lo, data[CODE_FILE + lo - CODE_VA:CODE_FILE + lo + 0x1000 - CODE_VA])
            except UcError:
                pass   # already mapped by a base class
        mu.mem_write(MOVE, b'\xc3')
        mu.hook_add(UC_HOOK_CODE, self.on_move, begin=MOVE, end=MOVE)
        mu.mem_map(HB, 0x1000, UC_PROT_ALL)
        self.hitbox = self.STUBS + 0x140
        mu.mem_write(self.API + 0x3b0, struct.pack('<Q', self.hitbox))
        mu.mem_write(self.hitbox, b'\xc3')
        mu.hook_add(UC_HOOK_CODE, self.on_hitbox, begin=self.hitbox, end=self.hitbox)
        self.grips, self.gmoves, self.proc_frame = [0, 0], [0, 0], 0

    def i32(self, addr):
        return struct.unpack('<i', bytes(self.mu.mem_read(addr, 4)))[0]

    def hb(self, addr):
        return struct.unpack('<hhhh', bytes(self.mu.mem_read(addr, 8)))

    def on_move(self, mu, address, size, _):
        sp = mu.reg_read(UC_X86_REG_RSP)
        assert mu.reg_read(UC_X86_REG_RCX) == self.PLAYER and mu.reg_read(UC_X86_REG_RDX) == self.PLAYER + 0x138
        a5 = struct.unpack('<Q', bytes(mu.mem_read(sp + 0x28, 8)))[0]
        vx, vy = struct.unpack('<ii', bytes(mu.mem_read(sp + 0x30, 8)))
        a7, a8 = self.i32(sp + 0x38), mu.mem_read(sp + 0x40, 1)[0]
        a9 = struct.unpack('<Q', bytes(mu.mem_read(sp + 0x48, 8)))[0]
        assert a5 == self.PLAYER + 0x60 and a7 == 0 and a8 == 0 and a9 == 0
        self.log.append((31, pack(self.hb(mu.reg_read(UC_X86_REG_R8))), pack(self.hb(mu.reg_read(UC_X86_REG_R9))), vx, vy))
        x, y = struct.unpack('<ii', bytes(mu.mem_read(self.PLAYER + 8, 8)))
        mu.mem_write(self.PLAYER + 8, struct.pack('<ii', s32(x + vx), s32(y + vy)))

    def on_hitbox(self, mu, address, size, _):
        assert mu.reg_read(UC_X86_REG_RCX) == self.PLAYER + 0x138
        i = mu.reg_read(UC_X86_REG_RDX) & 0xff
        self.log.append((30, i, 0, 0, 0))
        mu.reg_write(UC_X86_REG_RAX, HB + 8 * i)

    def on_engine(self, mu, address, size, _):
        if address != self.grip:
            return super().on_engine(mu, address, size, _)
        assert mu.reg_read(UC_X86_REG_RCX) == self.PLAYER
        sp = mu.reg_read(UC_X86_REG_RSP)
        xo, yo, tol = self.i32(sp + 0x28), self.i32(sp + 0x30), self.i32(sp + 0x38)
        key = (mu.reg_read(UC_X86_REG_RDX) & 0xff) | ((mu.reg_read(UC_X86_REG_R8) & 0xff) << 8) | \
              ((mu.reg_read(UC_X86_REG_R9) & 0xff) << 16)
        self.log.append((5, key, xo, yo, tol))
        i = sum(1 for e in self.log if e[0] == 5) - 1
        mu.mem_write(self.PLAYER + 8, struct.pack('<i', s32(self.i32(self.PLAYER + 8) + self.gmoves[i])))
        mu.reg_write(UC_X86_REG_RAX, self.grips[i] & 0xffffffff)

    def on_api(self, mu, address, size, _):
        if address != self.process:
            return super().on_api(mu, address, size, _)
        assert mu.reg_read(UC_X86_REG_RCX) == self.PLAYER + 0x138
        self.log.append((6, 0, 0, 0, 0))
        mu.mem_write(self.PLAYER + 0x140, struct.pack('<i', self.proc_frame))
        for off, fmt, x in ((0x138, '<Q', 0x1111), (0x144, '<H', 0x100), (0x146, '<H', 0x2222), (0x148, '<H', 0x3333),
                            (0x14a, '<H', 0x4444), (0x14c, '<H', 0x5555), (0x150, '<Q', 0x6666)):
            n = struct.calcsize(fmt)
            mu.mem_write(self.PLAYER + off, struct.pack(fmt, struct.unpack(fmt, bytes(mu.mem_read(self.PLAYER + off, n)))[0] ^ x))


def rnd_hitbox(r):
    return [r.choice([r.randint(-24, 24), r.randint(-0x8000, 0x7fff), 0x7fff, -0x8000, 0]) for _ in range(4)]


def rnd_player(r, which):
    v = dict(x=r.randint(-2**31, 2**31 - 1), y=r.choice([r.randint(-2**31, 2**31 - 1), r.randint(0, 0x400000)]),
             vx=r.randint(-0x100000, 0x100000), vy=r.choice([0, 1, -1, r.randint(-0x100000, 0x100000)]),
             ground_speed=r.randint(-0x100000, 0x100000), field_48=r.randint(-9, 9), on_ground=r.choice([0, 0, 0, 1, 2]),
             flags=r.randint(0, 255), collision_layers=r.randint(0, 255), collision_plane=r.randint(0, 255),
             **{'state.callback': r.choice(STATES), 'state.timer': r.choice([0, 0, 2, -1]),
                'state.priority': r.choice([0, 0, 0, 1, 0xff])},
             anim_138=r.getrandbits(63), frame_id=r.choice([0, 0, 1, 2, 3, 5, 6, 7, -1, r.randint(-3, 12)]),
             animation=r.choice([0x46, 0x46, 0x4b, 0x4c, 0x4d, 0x48, 0, 15, r.randint(0, 0x60)]),
             anim_146=r.randint(0, 0xffff), anim_speed=r.randint(0, 0xffff), anim_14a=r.randint(0, 0xffff),
             anim_14c=r.randint(0, 0xffff), frame_count=r.choice([0, 1, 6, 7, 8, r.randint(0, 12)]),
             anim_150=r.getrandbits(63), ani_frames=r.randint(0, 0xffff),
             climb_timer=r.choice([0, 1, 4, 5, 6, 7, -1, r.randint(-3, 12), 2**31 - 1]), field_1b0=r.randint(-5, 5),
             field_1dc=r.choice([0, 0, 1, 2]), field_1e8=r.choice([0, 0, 1, -1]), field_1f4=r.choice([0, 0, 2, 1]),
             input_up=r.choice([0, 0, 1, 2]), input_down=r.choice([0, 0, 1, 2]), input_left=r.randint(-1, 2),
             input_right=r.randint(-1, 2), jump_press=r.choice([0, 0, 0, 1, 2]), apply_jump_cap=r.randint(-1, 2),
             ability_timer=r.randint(-2, 3), field_36c=r.choice([0, 0, 1]))
    if which == 1 and r.random() < 0.5:
        v['on_ground'] = 0
    return v


def main(exe, iterations):
    r = random.Random(0x434c4d42)
    emu = ClimbEmu(exe)
    names = list(ROUTINES)
    bad = {n: 0 for n in names}
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        for i in range(2 * iterations):
            which = i % 2
            v = rnd_player(r, which)
            fm = r.choice([0, 0, 1, 2, 2, 3])
            idx = r.randint(0, 3)
            top = r.choice([v['y'] - 0x140000, v['y'] - 0x140001, v['y'] - 0x13ffff, r.randint(-2**31, 2**31 - 1)])
            bottom = r.choice([v['y'] + 0x140000, v['y'] + 0x140001, v['y'] + 0x13ffff, r.randint(-2**31, 2**31 - 1)])
            proc = r.choice([v['climb_timer'], v['frame_count'] - 1, 5, 6, 7, r.randint(-2, 9)])
            hit = r.choice([0, 0, 1, 1, 2])
            hmove = r.choice([0, r.randint(-0x100000, 0x100000)])
            hbs = rnd_hitbox(r) + rnd_hitbox(r)
            override = rnd_hitbox(r)
            sc = [fm, r.randint(-2**31, 2**31 - 1), s32(top), s32(bottom), r.randint(0, 0xffff), 0, 0, proc, hit, hmove,
                  *hbs, *override]
            emu.grips = [r.choice([0, 1, 1, 2]), r.choice([0, 1, 1, 2])]
            m = r.choice([0, 0x10000, -0x10000, r.randint(-0x100000, 0x100000)])
            emu.gmoves = [m, r.choice([m, m + 1, m - 1, 0, r.randint(-0x100000, 0x100000)])]
            emu.hits, emu.moves, emu.probes, emu.proc_frame = [hit], [hmove], 0, proc
            linked = r.random() < 0.6
            has_hb = r.random() < 0.3
            cam = r.randint(-9, 9)

            def pre(mu):
                mu.mem_write(emu.PLAYER + 0x130, struct.pack('<Q', LINK if linked else 0))
                mu.mem_write(emu.PLAYER + 0x198, struct.pack('<Q', HB + 0x10 if has_hb else 0))
                mu.mem_write(LINK + 0xbc, struct.pack('<i', cam))
                mu.mem_write(HB, struct.pack('<12h', *hbs, *override))
                mu.mem_write(INFO + 0x26, struct.pack('<H', idx))
                mu.mem_write(emu.ZONE + 0x1b0 + 4 * idx, struct.pack('<i', sc[2]))
                mu.mem_write(emu.ZONE + 0x1c0 + 4 * idx, struct.pack('<i', sc[3]))
                mu.mem_write(emu.SCENE + 0x4c34a8, struct.pack('<i', sc[1]))
                mu.mem_write(STATIC + 0x124c, struct.pack('<H', sc[4]))
            extra = {}

            def post(mu):
                extra['cam'] = struct.unpack('<i', bytes(mu.mem_read(LINK + 0xbc, 4)))[0] if linked else cam
            want = run_emu(emu, ROUTINES[names[which]], LAYOUT, v, fm, 0, pre=pre, post=post)
            want['cam'] = extra['cam']
            log = Log()
            arr = (ctypes.c_longlong * (N + 3))(*[v[n] for n, _, _ in LAYOUT], int(linked), cam, int(has_hb))
            ia = ctypes.c_int * 2
            dll.step(which, arr, (ctypes.c_int * len(sc))(*sc), ia(*emu.grips), ia(*emu.gmoves), ctypes.byref(log))
            got = {n: arr[k] & ((1 << 64) - 1) if f == 'Q' else arr[k] for k, (n, f, _) in enumerate(LAYOUT)}
            got['calls'] = [tuple(log.e[k]) for k in range(min(log.n, 16))]
            got['cam'] = arr[N + 1]
            compare(bad, names[which], v, want, got)
        for name, b in bad.items():
            print(f'routine {name}: {iterations - b}/{iterations} identical')
        return 1 if any(bad.values()) else 0


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 50000))
