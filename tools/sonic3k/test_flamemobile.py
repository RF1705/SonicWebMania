#!/usr/bin/env python3
"""Local FlameMobile data and encounter state regression (no native probe)."""
import argparse
from pathlib import Path
from PIL import Image
from export_aiz import Pack
from objects import GameState
from flamemobile import FlameMobile


def main(pack):
    b=FlameMobile(pack)
    assert b.placements==[(1094,19072,448),(1115,16640,1600)]
    assert len(b.bridges)==12 and b.sprites.frame_count==76
    for slot,x,y in b.placements:
        group=[r for r in b.bridges if abs(r[1]-x)<200 and abs(r[2]-y)<120]
        assert len(group)==6 and [r[3] for r in group]==[1,3,3,3,3,0]
        assert [r[1]-x for r in group]==[16,48,80,112,144,176]
        assert all(r[2]-y==89 for r in group)
        b.reset();g=GameState();g.rings=32;g.invincible=10000
        assert not b.tick(x,y,True,g,enabled=False) and b.active is None
        b.tick(x-160,y,False,g);assert b.active[0]==slot
        # Targeted hit cycles with invincibility to isolate boss HP from
        # projectile damage; not a normal-input gameplay replay.
        for hp in range(7,-1,-1):
            assert b.tick(b.x,b.y+12,True,g) and b.hp==hp
            if hp:
                for _ in range(b.HIT_DELAY+1):
                    b.tick(b.x,b.y+12,True,g)
                assert b.hp==hp, 'continuous contact must not count twice'
                b.tick(x-160,y,False,g)
        assert b.defeated and b.hp==0 and g.score==1000 and g.defeated=={slot} and not b.shots
        assert g.rings==32 and g.lives==3
        for _ in range(60):b.tick(x,y,True,g)
        assert b.explosion==0 and g.score==1000
        b.reset();g=GameState();g.shield=1
        b.tick(x-160,y,False,g);b.tick(b.x,b.y+12,False,g)
        assert g.shield==0 and g.pending==8 and b.hp==8
        b.reset();g=GameState();kinds=set()
        b.tick(x-160,y,False,g)
        for _ in range(360):
            b.tick(x-1000,y+100,False,g)
            kinds.update(s[0] for s in b.shots)
        assert kinds=={'Angled','Down','Forward'} and g.lives==3
        # Isolate all projectile directions and test contact via tick.
        for kind,vx,vy in [('Angled',3,3),('Down',0,3),('Forward',4,0)]:
            b.reset();g=GameState();g.rings=7
            b.tick(x-160,y,False,g)
            b.shots=[[kind,x-100-vx,y+90-vy,vx,vy,0,1]]
            b.tick(x-100,y+102,False,g)
            assert g.rings==0 and g.pending==8 and not b.shots
        b.reset();g=GameState();b.tick(x-160,y,False,g)
        image=Image.new('RGBA',(320,240));b.draw(image,int(x)-120,int(y)-90)
        assert image.getbbox()
        print(f'FlameMobile {slot}: placement, bridge metadata, eight hits, cooldown, reward, body damage, all projectile directions, drawing and reset OK')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pack',type=Path)
    main(Pack(p.parse_args().pack))
