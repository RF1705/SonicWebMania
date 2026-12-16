#!/usr/bin/env python3
"""Original Jawzun encounters and HCZ2 moving-wall state/visual masks."""
import argparse
from pathlib import Path
from PIL import Image, ImageDraw
from export_aiz import Pack
from objects import GameState
from hcz_stage import HydroStage
from jawzun import Jawzun
from hcz_wall import MovingWall


def main(pack,screenshot=None):
    j=Jawzun(pack);rows=j.rows[:]
    assert [r[0] for r in rows]==[493,494,495,496,498,501,502,505,506,507,514,515,516,517,518,519,520,521,522]
    assert all(r[3]==0 for r in rows) and j.sprites.frame_count==2
    assert not Jawzun(pack,'3K_HCZ1').rows
    for row in rows:
        slot,x,y,_=row;j.rows=[row]
        for side in (-1,1):
            j.reset();g=GameState();g.rings=8
            j.tick(x+side*384,y+12,False,g);assert not j.swimming
            j.tick(x+side*383,y+12,False,g);assert j.swimming[slot]==(x+side*2,side,1)
            for _ in range(10):j.tick(x+side*383,y+12,False,g)
            px,sign,age=j.swimming[slot];assert (px,sign,age)==(x+side*22,side,11)
            image=Image.new('RGBA',(128,96));j.draw(image,int(px)-64,int(y)-48,g);assert image.getbbox()
            j.tick(px+side*2,y+12,True,g);assert g.defeated=={slot} and g.score==100 and g.rings==8
            j.tick(px,y+12,True,g);assert g.score==100
            blank=Image.new('RGBA',(128,96));j.draw(blank,int(px)-64,int(y)-48,g);assert not blank.getbbox()
        for shield,rings in ((1,0),(0,5),(0,0)):
            j.reset();g=GameState();g.shield=shield;g.rings=rings
            j.tick(x-12,y+12,False,g)
            assert slot in j.spent and not j.swimming and g.score==0
            assert not g.shield and not g.rings and g.lives==(3 if shield or rings else 2)
        j.reset();g=GameState();g.invincible=60;j.tick(x-12,y+12,False,g)
        assert g.defeated=={slot} and g.score==100
    j.rows=rows;j.reset()
    print('Jawzun: 19 original placements, both directions, 384px trigger, 2px/frame, attack, damage and drawing OK')
    s=HydroStage(pack,'3K_HCZ2');w=MovingWall(s)
    assert (w.slot,w.x,w.y)==(621,2048,1824)
    assert set(w.tiles)=={(col,row) for col in range(64,96) for row in range(96,128)}
    for x,y in ((1008,1840),(3088,1840),(2048,1679),(2048,2128)):
        w.tick(x,y);assert not w.active and w.offset==0
    w.tick(2048,1840);assert w.active and w.pixels==.875
    for _ in range(7):w.tick(2695,1840)
    assert w.pixels==7
    for _ in range(8):w.tick(2696,1840)
    assert w.pixels==17
    for plane in (0,1):
        w.reset();samples=[(x,y,w.solid_at(x,y,plane)) for x in range(1000,1560,3) for y in range(1512,2070,5)]
        assert any(v for _,_,v in samples) and not all(v for _,_,v in samples)
        w.tick(2048,1840)
        assert all(w.solid_at(x,y,plane)==v for x,y,v in samples)
        for _ in range(7):w.tick(2048,1840)
        assert w.pixels==7 and all(w.solid_at(x+7,y,plane)==v for x,y,v in samples)
    w.reset();w.tick(2696,1840)
    for _ in range(1228):w.tick(2800,1840)
    assert w.finished and not w.active and w.pixels==1536
    w.tick(2800,1840);assert w.pixels==1536
    def render(offset):
        w.offset=offset*65536;cx,cy=1500,1720
        im=Image.new('RGBA',(s.W,s.H),(32,64,96,255));mask=s.terrain_palette.mask(im.size,cx,cy,1696,[])
        for name in s.behind:
            if name=='Move':w.draw(im,cx,cy,mask)
            else:s.draw_layer(im,name,cx,cy,mask)
        for name in s.front:s.draw_layer(im,name,cx,cy,mask)
        return im
    before=render(0);after=render(512);assert before.tobytes()!=after.tobytes()
    if screenshot:
        im=Image.new('RGB',(s.W*2,s.H+20),(15,22,32));im.paste(before,(0,20));im.paste(after,(s.W,20))
        d=ImageDraw.Draw(im);d.text((5,4),'Move layer: initial position',fill='white');d.text((s.W+5,4),'Move layer: +512 px',fill='white')
        im.resize((s.W*2*2,(s.H+20)*2),Image.Resampling.NEAREST).save(screenshot)
    w.reset();assert not w.active and not w.finished and w.pixels==0
    print('Wall: 1024 original tiles, trigger bounds, both speeds, 1536px stop, shifted masks on both planes, rendering and reset OK')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pack',type=Path);p.add_argument('--screenshot',type=Path)
    a=p.parse_args();main(Pack(a.pack),a.screenshot)
