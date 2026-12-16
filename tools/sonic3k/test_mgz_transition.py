"""Asset-free regression for the Marble Garden act handoff."""
import unittest
from types import SimpleNamespace
from mgz_transition import Transition


class Native:
    def __init__(self):self.closed=False
    def close(self):self.closed=True


class Scene:
    FOLDER='3K_MGZ'
    def __init__(self,pack,act,events=None):
        self.pack=pack;self.scene_id=act;self.events=events
        self.game=SimpleNamespace(score=0,lives=3,rings=0,pending=0,shield=0,defeated=set())
        self.boss=SimpleNamespace(defeated=False,explosion=0) if act=='1' else None
        self.ticks=0
    def tick_native(self,*args):self.ticks+=1
    def start_native(self,*args):return Native()


class TransitionTests(unittest.TestCase):
    def make(self,resolver=lambda *args:('3K_MGZ','2','Marble Garden 2',255),factory=Scene):
        s=Scene(object(),'1');n=Native()
        return s,n,Transition(s,n,None,None,factory,resolver,events='act2 events')

    def test_guard_and_transfer(self):
        s,n,t=self.make()
        t.tick(0);self.assertEqual(s.ticks,1)
        s.boss.defeated=True;s.boss.explosion=1
        t.tick(0);self.assertEqual(s.ticks,2)
        s.boss.explosion=0;s.game.pending=8
        t.tick(0);self.assertIsNone(t.age)
        s.game.pending=0;s.game.score=1250;s.game.lives=2;s.game.rings=18
        s.game.shield=1;s.game.defeated.add(42)
        for _ in range(t.DELAY-1):t.tick(0)
        self.assertIs(t.scene,s);self.assertFalse(n.closed)
        t.tick(0)
        self.assertEqual(t.scene.scene_id,'2');self.assertTrue(n.closed)
        g=t.scene.game
        self.assertEqual((g.score,g.lives,g.rings),(1250,2,18))
        self.assertEqual(g.shield,0);self.assertFalse(g.defeated)
        self.assertEqual(t.scene.events,'act2 events')
        t.tick(0);self.assertEqual(t.scene.ticks,1)
        t.close();self.assertTrue(t.native.closed)

    def test_invalid_scene_keeps_native(self):
        s,n,t=self.make(lambda *args:('3K_OTHER','1'))
        s.boss.defeated=True
        for _ in range(t.DELAY-1):t.tick(0)
        with self.assertRaises(ValueError):t.tick(0)
        self.assertIs(t.native,n);self.assertFalse(n.closed)

    def test_failed_spawn_keeps_native(self):
        class Broken(Scene):
            def start_native(self,*args):raise RuntimeError('spawn failed')
        s,n,t=self.make(factory=Broken);s.boss.defeated=True
        for _ in range(t.DELAY-1):t.tick(0)
        with self.assertRaises(RuntimeError):t.tick(0)
        self.assertIs(t.scene,s);self.assertFalse(n.closed)


if __name__=='__main__':
    unittest.main()
