"""Asset-free Gravitron phase, field and hit tests."""
import unittest
from cnz_gravitron import Arena,Gravitron


class Native:
    def __init__(self,x=100,y=200,grounded=True):
        self.state=(x,y,grounded)


class Game:
    def __init__(self):
        self.lives=3;self.pending=0;self.invincible=0;self.score=0
        self.defeated=set();self.hurts=0
    def hurt(self,direction):self.hurts+=1


class GravitronTests(unittest.TestCase):
    def make(self):
        return Gravitron(Arena(42,160,200,64,256)),Native(),Game()

    def test_activation_and_phases(self):
        b,n,g=self.make()
        n.state=(0,200,True);b.tick(n,False,g);self.assertFalse(b.active)
        n.state=(100,200,True)
        for _ in range(36):b.tick(n,False,g)
        self.assertEqual(b.phase,'hover');self.assertIsNone(b.ball_pos)
        b.tick(n,False,g);self.assertEqual(b.phase,'drop')
        for _ in range(48):b.tick(n,False,g)
        self.assertEqual(b.phase,'field');self.assertEqual(b.ball_pos,(160,186))
        for _ in range(84):b.tick(n,False,g)
        self.assertEqual(b.phase,'pickup')
        for _ in range(48):b.tick(n,False,g)
        self.assertEqual(b.phase,'retreat')

    def test_ground_pull_and_escape(self):
        b,n,g=self.make();b.active=True;b.phase='field'
        self.assertAlmostEqual(b.ground_pull(n),.45)
        n.state=(220,200,True);self.assertAlmostEqual(b.ground_pull(n),-.45)
        self.assertEqual(b.ground_pull(n,jump=True),0)
        n.state=(220,170,False);self.assertEqual(b.ground_pull(n),0)
        n.state=(220,200,True);b.phase='pickup'
        self.assertEqual(b.ground_pull(n),0)

    def test_field_and_pickup_hits(self):
        b,n,g=self.make();b.active=True;b.age=100
        n.state=(160,160,False);b.tick(n,True,g)
        self.assertEqual(g.hurts,1);self.assertEqual(b.hp,8)
        b.age=184;n.state=(138,180,False)
        self.assertEqual(b.tick(n,True,g),(0,-5))
        self.assertEqual(b.hp,7)
        b.tick(n,True,g);self.assertEqual(b.hp,7)
        self.assertEqual(g.score,0)

    def test_victory_and_reset(self):
        b,n,g=self.make();b.active=True;n.state=(138,180,False)
        for _ in range(8):
            b.age=184;b.cooldown=0;b.touching=False
            b.tick(n,True,g)
        self.assertTrue(b.defeated);self.assertEqual(b.hp,0)
        self.assertEqual((g.score,g.defeated),(1000,{42}))
        for _ in range(90):b.tick(n,True,g)
        self.assertTrue(b.complete);self.assertEqual(g.score,1000)
        b.reset();self.assertEqual(b.hp,8);self.assertFalse(b.active)

    def test_bad_arena(self):
        with self.assertRaises(ValueError):Arena(42,160,200,140,180)


if __name__=='__main__':unittest.main()
