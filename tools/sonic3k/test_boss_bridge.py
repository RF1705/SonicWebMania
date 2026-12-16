#!/usr/bin/env python3
"""Original arena bridge placements, staggered collapse and rendering."""
import argparse
import tempfile
from pathlib import Path
from PIL import Image
from export_aiz import Pack
from flamemobile import FlameMobile
from boss_bridge import BossBridge
from objects import GameState


def main(pack):
    flame=FlameMobile(pack);b=BossBridge(pack,flame)
    assert len(b.rows)==12 and b.groups=={1094:tuple(range(6)),1115:tuple(range(6,12))}
    assert b.sprites.frame_count==9
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)/'platforms';f.write_text('1 10 20 0 0 0 -16 -8 16\n');b.write(f)
        rows=f.read_text().splitlines();assert len(rows)==13
        for line,row in zip(rows[1:],b.rows):
            assert list(map(float,line.split()))==[row[0],row[1],row[2],0,0,0,-16,-8,16]
    for placement in flame.placements:
        slot,x,y=placement;group=b.groups[slot];other=set(range(12))-set(group)
        b.reset();row=b.rows[group[0]];_,bx,by,_=row
        assert not b.tick(placement,[['Forward',bx,by-8]]) and not b.starts
        assert not b.tick(None,[['Down',bx,by-8]]) and not b.starts
        assert not b.tick(placement,[['Down',bx,by-8]])
        start=b.clock;assert len(b.starts)==6
        for frame in range(1,53):
            changed=b.tick(placement,[['Down',bx,by-8]])
            expected=[i for offset,i in enumerate(group) if frame==12+offset*8]
            assert changed==expected,(slot,frame,changed,expected)
            assert not b.disabled&other
            assert b.starts[group[0]]==start+12
        assert b.disabled==set(group)
        assert b.displacement(group[-1])==0
        assert b.displacement(group[-2])==b.GRAVITY*36
        image=Image.new('RGBA',(320,240));b.draw(image,int(x)-50,int(y)-40);assert image.getbbox()
        for _ in range(72):b.tick(None,[])
        blank=Image.new('RGBA',(320,240));b.draw(blank,int(x)-50,int(y)-40);assert not blank.getbbox()
        assert b.reset()==list(group) and not b.disabled and not b.starts
        image=Image.new('RGBA',(320,240));b.draw(image,int(x)-50,int(y)-40);assert image.getbbox()
        print(f'Arena {slot}: six original segments, 12-frame delay, 8-frame propagation, falling sprites, arena isolation and reset OK')
        # Exercise the actual preview projectile scheduler without injecting
        # shots or igniting the bridge directly. Player positions are test
        # coordinates, not native movement inputs.
        flame.reset();b.reset();g=GameState();g.rings=32
        events=[]
        for frame in range(1,241):
            g.tick();flame.tick(x+(160 if frame==1 else 500),y+70,False,g)
            events.extend((frame,i) for i in b.tick(flame.active,flame.shots))
            if len(b.disabled)==6:break
        assert events==[(155+8*j,i) for j,i in enumerate(group)],events
        assert g.rings==32 and g.lives==3 and flame.hp==8
        assert not b.disabled&other
        print(f'Arena {slot}: actual preview fireball scheduler ignites all six segments by frame {frame}')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pack',type=Path)
    main(Pack(p.parse_args().pack))
