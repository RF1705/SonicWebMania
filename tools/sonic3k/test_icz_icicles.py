"""Synthetic icicle trigger, swept impact, damage and reset tests."""
import unittest
from icz_icicles import Icicle,Icicles


class Native:
    plane=0
    state=(100,150,True)
    floor=180
    queries=[]
    def hazard_floor(self,x,top,bottom,plane):
        self.queries.append((x,top,bottom,plane))
        return self.floor if self.floor is not None and top<=self.floor<=bottom else None


class Game:
    lives=3
    pending=0
    def __init__(self):self.hits=[]
    def hurt(self,direction):self.hits.append(direction)


class IcicleTests(unittest.TestCase):
    def make(self,delay=3):
        h=Icicles([Icicle(1,100,60,24,delay=delay)])
        n=Native();n.queries=[];g=Game()
        return h,n,g

    def test_warning_and_plane(self):
        h,n,g=self.make();s=h.states[1]
        n.plane=1;h.tick(n,g,512)
        self.assertEqual(s['phase'],'hanging')
        n.plane=0;n.state=(200,150,True);h.tick(n,g,512)
        self.assertEqual(s['phase'],'hanging')
        n.state=(100,150,True)
        for _ in range(3):h.tick(n,g,512)
        self.assertEqual(s['phase'],'warning');self.assertEqual(s['y'],60)
        h.tick(n,g,512);self.assertEqual(s['phase'],'falling')

    def test_live_floor_and_damage_once(self):
        h,n,g=self.make(0);s=h.states[1]
        for _ in range(100):
            h.tick(n,g,512)
            if s['phase']=='shatter':break
        self.assertEqual(s['phase'],'shatter')
        self.assertEqual(s['y']+24,180)
        self.assertEqual(g.hits,[1])
        for _ in range(36):h.tick(n,g,512)
        self.assertEqual(s['phase'],'gone')
        self.assertEqual(g.hits,[1])
        h.reset();self.assertEqual(h.states[1]['phase'],'hanging')

    def test_floor_removed_during_fall(self):
        h,n,g=self.make(0);s=h.states[1]
        h.tick(n,g,512)
        n.floor=240;n.state=(220,150,True)
        for _ in range(100):
            h.tick(n,g,512)
            if s['phase']=='shatter':break
        self.assertEqual(s['y']+24,240)
        self.assertFalse(g.hits)

    def test_invalid(self):
        with self.assertRaises(ValueError):Icicle(1,100,60,0)
        with self.assertRaises(ValueError):Icicle(1,100,60,24,plane=2)
        r=Icicle(1,100,60,24)
        with self.assertRaises(ValueError):Icicles([r,r])


if __name__=='__main__':unittest.main()
