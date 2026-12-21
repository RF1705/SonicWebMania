#!/usr/bin/env python3
"""Differential test of zone_bounds.hpp against the original players' bounds 0x200860.

Runs the routine of your local SonicOrigins.exe in the Unicorn emulator. The engine API it uses (the active
entity loop, GetEntitySlot and the animator's hitbox, API +0x3b0) is stubbed and logged. Up to four players
with random positions, speeds, states and hitboxes (or none, for the empty default hitbox), the Zone static's
bounds, death bounds, active flags and scroll speed, and the scene's floor mode are compared byte by byte with
the core: every player, the Zone static and every API call.

    python3 diff_zone_bounds.py /path/to/SonicOrigins.exe [iterations]
"""
import ctypes
import random
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64, UC_PROT_ALL, Uc
from unicorn.x86_const import UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_RIP, UC_X86_REG_RSP

ROOT = Path(__file__).resolve().parent
BASE = 0x140000000
CODE = (0x140001000, 0x140400000)
ENTRY = 0x200860
PLAY, API, STUBS, SCENE, ZONE, PSTATIC, HITBOX, DONE = (0x301000000, 0x310000000, 0x320000000, 0x340000000,
                                                       0x350000000, 0x352000000, 0x355000000, 0x360000000)
DEFAULT_HITBOX = 0x144000218
STACK = 0x7ff00000
PLAY_SIZE, PLAY_STRIDE, ZONE_SIZE = 0x300, 0x400, 0x270
API_STUBS = {0x18: 'active', 0x40: 'slot', 0x3b0: 'hitbox'}
PLAYER_CLASS = 7
STATES = [0, 0x1e7bf0, 0x1e7ac0, 0x210ae0, 0x1ea160, 0x1e63a0]

PLAYF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('vx', 'i', 0x18), ('vy', 'i', 0x1c), ('ground_vel', 'i', 0x34),
         ('on_ground', 'i', 0x50), ('state', 'S', 0xf0), ('push', 'i', 0x1d8), ('sidekick', 'i', 0x20c),
         ('crushable', 'i', 0x218), ('death_type', 'B', 0x2fc)]
ZONEF = [(f'{n}[{k}]', 'i', 0x190 + 0x10 * j + 4 * k)
         for j, n in enumerate(['player_l', 'player_r', 'player_t', 'player_b', 'death', 'active_l', 'active_r',
                                'active_t', 'active_b']) for k in range(4)]
ZONEF += [('scroll_speed', 'i', 0x220)]
CTYPES = {'i': 'std::int32_t', 'B': 'std::uint8_t'}


def _io(var, fields, buf):
    load, store = [], []
    for name, f, off in fields:
        if f == 'S':
            load.append(f'{{ std::uint64_t a; std::memcpy(&a, {buf} + {off}, 8); {var}.{name} = a ? a - 0x{BASE:x}ull : 0; }}')
            store.append(f'{{ std::uint64_t a = {var}.{name} ? {var}.{name} + 0x{BASE:x}ull : 0; std::memcpy({buf} + {off}, &a, 8); }}')
        else:
            load.append(f'std::memcpy(&{var}.{name}, {buf} + {off}, sizeof({CTYPES[f]}));')
            store.append(f'std::memcpy({buf} + {off}, &{var}.{name}, sizeof({CTYPES[f]}));')
    return '\n        '.join(load), '\n        '.join(store)


