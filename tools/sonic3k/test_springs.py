#!/usr/bin/env python3
"""Local original spring inventory and synthetic activation/spindash checks."""
import argparse
import struct
import tempfile
from pathlib import Path
from export_aiz import Pack
from springs import Springs
from viewer import Native


def main(probe, pack):
    springs = Springs(pack)
    assert len(springs.positions)==12
    assert {s[3] for s in springs.positions}=={0,2,3}
    print('12 original springs and sprite definitions OK')
    with tempfile.TemporaryDirectory() as tmp:
        fixture=Path(tmp)/'flat.geo'; objects=Path(tmp)/'springs.txt'
        w,h=64,16
        masks=bytearray(2*1024*38)
        for p in (0,1):
            off=p*1024*38
            masks[off+16:off+32]=bytes([1]*16)
        layer=[0xffff]*(w*h)
        for x in range(w): layer[12*w+x]=0xf000
        def make(y, text):
            fixture.write_bytes(b'S3KGEO1\0'+struct.pack('<HHii',w,h,96*65536,y*65536)+masks+struct.pack('<%dH'%(2*w*h),*(layer+[0xffff]*(w*h))))
            objects.write_text(text)
        make(192,'')
        n=Native(probe,fixture,0,objects)
        try:
            for _ in range(10): n.tick(0)
            for _ in range(4): n.tick(0,True,True); n.tick(0,False,True)
            assert n.charge==8 and n.crouch
            n.tick(0)
            assert n.vx>10 and n.rolling and not n.crouch
        finally: n.close()
        print('Spindash charge and release OK')
        for plane in (0,1):
            make(120,'7 96 184 0 0\n')
            n=Native(probe,fixture,plane,objects)
            try:
                for _ in range(90):
                    n.tick(0)
                    if n.fired==7: break
                assert n.fired==7 and not n.state[2]
                y=n.state[1]; n.tick(0); assert n.state[1]<y
            finally: n.close()
            make(192,'8 160 180 3 1\n')
            n=Native(probe,fixture,plane,objects)
            try:
                for _ in range(180):
                    n.tick(1)
                    if n.fired==8: break
                assert n.fired==8 and n.vx==-16
            finally: n.close()
            print('Plane',plane,'vertical and horizontal spring OK')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('probe',type=Path);p.add_argument('pack',type=Path)
    a=p.parse_args();main(a.probe.resolve(),Pack(a.pack))
