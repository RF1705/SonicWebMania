"""Synthetic tests for cannon capture, directional aim and release."""
import math
import unittest
from cnz_cannon import Cannon,Cannons


class Native:
    def __init__(self):
        self.state=(100,112,False);self.fallen=False
        self.launches=[];self.holds=0
    def launch(self,vx,vy):
        self.launches.append((vx,vy))
    def tick_current(self,vx,vy):
        assert (vx,vy)==(0,0)
        self.holds+=1


class CannonTests(unittest.TestCase):
    def make(self):
        return Native(),Cannons([Cannon(1,100,100)])

    def test_capture_aim_and_fire(self):
        n,c=self.make()
        self.assertTrue(c.capture(n,(70,112)))
        self.assertEqual(n.launches,[(0,0)])
        self.assertTrue(c.tick(n,direction=1))
        self.assertEqual(c.angle,1)
        c.tick(n,direction=1)
        self.assertEqual(c.angle,1)
        for _ in range(c.AIM_INTERVAL-1):c.tick(n,direction=1)
        self.assertEqual(c.angle,2)
        c.tick(n,jump=True)
        self.assertIsNone(c.active)
        self.assertAlmostEqual(n.launches[-1][0],12)
        self.assertAlmostEqual(n.launches[-1][1],0)
        self.assertEqual(c.cooldown,c.REENTRY_DELAY)

    def test_vertical_and_diagonal_launch(self):
        n,c=self.make();c.capture(n,n.state)
        c.tick(n,jump=True,up=True)
        self.assertEqual(n.launches[-1],(0,-12))
        c.reset();c.capture(n,n.state);c.tick(n,jump=True,down=True)
        self.assertAlmostEqual(n.launches[-1][0],0)
        self.assertAlmostEqual(n.launches[-1][1],12)
        c.reset();c.capture(n,n.state);c.tick(n,direction=-1,jump=True)
        self.assertAlmostEqual(n.launches[-1][0],-12/math.sqrt(2))
        self.assertAlmostEqual(n.launches[-1][1],-12/math.sqrt(2))

    def test_reentry_requires_exit_and_cooldown(self):
        n,c=self.make();c.capture(n,n.state);c.tick(n,jump=True)
        for _ in range(c.REENTRY_DELAY+2):self.assertFalse(c.capture(n,n.state))
        n.state=(50,112,False);self.assertFalse(c.capture(n,(100,112)))
        n.state=(100,112,False);self.assertTrue(c.capture(n,(50,112)))

    def test_miss_and_fast_crossing(self):
        n,c=self.make()
        n.state=(150,112,False)
        self.assertFalse(c.capture(n,(50,112)))
        self.assertFalse(c.tick(n,jump=True))
        self.assertFalse(n.launches)

    def test_fall_resets(self):
        n,c=self.make();c.capture(n,n.state)
        n.fallen=True;c.tick(n,jump=True)
        self.assertIsNone(c.active)
        self.assertEqual(n.launches,[(0,0)])


if __name__=='__main__':unittest.main()
