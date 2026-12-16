#!/usr/bin/env python3
"""Original MGZ wheel links, path endpoints, isolated activation and rendering."""
import argparse
from pathlib import Path
from PIL import Image
from export_aiz import Pack
from mgz_wheels import DashWheels


def main(pack):
    for act,counts in [('1',(7,17,6)),('2',(10,20,10))]:
        w=DashWheels(pack,act)
        assert (len(w.wheels),len(w.paths),len(w.koma))==counts
        assert (w.sprites.frame_count,w.platforms.frame_count,w.tops.frame_count)==(6,12,7)
        for slot,x,y,tag,direction in w.wheels:
            w.reset();assert not w.observe(x,y,False,10)
            assert not w.observe(x+40,y,True,11)
            expected=[i for i,p in enumerate(w.paths) if p.tag==tag]
            assert expected and w.observe(x,y,True,12)==expected
            assert not w.observe(x,y,True,13)
            for i,p in enumerate(w.paths):
                assert w.position(p)==(p.position(1) if i in expected else p.start)
                assert p.speed in (1,2)
            w.observe(x,y,False,76)
            assert all(w.position(p)==(p.end if i in expected else p.start) for i,p in enumerate(w.paths))
            w.observe(x,y,False,200)
            assert all(w.position(p)==(p.end if i in expected else p.start) for i,p in enumerate(w.paths))
            w.reset();assert all(w.position(p)==p.start for p in w.paths)
            im=Image.new('RGBA',(320,240));w.draw(im,int(x)-160,int(y)-120);assert im.getbbox()
        for slot,x,y,kind,direction in w.koma:
            w.reset();w.observe_koma(x,y,False,10);assert slot not in w.koma_spin
            w.observe_koma(x,y,True,11);assert w.koma_spin[slot]==11
            w.observe_koma(x,y,False,14)
            assert w.koma_frame(slot)==1%len(w.tops.animations['Top'].frames)
            w.observe_koma(x,y,False,71);assert slot not in w.koma_spin
            assert w.koma_frame(slot)==0
            w.observe_koma(x,y,True,72);w.reset();assert not w.koma_spin
            w.reset();w.update_koma_ride(x,y,False,100);assert w.koma_rider is None
            w.update_koma_ride(x,y,True,101);assert w.koma_rider==slot
            w.update_koma_ride(x+5,y,True,102);assert w.koma_positions[slot]==(x+5,y)
            w.update_koma_ride(x+6,y-2,False,103,True);assert w.koma_rider is None
            w.update_koma_ride(x+6,y-2,True,104);assert w.koma_rider is None
            w.reset();assert not w.koma_positions and w.koma_rider is None
            im=Image.new('RGBA',(96,96));w.draw(im,int(x)-48,int(y)-48);assert im.getbbox()
        print(f'MGZ{act}: {counts[0]} wheels, {counts[1]} linked paths, {counts[2]} Koma resources; activation isolation, endpoints, reset, rendering OK')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pack',type=Path)
    main(Pack(p.parse_args().pack))
