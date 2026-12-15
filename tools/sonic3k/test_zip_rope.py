#!/usr/bin/env python3
"""Original zip cable inventory and native grab, traverse, release checks."""
import argparse
import struct
import tempfile
from pathlib import Path
from export_aiz import Pack, export
from viewer import Native, Scene, advance


def main(pack, probe, screenshot=None):
    scene=Scene(pack)
    assert scene.zips.rows==[(163,8704,480,9616,708)]
    with tempfile.TemporaryDirectory() as tmp:
        f,s,p,t,c,w,r,z=(Path(tmp)/name for name in ('geo','springs','platforms','switches','collapse','walls','ropes','zips'))
        for path in (s,p,t,c,r):path.write_text('')
        w.write_text('0\n');scene.zips.write(z)
        export(pack,f);data=bytearray(f.read_bytes())
        struct.pack_into('<ii',data,12,8704*65536,492*65536);f.write_bytes(data)
        for plane in (0,1):
            scene=Scene(pack);n=Native(probe,f,plane,s,p,t,collapses=c,walls=w,ropes=r,zips=z)
            try:
                advance(scene,n,0)
                assert n.hanging==163 and scene.sonic.name=='HangGimmick',(n.state,n.hanging)
                last=n.state[0]
                for i in range(250):
                    advance(scene,n,0)
                    x,y,grounded=n.state
                    assert x>last and abs(y-(514+(x-8704)/4))<.001 and not grounded
                    if n.hanging<0:break
                    assert n.hanging==163 and scene.sonic.name=='HangGimmick'
                    if screenshot and plane==0 and i==65:scene.render(*n.state).resize((848,480)).save(screenshot)
                    last=x
                assert x==9616 and n.hanging==-1 and n.vx==8 and scene.sonic.name=='Jump'
                for _ in range(12):n.tick(0);assert n.hanging==-1
                n.tick(0,action=4);assert n.hanging==-1
                n.tick(0);assert n.hanging==163
                n.tick(0,True);assert n.hanging==-1 and n.vx>0
                n.tick(0,action=4);n.tick(0);assert n.hanging==163
                n.tick(-1,action=8);assert n.hanging==-1 and n.vx==-3
                print('Plane',plane,': grab, full traverse, automatic release, jump, knockback and reset OK; travel frames',i+1)
            finally:n.close()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('probe',type=Path);p.add_argument('pack',type=Path);p.add_argument('--screenshot',type=Path)
    a=p.parse_args();main(Pack(a.pack),a.probe.resolve(),a.screenshot)
