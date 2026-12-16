#!/usr/bin/env python3
"""Check supported Act 2 collapsing ledges and original collision planes."""
import argparse
import tempfile
from pathlib import Path
from export_aiz import Pack
from act_transition import Act2Geometry
from objects import GameState


def main(pack, probe, screenshot=None):
    with tempfile.TemporaryDirectory() as tmp:
        for slot in (637,638,653):
            scene=Act2Geometry(pack,GameState())
            assert [r[0] for r in scene.collapses.regions]==list(range(637,661))
            i=slot-637
            _,tx,ty,w,h,kind,delay,respawn,tiles=scene.collapses.regions[i]
            assert (w,h,delay,respawn)==(6,5,10,1)
            assert all(t==65535 or not t&0xc000 for t in tiles)
            x=tx*16+w*8
            n=scene.start_native(probe,tmp,x,ty*16-30,0)
            try:
                for _ in range(120):
                    scene.tick(n,0)
                    if n.collapse_ages[i]>=0:break
                assert n.collapse_ages[i]==0 and n.state[2],(slot,n.state,n.collapse_ages)
                contact=n.state[1]
                for _ in range(delay):scene.tick(n,0)
                assert n.state[2] and n.state[1]==contact
                for _ in range(80):
                    scene.tick(n,0)
                    if n.state[1]>contact+1:break
                assert not n.state[2] and n.state[1]>contact+1
                assert scene.collapses.ages==n.collapse_ages
                if screenshot and slot==653:scene.render(*n.state).resize((848,480)).save(screenshot)
                print(f'Act 2 region {slot}: plane A landing, delay, collapse and fall OK at {contact}')
            finally:n.close()
            scene=Act2Geometry(pack,GameState())
            n=scene.start_native(probe,tmp,x,ty*16-30,1)
            try:
                for _ in range(65):scene.tick(n,0)
                assert n.collapse_ages[i]==-1,(slot,n.state,n.collapse_ages)
                print(f'Act 2 region {slot}: plane B does not trigger the plane-A ledge')
            finally:n.close()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('probe',type=Path);p.add_argument('pack',type=Path);p.add_argument('--screenshot',type=Path)
    a=p.parse_args();main(Pack(a.pack),a.probe.resolve(),a.screenshot)
