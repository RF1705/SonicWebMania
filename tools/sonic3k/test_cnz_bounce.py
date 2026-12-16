"""Synthetic tests for swept bounce objects and one-shot contact."""
import unittest
from cnz_bounce import BounceObject,BounceObjects,contact,impulse


class Native:
    def __init__(self):self.state=(100,112,False);self.launches=[]
    def launch(self,vx,vy):self.launches.append((vx,vy))


class BounceTests(unittest.TestCase):
    def test_balloon_pops_once_until_reset(self):
        n=Native();b=BounceObjects([BounceObject(1,'balloon',100,100)])
        b.tick(n,(50,112))
        self.assertEqual(n.launches,[(0,-9)])
        self.assertEqual(b.popped,{1})
        n.state=(50,112,False);b.tick(n,(100,112))
        n.state=(100,112,False);b.tick(n,(50,112))
        self.assertEqual(len(n.launches),1)
        b.reset();b.tick(n,(50,112))
        self.assertEqual(len(n.launches),2)

    def test_bumper_recoil_and_latching(self):
        n=Native();b=BounceObjects([BounceObject(1,'bumper',100,100)])
        n.state=(85,112,False);b.tick(n,(50,112))
        self.assertEqual(n.launches,[(-8,0)])
        self.assertEqual(b.flash,{1:8})
        b.tick(n,(85,112));self.assertEqual(len(n.launches),1)
        n.state=(50,112,False);b.tick(n,(85,112))
        n.state=(115,112,False);b.tick(n,(150,112))
        self.assertEqual(n.launches[-1],(8,0))
        self.assertEqual(len(n.launches),2)

    def test_fast_crossing_and_miss(self):
        r=BounceObject(1,'bumper',100,100)
        self.assertTrue(contact(r,(50,112),(150,112)))
        self.assertEqual(impulse(r,(150,112),(50,112)),(-8,0))
        self.assertFalse(contact(r,(50,150),(150,150)))
        self.assertEqual(impulse(r,(100,112),(100,112)),(0,-8))

    def test_at_most_one_launch_per_tick(self):
        n=Native();b=BounceObjects([BounceObject(1,'balloon',100,100),BounceObject(2,'bumper',100,100)])
        b.tick(n,(50,112))
        self.assertEqual(len(n.launches),1)


if __name__=='__main__':unittest.main()
