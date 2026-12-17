"""Synthetic single Twin Hammer encounter and floor collision tests."""
import unittest
from lbz_twin_hammer import Arena,TwinHammer


class Native:
    plane=0
    state=(65,200,True)
    def hazard_floor(self,x,top,bottom,plane):
        return 200 if top<=200<=bottom else None


class Game:
    lives=3
    pending=0
    invincible=0
    def __init__(self):self.hits=[];self.score=0;self.defeated=set()
    def hurt(self,direction):self.hits.append(direction)


class HammerTests(unittest.TestCase):
    def make(self):
        return TwinHammer(Arena(42,160,200,48,272)),Native(),Game()

    def test_activation_and_swing(self):
        b,n,g=self.make();n.plane=1;b.tick(n,n.state[:2],False,g)
        self.assertFalse(b.active);n.plane=0
        for _ in range(60):b.tick(n,n.state[:2],False,g)
        self.assertEqual(b.phase,'swing');self.assertEqual(len(b.chains),2)
        self.assertTrue(all(len(c)==3 for c in b.chains))
        for _ in range(5):b.tick(n,n.state[:2],False,g)
        self.assertEqual(len(b.drops),1)
        for _ in range(100):b.tick(n,n.state[:2],False,g)
        self.assertEqual(b.phase,'exposed');self.assertFalse(b.drops)

    def test_six_hits_and_completion(self):
        b,n,g=self.make();b.active=True
        for hp in range(5,-1,-1):
            b.age=160;b.pose(160);b.touching=False;b.cooldown=0
            n.state=(b.x-24,b.y+2,False)
            self.assertEqual(b.tick(n,n.state[:2],True,g),(0,-5))
            self.assertEqual(b.hp,hp)
            b.tick(n,n.state[:2],True,g);self.assertEqual(b.hp,hp)
        self.assertEqual(g.score,1000);self.assertEqual(g.defeated,{42})
        for _ in range(60):b.tick(n,n.state[:2],True,g)
        self.assertTrue(b.complete);self.assertEqual(g.score,1000)
        b.reset();self.assertEqual(b.hp,6);self.assertFalse(b.active)

    def test_not_attacking_and_wrong_plane(self):
        b,n,g=self.make();b.active=True;b.age=160;b.pose(160)
        n.state=(b.x-24,b.y+2,False)
        n.plane=1;b.tick(n,n.state[:2],True,g)
        self.assertEqual(b.hp,6);self.assertFalse(g.hits)
        n.plane=0;b.tick(n,n.state[:2],False,g)
        self.assertEqual(b.hp,6);self.assertTrue(g.hits)

    def test_drop_sweep_and_floor(self):
        b,n,g=self.make();b.active=True;b.age=150
        b.drops=[(100,185,10)]
        n.state=(100,200,True)
        b.tick(n,(50,200),False,g)
        self.assertFalse(b.drops);self.assertTrue(g.hits)

    def test_invalid_arena(self):
        with self.assertRaises(ValueError):Arena(42,160,200,140,180)


if __name__=='__main__':unittest.main()
