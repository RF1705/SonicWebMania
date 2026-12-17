"""Synthetic IceCap freeze timing, escape and damage tests."""
import unittest
from icz_freeze import Vent,Freezing


class Native:
    plane=0
    state=(100,100,True)
    clock=30
    def __init__(self):self.commands=[]
    def set_frozen(self,value):self.commands.append(value)


class Game:
    pending=0
    invincible=0
    immunity=0
    def __init__(self):self.hits=[]
    def hurt(self,direction):self.hits.append(direction);self.pending=8


class FreezeTests(unittest.TestCase):
    def make(self):
        return Freezing([Vent(80,60,120,110)]),Native(),Game()

    def test_warning_plane_and_invulnerability(self):
        f,n,g=self.make()
        n.clock=29;f.after_tick(n,g);self.assertFalse(f.frozen)
        n.clock=30;n.plane=1;f.after_tick(n,g);self.assertFalse(f.frozen)
        n.plane=0;g.invincible=1;f.after_tick(n,g);self.assertFalse(f.frozen)
        g.invincible=0;f.after_tick(n,g);self.assertTrue(f.frozen)
        self.assertEqual(n.commands,[True])

    def test_escape_requires_press_edges(self):
        f,n,g=self.make();f.after_tick(n,g)
        for _ in range(30):self.assertTrue(f.before_tick(n,g,True))
        self.assertEqual(f.presses,1)
        for _ in range(4):
            self.assertTrue(f.before_tick(n,g,False))
            self.assertTrue(f.before_tick(n,g,True))
        self.assertFalse(f.frozen);self.assertEqual(n.commands,[True,False])
        self.assertEqual(f.recovery,90);self.assertFalse(g.hits)
        f.after_tick(n,g);self.assertFalse(f.frozen)

    def test_timeout_and_reset(self):
        f,n,g=self.make();f.after_tick(n,g)
        for _ in range(120):f.before_tick(n,g,False)
        self.assertFalse(f.frozen);self.assertEqual(g.hits,[-1])
        self.assertEqual(n.commands,[True,False])
        f.reset();self.assertEqual((f.age,f.recovery,f.presses),(0,0,0))

    def test_damage_action_cancels_freeze(self):
        f,n,g=self.make();f.after_tick(n,g)
        self.assertFalse(f.before_tick(n,g,False,8))
        self.assertFalse(f.frozen);self.assertEqual(n.commands,[True,False])

    def test_bad_vent(self):
        with self.assertRaises(ValueError):Vent(0,0,10,10,period=40)
        with self.assertRaises(ValueError):Vent(0,0,10,10,plane=2)


if __name__=='__main__':unittest.main()
