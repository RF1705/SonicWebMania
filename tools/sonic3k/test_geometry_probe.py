#!/usr/bin/env python3
"""Synthetic smoke tests for the standalone C++ probe, without game assets."""
import argparse
import pathlib
import struct
import subprocess
import tempfile


def test(probe):
    with tempfile.TemporaryDirectory() as tmp:
        fixture = pathlib.Path(tmp) / 'synthetic.geo'
        masks = bytearray(2*1024*38)
        for plane in (0, 1):
            off = plane*1024*38
            masks[off:off+16] = bytes(range(16))
            masks[off+16:off+32] = bytes([1]*16)
        for label, flags, expected in [
            ('normal', 0x5000, 3), ('xflip', 0x5400, 12),
            ('yflip', 0x5800, 0), ('xyflip', 0x5c00, 0),
            ('planeB', 0x4000, 3),
        ]:
            blob = (b'S3KGEO1\0' + struct.pack('<HHii', 1, 2, 3*65536, 0)
                    + masks + struct.pack('<4H', flags, 0xffff, 0xffff, 0xffff))
            fixture.write_bytes(blob)
            out = subprocess.check_output([probe, str(fixture)], text=True)
            assert f'Plane 1: first floor y={expected} ' in out, (label, out)
            if label == 'planeB':
                assert 'Plane 0: no floor below spawn' in out
            else:
                assert f'Plane 0: first floor y={expected} ' in out
            print(label, 'OK')
        fixture.write_bytes(blob[:-1])
        result = subprocess.run([probe, str(fixture)], capture_output=True)
        assert result.returncode == 1
        print('truncated fixture OK')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('probe', type=pathlib.Path)
    test(str(p.parse_args().probe.resolve()))
