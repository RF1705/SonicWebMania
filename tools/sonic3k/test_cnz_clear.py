"""Synthetic tests for guarded capsule completion and exact bonus accounting."""
import unittest
from types import SimpleNamespace
from cnz_clear import Capsule
from cnz_transition import CarnivalTransition


class Native:
    def __init__(self):self.closed=False;self.state=(100,100,False)
    def close(self):self.closed=True


class Scene:
    def __init__(self,pack,folder='3K_CNZ2',act='1'):
        self.pack=pack;self.FOLDER=folder;self.scene_id=act
        self.game=SimpleNamespace(score=1000,rings=20,lives=2,pending=0)
        self.boss=SimpleNamespace(complete=False)
        self.clear=Capsule(100,160)
        self.ticks=0
    def tick_native(self,*args,**kwargs):self.ticks+=1
    def start_native(self,*args):return Native()


class ClearTests(unittest.TestCase):
    def make(self):
        s=Scene(object());n=Native()
        return s,n,CarnivalTransition(s,n,None,None,Scene,lambda *a:('3K_ICZ','1','IceCap 1',255),ice_factory=Scene)

    def test_requires_boss_and_downward_button_crossing(self):
        s,n,t=self.make();c=s.clear;g=s.game;b=s.boss
        for y in (90,130):c.tick(100,y,b,g,36000)
        self.assertFalse(c.opened)
        b.complete=True
        for x,y in ((100,130),(100,90),(140,90),(140,130)):c.tick(x,y,b,g,36000)
        self.assertFalse(c.opened)
        c.tick(100,90,b,g,36000);c.tick(100,130,b,g,36000)
        self.assertTrue(c.opened);self.assertEqual(g.score,1000)

    def test_exact_bonus_and_next_zone(self):
        s,n,t=self.make();c=s.clear;g=s.game;b=s.boss
        b.complete=True;t.tick(0);self.assertEqual(t.age,0)
        c.tick(100,90,b,g,36000);c.tick(100,130,b,g,36000)
        t.tick(0);self.assertEqual(t.age,0)
        c.tick(100,130,b,g,36000,jump=True)
        for _ in range(c.results.DELAY):c.tick(100,130,b,g,36000)
        self.assertTrue(c.complete);self.assertEqual(g.score,3000)
        for _ in range(10):c.tick(100,130,b,g,36000)
        self.assertEqual(g.score,3000)
        for _ in range(t.DELAY):t.tick(0)
        self.assertTrue(n.closed)
        self.assertEqual(t.scene.FOLDER,'3K_ICZ')
        self.assertEqual((t.scene.game.score,t.scene.game.rings,t.scene.game.lives),(3000,0,2))
        t.tick(1);self.assertEqual(t.scene.ticks,1)

    def test_failed_icecap_start_preserves_native(self):
        s,n,t=self.make();s.boss.complete=True
        s.clear.tick(100,90,s.boss,s.game,36000)
        s.clear.tick(100,130,s.boss,s.game,36000)
        s.clear.tick(100,130,s.boss,s.game,36000,jump=True)
        for _ in range(s.clear.results.DELAY):s.clear.tick(100,130,s.boss,s.game,36000)
        class Broken(Scene):
            def start_native(self,*args):raise RuntimeError('spawn failed')
        t.ice_factory=Broken
        for _ in range(t.DELAY-1):t.tick(0)
        with self.assertRaises(RuntimeError):t.tick(0)
        self.assertIs(t.scene,s);self.assertFalse(n.closed)
        self.assertEqual(s.game.score,3000)


if __name__=='__main__':unittest.main()
