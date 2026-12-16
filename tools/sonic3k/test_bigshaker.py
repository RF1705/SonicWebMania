#!/usr/bin/env python3
"""Original BigShaker placement and isolated encounter regression."""
import argparse
from pathlib import Path
from PIL import Image
from export_aiz import Pack
from objects import GameState
from bigshaker import BigShaker


def main(pack):
    b=BigShaker(pack);assert (b.slot,b.ox,b.oy)==(806,14112,1736)
    assert b.sprites.frame_count==50
    g=GameState();g.rings=32
    b.tick(0,0,False,g);assert not b.active and not b.vortex(b.ox,b.oy,True)
    b.tick(b.ox-150,b.oy,False,g);assert b.active and b.y==b.oy-325
    for _ in range(109):b.tick(b.ox-150,b.oy,False,g)
    assert b.phase=='hover' and b.y==b.oy
    assert b.vortex(b.ox,b.oy+70,True) is None
    for _ in range(80):b.tick(b.ox-150,b.oy,False,g)
    assert b.phase=='spin'
    assert b.vortex(b.x-80,b.y+84,True)==(2.5,0)
    assert b.vortex(b.x+80,b.y+84,True)==(-2.5,0)
    assert b.vortex(b.x,b.y+40,True)==(0,1.375)
    assert b.vortex(b.x,b.y+128,True)==(0,-1.375)
    assert b.vortex(b.x+144,b.y+84,True) is None
    assert b.vortex(b.x,b.y+84,False) is None
    image=Image.new('RGBA',(320,240));b.draw(image,int(b.x)-160,int(b.y)-80);assert image.getbbox()
    b.tick(b.x,b.y+100,True,g);assert g.rings==0 and g.pending==8 and b.hp==6
    g=GameState();g.rings=32;g.invincible=10000
    b.tick(b.ox-150,b.oy,False,g)
    for hp in range(5,-1,-1):
        b.tick(b.x,b.y+12,True,g)
        assert b.hp==hp and b.bounce
        if hp:
            for _ in range(b.HIT_DELAY+1):b.tick(b.x,b.y+12,True,g)
            assert b.hp==hp
            b.tick(b.ox-150,b.oy,False,g)
    assert b.defeated and b.hp==0 and g.score==1000 and g.defeated=={806}
    assert g.rings==32 and g.lives==3 and not b.vortex(b.x,b.y+84,True)
    for _ in range(48):b.tick(b.x,b.y+12,True,g)
    assert b.explosion==0 and g.score==1000
    blank=Image.new('RGBA',(320,240));b.draw(blank,int(b.x)-160,int(b.y)-80);assert not blank.getbbox()
    b.reset();b.tick(b.ox,b.oy,True,g);assert not b.active
    b.reset();g=GameState();g.shield=1
    for _ in range(110):b.tick(b.ox-150,b.oy,False,g)
    b.tick(b.x,b.y+12,False,g);assert g.shield==0 and g.pending==8
    b.reset();assert not b.active and b.hp==6 and not b.bounce
    print('BigShaker original placement, 50 frames, entry, vortex directions/range, agitator damage, six hits, cooldown, reward, shield and reset OK')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pack',type=Path)
    main(Pack(p.parse_args().pack))
