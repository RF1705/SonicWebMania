#!/usr/bin/env python3
"""End-to-end interactive command regression (requires full movement probe)."""
import argparse
import struct
import subprocess
import tempfile
from pathlib import Path


def main(probe):
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)/'empty.geo';w=h=32
        f.write_bytes(b'S3KGEO1\0'+struct.pack('<HHii',w,h,96*65536,100*65536)+bytes(2*1024*38)+b'\xff\xff'*(2*w*h))
        for plane in (0,1):
            with subprocess.Popen([str(probe),str(f),str(plane),'interactive'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1) as proc:
                proc.stdout.readline()
                def read():
                    line=proc.stdout.readline()
                    if not line:raise RuntimeError('Movement probe stopped')
                    return list(map(float,line.strip().split(',')))
                def command(text):
                    proc.stdin.write(text+'\n');proc.stdin.flush();return read()
                try:
                    start=read();assert start[:2]==[96,100] and start[9]==0
                    wet=command('0 256 1');assert wet[9]==0
                    first=command('0 512 4 -0.25')
                    assert first[:5]==[100,99.75,4,-0.25,0] and first[9]==1
                    second=command('0 512 0 -4')
                    assert second[:5]==[100,95.75,0,-4,0] and second[9]==2
                    normal=command('0 0')
                    assert normal[:5]==[100,91.8125,0,-3.9375,0] and normal[9]==3
                    reset=command('0 4');assert reset[:5]==[96,100,0,0,0]
                    dry=command('0 0');assert dry[:5]==[96,100.21875,0,0.21875,0]
                    print('Plane',plane,': current command, clock, release to wet physics and dry respawn OK')
                finally:proc.stdin.close()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('probe',type=Path)
    main(p.parse_args().probe.resolve())
