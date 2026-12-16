"""Synthetic tests for carrying, attack recovery and Egg Drillster contact."""
import unittest
from mgz_flight import Flight,Drillster


class Game:
    def __init__(self):
        self.lives=3;self.pending=0;self.invincible=0;self.score=0;self.hits=[]
    def hurt(self,direction):self.hits.append(direction)


class FlightTests(unittest.TestCase):
    def test_steering_and_bounds(self):
        f=Flight()
        for _ in range(200):f.tick(1,up=True)
        self.assertEqual((f.x,f.y),(408,16))
        self.assertEqual((f.sx,f.sy),(f.x,f.y+24))
        for _ in range(200):f.tick(-1,down=True)
        self.assertEqual((f.x,f.y),(16,192))

    def test_jump_and_recovery(self):
        f=Flight();f.tick(jump=True)
        self.assertTrue(f.attacking);self.assertFalse(f.carried)
        for _ in range(100):f.tick()
        self.assertTrue(f.carried);self.assertFalse(f.attacking)
        self.assertEqual((f.sx,f.sy),(f.x,f.y+24))

    def test_drill_and_body_contacts(self):
        f=Flight();b=Drillster();g=Game()
        b.age=20;f.sx=440-4.6*20-34;f.sy=95
        f.carried=False;f.attack_age=1
        b.tick(f,g)
        self.assertEqual(b.hp,8);self.assertEqual(len(g.hits),1)
        b.age=20;f.sx=440-4.6*20;f.sy=95
        b.tick(f,g);self.assertEqual(b.hp,7)
        b.tick(f,g);self.assertEqual(b.hp,7)

    def test_vertical_phase_and_defeat(self):
        f=Flight();b=Drillster();g=Game()
        b.age=150;b.tick(f,g)
        self.assertEqual((b.phase,b.dx,b.dy),('vertical',0,-1))
        b.age=20;b.hp=1;f.sx=348;f.sy=95
        f.carried=False;f.attack_age=1
        b.tick(f,g)
        self.assertTrue(b.defeated);self.assertFalse(b.complete)
        self.assertEqual(g.score,1000)
        for _ in range(60):b.tick(f,g)
        self.assertTrue(b.complete);self.assertEqual(g.score,1000)

    def test_reset(self):
        f=Flight();b=Drillster()
        f.tick(jump=True);b.hp=2
        f.reset();b.reset()
        self.assertTrue(f.carried);self.assertEqual(b.hp,8)


if __name__=='__main__':unittest.main()
