#!/usr/bin/env python3
"""Differential test of fx_ani_tiles.hpp against the original FXAniTiles Create, Update and StageLoad.

Runs Create 0x186e20, Update 0x187120 and StageLoad 0x187000 (with the C runtime's string copies it calls) of your
local SonicOrigins.exe in the Unicorn emulator, with the engine API stubbed and logged (SetSpriteAnimation +0x388,
ProcessAnimation +0x3c8, DrawDynamicAniTiles +0x318, LoadSpriteAnimation +0x378). Random entities (aniID, frameID,
tileID, animate, disable, in the editor or not), and for the stage load every zone table entry with the per-act
flag and acts, are compared byte by byte with the core: the entity, the static and every call (the path loaded).

    python3 diff_fx_ani_tiles.py /path/to/SonicOrigins.exe [iterations]
"""
import ctypes
import random
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64, UC_PROT_ALL, Uc
from unicorn.x86_const import UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_RSP

ROOT = Path(__file__).resolve().parent
BASE = 0x140000000
CREATE, UPDATE, STAGE_LOAD = 0x186e20, 0x187120, 0x187000
ZONE_TABLE, ZONE_ENTRY = 0x140b60df0, 0x6c
ENT, API, STUBS, SINFO, STATIC, ZONE, DONE, STACK = (0x301000000, 0x310000000, 0x320000000, 0x330000000, 0x340000000,
                                                    0x350000000, 0x360000000, 0x7ff00000)
ENT_SIZE = 0x98
API_STUBS = {0x388: 'anim', 0x3c8: 'process', 0x318: 'tiles', 0x378: 'load'}
FIELDS = [('active', 'B', 0x54), ('ani_id', 'I', 0x80), ('frame_id', 'i', 0x84), ('tile_id', 'I', 0x88),
          ('animate', 'i', 0x8c), ('disable', 'i', 0x90), ('control_flag', 'i', 0x94)]
CTYPES = {'i': 'std::int32_t', 'I': 'std::uint32_t', 'B': 'std::uint8_t'}

WRAPPER = r'''
#include <cstring>
#include "fx_ani_tiles.hpp"
using namespace s3k_fx_ani_tiles;
struct Log { int n; long long e[8][4]; char path[128]; };
static Log* lg;
static void add(long long a, long long b = 0, long long c = 0, long long d = 0) {
    if (lg->n < 8) { long long* x = lg->e[lg->n]; x[0]=a; x[1]=b; x[2]=c; x[3]=d; }
    ++lg->n;
}
struct Eng {
    std::uint16_t frames;
    void set_animation(std::uint16_t f, std::uint16_t a, bool force, std::int32_t frame) { add(1, f, a, force ? 1 : 0); add(2, frame); }
    void process_animation() { add(3); }
    void draw_tiles(std::uint16_t tile) { add(4, tile); }
};
extern "C" void run(int which, unsigned char* e, int in_editor, int frames, const char* folder, int per_act, int act, Log* log) {
    lg = log;
    AniTiles t;
    %s
    Eng g{(std::uint16_t)frames};
    if (which == 0) create(t, in_editor != 0, (std::uint16_t)frames, g);
    else if (which == 1) update(t, g);
    else {
        std::string p = sprite_path(folder, per_act != 0, act);
        std::strncpy(log->path, p.c_str(), sizeof(log->path) - 1);
        add(5, 2);
    }
    %s
}
''' % ('\n    '.join(f'std::memcpy(&t.{n}, e + {o}, sizeof({CTYPES[f]}));' for n, f, o in FIELDS),
       '\n    '.join(f'std::memcpy(e + {o}, &t.{n}, sizeof({CTYPES[f]}));' for n, f, o in FIELDS))


class Log(ctypes.Structure):
    _fields_ = [('n', ctypes.c_int), ('e', (ctypes.c_longlong * 4) * 8), ('path', ctypes.c_char * 128)]


def build_lib(tmp, src_dir=ROOT):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text(WRAPPER)
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', f'-I{src_dir}',
                    str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    dll.run.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.c_ubyte), ctypes.c_int, ctypes.c_int, ctypes.c_char_p,
                        ctypes.c_int, ctypes.c_int, ctypes.POINTER(Log)]
    dll.run.restype = None
    return dll


