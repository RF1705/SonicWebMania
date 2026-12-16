#!/usr/bin/env python3
"""Original HCZ enemy inventory and isolated preview mechanics."""
import argparse
from pathlib import Path
from PIL import Image
from export_aiz import Pack
from objects import GameState
from hcz_enemies import HydroEnemies


def main(pack):
    e=HydroEnemies(pack);rows=e.rows[:]
    assert {name:sum(r[1]==name for r in rows) for name in ('Puff','Kapukapu')}=={'Puff':29,'Kapukapu':9}
    assert [r[0] for r in rows if r[1]=='Puff']==list(range(575,604))
    assert [r[0] for r in rows if r[1]=='Kapukapu']==list(range(607,616))
    assert all(s.frame_count==4 for s in e.sprites.values())
    for row in rows:
        slot,name,x,y,_=row;e.rows=[row];e.reset();g=GameState()
        e.tick(x,y+12,True,True,0,g)
        assert g.defeated=={slot} and g.score==100
        e.tick(x,y+12,True,True,0,g);assert g.score==100
        e.reset();g=GameState();g.rings=8
        if name=='Puff':
            e.ages[slot]=135
            px,py,_,frame=e.pose(row);assert frame==2
            e.tick(px,py+12,True,True,0,g)
            assert not g.defeated and g.rings==0 and g.pending==8
            e.reset();g=GameState();g.invincible=60;e.ages[slot]=135
            px,py,_,_=e.pose(row);e.tick(px,py+12,True,True,0,g)
            assert g.defeated=={slot}
        else:
            e.tick(x,y+12,False,False,0,g);assert e.attached is None
            e.tick(x,y+12,False,True,0,g);assert e.attached==slot
            for _ in range(120):e.tick(x,y+12,False,True,0,g)
            assert g.rings==6 and g.lives==3 and not g.pending
            for i in range(7):e.tick(x,y+12,False,True,1 if i%2 else -1,g)
            assert e.attached is None and slot in e.cooldowns
            e.reset();g=GameState();e.tick(x,y+12,False,True,0,g)
            for _ in range(60):e.tick(x,y+12,False,True,0,g)
            assert g.lives==2 and g.pending==4 and e.attached is None
            e.reset();g=GameState();g.rings=8;e.tick(x,y+12,False,True,0,g)
            e.tick(x,y+12,False,False,0,g);assert e.attached is None and g.rings==8
        e.reset();g=GameState();image=Image.new('RGBA',(96,96));e.draw(image,int(x)-48,int(y)-48,g)
        assert image.getbbox()
        g.defeated.add(slot);blank=Image.new('RGBA',(96,96));e.draw(blank,int(x)-48,int(y)-48,g);assert not blank.getbbox()
    e.rows=rows;e.reset()
    row=next(r for r in rows if r[1]=='Puff');slot=row[0]
    frames=[]
    for age in (0,128,133,197,202):
        e.ages[slot]=age;frames.append(e.pose(row)[3])
    assert frames==[0,1,2,3,0]
    print('38 original placements: Puff animation/vulnerability, Kapukapu latch/drain/escape, death, surfacing, one-time reward and rendering OK')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pack',type=Path)
    main(Pack(p.parse_args().pack))
