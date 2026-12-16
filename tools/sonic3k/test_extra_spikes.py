#!/usr/bin/env python3
"""Original directional/retractable spike placements and preview contacts."""
import argparse
from collections import Counter
from pathlib import Path
from PIL import Image
from export_aiz import Pack
from objects import Objects, GameState


def main(pack):
    for folder,expected in [('3K_AIZ1',9),('3K_AIZ2',78)]:
        obj=Objects(pack,folder);spikes=obj.extra_spikes
        assert len(obj.data['Spikes'])+len(spikes.rows)==expected
        assert not {r[0] for r in spikes.rows}&{r[0] for r in obj.data['Spikes']}
        rows=spikes.rows[:]
        for row in rows:
            slot,x,y,kind,moving,stagger,timer=row
            spikes.rows=[row]
            # Place the 24px player body on the outward-facing tip.
            dx,dy=spikes.directions[kind]
            px,py=x+dx*12,y+dy*12+12
            if moving:
                spikes.clock=timer+64*stagger
                assert spikes.extension(row)==0
                offsets=[]
                for _ in range(4):
                    spikes.tick(-1000,-1000,GameState());offsets.append(spikes.extension(row))
                assert offsets==[8,16,24,32]
                spikes.clock=timer+64*stagger+64
                offsets=[]
                for _ in range(4):
                    spikes.tick(-1000,-1000,GameState());offsets.append(spikes.extension(row))
                assert offsets==[24,16,8,0]
                g=GameState();g.rings=5;spikes.tick(px,py,g)
                assert g.rings==5 and not g.pending
                blank=Image.new('RGBA',(96,96));spikes.draw(blank,int(x)-48,int(y)-48)
                assert blank.getbbox() is None
            spikes.clock=timer+64*stagger+20
            g=GameState();g.rings=5;spikes.tick(px,py,g)
            assert g.rings==0 and g.pending==8 and g.lives==3,(slot,kind,g.rings)
            g=GameState();g.shield=1;spikes.tick(px,py,g)
            assert g.shield==0 and g.lives==3
            g=GameState();g.invincible=60;spikes.tick(px,py,g)
            assert g.lives==3 and not g.pending
            g=GameState();spikes.tick(px,py,g);assert g.lives==2 and g.pending==4
            g=GameState();g.rings=5;spikes.tick(x-dx*32,y-dy*32+12,g)
            assert g.rings==5 and not g.pending,(slot,kind,'back side')
            image=Image.new('RGBA',(96,96));spikes.draw(image,int(x)-48,int(y)-48)
            assert image.getbbox() is not None
        spikes.rows=rows
        print(folder,expected,'total spike placements; extra',dict(Counter((r[3],r[4]) for r in rows)),': damage, shields, death, invincibility, rendering and movement OK')
    # Full object-manager contact on a real ceiling hazard near the current route.
    obj=Objects(pack,'3K_AIZ2');g=obj.game;g.rings=7
    obj.tick(7968,1640,True,0)
    assert g.rings==0 and g.lives==3 and g.pending==8
    print('Shared object manager: ceiling spikes damage attacking player')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pack',type=Path)
    main(Pack(p.parse_args().pack))
