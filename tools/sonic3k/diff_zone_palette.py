#!/usr/bin/env python3
"""Differential check of zone_palette.hpp against the Zone stage load's palette copy in SonicOrigins.exe.

Runs 0x1fee2c..0x1fee86 of the Zone's stage load (the stage kind's switch through its jump table, image base in
rbx) in the Unicorn emulator, with the scene's stage kind (+0x4c3400) set and CopyPalette (API +0x290) stubbed and
logged, against the core on every kind from -3 to 9 and random ones. The executable is read locally and never
committed.

    python3 diff_zone_palette.py /path/to/SonicOrigins.exe [iterations]
"""
import ctypes
import random
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64, UC_PROT_ALL, Uc
from unicorn.x86_const import (UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RBX, UC_X86_REG_RCX, UC_X86_REG_RDX,
                               UC_X86_REG_RIP, UC_X86_REG_RSP)

ROOT = Path(__file__).resolve().parent
BASE = 0x140000000
START, END = 0x1fee2c, 0x1fee86
SCENE, API, STUBS, STACK = 0x340000000, 0x310000000, 0x320000000, 0x7ff00000


def load(mu, exe):
    data = Path(exe).read_bytes()
    pe = struct.unpack_from('<I', data, 0x3c)[0]
    count, opt = struct.unpack_from('<H', data, pe + 6)[0], struct.unpack_from('<H', data, pe + 20)[0]
    for i in range(count):
        o = pe + 24 + opt + 40 * i
        vsize, va, rsize, raw = struct.unpack_from('<IIII', data, o + 8)
        mu.mem_map(BASE + va, (max(vsize, rsize) + 0xfff) & ~0xfff, UC_PROT_ALL)
        mu.mem_write(BASE + va, data[raw:raw + min(rsize, vsize)])


def build_lib(tmp):
    src = Path(tmp) / 'wrap.cpp'
    src.write_text('#include "zone_palette.hpp"\n'
                   'extern "C" int run(int kind, unsigned char* out) {\n'
                   '    s3k_zone_palette::PaletteCopy c;\n'
                   '    if (!s3k_zone_palette::player_palette(kind, c)) return 0;\n'
                   '    out[0] = c.source_bank; out[1] = c.source_index; out[2] = c.count; return 1;\n'
                   '}\n')
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', f'-I{ROOT}',
                    str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    dll.run.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.c_ubyte)]
    return dll


class Original:
    """The executable mapped once (the scene and the API table in its data, as the game has them)."""

    def __init__(self, exe):
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_64)
        load(mu, exe)
        mu.mem_map(SCENE, 0x4c4000, UC_PROT_ALL)
        for va in (API, STUBS):
            mu.mem_map(va, 0x1000, UC_PROT_ALL)
        mu.mem_map(STACK - 0x10000, 0x20000, UC_PROT_ALL)
        mu.mem_write(0x144000210, struct.pack('<Q', SCENE))
        mu.mem_write(0x142e70150, struct.pack('<Q', API))
        mu.mem_write(API + 0x290, struct.pack('<Q', STUBS))
        mu.mem_write(STUBS, b'\xc3')
        self.calls = []
        mu.hook_add(UC_HOOK_CODE, self.stub, begin=STUBS, end=STUBS)

    def stub(self, mu, address, size, user):
        rsp = mu.reg_read(UC_X86_REG_RSP)
        count = mu.mem_read(rsp + 0x28, 1)[0]   # the fifth argument, past the return address and home space
        self.calls.append((mu.reg_read(UC_X86_REG_RCX) & 0xff, mu.reg_read(UC_X86_REG_RDX) & 0xff,
                           mu.reg_read(UC_X86_REG_R8) & 0xff, mu.reg_read(UC_X86_REG_R9) & 0xff, count))

    def run(self, kind):
        mu = self.mu
        self.calls = []
        mu.mem_write(SCENE + 0x4c3400, struct.pack('<i', kind))
        mu.reg_write(UC_X86_REG_RSP, STACK)
        mu.reg_write(UC_X86_REG_RBX, BASE)
        mu.reg_write(UC_X86_REG_RCX, 0x5a5a5a5a)
        mu.reg_write(UC_X86_REG_RDX, 0xa5a5a5a5)
        mu.emu_start(BASE + START, BASE + END, count=200)
        assert mu.reg_read(UC_X86_REG_RIP) == BASE + END
        return self.calls


def main(exe, iterations=200):
    r = random.Random(1)
    kinds = list(range(-3, 10)) + [r.randint(-0x80000000, 0x7fffffff) for _ in range(iterations)]
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        emu = Original(exe)
        for kind in kinds:
            out = (ctypes.c_ubyte * 3)()
            core = [(out[0], out[1], 0, 0, out[2])] if dll.run(kind, out) else []
            orig = emu.run(kind)
            if orig != core:
                bad += 1
                print(f'kind {kind}: original {orig} core {core}')
    print(f'{len(kinds) - bad}/{len(kinds)} identical')
    return bad


if __name__ == '__main__':
    sys.exit(1 if main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 200) else 0)
