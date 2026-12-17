"""Asset-free guarded IceCap Act 1 -> Act 2 handoff."""
import unittest
from types import SimpleNamespace
from cnz_transition import CarnivalTransition


class Native:
    def __init__(self):self.closed=False;self.state=(100,100,True)
    def close(self):self.closed=True


class Scene:
    def __init__(self,pack,folder,act):
        self.pack=pack;self.FOLDER=folder;self.scene_id=act
        self.game=SimpleNamespace(score=4200,lives=2,rings=31,pending=0)
        self.boss=SimpleNamespace(complete=False);self.ticks=0
    def start_native(self,*args):return Native()
    def tick_native(self,*args,**kwargs):self.ticks+=1


class TransitionTests(unittest.TestCase):
    def make(self,first=('3K_ICZ','1'),second=('3K_ICZ','2'),factory=Scene):
        s=Scene(object(),*first);n=Native()
        t=CarnivalTransition(s,n,None,None,Scene,lambda *a:(*second,'IceCap 2',255),ice_factory=factory)
        return s,n,t

    def test_both_layouts_and_totals(self):
        for first,second in ((('3K_ICZ','1'),('3K_ICZ','2')),(('3K_ICZ1','1'),('3K_ICZ2','1'))):
            s,n,t=self.make(first,second)
            t.tick(0);self.assertEqual(s.ticks,1)
            s.boss.complete=True;s.game.pending=8;t.tick(0)
            self.assertEqual(t.age,0);s.game.pending=0
            for _ in range(t.DELAY):t.tick(0)
            self.assertTrue(n.closed);self.assertEqual((t.scene.FOLDER,t.scene.scene_id),second)
            self.assertEqual((t.scene.game.score,t.scene.game.lives,t.scene.game.rings),(4200,2,31))
            t.tick(0);self.assertEqual(t.scene.ticks,1)
            t.close();self.assertTrue(t.native.closed)

    def test_wrong_scene_and_failed_start(self):
        class Broken(Scene):
            def start_native(self,*args):raise RuntimeError('spawn failed')
        for s,n,t,error in ((*self.make(second=('3K_LBZ','1')),ValueError),(*self.make(factory=Broken),RuntimeError)):
            s.boss.complete=True
            for _ in range(t.DELAY-1):t.tick(0)
            with self.assertRaises(error):t.tick(0)
            self.assertIs(t.scene,s);self.assertFalse(n.closed)


if __name__=='__main__':unittest.main()
