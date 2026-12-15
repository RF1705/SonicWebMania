#!/usr/bin/env python3
"""Check original wall inventory, side collision and character gate."""
import argparse
import struct
import tempfile
from pathlib import Path
from export_aiz import Pack, export
from viewer import Native, Scene, advance


def main(pack, probe, screenshot=None):
    scene=Scene(pack)
    assert [r[:6] for r in scene.walls.rows]==[(268,651,68,2,7,0),(277,319,66,2,7,1)]
    with tempfile.TemporaryDirectory() as tmp:
        f,s,p,t,c,w=(Path(tmp)/name for name in ('geo','springs','platforms','switches','collapse','walls'))
        for path in (s,p,t,c): path.write_text('')
        width,height=32,16
        masks=bytearray(2*1024*38)
        for plane in (0,1): masks[plane*1024*38+16:plane*1024*38+32]=bytes([1]*16)
        tiles=[65535]*(width*height)
        for x in range(width): tiles[12*width+x]=0xf000
        for direction in (1,-1):
            spawn=96 if direction==1 else 260
            f.write_bytes(b'S3KGEO1\0'+struct.pack('<HHii',width,height,spawn*65536,192*65536)+masks+struct.pack('<%dH'%(2*width*height),*(tiles+[65535]*(width*height))))
            for plane in (0,1):
                for knux,restricted,roll,broken in [(0,0,0,False),(0,0,1,True),(0,1,1,False),(1,1,0,True)]:
                    w.write_text(f'{knux}\n1 10 5 2 7 {restricted}\n')
                    n=Native(probe,f,plane,s,p,t,collapses=c,walls=w)
                    try:
                        for _ in range(10): n.tick(0)
                        if roll:
                            for _ in range(4): n.tick(direction,True,True);n.tick(direction,False,True)
                        for _ in range(100): n.tick(direction)
                        assert (n.wall_ages[0]>=0)==broken,(direction,plane,knux,restricted,roll,n.state,n.wall_ages)
                        assert (n.state[0]>192 if direction==1 else n.state[0]<160)==broken
                    finally:n.close()
        print('16 synthetic cases: both directions and planes, walking/rolling and Knuckles restriction OK')
        export(pack,f)
        data=bytearray(f.read_bytes());struct.pack_into('<ii',data,12,10360*65536,1090*65536);f.write_bytes(data)
        scene.walls.write(w)
        n=Native(probe,f,0,s,p,t,collapses=c,walls=w)
        try:
            for _ in range(20):advance(scene,n,0)
            assert n.state[2],n.state
            for _ in range(4):advance(scene,n,1,True,True);advance(scene,n,1,False,True)
            for _ in range(30):
                advance(scene,n,1)
                if n.wall_ages[0]>=0:break
            assert n.wall_ages[0]>=0 and n.wall_ages[1]<0,(n.state,n.wall_ages)
            for _ in range(5):advance(scene,n,1)
            assert scene.walls.removed(651,68) and not scene.walls.removed(319,66)
            if screenshot:scene.render(*n.state).resize((848,480)).save(screenshot)
            print('Actual AIZ1 unrestricted wall broken by Sonic spindash; restricted wall untouched')
        finally:n.close()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('probe',type=Path);p.add_argument('pack',type=Path);p.add_argument('--screenshot',type=Path)
    a=p.parse_args();main(Pack(a.pack),a.probe.resolve(),a.screenshot)
