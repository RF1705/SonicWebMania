#!/usr/bin/env python3
"""Asset-free test of the wheel-driven native platform path command."""
import argparse
import math
import struct
import subprocess
import tempfile
from pathlib import Path


def main(probe):
    with tempfile.TemporaryDirectory() as tmp:
        geo,springs,platforms=(Path(tmp)/n for n in ('flat.geo','springs','platforms'))
        w=h=32
        masks=bytearray(2*1024*38)
        for plane in range(2):
            for i in range(16):masks[(plane*1024+1)*38+16+i]=1
        tiles=[0xf001 if row==15 else 65535 for row in range(h) for _ in range(w)]
        geo.write_bytes(b'S3KGEO1\0'+struct.pack('<HHii',w,h,96*65536,70*65536)+masks+struct.pack('<%dH'%(w*h),*tiles)+b'\xff\xff'*(w*h))
        springs.write_text('');platforms.write_text('1 96 128 0 0 0 -32 -8 32\n')
        for plane in (0,1):
            with subprocess.Popen([str(probe),str(geo),str(plane),'interactive',str(springs),str(platforms)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1) as proc:
                proc.stdout.readline()
                def read():
                    line=proc.stdout.readline()
                    if not line:raise RuntimeError('Movement probe stopped')
                    return list(map(float,line.strip().split(',')))
                def cmd(s):
                    proc.stdin.write(s+'\n');proc.stdin.flush();return read()
                try:
                    read()
                    for _ in range(60):
                        state=cmd('0 0')
                        if state[4]:break
                    assert state[1]==120 and state[10]==0
                    assert cmd('0 8192 0 0 -16 2')==state
                    for i in range(1,13):
                        moved=cmd('0 0')
                        assert moved[1]==120-min(16,2*i) and moved[4] and moved[10]==0
                    reset=cmd('0 4');assert reset[:5]==[96,70,0,0,0]
                    for _ in range(60):
                        state=cmd('0 0')
                        if state[4]:break
                    assert state[1]==120 and state[10]==0
                    for offset in (-4,-8,-12,-8,-4,0,4,8):
                        before=state
                        assert cmd(f'0 65536 0 {offset}')==before
                        state=cmd('0 0')
                        assert state[1]==120+offset and state[4] and state[10]==0
                    reset=cmd('0 4');assert reset[:5]==[96,70,0,0,0]
                    for _ in range(60):
                        state=cmd('0 0')
                        if state[4]:break
                    assert state[1]==120 and state[10]==0
                    launched=cmd('0 131072 8 -9')
                    assert launched[:2]==state[:2] and launched[2:5]==[8,-9,0]
                    assert launched[9]==state[9] and launched[10]==-1
                    moved=cmd('0 0')
                    assert moved[0]>launched[0] and moved[1]<launched[1]
                    assert moved[9]==launched[9]+1
                    reset=cmd('0 4');assert reset[:5]==[96,70,0,0,0]
                    for _ in range(60):
                        state=cmd('0 0')
                        if state[4]:break
                    assert state[1]==120 and state[10]==0
                    rate=4 if plane==0 else -4
                    assert cmd(f'0 262144 0 24 16 {rate} 0')==state
                    epoch=state[9]
                    for i in range(1,257):
                        state=cmd('0 0')
                        angle=i*rate*math.tau/1024
                        assert state[4] and state[10]==0
                        assert abs(state[0]-(96+24*(math.cos(angle)-1)))<.001
                        assert abs(state[1]-(120+16*math.sin(angle)))<.001
                        assert state[9]==epoch+i
                    assert abs(state[0]-96)<.001 and abs(state[1]-120)<.001
                    state=cmd('0 1')
                    assert not state[4] and state[10]==-1
                    state=cmd('0 4');epoch=state[9]
                    assert state[:5]==[96,70,0,0,0]
                    for _ in range(60):
                        state=cmd('0 0')
                        if state[4]:break
                    assert state[4] and state[10]==0
                    angle=(state[9]-epoch)*rate*math.tau/1024
                    assert abs(state[1]-(120+16*math.sin(angle)))<.001
                    print(f'Plane {plane}: platform path, manual carry, launch and complete orbit OK')
                finally:proc.stdin.close()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('probe',type=Path)
    main(p.parse_args().probe.resolve())
