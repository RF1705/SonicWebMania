"""Synthetic tests for the final MGZ tally and next-zone handoff."""
import unittest
from types import SimpleNamespace
from mgz_results import Results,time_bonus
from mgz_transition import Transition


class Native:
    def __init__(self):self.closed=False
    def close(self):self.closed=True


class Scene:
    def __init__(self,pack,folder='3K_MGZ',act='2'):
        self.pack=pack;self.FOLDER=folder;self.scene_id=act
        self.game=SimpleNamespace(lives=2,rings=12,score=300,pending=0)
        self.ticks=0;self.boss=None
    def start_native(self,*args):return Native()
    def tick_native(self,*args,**kwargs):self.ticks+=1


class ResultsTests(unittest.TestCase):
    def test_brackets(self):
        for ticks,expected in ((0,50000),(1799,50000),(1800,10000),
                               (3599,10000),(3600,5000),(18000,100),(36000,0)):
            self.assertEqual(time_bonus(ticks),expected)
        with self.assertRaises(ValueError):time_bonus(-1)

    def test_tally_skip_and_exactly_once(self):
        g=SimpleNamespace(rings=12,score=300)
        r=Results(g,18000)
        self.assertEqual(r.total,1300)
        r.tick();self.assertEqual(g.score,400)
        r.tick(skip=True);self.assertEqual(g.score,1600)
        self.assertEqual((r.remaining,r.paid),(0,1300))
        for _ in range(r.DELAY):r.tick()
        self.assertTrue(r.complete)
        for _ in range(10):r.tick(skip=True)
        self.assertEqual(g.score,1600)

    def make_transition(self,resolver=lambda *a:('3K_CNZ1','1','Carnival Night 1',255),factory=Scene):
        s=Scene(object());n=Native()
        t=Transition(s,n,None,None,None,resolver,next_factory=factory)
        t.results=Results(s.game,36000)
        return s,n,t

    def test_next_zone_and_native_lifecycle(self):
        s,n,t=self.make_transition()
        with self.assertRaises(ValueError):t.advance_zone()
        t.tick(0,jump=True)
        for _ in range(t.results.DELAY):t.tick(0)
        self.assertTrue(t.zone_complete);self.assertTrue(n.closed)
        self.assertEqual(t.scene.FOLDER,'3K_CNZ1')
        self.assertEqual((t.scene.game.lives,t.scene.game.score),(2,1500))
        t.tick(1);self.assertEqual(t.scene.ticks,1)
        t.close();self.assertTrue(t.native.closed)

    def test_failed_next_zone_preserves_native(self):
        s,n,t=self.make_transition(lambda *a:('3K_OTHER','1','Other',255))
        t.tick(0,jump=True)
        for _ in range(t.results.DELAY-1):t.tick(0)
        with self.assertRaises(ValueError):t.tick(0)
        self.assertIs(t.scene,s);self.assertFalse(n.closed)
        self.assertEqual(s.game.score,1500)


if __name__=='__main__':unittest.main()
