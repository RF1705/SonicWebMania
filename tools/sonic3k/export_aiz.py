#!/usr/bin/env python3
"""Local-only Angel Island geometry fixture, using an owned Origins pack."""
import argparse
import hashlib
import struct
import zlib
from pathlib import Path


def md5(s):
    return hashlib.md5(s.encode('ascii')).digest()


def words(b):
    return b''.join(b[i:i+4][::-1] for i in range(0, 16, 4))


class Pack:
    def __init__(self, path):
        self.data = path.read_bytes()
        if self.data[:6] != b'RSDKv5':
            raise ValueError('Expected RSDKv5')
        n, = struct.unpack_from('<H', self.data, 6)
        end = 8 + n*24
        self.entries = {}
        for i in range(8, end, 24):
            key, off, flags = struct.unpack_from('<16sII', self.data, i)
            size = flags & 0x7fffffff
            if off < end or off+size > len(self.data) or key in self.entries:
                raise ValueError('Invalid archive directory')
            self.entries[key] = (off, size, bool(flags >> 31))

    def read(self, name):
        key = md5(name.lower())
        if key not in self.entries:
            key = words(key)
        off, size, encrypted = self.entries[key]
        raw = self.data[off:off+size]
        if not encrypted:
            return raw
        a, b = words(md5(name.upper())), words(md5(str(size)))
        k, i, j, swap = (size//4)&127, 0, 8, False
        out = bytearray()
        for byte in raw:
            v = byte ^ k ^ b[j]
            if swap:
                v = ((v << 4) | (v >> 4)) & 255
            out.append(v ^ a[i])
            i += 1
            j += 1
            if i <= 15:
                if j > 12:
                    j, swap = 0, not swap
            elif j <= 8:
                i, swap = 0, not swap
            else:
                k = (k+2)&127
                swap = not swap
                i, j = (k%12+3, k%7) if swap else (k%7, k%12+2)
        return bytes(out)


class Reader:
    def __init__(self, data, magic):
        self.data, self.pos = data, 0
        if self.take(4) != magic:
            raise ValueError('Invalid resource signature')

    def take(self, n):
        if n < 0 or self.pos+n > len(self.data):
            raise ValueError('Truncated resource')
        v = self.data[self.pos:self.pos+n]
        self.pos += n
        return v

    def u8(self): return self.take(1)[0]
    def u16(self): return int.from_bytes(self.take(2), 'little')
    def u32(self): return int.from_bytes(self.take(4), 'little')
    def string(self): return self.take(self.u8()).decode('utf-8').rstrip('\0')

    def compressed(self):
        size = self.u32()
        expected = int.from_bytes(self.take(4), 'big')
        if size < 4 or expected > 32*1024*1024:
            raise ValueError('Invalid compressed block')
        d = zlib.decompressobj()
        out = d.decompress(self.take(size-4), expected+1)
        if len(out) != expected or not d.eof or d.unused_data or d.unconsumed_tail:
            raise ValueError('Invalid compressed length')
        return out


def export(pack, output):
    folder = 'Data/Stages/3K_AIZ1/'
    r = Reader(pack.read(folder+'TileConfig.bin'), b'TIL\0')
    masks = r.compressed()
    if len(masks) != 2*1024*38 or r.pos != len(r.data):
        raise ValueError('Unexpected TileConfig size')
    r = Reader(pack.read(folder+'Scene1.bin'), b'SCN\0')
    r.take(16)
    r.take(r.u8()+1)
    layers = {}
    for _ in range(r.u8()):
        r.u8()
        name = r.string()
        r.take(2)
        w, h = r.u16(), r.u16()
        r.take(4)
        r.take(r.u16()*6)
        r.compressed()
        tiles = r.compressed()
        if len(tiles) != w*h*2 or name in layers:
            raise ValueError('Invalid layer')
        layers[name] = (w, h, tiles)
    player = []
    sizes = {0:1,1:2,2:4,3:1,4:2,5:4,6:4,7:4,9:8,10:4,11:4}
    for _ in range(r.u8()):
        key, n = r.take(16), r.u8()
        if not n:
            raise ValueError('Invalid object schema')
        fields = [(r.take(16), r.u8()) for _ in range(n-1)]
        for _ in range(r.u16()):
            slot, x, y = struct.unpack('<Hii', r.take(10))
            for _, t in fields:
                r.take(r.u16()*2 if t == 8 else sizes[t])
            if key in (md5('Player'), words(md5('Player'))):
                player.append((x, y))
    if len(player) != 1 or r.pos != len(r.data):
        raise ValueError('Unexpected player count or scene length')
    # Only the two foreground layers, in original tile order. Local fixture.
    a, b = layers['FG Low'], layers['FG High']
    if a[:2] != b[:2]:
        raise ValueError('Mismatched foreground geometry')
    output.write_bytes(b'S3KGEO1\0'+struct.pack('<HHii', *a[:2], *player[0])+masks+a[2]+b[2])
    print(f'{a[0]}x{a[1]} tiles, 2 layers, player={player[0][0]/65536:g},{player[0][1]/65536:g}')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('pack', type=Path)
    p.add_argument('output', type=Path)
    a = p.parse_args()
    export(Pack(a.pack), a.output)
