"""Asset-free ice region bounds and native serialization tests."""
import unittest
from icz_ice import IceRegion,IceTerrain


class Native:
    def configure_ice(self,rows):self.rows=list(rows)


class IceTests(unittest.TestCase):
    def test_bounds_and_planes(self):
        r=IceRegion(10,20,30,40,1)
        self.assertTrue(r.contains(10,20,0))
        self.assertFalse(r.contains(30,20,0))
        self.assertFalse(r.contains(10,40,0))
        self.assertFalse(r.contains(10,20,1))
        self.assertTrue(IceRegion(0,0,50,50,3).contains(1,1,1))

    def test_invalid_regions(self):
        for args in ((0,0,0,10,3),(0,0,10,10,0),(0,0,10,10,4),(0,0,float('inf'),10,3)):
            with self.assertRaises(ValueError):IceRegion(*args)
        with self.assertRaises(ValueError):IceTerrain([IceRegion(0,0,10,10)]*257)

    def test_serialization(self):
        n=Native();IceTerrain([IceRegion(0,10,20,30),IceRegion(40,50,60,70,2)]).configure(n)
        self.assertEqual(n.rows,[(0,10,20,30,3),(40,50,60,70,2)])


if __name__=='__main__':unittest.main()
