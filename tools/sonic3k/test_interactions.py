#!/usr/bin/env python3
"""Synthetic wall/roof scenarios and local original ring data checks."""
import argparse
import struct
import tempfile
from pathlib import Path
from test_movement_probe import run
from rings import RingState
from export_aiz import Pack


def collision_tests(probe):
    with tempfile.TemporaryDirectory() as tmp:
        fixture = Path(tmp)/'test.geo'
        w,h=32,12
        masks=bytearray(2*1024*38)
        for p in (0,1):
            off=p*1024*38
            masks[off+16:off+32]=bytes([1]*16)
        def make(wall=False,roof=False):
            layer=[0xffff]*(w*h)
            for x in range(w): layer[8*w+x]=0xf000
            if wall:
                for y in range(2,8): layer[y*w+10]=0xf000
            if roof:
                for x in range(2,10): layer[4*w+x]=0xa000
            fixture.write_bytes(b'S3KGEO1\0'+struct.pack('<HHii',w,h,96*65536,128*65536)+masks+struct.pack('<%dH'%(2*w*h),*(layer+[0xffff]*(w*h))))
        for plane in (0,1):
            make(wall=True)
            rows=run(probe,fixture,plane,'right')
            assert max(r['x'] for r in rows)<152 and rows[-1]['vx']==0, rows[-1]
            make(roof=True)
            rows=run(probe,fixture,plane,'jump')
            assert min(r['y'] for r in rows)>=103 and rows[-1]['grounded']==1, rows[-1]
            print('Plane',plane,'wall and roof OK')


def ring_tests(pack):
    rings=RingState(pack)
    assert len(rings.positions)==104
    slot,x,y=rings.positions[0]
    rings.tick(x,y+12)
    assert slot in rings.collected and slot in rings.sparkles
    count=len(rings.collected)
    for _ in range(25): rings.tick(x,y+12)
    assert len(rings.collected)==count and slot not in rings.sparkles
    print('104 rings, collection, no duplicate, sparkle expiration OK')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('probe',type=Path)
    p.add_argument('pack',type=Path)
    a=p.parse_args()
    collision_tests(a.probe.resolve())
    ring_tests(Pack(a.pack))
