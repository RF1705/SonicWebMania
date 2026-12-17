"""Asset-free snowboard entry, dismount and reset tests."""
import unittest
from icz_snowboard import Route,Snowboard


class Native:
    def __init__(self):
        self.state=(10,100,True);self.commands=[]
    def set_snowboard(self,enabled):
        self.commands.append(enabled)


class SnowboardTests(unittest.TestCase):
    def make(self):
        return Snowboard(Route(20,300,50,200)),Native()

    def test_enter_jump_and_dismount(self):
        s,n=self.make()
        s.before_tick(n);self.assertFalse(s.active)
        n.state=(20,100,True);s.before_tick(n)
        self.assertTrue(s.active);self.assertEqual(n.commands,[True])
        n.state=(100,60,False);s.after_tick(n)
        self.assertTrue(s.active);self.assertFalse(s.grounded)
        s.before_tick(n);self.assertEqual(n.commands,[True])
        n.state=(300,120,True);s.after_tick(n)
        self.assertTrue(s.finished);self.assertFalse(s.active)
        self.assertEqual(n.commands,[True,False])
        n.state=(40,100,True);s.before_tick(n)
        self.assertFalse(s.active)

    def test_vertical_exit_and_respawn(self):
        s,n=self.make();n.state=(20,100,True);s.before_tick(n)
        n.state=(80,201,False);s.after_tick(n)
        self.assertTrue(s.finished)
        s.reset();n.state=(20,100,True);s.before_tick(n)
        self.assertTrue(s.active);self.assertEqual(s.age,0)
        self.assertEqual(n.commands,[True,False,True])

    def test_invalid_bounds(self):
        for args in ((30,20,50,200),(0,100,20,10),(0,float('inf'),0,100)):
            with self.assertRaises(ValueError):Route(*args)


if __name__=='__main__':unittest.main()
