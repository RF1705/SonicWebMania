"""Exercise actual native ice-wall collisions on each plane."""
import argparse
import struct
import subprocess
import tempfile
from pathlib import Path


def main(probe):
    with tempfile.TemporaryDirectory() as tmp:
        geo=Path(tmp)/'ice.geo';w=h=32
        masks=bytearray(2*1024*38)
        for plane in range(2):
            for i in range(16):masks[(plane*1024+1)*38+16+i]=1
        tiles=[0xf001 if row==8 or (col==10 and row in (6,7)) else 65535
               for row in range(h) for col in range(w)]
        layer=struct.pack('<%dH'%(w*h),*tiles)
        geo.write_bytes(b'S3KGEO1\0'+struct.pack('<HHii',w,h,96*65536,70*65536)+masks+layer+layer)
        for plane in (0,1):
            for attack in (1,2,4):
                with subprocess.Popen([str(probe),str(geo),str(plane),'interactive'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1) as proc:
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
                        read()
                        state=cmd(f'0 8388608 1 10 6 1 2 {attack}')
                        assert state[-1]==-1
                        assert floor(165,90,140)==96
                        for _ in range(120):state=cmd('1 0')
                        assert state[4] and state[0]<153 and state[2]==0 and state[-1]==-1,state
                        if attack==1:
                            for _ in range(4):state=cmd('0 3')
                            state=cmd('1 0')
                        elif attack==2:
                            state=cmd('1 1')
                        else:
                            # Back away before accelerating on the board.
                            for _ in range(40):state=cmd('-1 0')
                            cmd('0 2097152 1')
                            for _ in range(90):
                                state=cmd('1 0')
                                if state[-1]>=0:break
                        for _ in range(20):
                            if state[-1]>=0:break
                            state=cmd('1 0')
                        assert state[-1]>=0,(plane,attack,state)
                        assert floor(165,90,140)==128
                        for _ in range(20):state=cmd('1 0')
                        assert state[0]>160,state
                        state=cmd('0 4')
                        assert state[-1]==-1
                        assert floor(165,90,140)==96
                        for _ in range(120):state=cmd('1 0')
                        assert state[0]<153 and state[-1]==-1,state
                    finally:proc.stdin.close()
                print(f'Plane {plane}, attack {attack}: intact, destruction, passage, reset OK')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('probe',type=Path)
    main(p.parse_args().probe.resolve())
