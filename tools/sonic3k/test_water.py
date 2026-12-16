#!/usr/bin/env python3
"""Original HCZ1 water placements, triggers, oxygen and bubble preview."""
import argparse
import math
from pathlib import Path
from PIL import Image
from export_aiz import Pack
from hydrocity import Hydrocity
from objects import GameState
from water import WaterState


def main(pack,screenshot=None):
    h=Hydrocity(pack);w=h.water
    assert w.initial_level==2000 and w.pools==[(3,384,1280,2688,1568)]
    assert [r[0] for r in w.sources]==list(range(629,638))
    assert [r[0] for r in w.triggers]==[567,568,822,830]
    assert w.surface_at(642,1279) is None and w.surface_at(642,1281)==1280
    assert w.surface_at(642,1568) is None and w.surface_at(642,2001)==2000
    for slot,x,y,hw,hh,left,right,rate in w.triggers:
        for side,target in ((-1,left),(1,right)):
            w.reset();g=GameState();w.tick(x+side*hw/2,y+16,g)
            assert w.target==target and w.level==2000+max(-rate,min(rate,target-2000)),(slot,w.level,w.target)
            for _ in range(math.ceil(abs(target-2000)/rate)+1):w.tick(x+side*hw/2,y+16,g)
            assert w.level==target
    print('Original global water, pool boundaries and all four height triggers OK')
    w.reset();g=GameState();g.rings=32
    w.tick(642,23,g);assert not w.underwater and w.air==1800
    w.tick(642,1310,g);assert w.transition=='enter' and w.underwater and w.air==1800 and len(w.splashes)==1
    for i in range(1,1800):
        w.tick(642,1310,g)
        assert w.air==1800-i and g.lives==3
        expected=5-(i-1080)//120 if i>=1080 else None
        assert w.countdown==expected
    w.tick(642,1310,g);assert w.air==0 and g.lives==2 and g.rings==0 and g.pending==4
    for _ in range(10):w.tick(642,1310,g)
    assert g.lives==2
    w.reset();g=GameState();w.tick(642,1310,g)
    for _ in range(300):w.tick(642,1310,g)
    w.tick(642,1279,g);assert w.transition=='exit' and not w.underwater and w.air==1800
    assert w.crossing_velocity(6,8,'enter')==(3,2)
    assert w.crossing_velocity(3,-3,'exit')==(3,-6)
    assert w.crossing_velocity(3,-6,'exit')==(3,-6)
    print('Air countdown 5..0, drowning once, surfacing and crossing velocity factors OK')
    for slot,x,y in w.sources:
        w.reset();g=GameState();g.rings=32
        for _ in range(245):w.tick(x+90,y+18,g)
        large=[b for b in w.bubbles if b[0]==x and b[3] and b[2]>=60]
        assert len(large)==1,(slot,large)
        bx,by,age,_=large[0];before=w.air
        w.tick(bx+4*math.sin((age+1)/12),by-w.BUBBLE_SPEED+18,g)
        assert w.air==1800 and before<1800 and g.rings==32 and g.lives==3
        assert not any(b[0]==x and b[3] for b in w.bubbles)
    print('All nine original emitters: generated rising large bubbles and replenished air OK')
    fresh=Hydrocity(pack);dry=fresh.render(4490,2091)
    for _ in range(245):fresh.observe(4490,2091)
    wet=fresh.render(4490,2091)
    assert dry.tobytes()!=wet.tobytes()
    assert fresh.water.underwater and fresh.water.bubbles and fresh.game.lives==3
    if screenshot:wet.resize((848,480),Image.Resampling.NEAREST).save(screenshot)
    print('Hydrocity.observe/render water integration OK')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pack',type=Path);p.add_argument('--screenshot',type=Path)
    a=p.parse_args();main(Pack(a.pack),a.screenshot)
