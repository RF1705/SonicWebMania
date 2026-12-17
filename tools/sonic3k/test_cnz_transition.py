"""Synthetic tests for Carnival Night act handoff and native ownership."""
import unittest
from types import SimpleNamespace
from cnz_transition import CarnivalTransition


class Native:
    def __init__(self):self.closed=False;self.state=(10,20,True)
    def close(self):self.closed=True


class Scene:
    def __init__(self,pack,folder='3K_CNZ1',act='1'):
        self.pack=pack;self.FOLDER=folder;self.scene_id=act
        self.game=SimpleNamespace(score=1200,lives=2,rings=17,pending=0,shield=1 if folder=='3K_CNZ1' else 0)
        self.boss=SimpleNamespace(complete=False)
        self.ticks=[]
    def tick_native(self,*args,**kwargs):self.ticks.append((args,kwargs))
    def start_native(self,*args):return Native()


class TransitionTests(unittest.TestCase):
    def make(self,resolver=lambda *a:('3K_CNZ2','1','Carnival Night 2',255),factory=Scene):
        s=Scene(object());n=Native()
        return s,n,CarnivalTransition(s,n,None,None,factory,resolver)

    def test_guard_and_transfer(self):
        s,n,t=self.make()
        t.tick(1,up=True)
        self.assertEqual(s.ticks[-1][1],{'up':True})
        s.boss.complete=True;s.game.pending=8
        t.tick(0);self.assertEqual(t.age,0)
        s.game.pending=0
        for _ in range(t.DELAY-1):t.tick(0)
        self.assertIs(t.scene,s);self.assertFalse(n.closed)
        t.tick(0)
        self.assertTrue(n.closed)
        self.assertEqual((t.scene.FOLDER,t.scene.scene_id),('3K_CNZ2','1'))
        self.assertEqual((t.scene.game.score,t.scene.game.lives,t.scene.game.rings),(1200,2,17))
        self.assertEqual(t.scene.game.shield,0)
        t.scene.boss.complete=True
        t.tick(1);self.assertEqual(len(t.scene.ticks),1)
        t.close();self.assertTrue(t.native.closed)

    def test_shared_folder(self):
        s,n,t=self.make(lambda *a:('3K_CNZ','2','Carnival Night 2',255))
        s.FOLDER='3K_CNZ';s.boss.complete=True
        for _ in range(t.DELAY):t.tick(0)
        self.assertEqual((t.scene.FOLDER,t.scene.scene_id),('3K_CNZ','2'))

    def test_unexpected_scene_keeps_native(self):
        s,n,t=self.make(lambda *a:('3K_OTHER','1','Other',255))
        s.boss.complete=True
        for _ in range(t.DELAY-1):t.tick(0)
        with self.assertRaises(ValueError):t.tick(0)
        self.assertIs(t.scene,s);self.assertFalse(n.closed)

    def test_failed_spawn_keeps_native(self):
        class Broken(Scene):
            def start_native(self,*args):raise RuntimeError('spawn failed')
        s,n,t=self.make(factory=Broken);s.boss.complete=True
        for _ in range(t.DELAY-1):t.tick(0)
        with self.assertRaises(RuntimeError):t.tick(0)
        self.assertIs(t.scene,s);self.assertFalse(n.closed)


if __name__=='__main__':unittest.main()
