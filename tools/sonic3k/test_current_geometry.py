#!/usr/bin/env python3
"""Run the standalone C++ transport test against original HCZ geometry and vectors."""
import argparse
import struct
import subprocess
import tempfile
from pathlib import Path
from export_aiz import Pack, Reader
from hcz_current import Currents


def main(pack, probe):
    root='Data/Stages/3K_HCZ1/'
    r=Reader(pack.read(root+'Scene1.bin'),b'SCN\0');r.take(16);r.take(r.u8()+1)
    layers={}
    for _ in range(r.u8()):
        r.u8();name=r.string().rstrip('\0');r.take(2);w,h=r.u16(),r.u16()
        r.take(4);r.take(r.u16()*6);r.compressed();layers[name]=(w,h,r.compressed())
    a,b=layers['FG Low'],layers['FG High']
    assert a[:2]==b[:2] and len(a[2])==len(b[2])==2*a[0]*a[1]
    r=Reader(pack.read(root+'TileConfig.bin'),b'TIL\0');masks=r.compressed()
    assert len(masks)==2*1024*38 and r.pos==len(r.data)
    c=Currents(pack);assert len(c.rows)==16
    with tempfile.TemporaryDirectory() as tmp:
        geo,vec=(Path(tmp)/name for name in ('hcz1.geo','current-vectors'))
        geo.write_bytes(b'S3KGEO1\0'+struct.pack('<HHii',*a[:2],642*65536,23*65536)+masks+a[2]+b[2])
        vec.write_text(''.join(f'{slot} {x} {y+16} {vx} {vy}\n' for slot,x,y,hw,hh,kind,tag,plane,wet,vx,vy in c.rows))
        subprocess.run([str(probe),str(geo),str(vec)],check=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('probe',type=Path);p.add_argument('pack',type=Path)
    a=p.parse_args();main(Pack(a.pack),a.probe.resolve())
