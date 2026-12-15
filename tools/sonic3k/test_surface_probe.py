#!/usr/bin/env python3
"""Synthetic directional probes and surface traversal; optional real AIZ query."""
import argparse
import csv
import io
import math
from pathlib import Path
import struct
import subprocess
import tempfile


def run(probe, fixture, plane, x, y, mode, action='ray', jump=-1, extra=()):
    return subprocess.check_output([str(probe),str(fixture),str(plane),str(x),str(y),str(mode),'96',action,str(jump),*map(str,extra)],text=True).strip()


def circle(path):
    # Synthetic circular cavity with a pixel-mask boundary. This is not a game asset.
    w=h=12; cx=cy=96; radius=64
    masks=bytearray(2*1024*38); tiles=[]
    for row in range(h):
        for col in range(w):
            index=row*w+col; ceiling=row<cy//16
            heights=[]; active=[]
            for i in range(16):
                solid=[j for j in range(16) if (col*16+i-cx)**2+(row*16+j-cy)**2>=radius**2]
                heights.append((max(solid) if ceiling else min(solid)) if solid else 0)
                active.append(int(bool(solid)))
            angle=round(math.atan2(-(col*16+7.5-cx),row*16+7.5-cy)*256/math.tau)%256
            for plane in (0,1):
                off=(plane*1024+index)*38
                masks[off:off+38]=bytes(heights+active+[int(ceiling),angle,angle,angle,angle,0])
            tiles.append(0xf000|index)
    path.write_bytes(b'S3KGEO1\0'+struct.pack('<HHii',w,h,cx*65536,cy*65536)+masks+struct.pack('<%dH'%(2*w*h),*(tiles+[65535]*(w*h))))


def main(probe, real=None):
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)/'circle.geo';circle(f)
        for plane in (0,1):
            for mode,(x,y) in enumerate(((96,160),(160,96),(96,32),(32,96))):
                hit=list(map(int,run(probe,f,plane,96,96,mode).split(',')))
                assert hit[:2]==[x,y] and hit[3]==mode,hit
            print('Plane',plane,'four directions OK')
            def ride(speed,frames,jump=-1):
                return list(csv.DictReader(io.StringIO(run(probe,f,plane,96,96,0,'ride',jump,(speed,frames)))))
            for speed, order in ((8,['0','1','2','3','0']),(-8,['0','3','2','1','0'])):
                rows=ride(speed,60)
                assert all(r['attached']=='1' for r in rows)
                modes=[]
                for r in rows:
                    if not modes or modes[-1]!=r['mode']: modes.append(r['mode'])
                    radius=math.hypot(float(r['x'])-96,float(r['y'])-96)
                    assert 62<=radius<=66,(r,radius)
                assert modes==order,modes
                assert math.hypot(float(rows[-1]['x'])-96,float(rows[-1]['y'])-160)<10
                print('Plane',plane,'synthetic loop',speed,'OK')
            jump=ride(8,1,1)[-1];assert jump['attached']=='0' and float(jump['vy'])<0
            slow=list(csv.DictReader(io.StringIO(run(probe,f,plane,96,96,2,'ride',-1,(1,1)))))[-1]
            assert slow['attached']=='0'
            print('Plane',plane,'jump and low-speed ceiling detachment OK')
        if real:
            for plane in (0,1):
                result=run(probe,real,plane,5264,1052,0)
                assert result=='5264,1071,0,0',result
            print('Original AIZ1 start floor on both planes OK')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('probe',type=Path);p.add_argument('--real',type=Path)
    a=p.parse_args();main(a.probe.resolve(),a.real)
