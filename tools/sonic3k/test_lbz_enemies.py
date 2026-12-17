"""Asset-free Launch Base enemy behavior tests."""
import unittest
from lbz_enemies import Enemy,Enemies


class Native:
    plane=0
    state=(100,160,False)
    vx=4


class Game:
    lives=3
    pending=0
    invincible=0
    def __init__(self):self.hits=[];self.defeated=set();self.score=0
    def hurt(self,direction):
        if not self.invincible:self.hits.append(direction);self.pending=8


class EnemyTests(unittest.TestCase):
    def test_snail_shell_and_shots(self):
        r=Enemy(1,'snail',100,148)
        n=Native();g=Game();e=Enemies([r])
        e.tick(n,n.state[:2],g,True)
        self.assertEqual(len(g.hits),1);self.assertFalse(g.defeated)
        g=Game();e.reset();e.states[1]['age']=75
        n.state=(200,160,False)
        e.tick(n,n.state[:2],g)
        self.assertEqual(len(e.shots),2)
        self.assertEqual({s[5] for s in e.shots},{-2.5,2.5})
        n.state=(90,160,False)
        self.assertEqual(e.tick(n,n.state[:2],g,True),(4,-5))
        self.assertEqual(g.score,100);self.assertEqual(g.defeated,{1})
        self.assertEqual(len(e.shots),2)
        e.reset();self.assertFalse(e.shots)

    def test_orb_motion_and_protection(self):
        e=Enemies([Enemy(1,'orb',100,148)])
        n=Native();g=Game();n.state=(200,160,False)
        e.tick(n,n.state[:2],g);self.assertEqual(e.states[1]['x'],100)
        e.tick(n,(190,160),g);self.assertEqual(e.states[1]['x'],101)
        self.assertEqual(len(e.weights(e.rows[0],e.states[1])),4)
        n.state=(101,160,False)
        e.tick(n,n.state[:2],g,True);self.assertFalse(g.defeated);self.assertTrue(g.hits)
        g=Game();g.invincible=1
        e.tick(n,n.state[:2],g);self.assertEqual(g.score,100)

    def test_ribot_weights_and_body(self):
        r=Enemy(1,'ribot',100,148)
        e=Enemies([r]);n=Native();g=Game()
        n.state=(112,180,False)
        e.tick(n,n.state[:2],g,True)
        self.assertTrue(g.hits);self.assertFalse(g.defeated)
        g=Game();e.reset();n.state=(100,152,False)
        self.assertEqual(e.tick(n,n.state[:2],g,True),(4,-5))
        self.assertEqual(g.defeated,{1})

    def test_plane_and_sweep(self):
        e=Enemies([Enemy(1,'snail',100,148,phase=70)])
        n=Native();g=Game();n.state=(150,160,False)
        e.tick(n,(50,160),g,True,before_plane=1);self.assertFalse(g.defeated)
        e.tick(n,(50,160),g,True,before_plane=0);self.assertEqual(g.defeated,{1})
        e.reset();g=Game();n.plane=1
        e.tick(n,(50,160),g,True);self.assertFalse(g.defeated)

    def test_invalid(self):
        with self.assertRaises(ValueError):Enemy(1,'other',100,148)
        with self.assertRaises(ValueError):Enemies([Enemy(1,'orb',100,148)]*2)


if __name__=='__main__':unittest.main()
