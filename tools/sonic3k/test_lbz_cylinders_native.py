"""Drive spiral routes through the actual native collision probe."""
import argparse
import struct
import subprocess
import tempfile
from pathlib import Path
from lbz_cylinders import Route,Cylinders


class Native:
    def __init__(self,proc):
        self.proc=proc;proc.stdout.readline();self.read()
    def read(self):
        line=self.proc.stdout.readline()
        if not line:raise RuntimeError('Movement probe stopped')
        s=list(map(float,line.strip().split(',')))
        self.state=(s[0],s[1],bool(s[4]));self.plane=int(s[11]);self.fallen=bool(s[18]);self.clock=int(s[9])
    def command(self,s):
        self.proc.stdin.write(s+'\n');self.proc.stdin.flush();self.read()
    def tick_current(self,dx,dy):self.command(f'0 512 {dx:.17g} {dy:.17g}')
    def launch(self,vx,vy):self.command(f'0 131072 {vx:.17g} {vy:.17g}')


def main(probe):
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)/'transport.geo';w=h=32
        masks=bytearray(2*1024*38)
        for plane in range(2):
            for i in range(16):masks[(plane*1024+1)*38+16+i]=1
        for plane in (0,1):
            for start,end,floor,expected in ((320,160,320,'complete'),(160,320,320,'complete'),(160,320,240,'blocked')):
                tiles=[0xf001 if row==floor//16 else 65535 for row in range(h) for _ in range(w)]
                layer=struct.pack('<%dH'%(w*h),*tiles)
                f.write_bytes(b'S3KGEO1\0'+struct.pack('<HHii',w,h,120*65536,(start-30 if end<start else start)*65536)+masks+layer+layer)
                with subprocess.Popen([str(probe),str(f),str(plane),'interactive'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1) as proc:
                    n=Native(proc)
                    try:
                        if end<start:
                            for _ in range(90):
                                n.command('0 0')
                                if n.state[2]:break
                            assert n.state[2] and n.state[1]==start,n.state
                        route=Route(1,120,start,end,plane=plane)
                        controller=Cylinders([route])
                        for _ in range(route.duration):
                            assert controller.tick(n,1,False)
                            if controller.result:break
                        assert controller.result==expected,(plane,start,end,n.state,controller.result)
                        assert abs(n.state[1]-(end if expected=='complete' else floor))<.025,n.state
                    finally:proc.stdin.close()
                print(f'Plane {plane}, {start}->{end}, {expected}: native spiral collision OK')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('probe',type=Path)
    main(p.parse_args().probe.resolve())
