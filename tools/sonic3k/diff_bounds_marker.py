#!/usr/bin/env python3
"""Differential test of bounds_marker.hpp against the original BoundsMarker object.

Runs the BoundsMarker routines of your local SonicOrigins.exe in the Unicorn emulator, each on its own:
the bounds for one player 0x1bf630, ApplyAllBounds 0x1bfb40, Restore 0x1bfc20, ReleaseLock 0x1c0210,
OpenLock 0x1c03a0, the nearest marker 0x1c0a20, Create 0x1c0530, State_Init 0x1c0d90, State_Apply 0x1c0d00,
State_Restore 0x1c0dd0, the exit check 0x1bfe20, Update 0x1c15a0 and the late update thunk 0x1bf5f0, with the
original slot setter and runner and 0x1df450. The engine API they use (the entity loops, GetEntity,
GetEntitySlot, ResetEntity, API +0x88 and GetTileLayer) is stubbed and logged. Random markers, up to four
players with their cameras and screens, the Zone static, the game mode and the debug flag are compared byte
by byte with the core: every marker, player and camera, the Zone static, every API call and the result.

    python3 diff_bounds_marker.py /path/to/SonicOrigins.exe [iterations]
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
ENTRIES = [0x1bf630, 0x1bfb40, 0x1bfc20, 0x1c0210, 0x1c03a0, 0x1c0a20, 0x1c0530, 0x1c0d90, 0x1c0d00, 0x1c0dd0,
           0x1bfe20, 0x1c15a0, 0x1bf5f0]
STATES = [0, 0x1c0d90, 0x1c0d00, 0x1c0dd0]
PSTATES = [0, 0x1e89e0, 0x1e7bf0, 0x1e7ac0, 0x1e7f80, 0x1ea790, 0x1eb890, 0x1ec280, 0x1ea160, 0x1e63a0]
MARK, PLAY, CAMS, API, STUBS, SETTINGS, SCREENS = (0x300000000, 0x301000000, 0x302000000, 0x310000000, 0x320000000,
                                                  0x321000000, 0x330000000)
SCENE, ZONE, BSTATIC, PSTATIC, DSTATIC, LAYER, DONE = (0x340000000, 0x350000000, 0x351000000, 0x352000000,
                                                       0x353000000, 0x354000000, 0x360000000)
BLANK = PLAY + 0x8000   # GetEntity's answer for a slot no player holds
STACK = 0x7ff00000
SCREEN_STRIDE, SCREEN_FIELDS = 0x96030, 0x96000
MARK_SIZE, MARK_STRIDE, PLAY_SIZE, PLAY_STRIDE, CAM_SIZE, CAM_STRIDE, ZONE_SIZE = 0x1a8, 0x200, 0x300, 0x400, 0x110, 0x200, 0x270
API_STUBS = {0x18: 'active', 0x20: 'all', 0x38: 'get', 0x40: 'slot', 0x60: 'reset', 0x88: 'onscreen', 0x3d8: 'layer'}
PLAYER_CLASS, MARKER_CLASS, DEBUG_CLASS = 7, 23, 41

MARKF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('range_x', 'i', 0x20), ('range_y', 'i', 0x24), ('active', 'B', 0x54),
         ('draw_group', 'B', 0x57), ('visible', 'B', 0x5d), ('state.callback', 'S', 0x60), ('state.timer', 'i', 0x68),
         ('state.priority', 'B', 0x6f), ('type', 'B', 0x90), ('align_from', 'B', 0x91), ('width', 'i', 0x94),
         ('offset', 'i', 0x98), ('restore_spd_x', 'i', 0x9c), ('restore_spd_y', 'i', 0xa0), ('lock_left', 'i', 0xa4),
         ('lock_right', 'i', 0xa8), ('vs_disable', 'i', 0xac), ('deactivated', 'i', 0xb0)]
for _j, _n in enumerate(['saved_death', 'saved_camera_t', 'saved_camera_b', 'saved_camera_l', 'saved_camera_r',
                         'saved_active_t', 'saved_active_b', 'saved_active_l', 'saved_active_r', 'restored', 'locked_l',
                         'locked_r']):
    MARKF += [(f'{_n}[{_k}]', 'i', 0xb4 + 0x10 * _j + 4 * _k) for _k in range(4)]
MARKF += [('has_saved', 'i', 0x174)] + [(f'applied[{_k}]', 'i', 0x178 + 4 * _k) for _k in range(4)]
MARKF += [('destroy_restored', 'i', 0x188), ('on_exit', 'B', 0x18c), ('restore_accel_x', 'i', 0x190),
          ('restore_accel_y', 'i', 0x194), ('was_applied', 'i', 0x198), ('scene_width', 'i', 0x19c),
          ('parameter', 'i', 0x1a0)]
PLAYF = [('x', 'i', 0x8), ('y', 'i', 0xc), ('class_id', 'H', 0x3e), ('state', 'S', 0xf0), ('screen', 'H', 0x196),
         ('sidekick', 'i', 0x20c), ('field_2fc', 'B', 0x2fc)]
CAMF = [('screen', 'i', 0x78), ('bound_l', 'i', 0xf4), ('bound_r', 'i', 0xf8), ('bound_t', 'i', 0xfc), ('bound_b', 'i', 0x100)]
ZONEF = [(f'{n}[{k}]', 'i', 0x150 + 0x10 * j + 4 * k)
         for j, n in enumerate(['camera_l', 'camera_r', 'camera_t', 'camera_b', 'player_l', 'player_r', 'player_t',
                                'player_b', 'death', 'active_l', 'active_r', 'active_t', 'active_b']) for k in range(4)]
ZONEF += [('fg_layer', 'H', 0x244), ('draw_group', 'B', 0x262)]
CTYPES = {'i': 'std::int32_t', 'H': 'std::uint16_t', 'B': 'std::uint8_t'}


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
    ml, ms = _io('m', MARKF, 'b')
    pl, ps = _io('p', PLAYF, 'b')
    cl, cs = _io('c', CAMF, 'b')
    zl, zs = _io('z', ZONEF, 'b')
    return r'''
#include <cstring>
#include "bounds_marker.hpp"
using namespace s3k_bounds;
struct Log { int n; long long e[96][4]; };
static Log* lg;
static void add(long long a, long long b, long long c, long long d) {
    if (lg->n < 96) { long long* x = lg->e[lg->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; }
    ++lg->n;
}
static void load_m(BoundsMarker& m, const unsigned char* b) { %(ml)s }
static void store_m(const BoundsMarker& m, unsigned char* b) { %(ms)s }
static void load_p(BoundsPlayer& p, const unsigned char* b) { %(pl)s }
static void store_p(const BoundsPlayer& p, unsigned char* b) { %(ps)s }
static void load_c(BoundsCamera& c, const unsigned char* b) { %(cl)s }
static void store_c(const BoundsCamera& c, unsigned char* b) { %(cs)s }
static void load_z(BoundsZone& z, const unsigned char* b) { %(zl)s }
static void store_z(const BoundsZone& z, unsigned char* b) { %(zs)s }
struct Eng {
    BoundsMarker* marks; int nmark;
    BoundsPlayer* players; int nplay; const int* slots; BoundsPlayer blank;
    BoundsZone* z; const CameraScreen* screens; int layer_w;
    int mark_index(const BoundsMarker& m) { return int(&m - marks); }
    template <class F> void for_each_player(F f) {
        add(10, 0x20, %(pc)d, 0);
        for (int k = 0; k < nplay; ++k) f(players[k]);
    }
    template <class F> void for_each_marker(bool active, F f) {
        add(10, active ? 0x18 : 0x20, %(mc)d, 0);
        for (int k = 0; k < nmark; ++k) f(marks[k]);
    }
    std::uint16_t slot_of(BoundsPlayer& p) {
        int k = int(&p - players);
        add(11, k, 0, 0);
        return (std::uint16_t)slots[k];
    }
    BoundsPlayer* player_at(std::uint16_t slot) {
        add(12, slot, 0, 0);
        for (int k = 0; k < nplay; ++k) if (slots[k] == slot) return &players[k];
        return &blank;
    }
    void check_on_screen(BoundsMarker& m) { add(13, mark_index(m), 0, 0); }
    void destroy(BoundsMarker& m) { add(14, mark_index(m), 0, 0); }
    std::int32_t layer_width(std::uint16_t layer) { add(15, layer, 0, 0); return layer_w; }
    void run_state(BoundsMarker& m, std::uint64_t cb) {
        switch (cb) {
        case kStateInit: state_init(m); break;
        case kStateApply: state_apply(m, *z, screens, %(pc)d, *this); break;
        case kStateRestore: state_restore(m, *z, screens, *this); break;
        default: add(99, (long long)cb, 0, 0);
        }
    }
};
extern "C" long long run(int which, unsigned char* marks, int nmark, unsigned char* players, int nplay, const int* slots,
                         const int* cam_of, unsigned char* cams, unsigned char* zone, const std::int32_t* scr,
                         const int* m, Log* log) {
    lg = log;
    BoundsMarker mk[4]; BoundsPlayer pp[4]; BoundsCamera cc[4]; BoundsZone z;
    for (int k = 0; k < nmark; ++k) load_m(mk[k], marks + k * %(ms_)d);
    for (int k = 0; k < 4; ++k) load_c(cc[k], cams + k * %(cs_)d);
    for (int k = 0; k < nplay; ++k) { load_p(pp[k], players + k * %(ps_)d); pp[k].camera = cam_of[k] >= 0 ? &cc[cam_of[k]] : nullptr; }
    load_z(z, zone);
    CameraScreen screens[4];
    for (int i = 0; i < 4; ++i) {
        const std::int32_t* q = scr + 6 * i;
        screens[i].x = q[0]; screens[i].y = q[1]; screens[i].w = q[2]; screens[i].h = q[3]; screens[i].cx = q[4]; screens[i].cy = q[5];
    }
    Eng e; e.marks = mk; e.nmark = nmark; e.players = pp; e.nplay = nplay; e.slots = slots; e.z = &z; e.screens = screens;
    e.layer_w = m[5];
    long long result = 0;
    BoundsMarker& t = mk[0];
    switch (which) {
    case 0: apply(t, pp[m[0]], m[1] != 0, z, screens, %(pc)d, e); break;
    case 1: apply_all(pp[m[0]], m[1] != 0, z, screens, %(pc)d, %(dc)d, e); break;
    case 2: restore(t, m[1] != 0, z, e); break;
    case 3: release_lock(t, (std::uint8_t)m[1], z, e); break;
    case 4: open_lock(t, (std::uint8_t)m[1], z, e); break;
    case 5: {
        if (m[0] < 0) { result = -1; break; }
        BoundsMarker* n = nearest(pp[m[0]].x, e);
        result = n ? e.mark_index(*n) : -1;
        break;
    }
    case 6: create(t, z, screens, m[2] == 1, m[3], e); break;
    case 7: state_init(t); break;
    case 8: state_apply(t, z, screens, %(pc)d, e); break;
    case 9: state_restore(t, z, screens, e); break;
    case 10: check_exit(t, z, screens, m[4], e); break;
    case 11: update(t, z, screens, m[6] != 0, m[4], e); break;
    case 12: late_update(t, e); break;
    }
    for (int k = 0; k < nmark; ++k) store_m(mk[k], marks + k * %(ms_)d);
    for (int k = 0; k < 4; ++k) store_c(cc[k], cams + k * %(cs_)d);
    for (int k = 0; k < nplay; ++k) store_p(pp[k], players + k * %(ps_)d);
    store_z(z, zone);
    return result;
}
''' % dict(ml=ml, ms=ms, pl=pl, ps=ps, cl=cl, cs=cs, zl=zl, zs=zs, pc=PLAYER_CLASS, mc=MARKER_CLASS, dc=DEBUG_CLASS,
           ms_=MARK_STRIDE, cs_=CAM_STRIDE, ps_=PLAY_STRIDE)


class Log(ctypes.Structure):
    _fields_ = [('n', ctypes.c_int), ('e', (ctypes.c_longlong * 4) * 96)]


def build_lib(tmp, src_dir=ROOT):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(_wrapper())
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', f'-I{src_dir}',
                    str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    bp, ip = ctypes.POINTER(ctypes.c_ubyte), ctypes.POINTER(ctypes.c_int)
    dll.run.argtypes = [ctypes.c_int, bp, ctypes.c_int, bp, ctypes.c_int, ip, ip, bp, bp, ip, ip, ctypes.POINTER(Log)]
    dll.run.restype = ctypes.c_longlong
    return dll


def s32(x):
    x &= 0xffffffff
    return x - (1 << 32) if x >> 31 else x


class MarkerEmu:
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
        for va, size in ((MARK, 0x10000), (PLAY, 0x10000), (CAMS, 0x1000), (API, 0x1000), (STUBS, 0x1000),
                         (SETTINGS, 0x1000), (SCREENS, 0x260000), (SCENE, 0x1000), (ZONE, 0x1000), (BSTATIC, 0x1000),
                         (PSTATIC, 0x2000), (DSTATIC, 0x3000), (LAYER, 0x1000), (DONE, 0x1000), (STACK - 0x10000, 0x20000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        for va, ptr in ((0x142e70150, API), (0x142e70188, SETTINGS), (0x142e70190, SCREENS), (0x144000210, SCENE),
                        (0x143db5ce0, ZONE), (0x143db5368, BSTATIC), (0x143db5958, PSTATIC), (0x143db54c8, DSTATIC)):
            mu.mem_write(va, struct.pack('<Q', ptr))
        for off in API_STUBS:
            mu.mem_write(API + off, struct.pack('<Q', STUBS + off))
        mu.mem_write(STUBS, b'\xc3' * 0x1000)
        mu.mem_write(DONE, b'\xc3')
        mu.mem_write(BSTATIC, struct.pack('<H', MARKER_CLASS))
        mu.mem_write(DSTATIC, struct.pack('<H', DEBUG_CLASS))
        mu.hook_add(UC_HOOK_CODE, self.on_api, begin=STUBS, end=STUBS + 0xfff)

    def on_api(self, mu, address, size, user):
        kind = API_STUBS.get(address - STUBS)
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        ret = 0
        if kind in ('active', 'all'):
            cls = rcx & 0xffff
            items = ([PLAY + PLAY_STRIDE * k for k in range(self.nplay)] if cls == PLAYER_CLASS else
                     [MARK + MARK_STRIDE * k for k in range(self.nmark)] if cls == MARKER_CLASS else [])
            cur = struct.unpack('<Q', bytes(mu.mem_read(rdx, 8)))[0]
            if cur == 0:
                self.log.append((10, 0x18 if kind == 'active' else 0x20, cls, 0))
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
        elif kind == 'get':
            slot = rcx & 0xffff
            self.log.append((12, slot, 0, 0))
            ret = next((PLAY + PLAY_STRIDE * k for k in range(self.nplay) if self.slots[k] == slot), BLANK)
        elif kind == 'onscreen':
            assert (rcx - MARK) % MARK_STRIDE == 8 and rdx == rcx + 0x18, (hex(rcx), hex(rdx))
            self.log.append((13, (rcx - MARK) // MARK_STRIDE, 0, 0))
        elif kind == 'reset':
            assert rdx & 0xffff == 0 and mu.reg_read(UC_X86_REG_R8) == 0
            self.log.append((14, (rcx - MARK) // MARK_STRIDE, 0, 0))
        elif kind == 'layer':
            self.log.append((15, rcx & 0xffff, 0, 0))
            ret = LAYER
        mu.reg_write(UC_X86_REG_RAX, ret & 0xffffffffffffffff)

    def run(self, which, marks, nmark, players, nplay, slots, cam_of, cams, zone, scr, m):
        mu = self.mu
        self.log, self.nmark, self.nplay, self.slots = [], nmark, nplay, slots
        for k in range(nmark):
            mu.mem_write(MARK + MARK_STRIDE * k, bytes(marks[k * MARK_STRIDE:(k + 1) * MARK_STRIDE]))
        for k in range(4):
            mu.mem_write(CAMS + CAM_STRIDE * k, bytes(cams[k * CAM_STRIDE:(k + 1) * CAM_STRIDE]))
        for k in range(nplay):
            buf = bytearray(players[k * PLAY_STRIDE:(k + 1) * PLAY_STRIDE])
            struct.pack_into('<Q', buf, 0x130, CAMS + CAM_STRIDE * cam_of[k] if cam_of[k] >= 0 else 0)
            mu.mem_write(PLAY + PLAY_STRIDE * k, bytes(buf))
        mu.mem_write(BLANK, bytes(PLAY_SIZE))
        for i in range(4):
            mu.mem_write(SCREENS + i * SCREEN_STRIDE + SCREEN_FIELDS, struct.pack('<6i', *scr[6 * i:6 * i + 6]))
        mu.mem_write(ZONE, bytes(zone))
        mu.mem_write(SETTINGS, struct.pack('<Q', MARK))   # SceneInfo->entity, for the late update thunk
        mu.mem_write(SETTINGS + 0x2c, struct.pack('<i', m[2]))
        mu.mem_write(SCENE, struct.pack('<i', m[3]))
        mu.mem_write(PSTATIC, struct.pack('<H', PLAYER_CLASS))
        mu.mem_write(PSTATIC + 0x1170, struct.pack('<i', m[4]))
        mu.mem_write(LAYER + 8, struct.pack('<H', m[5] & 0xffff))
        mu.mem_write(DSTATIC + 0x2230, bytes([m[6] & 0xff]))
        rsp = STACK - 0x100
        mu.mem_write(rsp, struct.pack('<Q', DONE))
        mu.reg_write(UC_X86_REG_RSP, rsp)
        rcx, rdx, r8 = MARK, m[1], 0
        if which in (0,):
            rdx, r8 = PLAY + PLAY_STRIDE * m[0], m[1]
        elif which == 1:
            rcx, rdx = PLAY + PLAY_STRIDE * m[0], m[1]
        elif which == 5:
            rcx = PLAY + PLAY_STRIDE * m[0] if m[0] >= 0 else 0
        mu.reg_write(UC_X86_REG_RCX, rcx)
        mu.reg_write(UC_X86_REG_RDX, rdx & 0xffffffffffffffff)
        mu.reg_write(UC_X86_REG_R8, r8 & 0xffffffffffffffff)
        mu.reg_write(UC_X86_REG_R9, 0)
        mu.reg_write(UC_X86_REG_RIP, BASE + ENTRIES[which])
        mu.emu_start(BASE + ENTRIES[which], DONE, count=400000)
        rax = mu.reg_read(UC_X86_REG_RAX)
        result = 0
        if which == 5:
            result = -1 if rax == 0 else (rax - MARK) // MARK_STRIDE
        out_m = b''.join(bytes(mu.mem_read(MARK + MARK_STRIDE * k, MARK_STRIDE)) for k in range(nmark))
        out_p = b''.join(bytes(mu.mem_read(PLAY + PLAY_STRIDE * k, PLAY_STRIDE)) for k in range(nplay))
        out_c = b''.join(bytes(mu.mem_read(CAMS + CAM_STRIDE * k, CAM_STRIDE)) for k in range(4))
        return out_m, out_p, out_c, bytes(mu.mem_read(ZONE, ZONE_SIZE)), self.log, result


def put(buf, fmt, off, v):
    struct.pack_into('<' + fmt, buf, off, v)


def scenario(r, which):
    """Random inputs: markers, players with cameras and screens, the Zone static and misc values."""
    nmark = r.choice([1, 1, 2, 3, 4])
    nplay = r.choice([1, 1, 2, 2, 3, 4])
    slots = r.sample(range(4), nplay) if r.random() < 0.4 else list(range(nplay))
    base_x, base_y = r.randint(0x100, 0x3000), r.randint(0x100, 0x800)

    def fixed(px):
        return s32((px << 16) | r.getrandbits(16)) if r.random() < 0.9 else s32(r.getrandbits(32))

    def bound():
        return r.choice([r.randint(-0x100, 0x4000), r.randint(0, 0x800), s32(r.getrandbits(32))])

    scr = []
    for k in range(4):
        cx, cy = r.choice([(212, 120), (160, 112), (r.randint(0, 400), r.randint(0, 300))])
        w, h = (2 * cx, 2 * cy) if r.random() < 0.8 else (r.randint(-10, 800), r.randint(-10, 600))
        sx = base_x - cx + r.randint(-400, 400) if r.random() < 0.85 else bound()
        sy = base_y - cy + r.randint(-300, 300) if r.random() < 0.85 else bound()
        scr += [sx, sy, w, h, cx, cy]
    marks = bytearray(r.getrandbits(8) for _ in range(MARK_STRIDE * nmark))
    for k in range(nmark):
        o = MARK_STRIDE * k
        put(marks, 'i', o + 0x8, fixed(base_x + r.randint(-500, 500)))
        put(marks, 'i', o + 0xc, fixed(base_y + r.randint(-300, 300)))
        put(marks, 'i', o + 0x20, r.choice([r.randint(0, 0x2000000), s32(r.getrandbits(32))]))
        put(marks, 'i', o + 0x24, r.choice([r.randint(0, 0x2000000), s32(r.getrandbits(32))]))
        put(marks, 'B', o + 0x54, r.choice([2, 2, 4, 5, r.getrandbits(8)]))
        state = r.choice(STATES)
        put(marks, 'Q', o + 0x60, BASE + state if state else 0)
        put(marks, 'i', o + 0x68, r.choice([0, 0, 1, r.randint(-5, 50)]))
        put(marks, 'B', o + 0x6f, r.choice([0, 0, 1, 0xff, r.getrandbits(8)]))
        put(marks, 'B', o + 0x90, r.choice([0, 1, 2, 3, r.randint(0, 5)]))
        put(marks, 'B', o + 0x91, r.choice([0, 1, 2, r.randint(0, 5)]))
        put(marks, 'i', o + 0x94, r.choice([r.randint(0, 0x8000000), r.randint(-3, 3000), s32(r.getrandbits(32))]))
        put(marks, 'i', o + 0x98, r.choice([0, r.randint(-100, 1100), s32(r.getrandbits(32))]))
        for off in (0x9c, 0xa0, 0x190, 0x194):
            put(marks, 'i', o + off, r.choice([0, r.randint(-0x80000, 0x80000), s32(r.getrandbits(32))]))
        for off in (0xa4, 0xa8):
            put(marks, 'i', o + off, r.choice([0, 0, 1, 2, 3, r.randint(-1, 5)]))
        for off in (0xac, 0xb0, 0x174, 0x188, 0x198):
            put(marks, 'i', o + off, r.choice([0, 0, 1, r.randint(-2, 3)]))
        for j in range(12):
            for i in range(4):
                if j in (5, 6, 7, 8, 9, 10, 11):
                    v = r.choice([0, 0, 1, r.randint(-2, 3)])
                elif j == 0:
                    v = fixed(base_y + r.randint(-500, 500))
                else:
                    v = bound()
                put(marks, 'i', o + 0xb4 + 0x10 * j + 4 * i, v)
        for i in range(4):
            put(marks, 'i', o + 0x178 + 4 * i, r.choice([0, 0, 1, r.randint(-2, 3)]))
        put(marks, 'B', o + 0x18c, r.choice([0, 1, 2, 3, r.getrandbits(8)]))
    players = bytearray(r.getrandbits(8) for _ in range(PLAY_STRIDE * nplay))
    cam_of = []
    for k in range(nplay):
        o = PLAY_STRIDE * k
        put(players, 'i', o + 0x8, fixed(base_x + r.randint(-700, 700)))
        put(players, 'i', o + 0xc, fixed(base_y + r.randint(-500, 500)))
        put(players, 'H', o + 0x3e, r.choice([PLAYER_CLASS] * 6 + [DEBUG_CLASS, r.getrandbits(16)]))
        st = r.choice(PSTATES if r.random() < 0.5 else [0x1ea160])
        put(players, 'Q', o + 0xf0, BASE + st if st else 0)
        put(players, 'H', o + 0x196, r.choice([k, r.randrange(4)]))
        put(players, 'i', o + 0x20c, r.choice([0, 0, 0, 1, r.randint(-2, 3)]))
        put(players, 'B', o + 0x2fc, r.choice([0, 0, 0, 0, 1]))
        cam_of.append(r.choice([k, k, k, -1, r.randrange(4)]))
    cams = bytearray(r.getrandbits(8) for _ in range(CAM_STRIDE * 4))
    for k in range(4):
        put(cams, 'i', CAM_STRIDE * k + 0x78, r.choice([k, r.randrange(4)]))
    zone = bytearray(r.getrandbits(8) for _ in range(ZONE_SIZE))
    for k in range(4):
        sx, sy, w, h = scr[6 * k:6 * k + 4]
        vals = [sx + r.randint(-300, 300), sx + w + r.randint(-300, 300), sy + r.randint(-200, 200),
                sy + h + r.randint(-200, 200)]
        for j in range(4):
            put(zone, 'i', 0x150 + 0x10 * j + 4 * k, vals[j] if r.random() < 0.85 else bound())
        for j in range(4, 9):
            put(zone, 'i', 0x150 + 0x10 * j + 4 * k, r.choice([fixed(base_y), bound()]))
        for j in range(9, 13):
            put(zone, 'i', 0x150 + 0x10 * j + 4 * k, r.choice([0, 1, 1, r.randint(-2, 3)]))
    for _ in range(r.choice([0, 0, 0, 1, 1, 2, 3])):   # values exactly on the comparisons' edges
        k = 0 if r.random() < 0.7 else r.randrange(nmark)
        o = MARK_STRIDE * k
        i = r.randrange(4)
        pick = r.randrange(7)
        mx = struct.unpack_from('<i', marks, o + 0x8)[0]
        w = struct.unpack_from('<i', marks, o + 0x94)[0]
        if pick == 0:   # a player exactly a width away
            put(players, 'i', PLAY_STRIDE * r.randrange(nplay) + 0x8, s32(mx + r.choice([w, -w, w - 1])))
        elif pick == 1:   # the Zone bound on the saved one
            j = r.randrange(4)
            put(zone, 'i', 0x150 + 0x10 * j + 4 * i, struct.unpack_from('<i', marks, o + 0xc4 + 0x10 * [2, 3, 0, 1][j] + 4 * i)[0])
        elif pick == 2:   # every screen's left or right edge on the marker's edge
            edge = (mx >> 16) + r.choice([-1, 1]) * ((w >> 16) if w >= 0 else -((-w) >> 16)) + r.choice([0, 0, -1, 1])
            right = r.random() < 0.5
            for sc in range(4):
                scr[6 * sc] = s32(edge - scr[6 * sc + 2]) if right else s32(edge)
        elif pick == 3:   # a player on the marker's height plus offset
            y = struct.unpack_from('<i', marks, o + 0xc)[0]
            off = struct.unpack_from('<i', marks, o + 0x98)[0]
            put(players, 'i', PLAY_STRIDE * r.randrange(nplay) + 0xc, s32(y + r.choice([1, -1]) * s32(off << 16)))
        elif pick in (4, 5):   # the same screen everywhere, the Zone's bounds on its edges or half a screen beyond
            scr = scr[:6] * 4
            sx, sy, sw, sh = scr[:4]
            for i in range(4):
                if pick == 4:
                    put(zone, 'i', 0x150 + 4 * i, s32(sx + r.choice([0, 0, -1, 1])))
                    put(zone, 'i', 0x160 + 4 * i, s32(sx + sw + r.choice([0, 0, -1, 1])))
                else:
                    put(zone, 'i', 0x150 + 4 * i, s32(sx - int(sw / 2) + r.choice([0, 1])))
                    put(zone, 'i', 0x160 + 4 * i, s32(int(sw / 2) + sw + sx - r.choice([0, 1])))
                    put(zone, 'i', 0x180 + 4 * i, s32(int(sh / 2) + sh + sy - r.choice([0, 1])))
                    put(zone, 'i', 0x170 + 4 * i, s32(sy - int(sh / 2) + r.choice([0, 1])))
        else:   # a marker on a screen's edge plus its update range
            sc = r.randrange(4)
            sx, sy, sw, sh, cx, cy = scr[6 * sc:6 * sc + 6]
            rx = struct.unpack_from('<i', marks, o + 0x20)[0]
            ry = struct.unpack_from('<i', marks, o + 0x24)[0]
            put(marks, 'i', o + 0x8, s32(((sx + cx) << 16) + r.choice([1, -1]) * s32((cx << 16) + rx) + r.choice([0, 1])))
            if r.random() < 0.5:
                put(marks, 'i', o + 0xc, s32(((sy + cy) << 16) + r.choice([1, -1]) * s32((cy << 16) + ry) + r.choice([0, 1])))
    m = [0] * 8
    m[0] = r.randrange(nplay) if which != 5 or r.random() < 0.9 else -1
    m[1] = r.choice([0, 1, 1, 2, r.getrandbits(8)])
    m[2] = r.choice([0, 0, 0, 1, 2])
    m[3] = r.choice([0, 0, 1, 3, 3])
    m[4] = r.choice([nplay, nplay, nplay, r.randint(0, 4)])
    m[5] = r.choice([0x100, r.getrandbits(16)])
    m[6] = r.choice([0, 0, 1, r.getrandbits(8)])
    if which == 5 and nmark >= 2 and m[0] >= 0 and r.random() < 0.5:   # markers equally far from the player
        x = struct.unpack_from('<i', players, PLAY_STRIDE * m[0] + 0x8)[0]
        x0 = struct.unpack_from('<i', marks, 0x8)[0]
        put(marks, 'i', MARK_STRIDE * r.randrange(1, nmark) + 0x8, s32(r.choice([x0, 2 * x - x0])))
        for k in range(nmark):
            put(marks, 'i', MARK_STRIDE * k + 0xb0, r.choice([0, 0, 0, 1]))
    if which in (9, 12) and r.random() < 0.5:   # State_Restore: the bounds on what the marker found, slow speeds
        for k in range(nmark):
            o = MARK_STRIDE * k
            for off in (0x9c, 0xa0):
                put(marks, 'i', o + off, s32(r.randint(-3, 3) << 16))
            for i in range(4):
                for j, saved in ((0, 0xe4), (1, 0xf4), (2, 0xc4), (3, 0xd4)):
                    if r.random() < 0.5:
                        put(zone, 'i', 0x150 + 0x10 * j + 4 * i, struct.unpack_from('<i', marks, o + saved + 4 * i)[0])
    if which in (0, 1, 8, 11) and r.random() < 0.5:   # a player the marker applies to, not in force yet
        o = PLAY_STRIDE * m[0] if m[0] >= 0 else 0
        put(players, 'H', o + 0x3e, PLAYER_CLASS)
        put(players, 'Q', o + 0xf0, BASE + 0x1ea160)
        put(players, 'i', o + 0x20c, 0)
        put(players, 'B', o + 0x2fc, 0)
        if cam_of[m[0]] < 0:
            cam_of[m[0]] = m[0]
        for i in range(4):
            put(marks, 'i', 0x178 + 4 * i, 0)
    return marks, nmark, players, nplay, slots, cam_of, cams, zone, scr, m


def compare(dll, emu, which, inputs):
    marks, nmark, players, nplay, slots, cam_of, cams, zone, scr, m = inputs
    want = emu.run(which, marks, nmark, players, nplay, slots, cam_of, cams, zone, scr, m)
    bm = (ctypes.c_ubyte * len(marks)).from_buffer_copy(marks)
    bp = (ctypes.c_ubyte * max(1, len(players))).from_buffer_copy(players)
    bc = (ctypes.c_ubyte * len(cams)).from_buffer_copy(cams)
    bz = (ctypes.c_ubyte * ZONE_SIZE).from_buffer_copy(zone)
    sl, co = (ctypes.c_int * 4)(*(slots + [0] * (4 - nplay))), (ctypes.c_int * 4)(*(cam_of + [-1] * (4 - nplay)))
    sc, mm, log = (ctypes.c_int * 24)(*scr), (ctypes.c_int * 8)(*m), Log()
    result = dll.run(which, bm, nmark, bp, nplay, sl, co, bc, bz, sc, mm, ctypes.byref(log))
    got_m = b''.join(bytes(bm)[k * MARK_STRIDE:k * MARK_STRIDE + MARK_SIZE] for k in range(nmark))
    want_m = b''.join(want[0][k * MARK_STRIDE:k * MARK_STRIDE + MARK_SIZE] for k in range(nmark))
    got_p = bytes(bp)[:len(players)]
    want_p = bytearray(want[1])
    for k in range(nplay):   # the camera pointer is the emulator's
        want_p[PLAY_STRIDE * k + 0x130:PLAY_STRIDE * k + 0x138] = players[PLAY_STRIDE * k + 0x130:PLAY_STRIDE * k + 0x138]
    got = (got_m, got_p, bytes(bc), bytes(bz), [tuple(log.e[k][j] for j in range(4)) for k in range(min(log.n, 96))], result)
    want = (want_m, bytes(want_p), want[2], want[3], want[4][:96], want[5])
    diffs = []
    for name, a, b in zip(('markers', 'players', 'cameras', 'zone', 'calls', 'result'), want, got):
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
        emu = MarkerEmu(exe)
        bad = 0
        for it in range(iterations):
            which = it % len(ENTRIES)
            diffs = compare(dll, emu, which, scenario(r, which))
            if diffs:
                bad += 1
                if not quiet and bad <= 8:
                    print(f'#{it} 0x{ENTRIES[which]:x}:', '; '.join(diffs))
        if not quiet:
            print(f'{iterations - bad}/{iterations} identical')
        return bad


if __name__ == '__main__':
    sys.exit(1 if main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000) else 0)
