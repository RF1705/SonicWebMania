#!/usr/bin/env python3
"""Isolated original-resource ScrewMobile preview regression."""
import argparse
from pathlib import Path
from PIL import Image,ImageDraw
from export_aiz import Pack
from objects import GameState
from hcz_stage import HydroStage
from screw_mobile import ScrewMobile


def main(pack,screenshot=None):
    stage=HydroStage(pack,'3K_HCZ2');b=ScrewMobile(pack,stage)
    assert [(a.slot,a.trigger_x,a.trigger_y,a.half_width,a.half_height,a.x,a.water,a.capsule) for a in b.arenas]==[(760,16577,1768,32,140,17104,2016,777),(761,17928,616,32,140,18272,864,778)]
    assert (b.sprites.frame_count,b.mobile.frame_count,b.pilot.frame_count)==(151,26,135)
    for a in b.arenas:
        b.reset();g=GameState();g.rings=32
        b.tick(a.trigger_x-32,a.trigger_y+16,False,g);assert not b.active
        b.tick(a.trigger_x,a.trigger_y+156,False,g);assert not b.active
        b.tick(a.trigger_x,a.trigger_y+16,False,g);assert b.active and b.arena==a
        for _ in range(63):b.tick(a.x-160,a.water,False,g)
        assert b.phase=='bomb' and b.y==a.water-64
        for _ in range(30):b.tick(a.x-160,a.water,False,g)
        assert len(b.bombs)==1
        bx,by,vy,age=b.bombs[0]
        b.tick(bx,by+12,True,g);assert g.rings==0 and g.pending==8 and b.hp==8
        g=GameState();g.rings=32;g.invincible=10000
        for _ in range(60):
            b.tick(a.x-160,a.water,False,g)
            if b.plumes:break
        assert b.plumes
        px,py,age=b.plumes[0]
        assert b.vortex(px-8,py-16,True)==(1,-5)
        assert b.vortex(px+8,py-16,False)==(-1,-5)
        assert b.vortex(px+25,py-16,True) is None
        for _ in range(240):
            b.tick(a.x-160,a.water,False,g)
            if b.phase=='spin':break
        assert b.phase=='spin'
        b.plumes.clear();assert b.vortex(b.x,b.y+48,True)==(0,-4)
        im=Image.new('RGBA',(320,240));b.draw(im,int(b.x)-160,int(b.y)-80);assert im.getbbox()
        if screenshot and a==b.arenas[0]:
            cx,cy=stage.camera(b.x,b.y+32);im=Image.new('RGBA',(stage.W,stage.H),(32,64,96,255));mask=stage.terrain_palette.mask(im.size,cx,cy,a.water,[])
            for name in stage.behind:stage.draw_layer(im,name,cx,cy,mask)
            b.draw(im,cx,cy)
            for name in stage.front:stage.draw_layer(im,name,cx,cy,mask)
            ImageDraw.Draw(im).text((5,5),'SCREWMOBILE | original terrain and boss sprites | preview',fill='white',stroke_width=1,stroke_fill='black')
            im.resize((848,480),Image.Resampling.NEAREST).save(screenshot)
        for hp in range(7,-1,-1):
            b.tick(b.x,b.y+12,True,g);assert b.hp==hp and b.bounce
            if hp:
                for _ in range(33):b.tick(b.x,b.y+12,True,g)
                assert b.hp==hp
                b.tick(a.x-160,a.water,False,g)
        assert b.defeated and g.score==1000 and g.defeated=={a.slot}
        assert g.rings==32 and g.lives==3 and not b.bombs and not b.plumes
        assert b.vortex(b.x,b.y+48,True) is None
        for _ in range(48):b.tick(b.x,b.y+12,True,g)
        assert b.explosion==0 and g.score==1000
        blank=Image.new('RGBA',(320,240));b.draw(blank,int(b.x)-160,int(b.y)-80);assert not blank.getbbox()
        print(f'Arena {a.slot}: trigger, entry, timed bombs, damage, upward water flow, eight hits, cooldown, reward and rendering OK')
    b.reset();assert not b.active and b.hp==8


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pack',type=Path);p.add_argument('--screenshot',type=Path)
    a=p.parse_args();main(Pack(a.pack),a.screenshot)
