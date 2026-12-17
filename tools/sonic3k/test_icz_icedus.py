"""Synthetic Icedus shield, throw, collision and completion tests."""
import math
import unittest
from icz_icedus import Arena,Icedus


class Native:
    plane=0
    state=(70,200,True)
    floor=200
    def hazard_floor(self,x,top,bottom,plane):
        return self.floor if top<=self.floor<=bottom else None


class Game:
    lives=3
    pending=0
    invincible=0
    def __init__(self):
        self.score=0;self.defeated=set();self.hits=[]
    def hurt(self,direction):self.hits.append(direction)


class IcedusTests(unittest.TestCase):
    def make(self):
        return Icedus(Arena(42,160,200,48,272)),Native(),Game()

    def test_guard_and_shield(self):
        b,n,g=self.make()
        n.plane=1;b.tick(n,True,g);self.assertFalse(b.active)
        n.plane=0
        for _ in range(60):b.tick(n,False,g)
        self.assertEqual(b.phase,'shield');self.assertEqual(len(b.balls),8)
        self.assertTrue(all(abs(math.hypot(x-b.x,y-b.y)-44)<.001 for x,y,_,_ in b.balls))
        n.state=(b.x,b.y+12,False)
        b.tick(n,True,g);self.assertEqual(b.hp,6);self.assertTrue(g.hits)

    def test_throw_and_floor(self):
        b,n,g=self.make()
        for _ in range(121):b.tick(n,False,g)
        self.assertEqual(b.phase,'throw')
        self.assertEqual(len(b.balls),8)
        self.assertTrue(all(vy<0 for _,_,_,vy in b.balls))
        for _ in range(90):b.tick(n,False,g)
        self.assertEqual(b.phase,'exposed')
        self.assertFalse(b.balls)

    def test_exposed_hit_cooldown_and_reward(self):
        b,n,g=self.make();b.active=True
        for hp in range(5,-1,-1):
            b.age=180;b.cooldown=0;b.touching=False
            n.state=(136,180,False)
            self.assertEqual(b.tick(n,True,g),(0,-5))
            self.assertEqual(b.hp,hp)
            b.tick(n,True,g);self.assertEqual(b.hp,hp)
        self.assertTrue(b.defeated)
        self.assertEqual((g.score,g.defeated),(1000,{42}))
        for _ in range(60):b.tick(n,True,g)
        self.assertTrue(b.complete);self.assertEqual(g.score,1000)
        b.reset();self.assertEqual(b.hp,6);self.assertFalse(b.active)

    def test_falling_is_not_an_attack(self):
        b,n,g=self.make();b.active=True;b.age=180
        n.state=(136,180,False)
        b.tick(n,False,g)
        self.assertEqual(b.hp,6);self.assertTrue(g.hits)

    def test_bad_arena(self):
        with self.assertRaises(ValueError):Arena(42,160,200,140,180)


if __name__=='__main__':unittest.main()
