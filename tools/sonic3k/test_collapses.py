#!/usr/bin/env python3
"""Exercise four original AIZ1 ledges and a synthetic respawn case."""
import argparse
import struct
import tempfile
from pathlib import Path
from export_aiz import Pack, export
from viewer import Native, Scene, advance


def main(pack, probe, screenshot=None):
    with tempfile.TemporaryDirectory() as tmp:
        f,s,p,t,c=(Path(tmp)/name for name in ('geo','springs','platforms','switches','collapse'))
        s.write_text('');p.write_text('');t.write_text('')
        scene=Scene(pack);export(pack,f);original=f.read_bytes();scene.collapses.write(c)
        assert len(scene.collapses.regions)==4
        for i,(x,y) in enumerate(((7512,930),(8664,565),(9304,865),(9640,820))):
            scene=Scene(pack)
            data=bytearray(original);struct.pack_into('<ii',data,12,x*65536,y*65536);f.write_bytes(data)
            n=Native(probe,f,0,s,p,t,collapses=c)
            try:
                for _ in range(120):
                    advance(scene,n,0)
                    if n.collapse_ages[i]>=0:break
                assert n.collapse_ages[i]==0 and n.state[2],(i,n.state,n.collapse_ages)
                contact=n.state[1]
                for _ in range(10):advance(scene,n,0)
                assert n.state[2] and n.state[1]==contact
                for _ in range(80):
                    advance(scene,n,0)
                    if not n.state[2] and n.state[1]>contact+1:break
                assert n.state[1]>contact+1,(i,n.state,n.collapse_ages)
                if screenshot and i==0:scene.render(*n.state).resize((848,480)).save(screenshot)
                print('Original region',i,'land, delay, collapse and fall OK at',contact,flush=True)
            finally:n.close()
        # Synthetic room with continuous lower floor, a collapsing ledge and
        # enough space to walk out of its respawn range without dying.
        w,h=64,32;masks=bytearray(2*1024*38)
        for plane in (0,1):masks[plane*1024*38+16:plane*1024*38+32]=bytes([1]*16)
        layer=[65535]*(w*h)
        for x in range(w):layer[20*w+x]=0xf000
        f.write_bytes(b'S3KGEO1\0'+struct.pack('<HHii',w,h,96*65536,90*65536)+masks+struct.pack('<%dH'%(2*w*h),*(layer+[65535]*(w*h))))
        c.write_text('1 4 8 4 1 0 10 1 '+' '.join(['61440']*4)+'\n')
        n=Native(probe,f,1,s,p,t,collapses=c)
        try:
            for _ in range(100):
                n.tick(0)
                if n.collapse_ages[0]==0:break
            assert n.state[2] and n.state[1]==128
            for _ in range(100):n.tick(0)
            assert n.state[2] and n.state[1]==320 and n.collapse_ages[0]>0
            for _ in range(180):
                n.tick(1)
                if n.collapse_ages[0]<0:break
            assert n.collapse_ages[0]==-1
            print('Synthetic plane B: collapse, lower floor landing and distance-based restoration OK')
        finally:n.close()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('probe',type=Path);p.add_argument('pack',type=Path);p.add_argument('--screenshot',type=Path)
    a=p.parse_args();main(Pack(a.pack),a.probe.resolve(),a.screenshot)