def _wrapper():
    pl, ps = _io('p', PLAYF, 'b')
    zl, zs = _io('z', ZONEF, 'b')
    return r'''
#include <cstring>
#include "zone_bounds.hpp"
using namespace s3k_zone_bounds;
struct Log { int n; long long e[32][4]; };
static Log* lg;
static void add(long long a, long long b, long long c, long long d) {
    if (lg->n < 32) { long long* x = lg->e[lg->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; }
    ++lg->n;
}
static void load_p(ZonePlayer& p, const unsigned char* b) { %(pl)s }
static void store_p(const ZonePlayer& p, unsigned char* b) { %(ps)s }
static void load_z(ZoneStatic& z, const unsigned char* b) { %(zl)s }
static void store_z(const ZoneStatic& z, unsigned char* b) { %(zs)s }
struct Eng {
    ZonePlayer* players; int nplay; const int* slots; const int* has_box; const std::int16_t* boxes;
    const std::int16_t* fallback;
    template <class F> void for_each_active_player(F f) {
        add(10, 0x18, %(pc)d, 0);
        for (int k = 0; k < nplay; ++k) f(players[k]);
    }
    std::uint16_t slot_of(ZonePlayer& p) {
        const int k = int(&p - players);
        add(11, k, 0, 0);
        return (std::uint16_t)slots[k];
    }
    BoundsHitbox hitbox_of(ZonePlayer& p) {
        const int k = int(&p - players);
        add(16, k, 0, 0);
        const std::int16_t* b = has_box[k] ? boxes + 4 * k : fallback;
        BoundsHitbox h; h.left = b[0]; h.top = b[1]; h.right = b[2]; h.bottom = b[3];
        return h;
    }
};
extern "C" void run(unsigned char* players, int nplay, const int* slots, const int* has_box, const std::int16_t* boxes,
                    const std::int16_t* fallback, unsigned char* zone, int floor_mode, Log* log) {
    lg = log;
    ZonePlayer pp[4]; ZoneStatic z;
    for (int k = 0; k < nplay; ++k) load_p(pp[k], players + k * %(ps_)d);
    load_z(z, zone);
    Eng e; e.players = pp; e.nplay = nplay; e.slots = slots; e.has_box = has_box; e.boxes = boxes; e.fallback = fallback;
    handle_bounds(z, (std::uint8_t)floor_mode, e);
    for (int k = 0; k < nplay; ++k) store_p(pp[k], players + k * %(ps_)d);
    store_z(z, zone);
}
''' % dict(pl=pl, ps=ps, zl=zl, zs=zs, pc=PLAYER_CLASS, ps_=PLAY_STRIDE)


class Log(ctypes.Structure):
    _fields_ = [('n', ctypes.c_int), ('e', (ctypes.c_longlong * 4) * 32)]


def build_lib(tmp, src_dir=ROOT):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(_wrapper())
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', f'-I{src_dir}',
                    str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    bp, ip, sp = ctypes.POINTER(ctypes.c_ubyte), ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int16)
    dll.run.argtypes = [bp, ctypes.c_int, ip, ip, sp, sp, bp, ctypes.c_int, ctypes.POINTER(Log)]
    dll.run.restype = None
    return dll


def s32(x):
    x &= 0xffffffff
    return x - (1 << 32) if x >> 31 else x


