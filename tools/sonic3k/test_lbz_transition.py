"""Asset-free guarded Launch Base Act 1 -> Act 2 handoff."""
import unittest
from types import SimpleNamespace
from cnz_transition import CarnivalTransition


class Native:
    def __init__(self):self.closed=False;self.state=(100,100,True)
    def close(self):self.closed=True


class Scene:
    def __init__(self,pack,folder,act):
        self.pack=pack;self.FOLDER=folder;self.scene_id=act
        self.game=SimpleNamespace(score=4200,lives=2,rings=31,pending=0,shield=0,speed=0)
        self.boss=SimpleNamespace(complete=False);self.ticks=0
    def start_native(self,*args):return Native()
    def tick_native(self,*args,**kwargs):self.ticks+=1


class TransitionTests(unittest.TestCase):
    def make(self,first=('3K_LBZ','1'),second=('3K_LBZ','2'),factory=Scene):
        s=Scene(object(),*first);n=Native()
        s.game.shield=2;s.game.speed=90
        def wrong_factory(*args):raise AssertionError('Expected Launch Base factory')
        t=CarnivalTransition(s,n,None,None,wrong_factory,lambda *a:(*second,'Launch Base 2',255),launch_factory=factory)
        return s,n,t

    def test_completion_and_pending_gate(self):
        s,n,t=self.make()
        for _ in range(t.DELAY):t.tick(0)
        self.assertIs(t.scene,s);self.assertEqual(t.age,0)
        s.boss.complete=True;s.game.pending=8;t.tick(0)
        self.assertEqual(t.age,0);s.game.pending=0
        s.game.lives=0;t.tick(0);self.assertEqual(t.age,0)
        s.game.lives=2
        for _ in range(t.DELAY-1):t.tick(0)
        self.assertIs(t.scene,s);self.assertFalse(n.closed)
        t.tick(0);self.assertTrue(n.closed)

    def test_both_layouts_and_totals(self):
        for first,second in ((('3K_LBZ','1'),('3K_LBZ','2')),(('3K_LBZ1','1'),('3K_LBZ2','1'))):
            calls=[]
            def factory(*args):
                calls.append(args)
                return Scene(*args)
            s,n,t=self.make(first,second,factory);s.boss.complete=True
            for _ in range(t.DELAY):t.tick(0)
            self.assertTrue(n.closed);self.assertEqual(calls,[(s.pack,*second)])
            self.assertEqual((t.scene.FOLDER,t.scene.scene_id),second)
            g=t.scene.game
            self.assertEqual((g.score,g.lives,g.rings,g.shield,g.speed),(4200,2,31,0,0))
            t.scene.boss.complete=True
            for _ in range(t.DELAY):t.tick(0)
            self.assertEqual(t.age,0);self.assertEqual(t.scene.ticks,t.DELAY)
            t.close();self.assertTrue(t.native.closed)

    def test_wrong_scene_and_failed_start(self):
        class Broken(Scene):
            def start_native(self,*args):raise RuntimeError('spawn failed')
        for s,n,t,error in ((*self.make(second=('3K_LBZ','1')),ValueError),(*self.make(second=('3K_ICZ','2')),ValueError),(*self.make(factory=Broken),RuntimeError)):
            s.boss.complete=True
            for _ in range(t.DELAY-1):t.tick(0)
            with self.assertRaises(error):t.tick(0)
            self.assertIs(t.scene,s);self.assertFalse(n.closed)
            self.assertEqual((s.game.score,s.game.rings),(4200,31))


if __name__=='__main__':unittest.main()
