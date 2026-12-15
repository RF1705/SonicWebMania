#!/usr/bin/env python3
"""Original enemy inventory and preview projectile/contact checks."""
import argparse
from pathlib import Path
from export_aiz import Pack
from objects import GameState
from enemies import Enemies
from viewer import Scene


def main(pack,screenshot=None):
    e=Enemies(pack)
    assert sum(r[1]=='Saruder' for r in e.rows)==5
    assert sum(r[1]=='Tulippon' for r in e.rows)==2
    for kind in ('Saruder','Tulippon'):
        e=Enemies(pack);g=GameState();slot,_,x,y,_=next(r for r in e.rows if r[1]==kind)
        for _ in range(40):e.tick(x+90,y,False,g)
        shot=next(s for s in e.shots if s[0]==kind)
        assert shot[1]>x and shot[3]>0
        sx,sy,vx,vy=shot[1:5]
        e.shots=[shot];g.rings=5
        e.tick(sx+vx,sy+vy+12,False,g)
        assert g.rings==0 and g.pending==8 and not e.shots
        g=GameState();e.tick(x,y+12,True,g)
        assert slot in g.defeated and g.score==100
        e.tick(x,y+12,True,g);assert g.score==100
        print(kind,'original sprite, projectile, damage and single defeat reward OK')
    e=Enemies(pack);g=GameState();kind,x,y='Saruder',6000,100
    e.shots=[[kind,x,y,1,0,99]];e.tick(0,0,False,g);assert not e.shots
    if screenshot:
        scene=Scene(pack);e=scene.objects.extra
        _,_,x,y,_=next(r for r in e.rows if r[1]=='Saruder')
        for _ in range(40):e.tick(x+90,y,False,scene.objects.game)
        scene.render(x+90,y+12,True).resize((848,480)).save(screenshot)
    print('5 Saruder, 2 Tulippon and projectile expiry OK')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pack',type=Path);p.add_argument('--screenshot',type=Path)
    a=p.parse_args();main(Pack(a.pack),a.screenshot)
