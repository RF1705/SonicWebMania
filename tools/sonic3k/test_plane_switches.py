#!/usr/bin/env python3
"""Original switch inventory and synthetic native plane/priority tests."""
import argparse
import struct
import tempfile
from pathlib import Path
from export_aiz import Pack
from plane_switches import load_switches
from viewer import Native


def main(pack, probe):
    rows=load_switches(pack)
    assert len(rows)==14 and sum(r[-1] for r in rows)==3
    assert {r[-2] for r in rows}=={0,192}
    print('14 original switches, including 3 ground-only and 1 rotated OK')
    with tempfile.TemporaryDirectory() as tmp:
        f,s,p,t=(Path(tmp)/name for name in ('geo','springs','platforms','switches'))
        s.write_text(''); p.write_text('')
        w,h=32,16
        masks=bytearray(2*1024*38)
        for plane in (0,1): masks[plane*1024*38+16:plane*1024*38+32]=bytes([1]*16)
        layer=[0xffff]*(w*h)
        for x in range(w): layer[12*w+x]=0xf000
        def fixture(x,y,entry):
            f.write_bytes(b'S3KGEO1\0'+struct.pack('<HHii',w,h,x*65536,y*65536)+masks+struct.pack('<%dH'%(2*w*h),*(layer+[0xffff]*(w*h))))
            t.write_text(entry+'\n')
        fixture(96,192,'1 160 180 12 16 0 0')
        n=Native(probe,f,0,s,p,t)
        try:
            for _ in range(120): n.tick(1)
            assert (n.plane,n.priority)==(1,1)
            for _ in range(400):
                n.tick(-1)
                if n.state[0]<150: break
            assert (n.plane,n.priority)==(0,0)
        finally: n.close()
        print('Bidirectional plane and draw-priority changes OK')
        fixture(160,150,'1 160 138 8 16 0 1')
        n=Native(probe,f,0,s,p,t)
        try:
            for _ in range(5): n.tick(0)
            assert n.plane==0 and not n.state[2]
            for _ in range(60): n.tick(0)
            assert n.state[2] and n.plane==1
            n.tick(0,action=4); assert n.plane==0 and n.priority==0
        finally: n.close()
        print('Ground-only activation and reset OK')
        fixture(160,150,'1 160 150 8 16 192 0')
        n=Native(probe,f,1,s,p,t)
        try:
            n.tick(0); assert n.plane==0
            for _ in range(60): n.tick(0)
            assert n.plane==1
        finally: n.close()
        print('Rotated switch OK')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('probe',type=Path);p.add_argument('pack',type=Path)
    a=p.parse_args();main(Pack(a.pack),a.probe.resolve())
