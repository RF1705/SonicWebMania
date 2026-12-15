#!/usr/bin/env python3
"""Original swing-rope inventory, grab, follow, release and reset checks."""
import argparse
import math
import struct
import tempfile
from pathlib import Path
from export_aiz import Pack, export
from ropes import points
from viewer import Native, Scene, advance


def main(pack, probe, screenshot=None):
    scene=Scene(pack)
    assert [(r[0],r[3],r[4]) for r in scene.ropes.rows]==[(160,9,0),(161,9,192),(162,9,384),(164,8,0)]
    with tempfile.TemporaryDirectory() as tmp:
        f,s,p,t,c,w,r=(Path(tmp)/name for name in ('geo','springs','platforms','switches','collapse','walls','ropes'))
        for path in (s,p,t,c): path.write_text('')
        w.write_text('0\n');scene.ropes.write(r)
        export(pack,f);original=f.read_bytes()
        for row in scene.ropes.rows:
            for plane in (0,1):
                scene=Scene(pack)
                hx,hy,_=list(points(row,1))[-1]
                data=bytearray(original)
                struct.pack_into('<ii',data,12,round(hx*65536),round((hy+12)*65536));f.write_bytes(data)
                n=Native(probe,f,plane,s,p,t,collapses=c,walls=w,ropes=r)
                try:
                    advance(scene,n,0)
                    assert n.hanging==row[0] and not n.state[2] and scene.sonic.name=='HangGimmick'
                    for _ in range(24):
                        advance(scene,n,0)
                        hx,hy,_=list(points(row,n.clock))[-1]
                        assert n.hanging==row[0] and math.hypot(n.state[0]-hx,n.state[1]-hy-34)<0.001
                    if screenshot and row[0]==160 and plane==0:
                        scene.render(*n.state).resize((848,480)).save(screenshot)
                    advance(scene,n,1,True)
                    assert n.hanging==-1 and n.vx==2 and scene.sonic.name=='Jump'
                    for _ in range(12):
                        n.tick(0);assert n.hanging==-1
                    n.tick(0,action=4);assert n.hanging==-1
                finally:n.close()
            print('Original rope',row[0],': grab, follow, release, cooldown and reset on both planes OK')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('probe',type=Path);p.add_argument('pack',type=Path);p.add_argument('--screenshot',type=Path)
    a=p.parse_args();main(Pack(a.pack),a.probe.resolve(),a.screenshot)
