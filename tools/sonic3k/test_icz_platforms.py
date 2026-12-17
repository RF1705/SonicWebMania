"""Asset-free ice platform geometry and motion tests."""
import math
import tempfile
import unittest
from pathlib import Path
from icz_platforms import IcePlatform,IcePlatforms


class Native:
    clock=42
    def __init__(self):self.indices=[]
    def configure_ice_platform(self,index):self.indices.append(index)


class PlatformTests(unittest.TestCase):
    def test_motion_and_epoch(self):
        r=IcePlatform(1,120,160,24,-16,4,(-16,-8,16,8))
        for t,x,y in ((0,120,160),(64,144,144),(128,120,160),(192,96,176),(256,120,160)):
            px,py=r.position(t+42,42)
            self.assertAlmostEqual(px,x);self.assertAlmostEqual(py,y)

    def test_native_fixture(self):
        r=IcePlatform(1,120,160,24,-16,4,(-16,-8,16,8))
        p=IcePlatforms([r]);n=Native()
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/'platforms'
            p.write(file)
            self.assertEqual(file.read_text(),'1 120 160 24 -16 4 -16 -8 16\n')
        p.configure(n)
        self.assertEqual(n.indices,[0]);self.assertEqual(p.epoch,42)
        p.reset(80);self.assertEqual(p.clock,80)

    def test_invalid_motion(self):
        box=(-16,-8,16,8)
        for ax,ay,rate in ((0,0,4),(128,128,16),(24,16,0),(math.inf,0,4)):
            with self.assertRaises(ValueError):IcePlatform(1,120,160,ax,ay,rate,box)
        r=IcePlatform(1,120,160,24,16,4,box)
        with self.assertRaises(ValueError):IcePlatforms([r,r])


if __name__=='__main__':unittest.main()
