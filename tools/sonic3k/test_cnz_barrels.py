"""Synthetic controller tests for Carnival Night barrels."""
import unittest
from cnz_barrels import Barrel,Barrels


class Native:
    def __init__(self):
        self.clock=0;self.riding=0;self.state=(100,100,True);self.commands=[]
    def schedule_platform_y(self,index,offset):
        self.commands.append((index,offset))


class BarrelTests(unittest.TestCase):
    def test_control_and_limits(self):
        n=Native();b=Barrels([Barrel(1,100,100),Barrel(2,200,100)])
        for _ in range(100):b.tick(n,up=True)
        self.assertEqual(b.offsets,[-96,0])
        for _ in range(100):b.tick(n,down=True)
        self.assertEqual(b.offsets,[96,0])
        previous=0
        for index,offset in n.commands:
            self.assertEqual(index,0);self.assertLessEqual(abs(offset-previous),4.000001)
            previous=offset

    def test_unoccupied_returns_to_origin(self):
        n=Native();b=Barrels([Barrel(1,100,100)])
        for _ in range(30):b.tick(n,down=True)
        n.riding=-1
        for _ in range(300):b.tick(n,up=True)
        self.assertAlmostEqual(b.offsets[0],0,delta=.1)
        b.reset();self.assertEqual(b.offsets,[0])

    def test_airborne_does_not_control(self):
        n=Native();n.state=(100,100,False)
        b=Barrels([Barrel(1,100,100)])
        b.tick(n,up=True);self.assertFalse(n.commands)


if __name__=='__main__':unittest.main()
