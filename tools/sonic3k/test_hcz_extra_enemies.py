#!/usr/bin/env python3
"""Original placements, family damage, shell launch and preview rendering."""
import argparse
from pathlib import Path
from PIL import Image
from export_aiz import Pack
from objects import GameState
from hcz_extra_enemies import HydroExtraEnemies


def main(pack):
    e=HydroExtraEnemies(pack);rows=e.rows[:]
    assert [r[0] for r in rows if r[1]=='Bunbun']==list(range(616,624))
    assert [r[0] for r in rows if r[1]=='YadorinJet']==list(range(795,802))
    assert [r[5:] for r in rows if r[1]=='YadorinJet']==[(1,64),(0,64),(0,64),(1,64),(0,96),(1,64),(1,64)]
    assert [s.frame_count for s in e.sprites.values()]==[8,17]
    for row in rows:
        slot,name,x,y,_,kind,timer=row;e.rows=[row];e.reset();g=GameState()
        image=Image.new('RGBA',(192,128));e.draw(image,int(x)-96,int(y)-64,g);assert image.getbbox()
        if name=='Bunbun':
            px,py,_=e.pose(row,36);g.rings=5
            e.tick(px,py+12,True,g);assert g.rings==0 and not g.defeated
            e.reset();g=GameState();e.tick(x,y+12,True,g)
            assert g.defeated=={slot} and g.score==100
        else:
            g.rings=5;e.tick(x+8,y-10,True,g)
            assert g.rings==0 and not g.defeated
            e.reset();g=GameState();e.tick(x-18,y+20,True,g)
            assert g.defeated=={slot} and g.score==100
            e.reset();g=GameState();g.rings=5
            for _ in range(timer-1):e.tick(x+100,y+60,False,g)
            assert not e.shots
            e.tick(x+100,y+60,False,g)
            assert slot in e.launched and len(e.shots)==1
            _,sx,sy,vx,vy,_=e.shots[0]
            assert abs(vx)==(2 if kind else 0)
            e.tick(sx+vx,sy+vy+12,True,g)
            assert g.rings==0 and g.pending==8 and not e.shots
            e.reset();g=GameState();e.launched.add(slot);e.tick(x,y+12,True,g)
            assert g.defeated=={slot} and g.score==100
        e.tick(x,y+12,True,g);assert g.score==100
        blank=Image.new('RGBA',(192,128));e.draw(blank,int(x)-96,int(y)-64,g);assert not blank.getbbox()
        e.reset();g=GameState();g.invincible=60;e.tick(x,y+12,True,g)
        assert g.defeated=={slot}
    print('15 placements, Bunbun family, protected shell, original launch timers, projectile contact, one-time reward and rendering OK')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pack',type=Path)
    main(Pack(p.parse_args().pack))
