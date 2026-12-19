#!/usr/bin/env python3
"""Differential test of player_shield.hpp against the original Shield object.

Create (RVA 0x1f2f30, with the data argument), Update (0x1f3ce0, which runs the original state
callbacks through the original state runner) and Draw (0x1f30d0) run in the Unicorn emulator
with the original slot setter, states and spark spawner 0x1f32c0. A logging stub replaces the
Origins draw hook 0x1b1230; engine stubs stand in for SetSpriteAnimation (+0x388),
ProcessAnimation (+0x3c8, advances the frame by a chosen step), GetFrameID (+0x3b8, a chosen
value), DrawSprite (+0x2e8), GetHitbox (+0x3b0, the test's hitbox or null), ResetEntity (+0x60),
CreateEntity (+0x70, the test's Debris entities) and the palette (+0x278 set, +0x280 get). The
player, the water object, the Shield and Debris statics are test memory.

    python3 diff_player_shield.py /path/to/SonicOrigins.exe [iterations]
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
from diff_player_glide import GlideEmu
from diff_player_jump import STATIC
from diff_player_roll_spindash import compare, run_emu, slot

ROUTINES = {'create': 0x1401f2f30, 'update': 0x1401f3ce0, 'draw': 0x1401f30d0}
HOOK = 0x1401b1230
PARENT, HB, SPARKS, WATER, DEBRIS_STATIC, SHIELD_STATIC = (0x3f0000000, 0x3f0001000, 0x3f0002000, 0x3f0004000,
                                                           0x3f0006000, 0x3f0007000)
STATES = [0x1f3990, 0x1f36f0, 0x1f3820, 0x1f3a10, 0x1f3ac0, 0x1f3b50, 0x1f3c40, 0]
LOGN = 700


class Log(ctypes.Structure):
    _fields_ = [('n', ctypes.c_int), ('e', (ctypes.c_longlong * 5) * LOGN)]


CTYPE = {'i': 'std::int32_t', 'B': 'std::uint8_t', 'b': 'std::int8_t', 'H': 'std::uint16_t', 'Q': 'std::uint64_t'}
ANIM = lambda name, base: [(name + '.frame_id', 'i', base + 8), (name + '.animation', 'H', base + 0xc),
                           (name + '.anim_speed', 'H', base + 0x10), (name + '.frame_count', 'H', base + 0x16)]
LAYOUT = [('x', 'i', 0x8), ('y', 'i', 0xc), ('scale_x', 'i', 0x10), ('scale_y', 'i', 0x14), ('alpha', 'i', 0x2c),
          ('field_38', 'i', 0x38), ('active', 'B', 0x54), ('direction', 'B', 0x56), ('draw_group', 'B', 0x57),
          ('draw_fx', 'B', 0x5b), ('ink', 'B', 0x5c), ('visible', 'B', 0x5d), *slot('state', 0x68), ('type', 'i', 0x78),
          ('timer', 'i', 0x7c), ('frame_flags', 'i', 0x80), ('shown', 'B', 0x84), *ANIM('anim', 0x88), *ANIM('anim2', 0xa8)]
PARENT_L = [('x', 'i', 0x8), ('y', 'i', 0xc), ('scale_x', 'i', 0x10), ('scale_y', 'i', 0x14), ('class_id', 'H', 0x3e),
            ('direction', 'B', 0x56), ('draw_group', 'B', 0x57), ('draw_fx', 'B', 0x5b), ('visible', 'B', 0x5d),
            ('shield', 'b', 0xe8), ('invincibility', 'i', 0x1c4), ('swap_inputs', 'i', 0x1e4), ('field_1e8', 'i', 0x1e8),
            ('super_state', 'i', 0x1f4)]
SPARK_L = [('scale_x', 'i', 0x10), ('scale_y', 'i', 0x14), ('vx', 'i', 0x18), ('vy', 'i', 0x1c), ('draw_group', 'B', 0x57),
           ('draw_fx', 'B', 0x5b), ('lifetime', 'i', 0x10c), ('anim.frame_id', 'i', 0x78), ('anim.animation', 'H', 0x7c),
           ('anim.anim_speed', 'H', 0x80)]
N, NP, NK = len(LAYOUT), len(PARENT_L), len(SPARK_L)


def io(layout, var, base):
    get = '\n'.join(f'    {var}.{n} = ({CTYPE[f]})v[{base + i}];' for i, (n, f, _) in enumerate(layout))
    put = '\n'.join(f'    v[{base + i}] = (long long){var}.{n};' for i, (n, _, _) in enumerate(layout))
    return get, put


SG, SP = io(LAYOUT, 's', 0)
PG, PP = io(PARENT_L, 'e.parent', N)
KG = '\n'.join(io(SPARK_L, f'e.sparks[{k}].s', N + NP + k * NK)[0] for k in range(4))
KP = '\n'.join(io(SPARK_L, f'e.sparks[{k}].s', N + NP + k * NK)[1] for k in range(4))
X = N + NP + 4 * NK
WRAPPER = r'''
#include "player_shield.hpp"
using namespace s3k_player;
struct Log { int n; long long e[%d][5]; };
static void add(Log* l, long long a, long long b, long long c, long long d, long long e) {
    if (l->n < %d) { long long* x = l->e[l->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; x[4]=e; }
    ++l->n;
}
struct Spark { ShieldSpark s; std::int32_t frame_id = 0; std::uint16_t animation = 0, anim_speed = 0; };
struct Eng {
    Log* log; const int* sc; ShieldObject* self; ShieldParent parent; Spark sparks[4]; int spawned = 0;
    Hitbox hb;
    int tag(ShieldAnimator& a) { return &a == &self->anim ? 0x88 : 0xa8; }
    void set_animation(ShieldAnimator& a, std::uint16_t af, std::uint16_t an, bool force, std::int32_t frame) {
        add(log, 1, af, an, force, frame);
        if (a.animation != an || force) {
            a.animation = an; a.frame_id = frame; a.anim_speed = (std::uint16_t)((an * 37 + 5) & 0xff);
        }
    }
    void set_spark_animation(ShieldSpark& sp, std::uint16_t af, std::uint16_t an, bool force, std::int32_t frame) {
        add(log, 1, af, an, force, frame);
        Spark& k = *reinterpret_cast<Spark*>(&sp);
        if (k.animation != an || force) {
            k.animation = an; k.frame_id = frame; k.anim_speed = (std::uint16_t)((an * 37 + 5) & 0xff);
        }
    }
    void process_animation(ShieldAnimator& a) { add(log, 6, tag(a), 0, 0, 0); a.frame_id += sc[10]; }
    std::int32_t frame_id(ShieldAnimator& a) { add(log, 7, tag(a), 0, 0, 0); return sc[11]; }
    void draw_sprite(ShieldObject& s, ShieldAnimator& a) { add(log, 12, tag(a), s.ink, s.direction, 0); }
    void draw_hook() { add(log, 13, 0x1f30d0, 0, 0, 0); }
    const Hitbox* hitbox(ShieldParent&) { add(log, 30, 0, 0, 0, 0); return sc[12] ? &hb : nullptr; }
    void reset_entity(ShieldObject&) { add(log, 22, 1, 0, 0, 0); }
    ShieldSpark& spawn_spark(std::uint16_t cls, std::int32_t x, std::int32_t y) {
        add(log, 4, cls, 1, x, y); return sparks[spawned++ & 3].s;
    }
    std::uint32_t get_palette_entry(std::uint8_t b, std::uint8_t i) { add(log, 25, b, i, 0, 0); return (unsigned)sc[13]; }
    void set_palette_entry(std::uint8_t b, std::uint8_t i, std::uint32_t c) { add(log, 26, b, i, c, 0); }
};
extern "C" void step(int which, long long* v, const int* sc, const unsigned* colors, Log* log) {
    ShieldObject s;
%s
    Eng e{log, sc, &s, {}, {}, 0, {(short)sc[14], (short)sc[15], (short)sc[16], (short)sc[17]}};
%s
%s
    for (int k = 0; k < 4; ++k) {
        e.sparks[k].frame_id = (int)v[%d + k * %d + 7]; e.sparks[k].animation = (unsigned short)v[%d + k * %d + 8];
        e.sparks[k].anim_speed = (unsigned short)v[%d + k * %d + 9];
    }
    WaterPalette water;
    water.bank = (unsigned char)sc[18]; water.flashing = (unsigned char)sc[19];
    for (int i = 0; i < 256; ++i) water.colors[i] = colors[i];
    ShieldScene scene;
    scene.floor_mode = (unsigned char)sc[0]; scene.scene_4c34dc = sc[1]; scene.player_class = (unsigned short)sc[2];
    scene.ani_frames = (unsigned short)sc[3]; scene.debris_class = (unsigned short)sc[4]; scene.zone_261 = (unsigned char)sc[5];
    scene.water = &water;
    s.parent = sc[6] ? &e.parent : nullptr;
    if (which == 0) { s.parent = nullptr; shield_create(s, sc[6] ? &e.parent : nullptr, scene, e); }
    else if (which == 1) shield_update(s, scene, e);
    else shield_draw(s, scene, e);
%s
%s
%s
    for (int k = 0; k < 4; ++k) {
        v[%d + k * %d + 7] = e.sparks[k].frame_id; v[%d + k * %d + 8] = e.sparks[k].animation;
        v[%d + k * %d + 9] = e.sparks[k].anim_speed;
    }
    v[%d] = water.flashing; v[%d] = s.parent != nullptr;
}
''' % (LOGN, LOGN, SG, PG, KG, N + NP, NK, N + NP, NK, N + NP, NK, SP, PP, KP, N + NP, NK, N + NP, NK, N + NP, NK, X, X + 1)
# The spark animator fields go through the Spark wrapper, not ShieldSpark.
WRAPPER = WRAPPER.replace('.s.anim.frame_id', '.frame_id').replace('.s.anim.animation', '.animation') \
                 .replace('.s.anim.anim_speed', '.anim_speed')


def build_lib(tmp):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(WRAPPER)
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-fwrapv', '-Wall', '-Wextra', '-Werror', '-shared',
                    '-fPIC', f'-I{ROOT}', str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    ip = ctypes.POINTER(ctypes.c_int)
    dll.step.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.c_longlong), ip, ctypes.POINTER(ctypes.c_uint),
                         ctypes.POINTER(Log)]
    return dll


def pack_into(raw, layout, v, base=0):
    for n, f, off in layout:
        x = v[n]
        if n.endswith('callback') and x:
            x += BASE
        struct.pack_into('<' + f, raw, base + off, x)


def unpack(layout, raw, base=0):
    out = {}
    for n, f, off in layout:
        x = struct.unpack_from('<' + f, raw, base + off)[0]
        out[n] = x - BASE if n.endswith('callback') and x else x
    return out


class ShieldEmu(GlideEmu):
    def __init__(self, exe):
        super().__init__(exe)
        mu = self.mu
        data = Path(exe).read_bytes()
        for lo in (0x1401b1000, 0x1401f2000, 0x1401f3000):
            try:
                mu.mem_map(lo, 0x1000, UC_PROT_ALL)
                mu.mem_write(lo, data[CODE_FILE + lo - CODE_VA:CODE_FILE + lo + 0x1000 - CODE_VA])
            except UcError:
                pass   # already mapped by a base class
        mu.mem_map(PARENT, 0x8000, UC_PROT_ALL)
        mu.mem_write(0x143db5a70, struct.pack('<Q', SHIELD_STATIC))
        mu.mem_write(0x143db5470, struct.pack('<Q', DEBRIS_STATIC))
        mu.mem_write(0x143db5258, struct.pack('<Q', WATER))
        mu.mem_write(HOOK, b'\xc3')
        mu.hook_add(UC_HOOK_CODE, self.on_hook, begin=HOOK, end=HOOK)
        names = ('process', 'frame', 'draw', 'hitbox', 'reset', 'create', 'getpal', 'setpal')
        offs = (0x3c8, 0x3b8, 0x2e8, 0x3b0, 0x60, 0x70, 0x280, 0x278)
        self.api = {}
        for i, (name, off) in enumerate(zip(names, offs)):
            va = self.STUBS + 0x300 + 8 * i
            self.api[va] = name
            mu.mem_write(self.API + off, struct.pack('<Q', va))
            mu.mem_write(va, b'\xc3')
        mu.hook_add(UC_HOOK_CODE, self.on_shield_api, begin=self.STUBS + 0x300, end=self.STUBS + 0x300 + 8 * len(names))
        self.sc = [0] * 20
        self.spawned = 0

    def on_hook(self, mu, address, size, _):
        self.log.append((13, (mu.reg_read(UC_X86_REG_RCX) - BASE) & 0xffffffff, mu.reg_read(UC_X86_REG_RDX) & 0xff, 0, 0))

    def on_shield_api(self, mu, address, size, _):
        name = self.api.get(address)
        if name is None:
            return
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        r8 = mu.reg_read(UC_X86_REG_R8)
        sc = self.sc
        if name == 'process':
            tag = rcx - self.PLAYER
            self.log.append((6, tag, 0, 0, 0))
            f = struct.unpack('<i', bytes(mu.mem_read(rcx + 8, 4)))[0]
            mu.mem_write(rcx + 8, struct.pack('<i', (f + sc[10] + 2**31) % 2**32 - 2**31))
        elif name == 'frame':
            self.log.append((7, rcx - self.PLAYER, 0, 0, 0))
            mu.reg_write(UC_X86_REG_RAX, sc[11] & 0xffffffff)
        elif name == 'draw':
            assert rdx == 0 and r8 & 0xff == 0
            ink, d = mu.mem_read(self.PLAYER + 0x5c, 1)[0], mu.mem_read(self.PLAYER + 0x56, 1)[0]
            self.log.append((12, rcx - self.PLAYER, ink, d, 0))
        elif name == 'hitbox':
            assert rcx == PARENT + 0x138 and rdx & 0xff == 0
            self.log.append((30, 0, 0, 0, 0))
            mu.reg_write(UC_X86_REG_RAX, HB if sc[12] else 0)
        elif name == 'reset':
            assert rdx & 0xffff == 0 and r8 == 0
            self.log.append((22, int(rcx == self.PLAYER), 0, 0, 0))
        elif name == 'create':
            s32 = lambda x: (x & 0xffffffff) - (1 << 32 if x & 0x80000000 else 0)
            self.log.append((4, rcx & 0xffff, rdx & 0xffffffff, s32(r8), s32(mu.reg_read(UC_X86_REG_R9))))
            mu.reg_write(UC_X86_REG_RAX, SPARKS + 0x200 * (self.spawned & 3))
            self.spawned += 1
        elif name == 'getpal':
            self.log.append((25, rcx & 0xff, rdx & 0xff, 0, 0))
            mu.reg_write(UC_X86_REG_RAX, sc[13] & 0xffffffff)
        else:
            self.log.append((26, rcx & 0xff, rdx & 0xff, r8 & 0xffffffff, 0))


def rnd(r, which):
    count = r.choice([0, 1, 2, 5, 12, r.randint(0, 40)])
    count2 = r.choice([0, 1, 3, 8, r.randint(0, 40)])
    v = dict(x=r.randint(-2**31, 2**31 - 1), y=r.randint(-2**31, 2**31 - 1), scale_x=r.randint(0, 0x400), scale_y=r.randint(0, 0x400),
             alpha=r.randint(0, 0x100), field_38=r.choice([0, 0, 0, 1]), active=r.randint(0, 4), direction=r.randint(0, 3),
             draw_group=r.randint(0, 15), draw_fx=r.randint(0, 7), ink=r.randint(0, 3), visible=r.randint(0, 1),
             **{'state.callback': r.choice(STATES), 'state.timer': r.choice([0, 0, 1, 3]), 'state.priority': r.choice([0, 0, 1, 0xff])},
             type=r.choice([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, -1]), timer=r.choice([0, 3, 23, 24, 25, r.randint(-5, 30)]),
             frame_flags=r.randint(0, 7), shown=r.choice([0, 1, 1]),
             **{'anim.frame_id': r.choice([count - 1, count - 2, count, r.randint(-2, 40)]), 'anim.animation': r.randint(0, 12),
                'anim.anim_speed': r.randint(0, 0xffff), 'anim.frame_count': count,
                'anim2.frame_id': r.choice([count2 - 1, count2 - 2, count2, r.randint(-2, 40)]), 'anim2.animation': r.randint(0, 12),
                'anim2.anim_speed': r.randint(0, 0xffff), 'anim2.frame_count': count2})
    player_class = r.randint(1, 0xffff)
    parent = dict(x=r.randint(-2**31, 2**31 - 1), y=r.randint(-2**31, 2**31 - 1), scale_x=r.randint(0, 0x400), scale_y=r.randint(0, 0x400),
                  class_id=r.choice([player_class, player_class, r.randint(0, 0xffff)]), direction=r.randint(0, 3),
                  draw_group=r.choice([0, 1, 4, 15]), draw_fx=r.randint(0, 7), visible=r.randint(0, 1),
                  shield=r.choice([0, 1, 2, 3, 4, 5, 6, 9, -1]), invincibility=r.randint(-2, 2), swap_inputs=r.choice([0, 0, 1]),
                  field_1e8=r.choice([0, 0, 1]), super_state=r.choice([0, 0, 1, 2, 3, -1]))
    sparks = [{n: r.randint(0, 255) if f == 'B' else r.randint(0, 0xffff) if f == 'H' else r.randint(-99, 99) for n, f, _ in SPARK_L}
              for _ in range(4)]
    sc = [r.choice([0, 0, 1, 2, 2, 3]), r.choice([0, 0, 1]), player_class, r.randint(0, 0xffff), r.randint(0, 0xffff),
          r.randint(0, 15), r.choice([0, 1, 1, 1]), 0, 0, 0, r.choice([0, 1, 1, -1]), r.randint(-9, 9),
          r.choice([0, 1, 1]), r.randint(-2**31, 2**31 - 1), *[r.randint(-0x20, 0x20) for _ in range(4)], r.randint(0, 7), r.randint(0, 1)]
    colors = [r.randint(0, 0xffffff) for _ in range(256)]
    return v, parent, sparks, sc, colors


def main(exe, iterations):
    r = random.Random(0x53484c44)
    emu = ShieldEmu(exe)
    names = list(ROUTINES)
    bad = {n: 0 for n in names}
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        for it in range(3 * iterations):
            which = it % 3
            v, parent, sparks, sc, colors = rnd(r, which)
            emu.sc, emu.spawned = sc, 0

            def pre(mu):
                raw = bytearray(0x200)
                pack_into(raw, PARENT_L, parent)
                mu.mem_write(PARENT, bytes(raw))
                raw = bytearray(0x800)
                for k in range(4):
                    pack_into(raw, SPARK_L, sparks[k], 0x200 * k)
                mu.mem_write(SPARKS, bytes(raw))
                mu.mem_write(HB, struct.pack('<4h', *sc[14:18]))
                mu.mem_write(WATER + 0xd0, bytes([sc[18]]) + b'\0\0\0' + struct.pack('<256I', *colors) + bytes([sc[19]]))
                mu.mem_write(emu.PLAYER + 0x60, struct.pack('<Q', PARENT if sc[6] and which else 0))
                mu.mem_write(emu.SCENE + 0x4c34dc, struct.pack('<i', sc[1]))
                mu.mem_write(STATIC, struct.pack('<H', sc[2]))
                mu.mem_write(SHIELD_STATIC + 4, struct.pack('<H', sc[3]))
                mu.mem_write(DEBRIS_STATIC, struct.pack('<H', sc[4]))
                mu.mem_write(emu.ZONE + 0x261, bytes([sc[5]]))
                if which == 0:
                    mu.reg_write(UC_X86_REG_RDX, PARENT if sc[6] else 0)
            extra = {}

            def post(mu):
                extra['parent'] = unpack(PARENT_L, bytes(mu.mem_read(PARENT, 0x200)))
                raw = bytes(mu.mem_read(SPARKS, 0x800))
                extra['sparks'] = [unpack(SPARK_L, raw, 0x200 * k) for k in range(4)]
                extra['flashing'] = mu.mem_read(WATER + 0x4d4, 1)[0]
                extra['has_parent'] = int(struct.unpack('<Q', bytes(mu.mem_read(emu.PLAYER + 0x60, 8)))[0] == PARENT)
            want = run_emu(emu, ROUTINES[names[which]], LAYOUT, v, sc[0], 0, pre=pre, post=post)
            want.update(extra)
            log = Log()
            arr = (ctypes.c_longlong * (X + 2))(*[v[n] for n, _, _ in LAYOUT], *[parent[n] for n, _, _ in PARENT_L],
                                                *[sp[n] for sp in sparks for n, _, _ in SPARK_L], 0, 0)
            dll.step(which, arr, (ctypes.c_int * len(sc))(*sc), (ctypes.c_uint * 256)(*colors), ctypes.byref(log))
            mask = lambda k, f: arr[k] & ((1 << 64) - 1) if f == 'Q' else arr[k]
            got = {n: mask(k, f) for k, (n, f, _) in enumerate(LAYOUT)}
            got['calls'] = [tuple(log.e[k]) for k in range(min(log.n, LOGN))]
            got['parent'] = {n: arr[N + k] for k, (n, _, _) in enumerate(PARENT_L)}
            got['sparks'] = [{n: arr[N + NP + j * NK + k] for k, (n, _, _) in enumerate(SPARK_L)} for j in range(4)]
            got['flashing'], got['has_parent'] = arr[X], arr[X + 1]
            if which == 0:
                got['has_parent'] = int(sc[6] != 0)   # Create stores the data pointer
            compare(bad, names[which], v, want, got)
        for name, b in bad.items():
            print(f'routine {name}: {iterations - b}/{iterations} identical')
        return 1 if any(bad.values()) else 0


if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 30000))