class AniEmu:
    def __init__(self, exe):
        data = Path(exe).read_bytes()
        mu = self.mu = Uc(UC_ARCH_X86, UC_MODE_64)
        pe = struct.unpack_from('<I', data, 0x3c)[0]
        count, opt = struct.unpack_from('<H', data, pe + 6)[0], struct.unpack_from('<H', data, pe + 20)[0]
        self.sections = [struct.unpack_from('<IIII', data, pe + 24 + opt + 40 * k + 8) for k in range(count)]
        self.data = data
        for vsize, sva, rsize, raw in self.sections:   # code and the read-only data (the zone table, the names)
            if BASE + sva >= 0x142000000:
                continue
            mu.mem_map(BASE + sva, (vsize + 0xfff) & ~0xfff, UC_PROT_ALL)
            mu.mem_write(BASE + sva, data[raw:raw + min(rsize, vsize)])
        for va in (0x142e70000, 0x142e8c000, 0x143db4000, 0x143db5000, 0x144000000):
            mu.mem_map(va, 0x1000, UC_PROT_ALL)
        for va in (ENT, API, STUBS, SINFO, STATIC, ZONE, DONE):
            mu.mem_map(va, 0x1000, UC_PROT_ALL)
        mu.mem_map(STACK - 0x10000, 0x20000, UC_PROT_ALL)
        for va, ptr in ((0x142e70150, API), (0x142e70188, SINFO), (0x143db47a8, STATIC), (0x143db5ce0, ZONE)):
            mu.mem_write(va, struct.pack('<Q', ptr))
        mu.mem_write(STUBS, b'\xc3' * 0x1000)
        mu.mem_write(DONE, b'\xc3')
        for off in API_STUBS:
            mu.mem_write(API + off, struct.pack('<Q', STUBS + off))
        mu.hook_add(UC_HOOK_CODE, self.on_api, begin=STUBS, end=STUBS + 0xfff)

    def folder(self, index):
        va = ZONE_TABLE + ZONE_ENTRY * index - BASE
        for vsize, sva, rsize, raw in self.sections:
            if sva <= va < sva + vsize:
                return self.data[raw + va - sva:raw + va - sva + 0x40].split(b'\0')[0]
        raise ValueError(index)

    def on_api(self, mu, address, size, user):
        kind = API_STUBS[address - STUBS]
        rcx, rdx, r8, r9 = (mu.reg_read(r) for r in (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9))
        ret = 0
        if kind == 'anim':
            assert r8 == ENT + 0x60
            frame = struct.unpack('<i', bytes(mu.mem_read(mu.reg_read(UC_X86_REG_RSP) + 0x28, 4)))[0]
            self.log += [(1, rcx & 0xffff, rdx & 0xffff, r9 & 0xffffffff), (2, frame, 0, 0)]
        elif kind == 'process':
            assert rcx == ENT + 0x60
            self.log.append((3, 0, 0, 0))
        elif kind == 'tiles':
            assert rcx == ENT + 0x60
            self.log.append((4, rdx & 0xffff, 0, 0))
        elif kind == 'load':
            self.path = bytes(mu.mem_read(rcx, 128)).split(b'\0')[0]
            self.log.append((5, rdx & 0xff, 0, 0))
            ret = 0x1234
        mu.reg_write(UC_X86_REG_RAX, ret)

    def run(self, which, ent, in_editor, frames, zone_index, per_act, act):
        mu = self.mu
        self.log, self.path = [], b''
        mu.mem_write(ENT, bytes(ent))
        mu.mem_write(SINFO + 0x2c, struct.pack('<i', in_editor))
        mu.mem_write(STATIC, struct.pack('<HHH', 9, 0, frames))
        mu.mem_write(ZONE + 4, bytes([act]))
        mu.mem_write(ZONE + 0x894, struct.pack('<H', zone_index))
        mu.mem_write(ZONE + 0x898, struct.pack('<i', per_act))
        rsp = STACK - 0x100
        mu.mem_write(rsp, struct.pack('<Q', DONE))
        mu.reg_write(UC_X86_REG_RSP, rsp)
        mu.reg_write(UC_X86_REG_RCX, ENT)
        entry = BASE + (CREATE, UPDATE, STAGE_LOAD)[which]
        mu.emu_start(entry, DONE, count=100000)
        frames_after = struct.unpack('<H', bytes(mu.mem_read(STATIC + 4, 2)))[0]
        return bytes(mu.mem_read(ENT, ENT_SIZE)), self.log, self.path, frames_after


def scenario(r):
    which = r.choice([0, 0, 1, 1, 1, 2])
    ent = bytearray(r.getrandbits(8) for _ in range(ENT_SIZE))
    for off in (0x80, 0x84, 0x88):
        struct.pack_into('<I', ent, off, r.choice([0, 1, 2, 704, r.getrandbits(16), r.getrandbits(32)]))
    for off in (0x8c, 0x90):
        struct.pack_into('<i', ent, off, r.choice([0, 0, 1, 1, r.randint(-2, 3)]))
    return (which, ent, r.choice([0, 0, 0, 1, r.randint(-1, 2)]), r.getrandbits(16), r.randrange(32),
            r.choice([0, 0, 1, r.randint(-2, 3)]), r.randrange(4))


def compare(dll, emu, inputs):
    which, ent, in_editor, frames, zone_index, per_act, act = inputs
    want_ent, want_log, want_path, want_frames = emu.run(*inputs)
    buf = (ctypes.c_ubyte * ENT_SIZE).from_buffer_copy(ent)
    log = Log()
    dll.run(which, buf, in_editor, frames, emu.folder(zone_index), per_act, act, ctypes.byref(log))
    got_log = [tuple(log.e[k][j] for j in range(4)) for k in range(min(log.n, 8))]
    diffs = []
    if bytes(buf) != want_ent:
        diffs.append(f'entity bytes {[hex(i) for i in range(ENT_SIZE) if bytes(buf)[i] != want_ent[i]][:8]}')
    if got_log != want_log:
        diffs.append(f'calls: original {want_log} core {got_log}')
    if which == 2 and log.path != want_path:
        diffs.append(f'path: original {want_path} core {log.path}')
    if which == 2 and want_frames != 0x1234:
        diffs.append('the static did not get the animation file')
    return diffs


def main(exe, iterations=20000, src_dir=ROOT, quiet=False, seed=1):
    r = random.Random(seed)
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp, src_dir)
        emu = AniEmu(exe)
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
