"""Asset-free tests for one-shot blackout, restoration, and respawn."""
import unittest
from cnz_lighting import LightRegion,Lighting


class LightingTests(unittest.TestCase):
    def make(self):
        return Lighting([LightRegion('blackout',0,0,10,10,.2,20),
                         LightRegion('restore',20,0,30,10,1,10)])

    def test_blackout_restore_and_reset(self):
        l=self.make()
        self.assertIsNone(l.tick(-1,5,0))
        self.assertEqual(l.value(),1)
        self.assertEqual(l.tick(5,5,10),'blackout')
        self.assertAlmostEqual(l.value(20),.6)
        self.assertIsNone(l.tick(5,5,30))
        self.assertAlmostEqual(l.value(),.2)
        self.assertEqual(l.tick(25,5,40),'restore')
        self.assertAlmostEqual(l.value(45),.6)
        self.assertEqual(l.value(50),1)
        self.assertIsNone(l.tick(5,5,60))
        l.reset()
        self.assertEqual(l.value(),1)
        self.assertEqual(l.tick(5,5,100),'blackout')

    def test_interrupted_fade_continuity(self):
        l=self.make()
        l.tick(5,5,10)
        before=l.value(20)
        l.tick(25,5,20)
        self.assertAlmostEqual(l.value(),before)
        self.assertAlmostEqual(l.value(25),.8)
        self.assertEqual(l.value(30),1)

    def test_instant_and_bounds(self):
        r=LightRegion('off',0,0,10,10,0,0)
        l=Lighting([r],initial=.8)
        self.assertFalse(r.contains(10,5))
        self.assertFalse(r.contains(5,10))
        l.tick(0,0,0)
        self.assertEqual(l.value(),0)
        for args in ((0,0,0,1,.5,20),(0,0,1,1,1.1,20),(0,0,1,1,.5,-1)):
            with self.assertRaises(ValueError):LightRegion('bad',*args)
        with self.assertRaises(ValueError):Lighting([r,r])


if __name__=='__main__':unittest.main()
