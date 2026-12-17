"""Exercise closed elevator timing and fail-open behavior against native terrain."""
import argparse
import struct
import subprocess
import tempfile
from pathlib import Path
from test_lbz_cylinders_native import Native
from lbz_elevators import Elevator,Elevators


def main(probe):
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)/'elevator.geo';w=h=32
        masks=bytearray(2*1024*38)
        for plane in range(2):
            for i in range(16):masks[(plane*1024+1)*38+16+i]=1
        for plane in (0,1):
            for floor,expected in ((320,'complete'),(240,'blocked')):
                tiles=[0xf001 if row==floor//16 else 65535 for row in range(h) for _ in range(w)]
                layer=struct.pack('<%dH'%(w*h),*tiles)
                f.write_bytes(b'S3KGEO1\0'+struct.pack('<HHii',w,h,120*65536,160*65536)+masks+layer+layer)
                with subprocess.Popen([str(probe),str(f),str(plane),'interactive'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1) as proc:
                    n=Native(proc)
                    try:
                        r=Elevator(1,120,160,320,duration=64,door_ticks=8,plane=plane)
                        e=Elevators([r]);s=e.states[1]
                        for _ in range(r.door_ticks):
                            assert e.tick(n,down=True)
                            assert n.state[:2]==(120,160)
                        assert s['closed']==1
                        for _ in range(r.duration+r.door_ticks):
                            assert e.tick(n)
                            if e.result:break
                        assert e.result==expected,(plane,floor,n.state,e.result)
                        assert abs(n.state[1]-floor)<.025,n.state
                        assert s['closed']==0
                        if expected=='complete':
                            for _ in range(e.REENTRY):e.tick(n)
                            for _ in range(r.duration+2*r.door_ticks):assert e.tick(n,up=True)
                            assert e.result=='complete' and abs(n.state[1]-160)<.025
                        else:assert s['fault']
                    finally:proc.stdin.close()
                print(f'Plane {plane}, floor {floor}: elevator {expected} OK')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('probe',type=Path)
    main(p.parse_args().probe.resolve())
