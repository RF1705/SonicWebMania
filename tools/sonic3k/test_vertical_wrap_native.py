#!/usr/bin/env python3
"""Full movement-probe regression for vertical seam and original MGZ1 spawn."""
import argparse
import struct
import subprocess
import tempfile
from pathlib import Path


def run(probe,fixture,plane,buffer,expected_floor):
    with subprocess.Popen([str(probe),str(fixture),str(plane),'interactive'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1) as proc:
        proc.stdout.readline()
        def read():
            line=proc.stdout.readline()
            if not line:raise RuntimeError('Movement probe stopped')
            return list(map(float,line.strip().split(',')))
        def command(text):
            proc.stdin.write(text+'\n');proc.stdin.flush();return read()
        try:
            first=read();assert command(f'0 4096 {buffer}')==first
            last=first;wraps=0
            for frame in range(1,181):
                state=command('0 0')
                assert not state[18] and state[9]==frame
                if last[1]-state[1]>1000:
                    wraps+=1
                    assert state[3]>0 and state[0]==first[0]
                if state[4]:break
                last=state
            assert state[1]==expected_floor and state[4] and wraps==1,(plane,state,wraps)
            if expected_floor==416:assert frame==78
            reset=command('0 4');assert reset[:5]==first[:5] and not reset[18]
            print(f'Plane {plane}: initial fall, wrap, landing and reset OK ({frame} frames)')
        finally:proc.stdin.close()


def main(probe,pack_path=None):
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'wrap.geo'
        if pack_path:
            from export_aiz import Pack,Reader
            from test_mgz_wrap import read_layers
            from mgz_wrap import VerticalSeam
            pack=Pack(pack_path);layers=read_layers(pack);seam=VerticalSeam.load(pack,layers);layers=seam.apply(layers)
            a,b=layers['FG Low'],layers['FG High']
            masks=Reader(pack.read('Data/Stages/3K_MGZ/TileConfig.bin'),b'TIL\0').compressed()
            path.write_bytes(b'S3KGEO1\0'+struct.pack('<HHii',*a[:2],192*65536,3840*65536)+masks+a[3]+b[3])
            buffer=seam.buffer;floor=416
        else:
            # Synthetic 4608px stage, same seam period and duplicate floor.
            w,h=32,288;mask=bytearray(2*1024*38)
            for plane in range(2):
                for col in range(16):mask[(plane*1024+1)*38+16+col]=1
            tiles=[0xf001 if row in (26,282) else 65535 for row in range(h) for _ in range(w)]
            path.write_bytes(b'S3KGEO1\0'+struct.pack('<HHii',w,h,192*65536,3840*65536)+mask+struct.pack('<%dH'%(w*h),*tiles)+b'\xff\xff'*(w*h))
            buffer=512;floor=416
        for plane in (0,1):run(probe,path,plane,buffer,floor)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('probe',type=Path);p.add_argument('pack',nargs='?',type=Path)
    a=p.parse_args();main(a.probe.resolve(),a.pack)
