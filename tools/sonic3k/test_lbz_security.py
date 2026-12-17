"""Asset-free alarm sensors, repeated interception and combat."""
import unittest
from lbz_security import Sensor,Security


class Native:
    plane=0
    state=(100,160,True)
    vx=4


class Game:
    lives=3
    pending=0
    invincible=0
    def __init__(self):self.score=0;self.hits=[]
    def hurt(self,direction):self.hits.append(direction);self.pending=8


class SecurityTests(unittest.TestCase):
    def make(self):
        return Security([Sensor(1,100,160,interval=30)]),Native(),Game()

    def test_swept_sensor(self):
        r=Sensor(1,100,160)
        self.assertTrue(r.crossed((60,160),(140,160)))
        self.assertFalse(r.crossed((60,100),(140,100)))
        self.assertFalse(r.crossed((60,160),(70,160)))

    def test_plane_and_reactivation(self):
        s,n,g=self.make()
        n.plane=1;s.tick(n,(60,160),g);self.assertFalse(s.active)
        n.plane=0;s.tick(n,(60,160),g,before_plane=1)
        self.assertTrue(s.active);self.assertEqual(len(s.bots),1)
        n.state=(500,160,True);s.tick(n,(100,160),g)
        self.assertFalse(s.active);self.assertFalse(s.bots)
        n.state=(100,160,True);s.tick(n,(60,160),g)
        self.assertTrue(s.active);self.assertEqual(len(s.bots),1)

    def test_repeat_and_bounded_spawn(self):
        s,n,g=self.make()
        s.tick(n,(60,160),g)
        for _ in range(60):
            # Keep the existing bot out of contact to verify the per-sensor cap.
            s.bots[0].update(x=100,y=60,vx=0,vy=0)
            s.tick(n,n.state[:2],g)
            self.assertEqual(len(s.bots),1)
        s.bots.clear()
        s.tick(n,n.state[:2],g)
        self.assertEqual(len(s.bots),1)

    def test_combat_and_reset(self):
        s,n,g=self.make()
        s.tick(n,(60,160),g)
        s.bots[0].update(x=100,y=148,vx=0,vy=0)
        n.state=(100,160,False)
        self.assertEqual(s.tick(n,(100,160),g,True),(4,-5))
        self.assertEqual(g.score,100);self.assertFalse(s.bots)
        s.tick(n,(100,160),g,True);self.assertEqual(g.score,100)
        s.reset();self.assertFalse(s.active);self.assertFalse(s.bots)
        s.tick(n,(60,160),g)
        s.bots[0].update(x=100,y=148,vx=0,vy=0)
        s.tick(n,(100,160),g,False)
        self.assertEqual(len(g.hits),1);self.assertEqual(g.score,100)

    def test_bad_sensor(self):
        with self.assertRaises(ValueError):Sensor(1,100,160,interval=0)
        with self.assertRaises(ValueError):Security([Sensor(1,100,160)]*2)


if __name__=='__main__':unittest.main()
