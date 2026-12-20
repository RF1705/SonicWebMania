#!/usr/bin/env python3
"""Differential test of camera.hpp against the original Camera object.

Runs the Camera routines of your local SonicOrigins.exe in the Unicorn emulator, each on its own:
the screen placement 0x1c1820 and 0x1c1b30, the moving bounds 0x1c2770 and 0x1c29b0, the states
0x1c2170, 0x1c21d0, 0x1c2280, 0x1c2560 and 0x1c2630, LateUpdate 0x1c1e40 (with the original slot
runner running the real states), Create 0x1c1c80, StageLoad 0x1c20c0, StaticUpdate 0x1c2720,
ShakeScreen 0x1c1f30 and SetTargetEntity 0x1c2000. The engine API they use (AddCamera, the screen
count, ResetEntitySlot, the entity loops and their break) is stubbed and logged. Random cameras,
targets, screens, zone bounds, Camera statics, scene flags and controller input are compared byte by
byte with the core: the camera and target entities, all four screens, the Zone and Camera statics and
every API call.

    python3 diff_camera.py /path/to/SonicOrigins.exe [iterations]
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

ROOT = Path(__file__).resolve().parent
BASE = 0x140000000
CODE = (0x140001000, 0x140400000)
ENTRIES = [0x1c1820, 0x1c1b30, 0x1c2770, 0x1c29b0, 0x1c2170, 0x1c21d0, 0x1c2280, 0x1c2560, 0x1c2630, 0x1c1e40,
           0x1c1c80, 0x1c20c0, 0x1c2720, 0x1c1f30, 0x1c2000]
STATES = [0, 0x1c2170, 0x1c21d0, 0x1c2280, 0x1c2560, 0x1c2630]
CAM, TGT, API, STUBS, SETTINGS, SCREENS = 0x300000000, 0x300010000, 0x310000000, 0x320000000, 0x321000000, 0x330000000
SCENE, ZONE, CSTATIC, PSTATIC, CTRL, DONE = 0x340000000, 0x350000000, 0x351000000, 0x352000000, 0x353000000, 0x360000000
STACK = 0x7ff00000
SCREEN_STRIDE, SCREEN_FIELDS = 0x96030, 0x96000
API_STUBS = {0x18: 'active', 0x20: 'all', 0x28: 'break', 0x68: 'reset', 0xe8: 'addcam', 0xf0: 'count'}
CAM_SIZE, TGT_SIZE, ZONE_SIZE, STATIC_SIZE = 0x110, 0x40, 0x1d0, 0x14
# (name, struct format, offset) of the camera entity; S: a state callback, T: the target pointer
CAMF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('vx', 'i', 0x18), ('vy', 'i', 0x1c), ('active', 'B', 0x54),
        ('state.callback', 'S', 0x60), ('state.timer', 'i', 0x68), ('state.priority', 'B', 0x6f), ('target', 'T', 0x70),
        ('screen', 'i', 0x78)]
for _i, _n in enumerate(['center_x', 'center_y', 'target_move_x', 'target_move_y', 'last_x', 'last_y', 'shake_x',
                         'shake_y', 'shake_period_x', 'shake_period_y', 'shake_timer_x', 'shake_timer_y', 'look_x',
                         'look_y', 'offset_x', 'offset_y', 'offset_y_hold', 'center_offset_y', 'adjust_y']):
    CAMF.append((_n, 'i', 0x7c + 4 * _i))
for _i, _n in enumerate(['bound_speed_h', 'bound_speed_v', 'bound_speed_h_reset', 'bound_speed_v_reset', 'bound_l',
                         'bound_r', 'bound_t', 'bound_b', 'bound_b_step']):
    CAMF.append((_n, 'i', 0xe4 + 4 * _i))
TGTF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('vx', 'i', 0x18), ('vy', 'i', 0x1c), ('class_id', 'H', 0x3e)]
ZONEF = [('timer', 'i', 0x14c)] + [(f'{n}[{k}]', 'i', 0x150 + 0x10 * j + 4 * k)
                                    for j, n in enumerate(['camera_l', 'camera_r', 'camera_t', 'camera_b', 'player_l',
                                                           'player_r', 'player_t', 'player_b']) for k in range(4)]
STATICF = [('class_id', 'H', 0), ('max_x', 'i', 4), ('max_y', 'i', 8), ('default_x', 'i', 0xc), ('default_y', 'i', 0x10)]
CTYPES = {'i': 'std::int32_t', 'H': 'std::uint16_t', 'B': 'std::uint8_t'}


def _io(var, fields, buf):
    load, store = [], []
    for name, f, off in fields:
        if f == 'S':
            load.append(f'{{ std::uint64_t a; std::memcpy(&a, {buf} + {off}, 8); {var}.{name} = a ? a - 0x{BASE:x}ull : 0; }}')
            store.append(f'{{ std::uint64_t a = {var}.{name} ? {var}.{name} + 0x{BASE:x}ull : 0; std::memcpy({buf} + {off}, &a, 8); }}')
        elif f == 'T':
            load.append(f'{{ std::uint64_t a; std::memcpy(&a, {buf} + {off}, 8); {var}.{name} = a ? &t : nullptr; }}')
            store.append(f'{{ std::uint64_t a = {var}.{name} ? 0x{TGT:x}ull : 0; std::memcpy({buf} + {off}, &a, 8); }}')
        else:
            load.append(f'std::memcpy(&{var}.{name}, {buf} + {off}, sizeof({CTYPES[f]}));')
            store.append(f'std::memcpy({buf} + {off}, &{var}.{name}, sizeof({CTYPES[f]}));')
    return load, store


def _wrapper():
    cl, cs = _io('c', CAMF, 'cam')
    tl, ts = _io('t', TGTF, 'tgt')
    zl, zs = _io('z', ZONEF, 'zone')
    sl, ss = _io('st', STATICF, 'stat')
    return r'''
#include <cstring>
#include "camera.hpp"
using namespace s3k_camera;
struct Log { int n; long long e[64][5]; };
static Log* lg;
static void add(long long a, long long b, long long c, long long d, long long e) {
    if (lg->n < 64) { long long* x = lg->e[lg->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; x[4]=e; }
    ++lg->n;
}
struct Eng {
    CameraScreen* screens; CameraZone* z; CameraStatic* st; CameraInput in; int count;
    void run_state(CameraEntity& c, std::uint64_t cb) {
        CameraScreen& s = screens[c.screen];
        switch (cb) {
        case kStateCenter: state_center(c, s); break;
        case kStateFollowX: state_follow_x(c, s, *z, *st); break;
        case kStateFollowXY: state_follow_xy(c, s, *z, *st); break;
        case kStateFollowY: state_follow_y(c, s, *z, *st); break;
        case kStateMapView: state_map_view(c, s, *z, in); break;
        default: add(99, (long long)cb, 0, 0, 0);
        }
    }
    void add_camera(CameraEntity&, std::int32_t x, std::int32_t y) { add(1, x, y, 0, 0); }
    std::int32_t screen_count() { add(2, 12, 0, 0, 0); return count; }
    void reset_entity_slot(std::uint16_t s, std::uint16_t cls, std::int32_t d) { add(3, s, cls, d, 0); }
};
extern "C" void run(int which, unsigned char* cam, unsigned char* tgt, std::int32_t* scr, unsigned char* zone,
                    unsigned char* stat, const int* m, Log* log) {
    lg = log;
    CameraEntity c; CameraTarget t; CameraZone z; CameraStatic st;
    %(load)s
    CameraScreen screens[4];
    for (int i = 0; i < 4; ++i) {
        std::int32_t* p = scr + 6 * i;
        screens[i].x = p[0]; screens[i].y = p[1]; screens[i].w = p[2]; screens[i].h = p[3];
        screens[i].cx = p[4]; screens[i].cy = p[5];
    }
    Eng e; e.screens = screens; e.z = &z; e.st = &st; e.count = m[6];
    e.in.up = m[7]; e.in.down = m[8]; e.in.left = m[9]; e.in.right = m[10]; e.in.a = m[11];
    CameraScreen& s = screens[c.screen & 3];
    switch (which) {
    case 0: update_screen(c, s); break;
    case 1: update_screen_zone(c, s, z); break;
    case 2: handle_h_bounds(c, s, z); break;
    case 3: handle_v_bounds(c, s, z); break;
    case 4: state_center(c, s); break;
    case 5: state_follow_x(c, s, z, st); break;
    case 6: state_follow_xy(c, s, z, st); break;
    case 7: state_follow_y(c, s, z, st); break;
    case 8: state_map_view(c, s, z, e.in); break;
    case 9: late_update(c, s, e); break;
    case 10: create(c, m[0], screens, z, st, m[1] == 1, m[2], m[3] != 0, (std::uint16_t)m[4], e); break;
    case 11: stage_load(st, (std::uint32_t)m[5], e); break;
    case 12: static_update(st, (std::uint32_t)m[5]); break;
    case 13:   // ShakeScreen: the loop meets this camera, which takes it if its screen matches
        if (c.screen == m[0]) { shake(c, m[12], m[13], m[14], m[15]); add(4, 0, 0, 0, 0); }
        break;
    case 14:
        if (c.screen == m[0]) { set_target(c, &t); add(4, 0, 0, 0, 0); }
        break;
    }
    %(store)s
    for (int i = 0; i < 4; ++i) {
        std::int32_t* p = scr + 6 * i;
        p[0] = screens[i].x; p[1] = screens[i].y; p[2] = screens[i].w; p[3] = screens[i].h;
        p[4] = screens[i].cx; p[5] = screens[i].cy;
    }
}
''' % dict(load='\n    '.join(cl + tl + zl + sl), store='\n    '.join(cs + ts + zs + ss))


class Log(ctypes.Structure):
    _fields_ = [('n', ctypes.c_int), ('e', (ctypes.c_longlong * 5) * 64)]


def build_lib(tmp, src_dir=ROOT):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(_wrapper())
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', f'-I{src_dir}',
                    str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    bp, ip = ctypes.POINTER(ctypes.c_ubyte), ctypes.POINTER(ctypes.c_int)
    dll.run.argtypes = [ctypes.c_int, bp, bp, ip, bp, bp, ip, ctypes.POINTER(Log)]
    return dll


def s32(x):
    x &= 0xffffffff
    return x - (1 << 32) if x >> 31 else x


class CameraEmu:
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
        for va in (0x142e70000, 0x142e8c000, 0x143db5000, 0x144000000):
            mu.mem_map(va, 0x1000, UC_PROT_ALL)
        for va, size in ((CAM, 0x1000), (TGT, 0x1000), (API, 0x1000), (STUBS, 0x1000), (SETTINGS, 0x1000),
                         (SCREENS, 0x260000), (SCENE, 0x4c4000), (ZONE, 0x1000), (CSTATIC, 0x1000), (PSTATIC, 0x1000),
                         (CTRL, 0x1000), (DONE, 0x1000), (STACK - 0x10000, 0x20000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        for va, ptr in ((0x142e70150, API), (0x142e70188, SETTINGS), (0x142e70190, SCREENS), (0x142e70198, CTRL),
                        (0x144000210, SCENE), (0x143db5ce0, ZONE), (0x143db53c0, CSTATIC)):
            mu.mem_write(va, struct.pack('<Q', ptr))
        for off in API_STUBS:
            mu.mem_write(API + off, struct.pack('<Q', STUBS + off))
        mu.mem_write(STUBS, b'\xc3' * 0x1000)
        mu.mem_write(DONE, b'\xc3')
        mu.hook_add(UC_HOOK_CODE, self.on_api, begin=STUBS, end=STUBS + 0xfff)

    def on_api(self, mu, address, size, user):
        kind = API_STUBS.get(address - STUBS)
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        r8, r9 = mu.reg_read(UC_X86_REG_R8), mu.reg_read(UC_X86_REG_R9)
        ret = 0
        if kind in ('active', 'all'):   # the loop yields this camera once
            cur = struct.unpack('<Q', bytes(mu.mem_read(rdx, 8)))[0]
            if cur == 0:
                mu.mem_write(rdx, struct.pack('<Q', CAM))
                ret = 1
        elif kind == 'break':
            self.log.append((4, 0, 0, 0, 0))
        elif kind == 'reset':
            self.log.append((3, rcx & 0xffff, rdx & 0xffff, s32(r8), 0))
        elif kind == 'addcam':
            assert rcx == CAM + 0x7c and r9 & 0xff == 0, (hex(rcx), r9)
            self.log.append((1, s32(rdx), s32(r8), 0, 0))
        elif kind == 'count':
            self.log.append((2, rcx & 0xffffffff, 0, 0, 0))
            ret = self.count
        mu.reg_write(UC_X86_REG_RAX, ret & 0xffffffffffffffff)

    def run(self, which, cam, tgt, scr, zone, stat, m):
        mu = self.mu
        self.log, self.count = [], m[6]
        mu.mem_write(CAM, bytes(cam))
        mu.mem_write(TGT, bytes(tgt))
        for i in range(4):
            mu.mem_write(SCREENS + i * SCREEN_STRIDE + SCREEN_FIELDS, struct.pack('<6i', *scr[6 * i:6 * i + 6]))
        mu.mem_write(ZONE, bytes(zone))
        mu.mem_write(CSTATIC, bytes(stat))
        mu.mem_write(SETTINGS + 0x2c, struct.pack('<i', m[1]))
        mu.mem_write(SCENE + 0x4c33f0, struct.pack('<I', m[5] & 0xffffffff))
        mu.mem_write(SCENE + 0x4c3410, struct.pack('<i', m[2]))
        mu.mem_write(PSTATIC, struct.pack('<H', m[4]))
        mu.mem_write(0x143db5958, struct.pack('<Q', PSTATIC if m[3] else 0))
        mu.mem_write(CTRL + 0x90, struct.pack('<i', m[7]) + b'\0' * 8 + struct.pack('<i', m[8]) + b'\0' * 8 +
                     struct.pack('<i', m[9]) + b'\0' * 8 + struct.pack('<i', m[10]) + b'\0' * 8 + struct.pack('<i', m[11]))
        rsp = STACK - 0x100
        mu.mem_write(rsp, struct.pack('<Q', DONE))
        mu.mem_write(rsp + 0x28, struct.pack('<i', m[15]))   # ShakeScreen's fifth argument
        mu.reg_write(UC_X86_REG_RSP, rsp)
        mu.reg_write(UC_X86_REG_RCX, CAM)
        mu.reg_write(UC_X86_REG_RDX, m[0] & 0xffffffffffffffff)
        if which == 13:
            mu.reg_write(UC_X86_REG_RCX, m[0] & 0xffffffff)
            mu.reg_write(UC_X86_REG_RDX, m[12] & 0xffffffff)
            mu.reg_write(UC_X86_REG_R8, m[13] & 0xffffffff)
            mu.reg_write(UC_X86_REG_R9, m[14] & 0xffffffff)
        if which == 14:
            mu.reg_write(UC_X86_REG_RCX, m[0] & 0xffffffff)
            mu.reg_write(UC_X86_REG_RDX, TGT)
        mu.reg_write(UC_X86_REG_RIP, BASE + ENTRIES[which])
        mu.emu_start(BASE + ENTRIES[which], DONE, count=200000)
        out_scr = []
        for i in range(4):
            out_scr += struct.unpack('<6i', bytes(mu.mem_read(SCREENS + i * SCREEN_STRIDE + SCREEN_FIELDS, 24)))
        return (bytes(mu.mem_read(CAM, CAM_SIZE)), bytes(mu.mem_read(TGT, TGT_SIZE)), out_scr,
                bytes(mu.mem_read(ZONE, ZONE_SIZE)), bytes(mu.mem_read(CSTATIC, STATIC_SIZE)), self.log)


def put(buf, fmt, off, v):
    struct.pack_into('<' + fmt, buf, off, v)


def rnd_px(r):
    return r.choice([r.randint(-64, 64), r.randint(0, 0x2000), r.randint(-0x8000, 0x7fff), s32(r.getrandbits(32))])


def scenario(r, which):
    """Random inputs: a camera, its target, four screens, the zone and Camera statics, misc values."""
    cam = bytearray(r.getrandbits(8) for _ in range(CAM_SIZE))
    tgt = bytearray(r.getrandbits(8) for _ in range(TGT_SIZE))
    screen = r.randrange(4)
    near = r.random() < 0.7
    base_x, base_y = r.randint(0, 0x2000), r.randint(0, 0x800)

    def fixed(px):
        return s32((px << 16) | r.getrandbits(16)) if r.random() < 0.9 else s32(r.getrandbits(32))

    # The screen centers stay above 1px: below, the follow speed's divisor is 0 and the original faults.
    cx, cy = r.choice([(212, 120), (160, 112), (200, 120), (r.randint(2, 400), r.randint(2, 300))])
    w, h = (2 * cx, 2 * cy) if r.random() < 0.8 else (r.randint(0, 800), r.randint(0, 600))
    put(cam, 'i', 0x8, fixed(base_x + r.randint(-40, 40)) if near else s32(r.getrandbits(32)))
    put(cam, 'i', 0xc, fixed(base_y + r.randint(-40, 40)) if near else s32(r.getrandbits(32)))
    put(cam, 'i', 0x18, r.choice([0, r.randint(-0x100000, 0x100000), s32(r.getrandbits(32))]))
    put(cam, 'i', 0x1c, r.choice([0, r.randint(-0x100000, 0x100000), s32(r.getrandbits(32))]))
    put(cam, 'B', 0x54, r.choice([0, 1, 2, 2, r.getrandbits(8)]))
    state = r.choice(STATES)
    put(cam, 'Q', 0x60, BASE + state if state else 0)
    put(cam, 'i', 0x68, r.choice([0, 0, 1, 2, r.randint(-5, 50)]))
    put(cam, 'B', 0x6f, r.choice([0, 0, 1, 0xff, r.getrandbits(8)]))
    put(cam, 'Q', 0x70, TGT if r.random() < 0.85 else 0)
    put(cam, 'i', 0x78, screen if r.random() < 0.95 else r.randrange(4))
    for off in (0x84, 0x88):
        put(cam, 'i', off, r.choice([0, 0, r.randint(-0x400000, 0x400000), s32(r.getrandbits(32))]))
    put(cam, 'i', 0x8c, fixed(base_x + r.randint(-40, 40)) if near else s32(r.getrandbits(32)))
    put(cam, 'i', 0x90, fixed(base_y + r.randint(-40, 40)) if near else s32(r.getrandbits(32)))
    for off in (0x94, 0x98):
        put(cam, 'i', off, r.choice([0, 0, r.randint(-8, 8), s32(r.getrandbits(32))]))
    for off in (0x9c, 0xa0, 0xa4, 0xa8):
        put(cam, 'i', off, r.choice([0, 1, 2, r.randint(-3, 10), s32(r.getrandbits(32))]))
    for off in (0xac, 0xb0):
        put(cam, 'i', off, r.choice([0, 0, r.randint(-0x60, 0x60), s32(r.getrandbits(32))]))
    put(cam, 'i', 0xb4, r.choice([0, 0x80000, r.randint(0, 0x200000), s32(r.getrandbits(32))]))
    put(cam, 'i', 0xb8, r.choice([0, 0x200000, r.randint(-0x400000, 0x400000), s32(r.getrandbits(32))]))
    put(cam, 'i', 0xbc, r.choice([0, 0, 1, s32(r.getrandbits(32))]))
    put(cam, 'i', 0xc0, r.choice([0x68, cy, r.randint(0, 300), s32(r.getrandbits(32))]))
    put(cam, 'i', 0xc4, r.choice([0, 0, r.randint(-0x200000, 0x200000), s32(r.getrandbits(32))]))
    for off in (0xe4, 0xe8, 0xec, 0xf0, 0x104):
        put(cam, 'i', off, r.choice([2, 3, r.randint(-5, 20), s32(r.getrandbits(32))]))
    zone = bytearray(r.getrandbits(8) for _ in range(ZONE_SIZE))
    put(zone, 'i', 0x14c, r.choice([r.randint(0, 1000), r.randint(-1000, 0), s32(r.getrandbits(32))]))
    for k in range(4):
        l = base_x - cx + r.randint(-600, 600)
        t = base_y - cy + r.randint(-400, 400)
        vals = [l, l + r.choice([w, w + r.randint(0, 3000), r.randint(-500, 5000)]), t,
                t + r.choice([h, h + r.randint(0, 2000), r.randint(-500, 3000)])]
        for j in range(4):
            put(zone, 'i', 0x150 + 0x10 * j + 4 * k, vals[j] if r.random() < 0.9 else rnd_px(r))
        own = [v + r.choice([0, 0, r.randint(-300, 300)]) for v in vals]   # the camera's own bounds, near the zone's
        if k == screen:
            for j in range(4):
                put(cam, 'i', 0xf4 + 4 * j, own[j] if r.random() < 0.9 else rnd_px(r))
    scr = []
    for k in range(4):
        sx = base_x - cx + r.randint(-300, 300) if near else rnd_px(r)
        sy = base_y - cy + r.randint(-200, 200) if near else rnd_px(r)
        scr += [sx, sy, w, h, cx, cy] if k == screen or r.random() < 0.5 else \
            [rnd_px(r) for _ in range(4)] + [r.randint(2, 0x7fff), r.randint(2, 0x7fff)]
    tx = fixed(base_x + r.choice([r.randint(-20, 20), r.randint(-300, 300)]))
    ty = fixed(base_y + r.choice([r.randint(-20, 20), r.randint(-300, 300)]))
    put(tgt, 'i', 0x8, tx if r.random() < 0.95 else s32(r.getrandbits(32)))
    put(tgt, 'i', 0xc, ty if r.random() < 0.95 else s32(r.getrandbits(32)))
    put(tgt, 'i', 0x18, r.choice([0, r.randint(-0x200000, 0x200000), r.randint(-0x1000000, 0x1000000), s32(r.getrandbits(32))]))
    put(tgt, 'i', 0x1c, r.choice([0, r.randint(-0x200000, 0x200000), r.randint(-0x1000000, 0x1000000), s32(r.getrandbits(32))]))
    player_class = r.randint(1, 40)
    put(tgt, 'H', 0x3e, player_class if r.random() < 0.6 else r.getrandbits(16))
    stat = bytearray(r.getrandbits(8) for _ in range(STATIC_SIZE))
    flags = r.choice([0, 0x20, r.getrandbits(32)])
    dx = s32(((flags & 0x20) | 0x40) << 14)
    put(stat, 'H', 0, r.randint(1, 60))
    put(stat, 'i', 4, r.choice([dx, dx, 0x100000, 0x180000, r.randint(0, 0x200000), s32(r.getrandbits(32))]))
    put(stat, 'i', 8, r.choice([0x180000, 0x180000, r.randint(0, 0x200000), s32(r.getrandbits(32))]))
    put(stat, 'i', 0xc, r.choice([dx, struct.unpack_from('<i', stat, 4)[0], s32(r.getrandbits(32))]))
    put(stat, 'i', 0x10, r.choice([0x180000, struct.unpack_from('<i', stat, 8)[0], s32(r.getrandbits(32))]))
    if r.random() < 0.1:   # speed limits at their usual values, whatever those are (negative ones too)
        for off in (4, 8):
            v = r.randint(-0x300000, 0x300000)
            put(stat, 'i', off, v)
            put(stat, 'i', off + 8, v)
    if r.random() < 0.3:   # values exactly on the comparisons' edges
        sc = struct.unpack_from('<i', cam, 0x78)[0] & 3
        sx, sy, sw, sh, scx, scy = scr[6 * sc:6 * sc + 6]
        pick = r.randrange(8)
        if pick == 0:
            put(cam, 'i', 0xf4, sx)
        elif pick == 1:
            put(cam, 'i', 0xf8, s32(sx + sw))
        elif pick == 2:
            put(cam, 'i', 0x100, s32(sy + sh))
        elif pick == 3:
            put(cam, 'i', 0x100, s32(struct.unpack_from('<i', zone, 0x180 + 4 * sc)[0] + struct.unpack_from('<i', cam, 0x104)[0]))
        elif pick == 4:
            put(cam, 'i', 0xfc, sy)
        elif pick == 5:   # the target on the dead zone's edge
            put(cam, 'i', 0x84, 0)
            put(tgt, 'i', 0x8, s32(struct.unpack_from('<i', cam, 0x8)[0] + r.choice([1, -1]) * struct.unpack_from('<i', cam, 0xb4)[0]))
        elif pick == 6:
            put(cam, 'i', 0x88, 0)
            y = struct.unpack_from('<i', cam, 0xc)[0]
            off, adj = struct.unpack_from('<i', cam, 0xb8)[0], struct.unpack_from('<i', cam, 0xc4)[0]
            put(tgt, 'i', 0xc, s32(y + adj + r.choice([off, -off])))
        else:   # the map view on the screen center
            put(cam, 'i', 0x8, s32((scx << 16) | r.getrandbits(16)))
            put(cam, 'i', 0xc, s32((scy << 16) | r.getrandbits(16)))
    m = [0] * 16
    m[0] = r.choice([screen, screen, r.randrange(4)])
    m[1] = r.choice([0, 0, 0, 1, 2])
    m[2] = r.choice([0, 0, 0, 1, r.getrandbits(8)])
    m[3] = r.choice([0, 1, 1])
    m[4] = player_class
    m[5] = flags
    m[6] = r.choice([0, 1, 2, 4])
    for k in range(7, 12):
        m[k] = r.choice([0, 0, 1, 1, 2])
    m[12], m[13] = r.choice([0, 8, r.randint(-16, 16)]), r.choice([0, 4, r.randint(-16, 16)])
    m[14], m[15] = r.choice([1, 2, r.randint(-2, 10)]), r.choice([1, 2, r.randint(-2, 10)])
    return cam, tgt, scr, zone, stat, m


def compare(dll, emu, which, inputs):
    cam, tgt, scr, zone, stat, m = inputs
    want = emu.run(which, cam, tgt, scr, zone, stat, m)
    bc, bt, bz, bs = (ctypes.c_ubyte * CAM_SIZE).from_buffer_copy(cam), (ctypes.c_ubyte * TGT_SIZE).from_buffer_copy(tgt), \
        (ctypes.c_ubyte * ZONE_SIZE).from_buffer_copy(zone), (ctypes.c_ubyte * STATIC_SIZE).from_buffer_copy(stat)
    sc, mm, log = (ctypes.c_int * 24)(*scr), (ctypes.c_int * 16)(*m), Log()
    dll.run(which, bc, bt, sc, bz, bs, mm, ctypes.byref(log))
    got = (bytes(bc), bytes(bt), list(sc), bytes(bz), bytes(bs),
           [tuple(log.e[k][j] for j in range(5)) for k in range(min(log.n, 64))])
    diffs = []
    for name, a, b in zip(('camera', 'target', 'screens', 'zone', 'static', 'calls'), want, got):
        if a != b:
            if isinstance(a, bytes):
                offs = [hex(k) for k in range(len(a)) if a[k] != b[k]]
                diffs.append(f'{name} bytes {offs[:12]}')
            else:
                diffs.append(f'{name}: original {a} core {b}')
    return diffs


def main(exe, iterations=20000, src_dir=ROOT, quiet=False, seed=1):
    r = random.Random(seed)
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp, src_dir)
        emu = CameraEmu(exe)
        bad = 0
        for it in range(iterations):
            which = it % len(ENTRIES)
            diffs = compare(dll, emu, which, scenario(r, which))
            if diffs:
                bad += 1
                if not quiet and bad <= 5:
                    print(f'#{it} 0x{ENTRIES[which]:x}:', '; '.join(diffs))
        if not quiet:
            print(f'{iterations - bad}/{iterations} identical')
        return bad


if __name__ == '__main__':
    sys.exit(1 if main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000) else 0)
