#!/usr/bin/env python3
"""Real platform inventory and synthetic rider / enemy patrol tests."""
import argparse
import struct
import tempfile
from pathlib import Path
from export_aiz import Pack
from platforms import Platforms
from viewer import Native
from objects import Objects


def main(pack, probe):
    p=Platforms(pack)
    assert len(p.rows)==3
    assert [(r[3],r[4]) for r in p.rows]==[(0,-32),(64,0),(0,-64)]
    print('3 original linear platforms, dimensions and amplitudes OK')
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)/'flat.geo'; springs=Path(tmp)/'springs'; platforms=Path(tmp)/'platforms'
        w,h=64,32
        f.write_bytes(b'S3KGEO1\0'+struct.pack('<HHii',w,h,96*65536,70*65536)+bytes(2*1024*38)+b'\xff\xff'*(2*w*h))
        springs.write_text('')
        for ax,ay in [(40,0),(0,40)]:
            platforms.write_text(f'1 96 128 {ax} {ay} 3 -32 -19 32\n')
            row=(1,96,128,ax,ay,3,-32,-19,32,0)
            for plane in (0,1):
                n=Native(probe,f,plane,springs,platforms)
                try:
                    for _ in range(90):
                        n.tick(0)
                        if n.riding==0: break
                    assert n.riding==0 and n.state[2]
                    x0,y0,_=n.state; px0,py0=p.position(row,n.clock)
                    for _ in range(40): n.tick(0)
                    px,py=p.position(row,n.clock)
                    assert n.riding==0 and abs(n.state[0]-x0-px+px0)<.0001
                    assert abs(n.state[1]-y0-py+py0)<.0001
                    n.tick(0,True); assert n.riding==-1 and not n.state[2]
                finally: n.close()
            print('Both planes: landing, carrying and jumping off',ax,ay,'OK')
    o=Objects(pack); slot,x,y,_=o.data['Cyclone'][0]
    for _ in range(32): o.tick(x,y-100,False,0)
    assert o.enemies[slot][0]==x+24 and o.enemies[slot][3]==16
    for _ in range(16): o.tick(x,y-100,False,0)
    assert o.enemies[slot][2]==-1
    o.tick(x,y-100,False,0); assert o.enemies[slot][0]<x+24
    ex,ey,*_=o.enemies[slot]; o.tick(ex,ey+12,True,0)
    assert slot in o.game.defeated and o.game.score==100
    print('Cyclone bounded patrol, turn, contact at moved position OK')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('probe',type=Path);p.add_argument('pack',type=Path)
    a=p.parse_args();main(Pack(a.pack),a.probe.resolve())
