#!/usr/bin/env python3
"""Original HCZ2 capsules, guarded completion and Marble Garden scene fixtures."""
import argparse
import struct
import tempfile
from pathlib import Path
from PIL import Image
from export_aiz import Pack
from objects import GameState
from hcz_stage import HydroStage, next_regular_scene
from hcz_clear import CapsuleClear, next_marble_garden
from screw_mobile import ScrewMobile
from marble_garden import MarbleGarden


def main(pack):
    s=HydroStage(pack,'3K_HCZ2');s.game=GameState();s.clear=CapsuleClear(pack,s);s.boss=ScrewMobile(pack,s)
    c,b=s.clear,s.boss
    assert c.capsules=={777:(17104,2016),778:(18318,864)}
    assert c.sprites.frame_count==12 and c.animals.frame_count==41
    for a in b.arenas:
        c.reset();b.reset();g=s.game=GameState();g.rings=32;g.score=1000;g.lives=2
        x,y=c.capsules[a.capsule];top=y+c.BUTTON_Y
        def cross(px):
            c.tick(px,top-5,b,g);c.tick(px,top+5,b,g)
        def rejected():
            try:next_marble_garden(s,MarbleGarden)
            except ValueError:return
            raise AssertionError('Premature zone handoff')
        cross(x);assert not c.opened;rejected()
        # Isolate the capsule gate from the boss simulation.
        b.active=True;b.defeated=True;b.arena=a;b.explosion=1
        cross(x);assert not c.opened;rejected()
        b.explosion=0;g.pending=8;cross(x);assert not c.opened;g.pending=0
        other=next(v for k,v in c.capsules.items() if k!=a.capsule)
        c.tick(other[0],other[1]-53,b,g);c.tick(other[0],other[1]-43,b,g)
        assert not c.opened
        c.previous=None  # isolate the upward approach from the distant capsule sample
        c.tick(x,top+5,b,g);c.tick(x,top-5,b,g);assert not c.opened
        cross(x+17);assert not c.opened
        closed=Image.new('RGBA',(192,144));c.draw(closed,int(x)-96,int(y)-72);assert closed.getbbox()
        cross(x);assert c.opened and c.selected==a.capsule and c.bonus==3200 and g.score==1000
        rejected()
        for _ in range(c.DELAY-1):c.tick(x,top,b,g)
        assert not c.complete and g.score==1000
        c.tick(x,top,b,g);assert c.complete and c.paid==3200 and g.score==4200
        for _ in range(20):c.tick(x,top,b,g)
        assert g.score==4200
        mg=next_marble_garden(s,MarbleGarden)
        assert (mg.FOLDER,mg.scene_id)==('3K_MGZ','1') and mg.game.score==4200 and mg.game.lives==2
        assert mg.game.rings==0 and not mg.game.defeated and g.rings==32
        c.age=20;opened=Image.new('RGBA',(192,144));c.draw(opened,int(x)-96,int(y)-72)
        assert opened.getbbox() and closed.tobytes()!=opened.tobytes()
        print(f'Capsule {a.capsule}: boss gate, correct arena, downward contact, animals, one-time bonus and zone handoff OK')
    assert next_regular_scene(pack,'3K_HCZ2')[:2]==('3K_MGZ','1')
    assert next_regular_scene(pack,'3K_MGZ','1')[:2]==('3K_MGZ','2')
    for act,width,height,count,x,y,layers in [('1',12288,4608,1137,192,3840,4),('2',16768,4096,954,352,2238,7)]:
        mg=MarbleGarden(pack,act)
        assert (mg.width,mg.height,mg.entity_count,len(mg.layers))==(width,height,count,layers)
        assert mg.spawn==(x*65536,y*65536) and mg.terrain_palette is None
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'mgz.geo';mg.fixture(path);data=path.read_bytes()
            assert struct.unpack_from('<HHii',data,8)==(width//16,height//16,*mg.spawn)
            assert data[20:20+2*1024*38]==mg.masks
            assert data[20+2*1024*38:]==mg.layers['FG Low'][3]+mg.layers['FG High'][3]
        other=(1300,1800) if act=='1' else (x+768,y)
        assert mg.render(x,y).tobytes()!=mg.render(*other).tobytes()
        print(f'MGZ{act}: original layout, spawn, exact collision fixture and terrain render OK')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pack',type=Path)
    main(Pack(p.parse_args().pack))
