"""Asset-free rotating hazard regression tests."""
import unittest
from lbz_spikes import Rotor,Rotors,contact


class Native:
    plane=0
    state=(100,160,True)


class Game:
    lives=3
    pending=0
    invincible=0
    immunity=0
    def __init__(self):self.hits=[]
    def hurt(self,direction):self.hits.append(direction);self.pending=8


class RotorTests(unittest.TestCase):
    def test_rotation_and_reset(self):
        r=Rotor(1,100,100,radius_x=32,radius_y=24,count=1,period=96)
        self.assertEqual(r.position(0,0),(132,100))
        self.assertAlmostEqual(r.position(24,0)[0],100)
        self.assertAlmostEqual(r.position(24,0)[1],124)
        self.assertEqual(r.position(96,0),r.position(0,0))
        s=Rotors([r]);n=Native();g=Game()
        for _ in range(96):s.tick(n,n.state[:2],g)
        self.assertEqual(s.clock,96);s.reset();self.assertEqual(s.clock,0)
        reverse=Rotor(2,100,100,period=96,direction=-1)
        self.assertAlmostEqual(reverse.position(24,0)[1],76)

    def test_swept_relative_contact(self):
        self.assertIsNotNone(contact((60,160),(140,160),(100,148),(100,148)))
        self.assertIsNotNone(contact((100,160),(100,160),(60,148),(140,148)))
        self.assertIsNone(contact((60,100),(140,100),(100,148),(100,148)))
        self.assertIsNone(contact((60,160),(140,160),(100,80),(180,80)))

    def test_fast_crossing_and_plane_change(self):
        r=Rotor(1,100,148,count=1,phase=0)
        s=Rotors([r]);n=Native();g=Game();n.state=(180,160,True)
        s.tick(n,(80,160),g,before_plane=1);self.assertFalse(g.hits)
        s.reset();s.tick(n,(80,160),g,before_plane=0);self.assertEqual(g.hits,[-1])
        s.reset();g=Game();n.plane=1;s.tick(n,(80,160),g);self.assertFalse(g.hits)

    def test_immunity_and_single_hit(self):
        r=Rotor(1,100,148,count=1)
        s=Rotors([r,Rotor(2,100,148,count=1)])
        n=Native();n.state=(132,160,True);g=Game()
        g.invincible=1;s.tick(n,n.state[:2],g);self.assertFalse(g.hits)
        g.invincible=0;g.immunity=1;s.tick(n,n.state[:2],g);self.assertFalse(g.hits)
        g.immunity=0;s.tick(n,n.state[:2],g);self.assertEqual(len(g.hits),1)
        s.tick(n,n.state[:2],g);self.assertEqual(len(g.hits),1)

    def test_validation(self):
        for args in ({'count':0},{'period':0},{'radius_x':float('nan')},{'phase':96},{'direction':0}):
            with self.assertRaises(ValueError):Rotor(1,100,100,**args)
        with self.assertRaises(ValueError):Rotors([Rotor(1,100,100)]*2)


if __name__=='__main__':unittest.main()