class BoundsEmu:
    def __init__(self, exe):
        data = Path(exe).read_bytes()
        mu = self.mu = Uc(UC_ARCH_X86, UC_MODE_64)
        pe = struct.unpack_from('<I', data, 0x3c)[0]
        count, opt = struct.unpack_from('<H', data, pe + 6)[0], struct.unpack_from('<H', data, pe + 20)[0]
        sections = [struct.unpack_from('<IIII', data, pe + 24 + opt + 40 * k + 8) for k in range(count)]
        lo, hi = CODE
        vsize, sva, rsize, raw = next(s for s in sections if s[1] <= lo - BASE < s[1] + s[0])
        mu.mem_map(lo, hi - lo, UC_PROT_ALL)
        mu.mem_write(lo, data[raw + lo - BASE - sva:raw + hi - BASE - sva])
        for va in (0x142e70000, 0x143db5000, 0x144000000):
            mu.mem_map(va, 0x1000, UC_PROT_ALL)
        for va, size in ((PLAY, 0x10000), (API, 0x1000), (STUBS, 0x1000), (SCENE, 0x4c4000), (ZONE, 0x1000),
                         (PSTATIC, 0x2000), (HITBOX, 0x1000), (DONE, 0x1000), (STACK - 0x10000, 0x20000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        for va, ptr in ((0x142e70150, API), (0x144000210, SCENE), (0x143db5ce0, ZONE), (0x143db5958, PSTATIC)):
            mu.mem_write(va, struct.pack('<Q', ptr))
        for off in API_STUBS:
            mu.mem_write(API + off, struct.pack('<Q', STUBS + off))
        mu.mem_write(STUBS, b'\xc3' * 0x1000)
        mu.mem_write(DONE, b'\xc3')
        mu.mem_write(PSTATIC, struct.pack('<H', PLAYER_CLASS))
        mu.hook_add(UC_HOOK_CODE, self.on_api, begin=STUBS, end=STUBS + 0xfff)

    def on_api(self, mu, address, size, user):
        kind = API_STUBS.get(address - STUBS)
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        ret = 0
        if kind == 'active':
            cls = rcx & 0xffff
            items = [PLAY + PLAY_STRIDE * k for k in range(self.nplay)] if cls == PLAYER_CLASS else []
            cur = struct.unpack('<Q', bytes(mu.mem_read(rdx, 8)))[0]
            if cur == 0:
                self.log.append((10, 0x18, cls, 0))
                nxt = 0
            else:
                nxt = items.index(cur) + 1
            if nxt < len(items):
                mu.mem_write(rdx, struct.pack('<Q', items[nxt]))
                ret = 1
        elif kind == 'slot':
            k = (rcx - PLAY) // PLAY_STRIDE
            self.log.append((11, k, 0, 0))
            ret = self.slots[k]
        elif kind == 'hitbox':
            assert (rcx - PLAY) % PLAY_STRIDE == 0x138 and rdx & 0xff == 0, (hex(rcx), hex(rdx))
            k = (rcx - PLAY) // PLAY_STRIDE
            self.log.append((16, k, 0, 0))
            ret = HITBOX + 8 * k if self.has_box[k] else 0
        mu.reg_write(UC_X86_REG_RAX, ret & 0xffffffffffffffff)

    def run(self, players, nplay, slots, has_box, boxes, fallback, zone, floor_mode):
        mu = self.mu
        self.log, self.nplay, self.slots, self.has_box = [], nplay, slots, has_box
        for k in range(nplay):
            mu.mem_write(PLAY + PLAY_STRIDE * k, bytes(players[k * PLAY_STRIDE:(k + 1) * PLAY_STRIDE]))
        mu.mem_write(HITBOX, struct.pack('<16h', *boxes))
        mu.mem_write(DEFAULT_HITBOX, struct.pack('<4h', *fallback))
        mu.mem_write(ZONE, bytes(zone))
        mu.mem_write(SCENE + 0x4c34ac, bytes([floor_mode]))
        rsp = STACK - 0x100
        mu.mem_write(rsp, struct.pack('<Q', DONE))
        mu.reg_write(UC_X86_REG_RSP, rsp)
        mu.reg_write(UC_X86_REG_RIP, BASE + ENTRY)
        mu.emu_start(BASE + ENTRY, DONE, count=100000)
        out_p = b''.join(bytes(mu.mem_read(PLAY + PLAY_STRIDE * k, PLAY_STRIDE)) for k in range(nplay))
        return out_p, bytes(mu.mem_read(ZONE, ZONE_SIZE)), self.log


def put(buf, fmt, off, v):
    struct.pack_into('<' + fmt, buf, off, v)


def get(buf, fmt, off):
    return struct.unpack_from('<' + fmt, buf, off)[0]


def scenario(r):
    """Random players near random bounds, with values exactly on the comparisons' edges in a part of them."""
    nplay = r.choice([1, 1, 2, 2, 3, 4])
    slots = r.sample(range(4), nplay) if r.random() < 0.4 else list(range(nplay))
    has_box = [r.choice([1, 1, 1, 0]) for _ in range(4)]
    boxes = [r.choice([v, r.randint(-0x8000, 0x7fff)]) for v in (-10, -20, 10, 20) * 4]
    fallback = [r.choice([0, 0, r.randint(-30, 30)]) for _ in range(4)]
    base_x, base_y = r.randint(0x100, 0x3000), r.randint(0x100, 0x800)

    def bound(base):
        return r.choice([s32((base + r.randint(-100, 100)) << 16), s32(((base + r.randint(-100, 100)) << 16) | r.getrandbits(16)),
                         s32(r.getrandbits(32))])

    zone = bytearray(r.getrandbits(8) for _ in range(ZONE_SIZE))
    for k in range(4):
        put(zone, 'i', 0x190 + 4 * k, bound(base_x - 150))
        put(zone, 'i', 0x1a0 + 4 * k, bound(base_x + 150))
        put(zone, 'i', 0x1b0 + 4 * k, bound(base_y - 100))
        put(zone, 'i', 0x1c0 + 4 * k, bound(base_y + 100))
        put(zone, 'i', 0x1d0 + 4 * k, bound(base_y + 100))
        for j in range(4):
            put(zone, 'i', 0x1e0 + 0x10 * j + 4 * k, r.choice([0, 1, 1, 1, r.randint(-2, 3)]))
    put(zone, 'i', 0x220, r.choice([0, 0, r.randint(-0x40000, 0x40000), s32(r.getrandbits(32))]))
    players = bytearray(r.getrandbits(8) for _ in range(PLAY_STRIDE * nplay))
    for k in range(nplay):
        o = PLAY_STRIDE * k
        put(players, 'i', o + 0x8, s32(((base_x + r.randint(-200, 200)) << 16) | r.getrandbits(16)))
        put(players, 'i', o + 0xc, s32(((base_y + r.randint(-150, 150)) << 16) | r.getrandbits(16)))
        for off in (0x18, 0x1c, 0x34):
            put(players, 'i', o + off, r.choice([0, r.randint(-0x80000, 0x80000), s32(r.getrandbits(32))]))
        put(players, 'i', o + 0x50, r.choice([0, 1, 1, r.randint(-2, 3)]))
        st = r.choice(STATES)
        put(players, 'Q', o + 0xf0, BASE + st if st else 0)
        put(players, 'i', o + 0x20c, r.choice([0, 0, 1, r.randint(-2, 3)]))
        put(players, 'i', o + 0x218, r.choice([0, 0, 1]))
        put(players, 'B', o + 0x2fc, r.choice([0, 0, 0, 1, 3]))
    for _ in range(r.choice([0, 1, 1, 2, 3])):   # values exactly on the edges
        k = r.randrange(nplay)
        o = PLAY_STRIDE * k
        i = slots[k] if get(players, 'i', o + 0x20c) == 0 else 0
        box = boxes[4 * k:4 * k + 4] if has_box[k] else fallback
        d = r.choice([-1, 0, 0, 1])
        speed = get(zone, 'i', 0x220)
        pick = r.randrange(7)
        if pick == 0:
            put(players, 'i', o + 0x8, s32(get(zone, 'i', 0x190 + 4 * i) - (box[0] << 16) + d))
        elif pick == 1:
            put(players, 'i', o + 0x8, s32(get(zone, 'i', 0x1a0 + 4 * i) - (box[2] << 16) + d))
        elif pick == 2:
            put(players, 'i', o + 0xc, s32(get(zone, 'i', 0x1b0 + 4 * i) + 0x140000 + d))
        elif pick == 3:
            put(players, 'i', o + 0xc, s32(get(zone, 'i', 0x1c0 + 4 * i) - 0x140000 + d))
        elif pick == 4:
            put(players, 'i', o + 0xc, s32(r.choice([get(zone, 'i', 0x1c0 + 4 * i), get(zone, 'i', 0x1d0 + 4 * i),
                                                     get(zone, 'i', 0x1b0 + 4 * i)]) + d))
        elif pick == 5:   # speeds on the scroll speed
            put(players, 'i', o + r.choice([0x18, 0x34]), s32(speed + d))
        else:   # a sidekick on the edge of its catch range
            vx = get(players, 'i', o + 0x18)
            av = vx if vx >= 0 else -vx
            put(players, 'i', o + 0x20c, 1)
            if r.random() < 0.5:
                put(players, 'i', o + 0x8, s32(get(zone, 'i', 0x190) - speed - av - 0x10000 - (box[0] << 16) + d))
            else:
                put(players, 'i', o + 0x8, s32(get(zone, 'i', 0x1a0) - speed + 0x10000 + av - (box[2] << 16) + d))
    floor_mode = r.choice([0, 0, 0, 2, 2, 1, r.getrandbits(8)])
    return players, nplay, slots, has_box, boxes, fallback, zone, floor_mode


def compare(dll, emu, inputs):
    players, nplay, slots, has_box, boxes, fallback, zone, floor_mode = inputs
    want = emu.run(*inputs)
    bp = (ctypes.c_ubyte * len(players)).from_buffer_copy(players)
    bz = (ctypes.c_ubyte * ZONE_SIZE).from_buffer_copy(zone)
    sl = (ctypes.c_int * 4)(*(slots + [0] * (4 - nplay)))
    hb = (ctypes.c_int * 4)(*has_box)
    bx, fb = (ctypes.c_int16 * 16)(*boxes), (ctypes.c_int16 * 4)(*fallback)
    log = Log()
    dll.run(bp, nplay, sl, hb, bx, fb, bz, floor_mode, ctypes.byref(log))
    got = (bytes(bp), bytes(bz), [tuple(log.e[k][j] for j in range(4)) for k in range(min(log.n, 32))])
    want = (want[0], want[1], want[2][:32])
    diffs = []
    for name, a, b in zip(('players', 'zone', 'calls'), want, got):
        if a != b:
            if isinstance(a, bytes):
                diffs.append(f'{name} bytes {[hex(k) for k in range(len(a)) if a[k] != b[k]][:12]}')
            else:
                diffs.append(f'{name}: original {a} core {b}')
    return diffs


def main(exe, iterations=20000, src_dir=ROOT, quiet=False, seed=1):
    r = random.Random(seed)
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp, src_dir)
        emu = BoundsEmu(exe)
        bad = 0
        for it in range(iterations):
            diffs = compare(dll, emu, scenario(r))
            if diffs:
                bad += 1
                if not quiet and bad <= 8:
                    print(f'#{it}:', '; '.join(diffs))
        if not quiet:
            print(f'{iterations - bad}/{iterations} identical')
        return bad


if __name__ == '__main__':
    sys.exit(1 if main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000) else 0)
