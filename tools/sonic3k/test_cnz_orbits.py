"""Synthetic orbit path and native configuration tests."""
import math
import unittest
from cnz_orbits import Orbit,Orbits


class Native:
    clock=23
    def __init__(self):self.commands=[]
    def configure_orbit(self,*args):self.commands.append(args)


class OrbitTests(unittest.TestCase):
    def make(self,rate=4,phase=0):
        return Orbit(12,100,200,24,16,rate,phase,(-16,-8,16,8))

    def test_quarter_turns_and_reset(self):
        r=self.make()
        for clock,expected in ((0,(100,200)),(64,(76,216)),(128,(52,200)),(192,(76,184)),(256,(100,200))):
            for actual,want in zip(r.position(clock),expected):
                self.assertAlmostEqual(actual,want)
        self.assertEqual(r.position(300,300),(100,200))
        r=self.make(-4)
        self.assertAlmostEqual(r.position(64)[1],184)

    def test_phase_and_speed_limit(self):
        r=self.make(4,256)
        self.assertAlmostEqual(r.position(64)[0],76)
        self.assertAlmostEqual(r.position(64)[1],184)
        for args in ((128,128,16,0),(24,16,0,0),(24,16,4,1024)):
            with self.assertRaises(ValueError):Orbit(1,0,0,*args,(-16,-8,16,8))

    def test_platform_index_after_barrels(self):
        n=Native();o=Orbits([self.make()])
        o.configure(n,3)
        self.assertEqual(n.commands,[(3,24,16,4,0)])
        self.assertEqual((o.epoch,o.clock),(23,23))
        o.reset(99);self.assertEqual(o.rows[0].position(o.clock,o.epoch),(100,200))


if __name__=='__main__':unittest.main()
