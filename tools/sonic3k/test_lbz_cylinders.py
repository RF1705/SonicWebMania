"""Asset-free route motion, capture, interruption and validation."""
import unittest
from lbz_cylinders import Route,Cylinders


class Native:
    plane=0
    fallen=False
    def __init__(self,x=120,y=320,grounded=True):
        self.state=(x,y,grounded);self.moves=[];self.launches=[];self.block=False
    def tick_current(self,dx,dy):
        self.moves.append((dx,dy))
        if not self.block:self.state=(self.state[0]+dx,self.state[1]+dy,False)
    def launch(self,vx,vy):self.launches.append((vx,vy))


class RouteTests(unittest.TestCase):
    def test_up_and_down(self):
        for y,end,grounded in ((320,160,True),(160,320,False)):
            r=Route(1,120,y,end)
            c=Cylinders([r]);n=Native(y=y,grounded=grounded)
            for _ in range(r.duration):self.assertTrue(c.tick(n,1,False))
            self.assertIsNone(c.active);self.assertEqual(c.result,'complete')
            self.assertAlmostEqual(n.state[0],120);self.assertAlmostEqual(n.state[1],end)
            self.assertEqual(n.launches,[(3,0)])
            self.assertTrue(all(abs(dx)<=6 and abs(dy)<=6 for dx,dy in n.moves))
            self.assertTrue(any(dx>0 for dx,dy in n.moves))
            self.assertTrue(any(dx<0 for dx,dy in n.moves))

    def test_plane_entry_and_jump(self):
        r=Route(1,120,320,160);c=Cylinders([r]);n=Native()
        n.plane=1;self.assertFalse(c.tick(n,1,False))
        n.plane=0;self.assertFalse(c.tick(n,0,False))
        self.assertTrue(c.tick(n,1,False))
        self.assertFalse(c.tick(n,1,True))
        self.assertEqual(c.result,'interrupted');self.assertEqual(n.launches,[(3,-5)])
        self.assertFalse(c.tick(n,1,False))

    def test_blocked_and_damage(self):
        r=Route(1,120,320,160);c=Cylinders([r]);n=Native();n.block=True
        self.assertTrue(c.tick(n,1,False));self.assertEqual(c.result,'blocked')
        self.assertFalse(n.launches)
        c.reset();n.block=False
        self.assertTrue(c.tick(n,1,False))
        self.assertFalse(c.tick(n,1,False,action=8))
        self.assertEqual(c.result,'interrupted')

    def test_invalid(self):
        with self.assertRaises(ValueError):Route(1,120,320,160,radius=48,turns=6,duration=32)
        with self.assertRaises(ValueError):Route(1,120,320,320)
        r=Route(1,120,320,160)
        with self.assertRaises(ValueError):Cylinders([r,r])


if __name__=='__main__':unittest.main()
