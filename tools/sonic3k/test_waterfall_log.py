#!/usr/bin/env python3
"""Original waterfall log inventory, landing, descent, release and reset."""
import argparse
import struct
import tempfile
from pathlib import Path
from export_aiz import Pack, export
from viewer import Native, Scene, advance


def main(pack, probe, screenshot=None):
    scene=Scene(pack)
    assert scene.logs.rows==[(192,9472,768,1,-24,-8,24,0)]
    with tempfile.TemporaryDirectory() as tmp:
        f,s,p,t,c,w,r,z,l=(Path(tmp)/name for name in ('geo','springs','platforms','switches','collapse','walls','ropes','zips','logs'))
        for path in (s,p,t,c,r,z): path.write_text('')
        w.write_text('0\n');scene.logs.write(l);export(pack,f)
        data=bytearray(f.read_bytes());struct.pack_into('<ii',data,12,9472*65536,700*65536);f.write_bytes(data)
        for plane in (0,1):
            scene=Scene(pack);n=Native(probe,f,plane,s,p,t,collapses=c,walls=w,ropes=r,zips=z,logs=l)
            try:
                for _ in range(90):
                    advance(scene,n,0)
                    if n.riding==0:break
                assert n.riding==0 and n.state[2] and n.state[1]==760 and n.log_positions==[768]
                for i in range(1,121):
                    advance(scene,n,0)
                    assert n.riding==0 and n.state[2] and n.state[1]==760+i and scene.logs.positions==[768+i]
                if screenshot and plane==0:scene.render(*n.state).resize((848,480)).save(screenshot)
                advance(scene,n,1,True);assert n.riding==-1 and not n.state[2]
                n.tick(0,action=4);assert n.log_positions==[768] and n.riding==-1
                for _ in range(90):
                    n.tick(0)
                    if n.riding==0:break
                assert n.riding==0
                for _ in range(650):n.tick(0)
                assert n.log_positions==[1392] and n.riding==0 and n.state[1]==1384
                print('Plane',plane,': landing, 120-frame descent, jump, reset, full descent and stop OK')
            finally:n.close()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('probe',type=Path);p.add_argument('pack',type=Path);p.add_argument('--screenshot',type=Path)
    a=p.parse_args();main(Pack(a.pack),a.probe.resolve(),a.screenshot)
