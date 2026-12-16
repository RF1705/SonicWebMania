#!/usr/bin/env python3
"""Synthetic end-to-end movement-probe regression for platform enable commands."""
import argparse
import struct
import subprocess
import tempfile
from pathlib import Path


def main(probe):
    with tempfile.TemporaryDirectory() as tmp:
        f,s,p=(Path(tmp)/name for name in ('flat.geo','springs','platforms'))
        w,h=32,32
        f.write_bytes(b'S3KGEO1\0'+struct.pack('<HHii',w,h,96*65536,70*65536)+bytes(2*1024*38)+b'\xff\xff'*(2*w*h))
        s.write_text('');p.write_text('1 96 128 0 0 0 -16 -8 16\n2 96 192 0 0 0 -16 -8 16\n')
        for plane in (0,1):
            with subprocess.Popen([str(probe),str(f),str(plane),'interactive',str(s),str(p)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1) as proc:
                proc.stdout.readline()
                def read():
                    return list(map(float,proc.stdout.readline().strip().split(',')))
                def command(text):
                    proc.stdin.write(text+'\n');proc.stdin.flush();return read()
                read()
                def land(index):
                    for _ in range(90):
                        state=command('0 0')
                        if state[10]==index:break
                    assert state[10]==index and state[4]==1,state
                    return state
                try:
                    before=land(0);assert before[1]==120
                    released=command('0 128 0 0')
                    assert released[0:4]==before[0:4] and released[9]==before[9]
                    assert released[10]==-1 and released[4]==0
                    assert land(1)[1]==184
                    command('0 128 0 1');command('0 4')
                    assert land(0)[1]==120
                    print('Plane',plane,': bridge landing, disable, fall onto lower support and restore OK')
                finally:proc.stdin.close()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('probe',type=Path)
    main(p.parse_args().probe.resolve())
