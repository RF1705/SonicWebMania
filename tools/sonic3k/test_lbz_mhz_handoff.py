"""Asset-free handoff and optional original Mushroom Hill archive regression."""
import argparse
import struct
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from lbz_mhz_handoff import prepare_handoff


class Native:
    closed=False
    def close(self):self.closed=True


class Scene:
    def __init__(self,pack,folder,act):
        self.pack=pack;self.FOLDER=folder;self.scene_id=act
        self.game=SimpleNamespace(score=4800,lives=3,rings=22,shield=1,speed=40,invincible=10,immunity=5,pending=0)
        self.boss=SimpleNamespace(complete=True)
    def start_native(self,*args):return Native()


class HandoffTests(unittest.TestCase):
    def make(self):
        s=Scene(object(),'3K_LBZ2','1');n=Native()
        return s,n
    def test_explicit_gate_and_fresh_scene(self):
        s,n=self.make()
        def resolve(*args):return ('3K_MHZ','1','Mushroom Hill Zone 1',0)
        def run(confirmed):
            return prepare_handoff(s,n,None,None,resolve,Scene,exit_confirmed=confirmed)
        with self.assertRaises(ValueError):run(False)
        s.game.pending=8
        with self.assertRaises(ValueError):run(True)
        s.game.pending=0;s.game.lives=0
        with self.assertRaises(ValueError):run(True)
        s.game.lives=3
        target,new=run(True)
        self.assertEqual((target.FOLDER,target.scene_id),('3K_MHZ','1'))
        self.assertIsNot(new,n);self.assertFalse(n.closed)
        self.assertEqual((target.game.score,target.game.lives,target.game.rings,target.game.shield,target.game.speed,target.game.invincible,target.game.immunity),(4800,3,0,0,0,0,0))
        self.assertEqual((s.game.rings,s.game.shield,s.game.speed),(22,1,40))
    def test_wrong_scene_and_start_failure(self):
        s,n=self.make()
        with self.assertRaises(ValueError):
            prepare_handoff(s,n,None,None,lambda *a:('3K_MHZ','2'),Scene,exit_confirmed=True)
        class Broken(Scene):
            def start_native(self,*args):raise RuntimeError('start failed')
        with self.assertRaises(RuntimeError):
            prepare_handoff(s,n,None,None,lambda *a:('3K_MHZ','1'),Broken,exit_confirmed=True)
        self.assertFalse(n.closed);self.assertEqual(s.game.rings,22)


def real(path):
    from export_aiz import Pack
    from hcz_stage import next_regular_scene
    from mhz_stage import MushroomHill
    from plane_switches import load_switches
    p=Pack(path)
    assert next_regular_scene(p,'3K_LBZ2','1')[:2]==('3K_MHZ','1')
    assert next_regular_scene(p,'3K_MHZ','1')[:2]==('3K_MHZ','2')
    expected=[(1,1120,184,1049,400,1388,360,149,25,118,9,0),
              (2,1186,168,1085,336,1964,338,146,24,93,6,30)]
    for act,w,h,count,x,y,rings,switches,springs,mushrooms,platforms,jet in expected:
        s=MushroomHill(p,scene_id=str(act))
        assert (s.width,s.height,s.entity_count)==(w*16,h*16,count)
        assert s.spawn==(x*65536,y*65536)
        assert len(s.rings.positions)==rings
        assert len(load_switches(p,s.FOLDER,s.scene_id))==switches
        assert len(s.springs.positions)==springs
        assert len(s.entities['Mushroom'])==mushrooms
        assert len(s.entities['PlatShroom'])==platforms
        assert len(s.entities.get('JetMobile',[]))==jet
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'mhz.geo';s.fixture(f)
            data=f.read_bytes()
            assert struct.unpack_from('<HHii',data,8)==(w,h,*s.spawn)
            assert data[20:20+2*1024*38]==s.masks
            assert data[20+2*1024*38:]==s.layers['FG Low'][3]+s.layers['FG High'][3]
        image=s.render(x,y);assert image.size==(424,240)
        print(f'MHZ{act}: original geometry, spawn, entity inventory and render OK')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('pack',nargs='?',type=Path);a=p.parse_args()
    result=unittest.main(argv=[__file__],exit=False).result
    if not result.wasSuccessful():raise SystemExit(1)
    if a.pack:real(a.pack)
