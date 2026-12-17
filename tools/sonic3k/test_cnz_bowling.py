"""Synthetic Bowling Spin indirect-hit and floor lifecycle tests."""
import unittest
from cnz_bowling import Arena,BowlingSpin


class Native:
    def __init__(self):
        self.state=(0,0,False);self.removals=[]
    def break_floor(self,*args):self.removals.append(args)


class Game:
    def __init__(self):
        self.lives=3;self.pending=0;self.score=0;self.defeated=set();self.hurts=0
    def hurt(self,direction):self.hurts+=1


class BowlingTests(unittest.TestCase):
    def make(self):
        return BowlingSpin(Arena(42,160,100,64,256,((6,12,2),(8,12,2)))),Native(),Game()

    def cycle(self,b,n,g,attack):
        if attack:
            n.state=(160,112,False)
            b.tick(n,True,g)
        else:
            n.state=(80,190,False)
            b.tick(n,False,g)
        n.state=(80,190,False)
        for _ in range(b.PERIOD-1):b.tick(n,False,g)

    def test_direct_hit_only_opens(self):
        b,n,g=self.make()
        b.tick(n,True,g);self.assertFalse(b.active)
        n.state=(160,112,False);b.tick(n,True,g)
        self.assertTrue(b.active);self.assertTrue(b.open);self.assertEqual(b.hp,5)
        for _ in range(10):b.tick(n,True,g)
        self.assertEqual(b.hp,5)
        n.state=(80,190,False)
        for _ in range(109):b.tick(n,False,g)
        self.assertEqual(b.hp,5)
        b.tick(n,False,g)
        self.assertEqual(b.hp,4)
        self.assertFalse(n.removals)

    def test_missed_cycle_breaks_floor_once(self):
        b,n,g=self.make()
        self.cycle(b,n,g,False)
        self.assertEqual(n.removals,[(6,12,2)])
        self.assertEqual(b.broken,{(6,12),(7,12)})
        self.assertEqual(b.transform(123,6,12),65535)
        self.assertEqual(b.transform(123,8,12),123)
        self.cycle(b,n,g,False)
        self.assertEqual(n.removals,[(6,12,2),(8,12,2)])
        self.cycle(b,n,g,False)
        self.assertEqual(len(n.removals),2)
        b.reset()
        self.assertFalse(b.broken);self.assertFalse(b.debris)
        self.assertEqual(b.transform(123,6,12),123)

    def test_defeat_and_reward_once(self):
        b,n,g=self.make()
        for _ in range(5):self.cycle(b,n,g,True)
        self.assertTrue(b.defeated)
        self.assertEqual((b.hp,g.score),(0,1000))
        self.assertEqual(g.defeated,{42})
        for _ in range(100):b.tick(n,True,g)
        self.assertTrue(b.complete);self.assertEqual(g.score,1000)

    def test_bad_arena(self):
        with self.assertRaises(ValueError):Arena(42,160,100,64,256,((6,12,2),(7,12,2)))


if __name__=='__main__':unittest.main()
