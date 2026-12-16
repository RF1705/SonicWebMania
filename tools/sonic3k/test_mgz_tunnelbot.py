"""Asset-free regression for the experimental Tunnelbot."""
import math
import unittest
from mgz_tunnelbot import Arena,Tunnelbot


class Game:
    def __init__(self):
        self.lives=3;self.pending=0;self.invincible=0
        self.defeated=set();self.score=0;self.hits=[]
    def hurt(self,direction):self.hits.append(direction)


class TunnelbotTests(unittest.TestCase):
    def make(self):
        return Tunnelbot(Arena(42,500,300),None),Game()

    def test_activation_and_phases(self):
        b,g=self.make()
        b.tick(200,300,True,g)
        self.assertFalse(b.active)
        b.tick(500,300,False,g)
        self.assertTrue(b.active);self.assertTrue(b.quake)
        self.assertEqual(b.phase,'ceiling_drill')
        self.assertTrue(b.debris)
        for _ in range(40):b.tick(0,0,False,g)
        self.assertEqual(b.phase,'upper_exposed')
        for _ in range(80):b.tick(0,0,False,g)
        self.assertEqual(b.phase,'floor_drill')
        self.assertTrue(b.quake)
        for _ in range(40):b.tick(0,0,False,g)
        self.assertEqual(b.phase,'lower_exposed')

    def test_damage_cooldown_and_reward(self):
        b,g=self.make();b.active=True;b.age=40
        x=500+48*math.sin(41*math.tau/b.PERIOD)
        b.tick(x,260,True,g)
        self.assertEqual(b.hp,5)
        b.tick(x,260,True,g)
        self.assertEqual(b.hp,5)
        b.hp=1;b.cooldown=0;b.touching=False
        b.tick(x,260,True,g)
        self.assertTrue(b.defeated)
        self.assertEqual(g.score,1000);self.assertEqual(g.defeated,{42})
        for _ in range(50):b.tick(x,260,True,g)
        self.assertEqual(b.explosion,0);self.assertEqual(g.score,1000)

    def test_reset(self):
        b,g=self.make();b.tick(500,300,False,g)
        b.reset()
        self.assertFalse(b.active)
        self.assertFalse(b.debris);self.assertEqual(b.hp,6)


if __name__=='__main__':
    unittest.main()
