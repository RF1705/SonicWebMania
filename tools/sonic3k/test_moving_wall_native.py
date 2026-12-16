#!/usr/bin/env python3
"""Interactive movement probe regression for moving layer setup and crush."""
import argparse
import struct
import subprocess
import tempfile
from pathlib import Path


def main(probe):
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'wall.geo';w=h=32
        masks=bytearray(2*1024*38)
        for plane in range(2):
            for i in range(16):masks[(plane*1024+1)*38+16+i]=1
        tiles=[0xf001 if row==12 or (col==9 and 6<=row<12) else 65535 for row in range(h) for col in range(w)]
        path.write_bytes(b'S3KGEO1\0'+struct.pack('<HHii',w,h,119*65536,150*65536)+masks+struct.pack('<%dH'%(w*h),*tiles)+b'\xff\xff'*(w*h))
        for plane in (0,1):
            with subprocess.Popen([str(probe),str(path),str(plane),'interactive'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1) as proc:
                proc.stdout.readline()
                def read():
                    line=proc.stdout.readline()
                    if not line:raise RuntimeError('Movement probe stopped')
                    return list(map(float,line.strip().split(',')))
                def command(text):
                    proc.stdin.write(text+'\n');proc.stdin.flush();return read()
                try:
                    start=read();assert start[:2]==[119,150]
                    configured=command('0 1024 6\n'+'\n'.join(f'6 {row} 61441' for row in range(6,12)))
                    assert configured==start
                    first=command('0 2048 1');assert first[:2]==[120,150] and first[9]==0
                    second=command('0 2048 3');assert second[:2]==[122,150] and not second[18]
                    for offset in range(4,18):assert command(f'0 2048 {offset}')[0]==119+offset
                    crush=command('0 2048 18');assert crush[:2]==[119,150] and crush[18] and crush[9]==0
                    again=command('0 2048 1');assert again[:2]==[120,150] and not again[18]
                    reset=command('0 4');assert reset[:2]==[119,150] and not reset[18]
                    again=command('0 2048 1');assert again[:2]==[120,150]
                    print('Plane',plane,': configure, push, crush, no extra clock, respawn offset reset OK')
                finally:proc.stdin.close()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('probe',type=Path)
    main(p.parse_args().probe.resolve())
