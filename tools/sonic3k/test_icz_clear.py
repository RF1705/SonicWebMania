"""Asset-free IceCap capsule and Launch Base handoff tests."""
import unittest
from types import SimpleNamespace
from cnz_clear import Capsule
from cnz_transition import CarnivalTransition


class Native:
    def __init__(self):
        self.closed=False;self.state=(100,100,False)
    def close(self):self.closed=True


class Scene:
    def __init__(self,pack,folder,act):
        self.pack=pack;self.FOLDER=folder;self.scene_id=act
        self.game=SimpleNamespace(score=4200,lives=2,rings=31,pending=0)
        self.boss=SimpleNamespace(complete=False)
        self.clear=Capsule(100,160);self.ticks=0
    def tick_native(self,*args,**kwargs):self.ticks+=1
    def start_native(self,*args):return Native()


class ClearTests(unittest.TestCase):
    def make(self,first=('3K_ICZ','2'),second=('3K_LBZ','1'),factory=Scene):
        s=Scene(object(),*first);n=Native()
        t=CarnivalTransition(s,n,None,None,Scene,lambda *a:(*second,'Launch Base 1',255),launch_factory=factory)
        return s,n,t

    def open(self,s):
        s.boss.complete=True
        s.clear.tick(100,90,s.boss,s.game,36000)
        s.clear.tick(100,130,s.boss,s.game,36000)
        self.assertTrue(s.clear.opened)

    def pay(self,s):
        s.clear.tick(100,130,s.boss,s.game,36000,jump=True)
        for _ in range(s.clear.results.DELAY):s.clear.tick(100,130,s.boss,s.game,36000)
        self.assertTrue(s.clear.complete)

    def test_boss_and_tally_gate(self):
        s,n,t=self.make()
        for y in (90,130):s.clear.tick(100,y,s.boss,s.game,36000)
        self.assertFalse(s.clear.opened)
        for _ in range(t.DELAY):t.tick(0)
        self.assertIs(t.scene,s)
        self.open(s)
        for _ in range(t.DELAY):t.tick(0)
        self.assertIs(t.scene,s)
        self.pay(s)
        self.assertEqual(s.game.score,7300)
        for _ in range(10):s.clear.tick(100,130,s.boss,s.game,36000)
        self.assertEqual(s.game.score,7300)

    def test_both_layouts_and_new_zone_totals(self):
        for first,second in ((('3K_ICZ','2'),('3K_LBZ','1')),(('3K_ICZ2','1'),('3K_LBZ1','1'))):
            s,n,t=self.make(first,second)
            self.open(s);self.pay(s)
            for _ in range(t.DELAY):t.tick(0)
            self.assertTrue(n.closed)
            self.assertEqual((t.scene.FOLDER,t.scene.scene_id),second)
            self.assertEqual((t.scene.game.score,t.scene.game.lives,t.scene.game.rings),(7300,2,0))
            t.tick(0);self.assertEqual(t.scene.ticks,1)
            t.close();self.assertTrue(t.native.closed)

    def test_wrong_scene_and_failed_start(self):
        class Broken(Scene):
            def start_native(self,*args):raise RuntimeError('spawn failed')
        for s,n,t,error in ((*self.make(second=('3K_LBZ','2')),ValueError),(*self.make(factory=Broken),RuntimeError)):
            self.open(s);self.pay(s)
            for _ in range(t.DELAY-1):t.tick(0)
            with self.assertRaises(error):t.tick(0)
            self.assertIs(t.scene,s);self.assertFalse(n.closed)
            self.assertEqual(s.game.score,7300)


if __name__=='__main__':unittest.main()
