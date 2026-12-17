"""Closed elevator door, station, interruption and validation regressions."""
import unittest
from lbz_elevators import Elevator,Elevators


class Native:
    plane=0
    fallen=False
    def __init__(self):
        self.state=(120,320,True);self.moves=[];self.launches=[];self.block=False
    def tick_current(self,dx,dy):
        self.moves.append((dx,dy))
        if not self.block:self.state=(self.state[0]+dx,self.state[1]+dy,False)
    def launch(self,vx,vy):self.launches.append((vx,vy))


class ElevatorTests(unittest.TestCase):
    def make(self):
        r=Elevator(1,120,320,160,duration=64,door_ticks=8)
        return r,Elevators([r]),Native()

    def test_round_trip_and_doors(self):
        r,e,n=self.make();s=e.states[1]
        self.assertFalse(e.tick(n,down=True))
        self.assertFalse(e.tick(n,up=True,down=True))
        for _ in range(r.door_ticks):
            self.assertTrue(e.tick(n,up=True))
            self.assertEqual(n.state[1],320)
        self.assertEqual((s['phase'],s['closed']),('moving',1))
        for _ in range(r.duration):
            self.assertTrue(e.tick(n,down=True))
            self.assertEqual(s['closed'],1)
        self.assertEqual((s['phase'],s['station']),('opening',1))
        self.assertAlmostEqual(n.state[1],160)
        for _ in range(r.door_ticks):self.assertTrue(e.tick(n))
        self.assertIsNone(e.active);self.assertEqual(e.result,'complete')
        self.assertEqual(s['closed'],0);self.assertEqual(n.launches,[(3,0)])
        for _ in range(e.REENTRY):e.tick(n)
        self.assertFalse(e.tick(n,up=True))
        for _ in range(r.duration+2*r.door_ticks):self.assertTrue(e.tick(n,down=True))
        self.assertEqual(s['station'],0);self.assertAlmostEqual(n.state[1],320)
        self.assertEqual(n.launches,[(3,0),(3,0)])

    def test_interlock_and_plane(self):
        r,e,n=self.make()
        self.assertFalse(e.tick(n,up=True,allow_entry=False))
        n.plane=1;self.assertFalse(e.tick(n,up=True))
        n.plane=0;self.assertTrue(e.tick(n,up=True))
        n.plane=1;self.assertFalse(e.tick(n));self.assertEqual(e.result,'interrupted')

    def test_obstruction_and_damage(self):
        r,e,n=self.make();s=e.states[1]
        for _ in range(r.door_ticks):e.tick(n,up=True)
        n.block=True
        self.assertTrue(e.tick(n))
        self.assertEqual(e.result,'blocked');self.assertEqual(s['closed'],0)
        self.assertTrue(s['fault']);self.assertFalse(n.launches)
        for _ in range(e.REENTRY+1):self.assertFalse(e.tick(n,up=True))
        e.reset();n.block=False
        self.assertTrue(e.tick(n,up=True))
        self.assertFalse(e.tick(n,action=8));self.assertEqual(e.result,'interrupted')
        self.assertEqual(e.states[1]['closed'],0)

    def test_invalid(self):
        for args in ((1,120,320,320),(1,120,320,1600)):
            with self.assertRaises(ValueError):Elevator(*args)
        r,e,n=self.make()
        with self.assertRaises(ValueError):Elevators([r,r])


if __name__=='__main__':unittest.main()
