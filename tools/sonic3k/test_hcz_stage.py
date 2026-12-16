#!/usr/bin/env python3
"""Original HCZ scene layouts, Act 2 shared loaders and explicit handoff policy."""
import argparse
from pathlib import Path
from types import SimpleNamespace
import tempfile
import struct
import subprocess
from PIL import Image, ImageDraw
from export_aiz import Pack, md5, words
from hcz_stage import HydroStage, next_regular_scene, next_hydro_act
from objects import GameState
from hcz_enemies import HydroEnemies
from hcz_extra_enemies import HydroExtraEnemies
from hcz_current import Currents


def main(pack, probe=None, screenshot=None):
    a=HydroStage(pack);b=HydroStage(pack,'3K_HCZ2')
    assert (a.width,a.height,a.entity_count)==(14336,3072,845)
    assert (b.width,b.height,b.entity_count)==(18560,3072,814)
    assert b.spawn==(272*65536,2092*65536)
    assert list(b.layers)==['BG Low','BG High','FG Low','FG High','FG Supa High','Move']
    assert set(b.behind+b.front)==set(b.layers)
    assert len(b.entities['Ring'])==259 and len(b.entities['PlaneSwitch'])==44
    assert len(b.entities['Water'])==6 and len(b.entities['Capsule'])==2
    assert len(b.entities['HCZ2WallEvent'])==1
    assert len(b.terrain_palette.banks[1])==160
    def field(values,name):
        k=md5(name);return int.from_bytes(values[k] if k in values else values[words(k)],'little')
    water=[(slot,y/65536) for slot,x,y,values in b.entities['Water'] if field(values,'type')==0]
    assert water==[(349,1696)]
    assert len([r for r in b.entities['Water'] if field(r[3],'type')==3])==4
    assert len([r for r in b.entities['Water'] if field(r[3],'type')==2])==1
    assert all(field(r[3],'type')==field(r[3],'moveType')==field(r[3],'planeFilter')==0 and field(r[3],'filter')==255 for r in b.entities['Ring'])
    assert next_regular_scene(pack,'3K_HCZ1')[:2]==('3K_HCZ2','1')
    assert next_regular_scene(pack,'3K_HCZ2')[:2]==('3K_MGZ','1')
    e=HydroEnemies(pack,b.FOLDER);extra=HydroExtraEnemies(pack,b.FOLDER);c=Currents(pack,b.FOLDER)
    assert {name:sum(r[1]==name for r in e.rows) for name in ('Puff','Kapukapu')}=={'Puff':11,'Kapukapu':8}
    assert len(extra.rows)==16 and all(r[1]=='YadorinJet' for r in extra.rows)
    assert len(c.rows)==2 and not c.active_tags and not c.intro
    for slot,x,y,hw,hh,kind,tag,plane,wet,vx,vy in c.rows:
        assert c.select(x,y+16,0,True) is None
        c.active_tags.add(tag);assert c.select(x,y+16,0,True)==(slot,vx,vy)
        c.reset()
    # The handoff can be tested independently of the unbuilt native probe.
    a.game=GameState();a.game.score=3200;a.game.lives=2;a.game.rings=31;a.game.shield=1;a.game.defeated.add(806)
    a.boss=SimpleNamespace(defeated=False,explosion=0)
    def factory(pack,folder):
        s=HydroStage(pack,folder);s.game=GameState();return s
    def rejected():
        try:next_hydro_act(a,factory)
        except ValueError:return
        raise AssertionError('Premature handoff')
    rejected();a.boss.defeated=True;a.boss.explosion=1;rejected()
    a.boss.explosion=0;a.game.pending=4;rejected();a.game.pending=0
    n=next_hydro_act(a,factory)
    assert n.FOLDER==b.FOLDER and n.spawn==b.spawn
    assert (n.game.score,n.game.lives,n.game.rings,n.game.shield)==(3200,2,0,0)
    assert not n.game.defeated and a.game.rings==31 and a.game.defeated=={806}
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)/'hcz2.geo';b.fixture(f);data=f.read_bytes()
        assert struct.unpack_from('<HHii',data,8)==(1160,192,*b.spawn)
        assert data[20:20+2*1024*38]==b.masks
        assert data[20+2*1024*38:]==b.layers['FG Low'][3]+b.layers['FG High'][3]
        if probe:subprocess.run([str(probe),str(f)],check=True)
    def render(x,y,level):
        cx,cy=b.camera(x,y);im=Image.new('RGBA',(b.W,b.H),(32,64,96,255))
        mask=b.terrain_palette.mask(im.size,cx,cy,level,[])
        for name in b.behind+b.front:b.draw_layer(im,name,cx,cy,mask)
        return im
    wet=render(272,2092,1696);dry=render(272,2092,4000)
    assert wet.tobytes()!=dry.tobytes()
    assert render(1800,1968,1696).tobytes()!=wet.tobytes()
    if screenshot:
        ImageDraw.Draw(wet).text((5,5),'HYDROCITY 2 | original terrain preview',fill='white',stroke_width=1,stroke_fill='black')
        wet.resize((848,480),Image.Resampling.NEAREST).save(screenshot)
    print('Both original layouts, Act 2 water/ring/switch metadata, 35 reused enemies, two currents, scene handoff, fixture and rendering OK')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pack',type=Path);p.add_argument('--geometry-probe',type=Path);p.add_argument('--screenshot',type=Path)
    a=p.parse_args();main(Pack(a.pack),a.geometry_probe,a.screenshot)
