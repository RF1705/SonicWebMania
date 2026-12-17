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

    def test_corkey_rail_warning_and_fire(self):
        class FloorNative(Native):
            def __init__(self):self.queries=[]
            def hazard_floor(self,x,top,bottom,plane):
                self.queries.append((x,top,bottom,plane))
                return 224 if top<=224<=bottom else None
        r=Enemy(1,'corkey',100,64,phase=58)
        e=Enemies([r]);n=FloorNative();g=Game();n.state=(200,160,False)
        e.tick(n,n.state[:2],g)
        self.assertAlmostEqual(e.states[1]['x'],101.25)
        for _ in range(16):e.tick(n,n.state[:2],g)
        self.assertEqual(e.states[1]['age'],75)
        self.assertFalse(n.queries)
        self.assertEqual(e.states[1]['x'],101.25)
        e.tick(n,n.state[:2],g)
        self.assertEqual(e.states[1]['beam'],(76,224))
        self.assertTrue(all(b-a<=64 and p==0 for _,a,b,p in n.queries))
        self.assertEqual(n.queries[-1][2],270)
        n.state=(160,160,False)
        e.tick(n,(50,160),g);self.assertEqual(len(g.hits),1)
        e.reset();g=Game();e.states[1]['age']=75
        n.state=(100,260,False)
        e.tick(n,n.state[:2],g);self.assertFalse(g.hits)
        e.states[1]['age']=95
        e.tick(n,n.state[:2],g);self.assertIsNone(e.states[1]['beam'])

    def test_corkey_plane_and_attack(self):
        class FloorNative(Native):
            def hazard_floor(self,*args):return None
        e=Enemies([Enemy(1,'corkey',100,64,phase=75)])
        n=FloorNative();g=Game();n.state=(100,160,False);n.plane=1
        e.tick(n,n.state[:2],g);self.assertFalse(g.hits)
        n.plane=0;n.state=(90,70,False)
        self.assertEqual(e.tick(n,n.state[:2],g,True),(4,-5))
        self.assertEqual(g.defeated,{1})
        e.reset();self.assertIsNone(e.states[1]['beam'])

    def test_invalid(self):
        with self.assertRaises(ValueError):Enemy(1,'other',100,148)
        with self.assertRaises(ValueError):Enemies([Enemy(1,'orb',100,148)]*2)


if __name__=='__main__':unittest.main()
