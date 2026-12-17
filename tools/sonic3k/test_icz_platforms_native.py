"""Native moving ice platform carry, jump inheritance and hazard queries."""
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
        springs.write_text('');platforms.write_text('1 96 128 24 16 4 -32 -8 32\n')
        for plane in (0,1):
            with subprocess.Popen([str(probe),str(geo),str(plane),'interactive',str(springs),str(platforms)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1) as proc:
                proc.stdout.readline()
                def read():
                    line=proc.stdout.readline()
                    if not line:raise RuntimeError('Movement probe stopped')
                    return list(map(float,line.strip().split(',')))
                def cmd(s):
                    proc.stdin.write(s+'\n');proc.stdin.flush()
                    return read()
                def floor(x,top,bottom):
                    proc.stdin.write(f'0 16777216 {x} {top} {bottom} {plane}\n');proc.stdin.flush()
                    return int(proc.stdout.readline())
                try:
                    state=read()
                    assert cmd('0 33554432 0')==state
                    for _ in range(90):
                        state=cmd('0 0')
                        if state[4]:break
                    assert state[4] and state[10]==0,state
                    offset=state[0]-(96+24*math.sin(state[9]*4*math.tau/1024))
                    for _ in range(256):
                        state=cmd('0 0')
                        angle=state[9]*4*math.tau/1024
                        assert state[4] and state[10]==0,state
                        assert abs(state[0]-(96+offset+24*math.sin(angle)))<.001,state
                        assert abs(state[1]-(120+16*math.sin(angle)))<.001,state
                        if int(state[9])%16==0:
                            px=round(96+24*math.sin(angle))
                            assert abs(floor(px,100,150)-state[1])<=1.001
                            assert floor(250,100,150)==-1
                    # Jump on a nonzero horizontal-velocity frame.
                    while int(state[9])%256!=0:state=cmd('0 0')
                    old=state
                    state=cmd('0 1')
                    expected=24*math.sin(4*math.tau/1024)
                    assert not state[4] and state[10]==-1 and state[3]<0,state
                    assert abs(state[2]-expected)<.001,state
                    assert state[9]==old[9]+1
                    reset=cmd('0 4');epoch=reset[9]
                    assert reset[:5]==[96,70,0,0,0]
                    assert floor(96,100,150)==120
                    for _ in range(90):
                        state=cmd('0 0')
                        if state[4]:break
                    assert state[4] and state[10]==0,state
                    assert abs(state[1]-(120+16*math.sin((state[9]-epoch)*4*math.tau/1024)))<.001,state
                    # Boss-owned platform collision can be removed mid-ride.
                    before=state
                    state=cmd('0 128 0 0')
                    assert state[:2]==before[:2] and state[9]==before[9]
                    assert not state[4] and state[10]==-1
                    assert floor(round(state[0]),100,150)==-1
                    state=cmd('0 0')
                    assert state[1]>before[1] and state[10]==-1
                    cmd('0 4')
                    state=cmd('0 128 0 1')
                    assert floor(96,100,150)==120
                    for _ in range(90):
                        state=cmd('0 0')
                        if state[4]:break
                    assert state[4] and state[10]==0
                    print(f'Plane {plane}: ice platform carry, jump momentum, hazard floor, detachment and respawn OK')
                finally:proc.stdin.close()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('probe',type=Path)
    main(p.parse_args().probe.resolve())
