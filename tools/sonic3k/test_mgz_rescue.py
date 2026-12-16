"""Asset-free rescue, battle and landing state regression."""
import unittest
from types import SimpleNamespace
from mgz_flight import Flight,Drillster
from mgz_rescue import Rescue
from mgz_events import Region


class Battle:
    def __init__(self):
        self.flight=Flight();self.boss=Drillster()
        self.game=SimpleNamespace(lives=2,rings=17,score=300)
        self.ticks=[]
    def tick(self,*args):
        self.ticks.append(args)


class RescueTests(unittest.TestCase):
    def test_phase_sequence_and_shared_state(self):
        b=Battle();r=Rescue(b);g=b.game
        self.assertEqual(r.phase,'rescue')
        for _ in range(r.RESCUE_TICKS):r.tick(1,True,False,True)
        self.assertEqual(r.phase,'battle')
        self.assertEqual((b.flight.y,b.flight.sy),(115,139))
        self.assertFalse(b.ticks)
        r.tick(1,True,False,True)
        self.assertEqual(b.ticks[-1],(1,True,False,True))
        g.rings=0;g.score+=1000
        b.boss.defeated=True;b.boss.explosion=1
        r.tick()
        self.assertEqual(r.phase,'battle')
        b.boss.explosion=0;r.tick()
        self.assertEqual(r.phase,'landing')
        for _ in range(r.LAND_TICKS):r.tick()
        self.assertTrue(r.complete)
        self.assertEqual((b.flight.sx,b.flight.sy),(212,200))
        self.assertIs(b.game,g)
        self.assertEqual((g.lives,g.rings,g.score),(2,0,1300))
        n=len(b.ticks);r.tick();self.assertEqual(len(b.ticks),n)

    def test_game_over_stops_rescue(self):
        b=Battle();r=Rescue(b);b.game.lives=0
        r.tick();self.assertEqual(r.age,0)

    def test_flight_region_flag(self):
        self.assertFalse(Region('a',0,0,1,1).flight)
        self.assertTrue(Region('b',0,0,1,1,flight=True).flight)
        with self.assertRaises(ValueError):Region('c',0,0,1,1,flight=1)


if __name__=='__main__':unittest.main()
