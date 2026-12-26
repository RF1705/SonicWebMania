#!/usr/bin/env python3
"""Differential check of player_sprites.hpp against the players' sprite loading 0x1e50a0 in SonicOrigins.exe.

Runs 0x1e50a0 in the Unicorn emulator on a Player entity with its character (+0x1a8) and the scene's stage kind
(+0x4c3400) set, LoadSpriteAnimation (API +0x378) stubbed (it logs the path and the scope and returns a new id)
and the Player static (0x143db5958) in mapped memory; compares the loads, the static's six fields and the entity's
+0x36c with the core's on every kind from -3 to 9 with the characters 0..17 and random pairs. The executable is
read locally and never committed.

    python3 diff_player_sprites.py /path/to/SonicOrigins.exe [iterations]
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
FUNC = 0x1e50a0
SCENE, API, STUBS, STACK, STATIC, ENTITY, RET = (0x340000000, 0x310000000, 0x320000000, 0x7ff00000,
                                                0x330000000, 0x350000000, 0x360000000)
FIELDS = (0x123c, 0x123e, 0x1240, 0x1242, 0x1244, 0x1246)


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
    src.write_text('#include "player_sprites.hpp"\n'
                   '#include <cstring>\n'
                   'extern "C" int run(int kind, int character, char* paths, unsigned short* offsets, int* v36c) {\n'
                   '    const auto s = s3k_player_sprites::player_sprites(kind, character);\n'
                   '    for (int i = 0; i < s.count; ++i) {\n'
                   '        std::strncpy(paths + 64 * i, s.loads[i].path, 63); offsets[i] = s.loads[i].static_offset;\n'
                   '    }\n'
                   '    *v36c = s.set_36c ? s.value_36c : -1;\n'
                   '    return s.count;\n'
                   '}\n')
    lib = Path(tmp) / 'wrap.so'
    subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', f'-I{ROOT}',
                    str(src), '-o', str(lib)], check=True)
    dll = ctypes.CDLL(str(lib))
    dll.run.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_char_p, ctypes.POINTER(ctypes.c_ushort),
                        ctypes.POINTER(ctypes.c_int)]
    return dll


def core(dll, kind, character):
    """The core's loads as (path, scope, id), the static's fields and +0x36c as the emulation sees them."""
    paths = ctypes.create_string_buffer(64 * 3)
    offsets = (ctypes.c_ushort * 3)()
    v36c = ctypes.c_int()
    n = dll.run(kind, character, paths, offsets, ctypes.byref(v36c))
    loads, fields = [], dict.fromkeys(FIELDS, 0xffff)
    for i in range(n):
        loads.append((paths.raw[64 * i:64 * i + 64].split(b'\0')[0].decode(), 2, 0x100 + i))
        fields[offsets[i]] = 0x100 + i
    return loads, [fields[f] for f in FIELDS], v36c.value


class Original:
    """The executable mapped once (the scene, the API table and the Player static as the game has them)."""

    def __init__(self, exe):
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_64)
        load(mu, exe)
        mu.mem_map(SCENE, 0x4c4000, UC_PROT_ALL)
        for va in (API, STUBS, RET, ENTITY):
            mu.mem_map(va, 0x1000, UC_PROT_ALL)
        mu.mem_map(STATIC, 0x2000, UC_PROT_ALL)
        mu.mem_map(STACK - 0x10000, 0x20000, UC_PROT_ALL)
        mu.mem_write(0x144000210, struct.pack('<Q', SCENE))
        mu.mem_write(0x142e70150, struct.pack('<Q', API))
        mu.mem_write(0x143db5958, struct.pack('<Q', STATIC))
        mu.mem_write(API + 0x378, struct.pack('<Q', STUBS))
        mu.mem_write(STUBS, b'\xc3')
        mu.hook_add(UC_HOOK_CODE, self.stub, begin=STUBS, end=STUBS)

    def stub(self, mu, address, size, user):
        path = bytes(mu.mem_read(mu.reg_read(UC_X86_REG_RCX), 64)).split(b'\0')[0].decode()
        result = 0x100 + len(self.loads)
        self.loads.append((path, mu.reg_read(UC_X86_REG_RDX) & 0xff, result))
        mu.reg_write(UC_X86_REG_RAX, result)

    def run(self, kind, character):
        mu = self.mu
        self.loads = []
        mu.mem_write(SCENE + 0x4c3400, struct.pack('<i', kind))
        for f in FIELDS:
            mu.mem_write(STATIC + f, struct.pack('<H', 0xffff))
        mu.mem_write(ENTITY + 0x1a8, struct.pack('<i', character))
        mu.mem_write(ENTITY + 0x36c, struct.pack('<i', -1))
        mu.mem_write(STACK, struct.pack('<Q', RET))
        mu.reg_write(UC_X86_REG_RSP, STACK)
        mu.reg_write(UC_X86_REG_RCX, ENTITY)
        mu.reg_write(UC_X86_REG_RDX, 0xa5a5a5a5)
        mu.emu_start(BASE + FUNC, RET, count=400)
        assert mu.reg_read(UC_X86_REG_RIP) == RET
        fields = [struct.unpack('<H', mu.mem_read(STATIC + f, 2))[0] for f in FIELDS]
        return self.loads, fields, struct.unpack('<i', mu.mem_read(ENTITY + 0x36c, 4))[0]


def main(exe, iterations=20000):
    r = random.Random(1)
    cases = [(k, c) for k in range(-3, 10) for c in range(18)]
    cases += [(r.choice([r.randint(-8, 12), r.randint(-0x80000000, 0x7fffffff)]),
               r.choice([1, 2, 4, 8, 0x10, r.randint(-0x80000000, 0x7fffffff)])) for _ in range(iterations)]
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        dll = build_lib(tmp)
        emu = Original(exe)
        for kind, character in cases:
            orig, mine = emu.run(kind, character), core(dll, kind, character)
            if orig != mine:
                bad += 1
                if bad <= 10:
                    print(f'kind {kind} character {character}: original {orig} core {mine}')
    print(f'{len(cases) - bad}/{len(cases)} identical')
    return bad


if __name__ == '__main__':
    sys.exit(1 if main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000) else 0)
