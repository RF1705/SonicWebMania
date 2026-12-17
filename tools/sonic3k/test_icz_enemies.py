"""Asset-free Penguinator patrol and Star Pointer shield/projectile tests."""
import unittest
from icz_enemies import Enemy,Enemies


class Native:
    plane=0
    state=(200,112,True)
    vx=0
    floor=112
    def hazard_floor(self,x,top,bottom,plane):
        return self.floor if self.floor is not None and top<=self.floor<=bottom else None


class Game:
    lives=3
    pending=0
    shield=0
    invincible=0
    def __init__(self):
        self.defeated=set();self.score=0;self.hits=[]
    def hurt(self,direction):
        self.hits.append(direction)


class EnemiesTests(unittest.TestCase):
    def make(self,family):
        return Enemies([Enemy(1,family,100,100)]),Native(),Game()

    def test_penguin_walk_slide_and_edge(self):
        e,n,g=self.make('penguin');s=e.states[1]
        e.tick(n,g);self.assertEqual(s['x'],100.75)
        s['age']=47
        e.tick(n,g);self.assertEqual(s['x'],103.5)
        n.floor=None
        e.tick(n,g);self.assertEqual(s['x'],103.5)
        self.assertEqual(s['facing'],-1)
        n.floor=112
        e.tick(n,g);self.assertEqual(s['x'],100.75)
        self.assertFalse(g.hits)

    def test_actual_jump_and_reward_once(self):
        e,n,g=self.make('penguin');n.state=(100,112,False)
        e.tick(n,g,False);self.assertEqual(len(g.hits),1)
        self.assertEqual(e.tick(n,g,True),(0,-5))
        self.assertEqual((g.defeated,g.score),({1},100))
        e.tick(n,g,True);self.assertEqual(g.score,100)
        e.reset();self.assertEqual(e.states[1]['x'],100)

    def test_star_shoots_four_and_becomes_vulnerable(self):
        e,n,g=self.make('star');s=e.states[1]
        for _ in range(192):e.tick(n,g)
        self.assertFalse(s['balls'])
        self.assertTrue(e.shots)
        n.state=(100,112,False)
        e.tick(n,g,True)
        self.assertEqual(g.defeated,{1})
        self.assertEqual(g.score,100)
        self.assertTrue(e.shots)
        e.reset();self.assertEqual(e.states[1]['balls'],set(range(4)))
        self.assertFalse(e.shots)

    def test_orbit_shield_removes_contacted_ball(self):
        e,n,g=self.make('star');s=e.states[1]
        n.state=(124,112,True);g.shield=1
        e.tick(n,g,True)
        self.assertEqual(s['balls'],{1,2,3})
        self.assertFalse(g.defeated);self.assertFalse(g.hits)
        e.shots=[(1,0,124,100,0,0,0)]
        e.tick(n,g)
        self.assertFalse(e.shots);self.assertFalse(g.hits)
        self.assertEqual(g.shield,1)

    def test_plane_and_invalid(self):
        e,n,g=self.make('star');n.plane=1;n.state=(100,112,True)
        for _ in range(200):e.tick(n,g,True)
        self.assertEqual(e.states[1]['age'],0)
        self.assertFalse(e.shots);self.assertFalse(g.defeated)
        with self.assertRaises(ValueError):Enemy(1,'unknown',100,100)
        with self.assertRaises(ValueError):Enemies([Enemy(1,'star',100,100)]*2)


if __name__=='__main__':unittest.main()
