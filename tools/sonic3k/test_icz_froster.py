"""Asset-free Froster platform, freezing and two-phase boss tests."""
import unittest
from icz_froster import Arena,Froster
from icz_platforms import IcePlatform,IcePlatforms
from icz_freeze import Freezing


class Native:
    plane=0
    clock=0
    state=(90,240,True)
    def __init__(self):
        self.commands=[];self.freeze_commands=[]
    def set_platform_enabled(self,index,enabled):
        self.commands.append((index,enabled))
    def set_frozen(self,enabled):
        self.freeze_commands.append(enabled)


class Game:
    lives=3
    pending=0
    invincible=0
    immunity=0
    def __init__(self):
        self.score=0;self.defeated=set();self.hits=[]
    def hurt(self,direction):self.hits.append(direction)


class FrosterTests(unittest.TestCase):
    def make(self):
        p=IcePlatforms([IcePlatform(1,160,192,24,0,4,(-16,-8,16,8))])
        b=Froster(Arena(42,64,256,240),p,0)
        n=Native();g=Game();f=Freezing()
        b.bind(n)
        return b,n,g,f,p

    def test_activation_platform_and_plane(self):
        b,n,g,f,p=self.make()
        self.assertEqual(p.hidden,{1});self.assertEqual(n.commands,[(0,False)])
        n.plane=1;b.tick(n,False,g,f);self.assertFalse(b.active)
        n.plane=0;b.tick(n,False,g,f)
        self.assertTrue(b.active);self.assertEqual(p.hidden,set())
        self.assertEqual(n.commands,[(0,False),(0,True)])
        n.clock=64;b.tick(n,False,g,f)
        self.assertAlmostEqual(b.x,184)
        self.assertAlmostEqual(b.y,128)

    def test_warning_and_side_gas(self):
        b,n,g,f,p=self.make();b.tick(n,False,g,f)
        n.state=(120,196,True);b.age=36
        b.tick(n,False,g,f)
        self.assertEqual(b.phase,'warning');self.assertFalse(f.frozen)
        b.age=52;b.tick(n,False,g,f)
        self.assertTrue(f.frozen);self.assertEqual(n.freeze_commands,[True])
        self.assertEqual(b.hp,8)
        f.thaw(n)
        b.tick(n,False,g,f)
        self.assertFalse(f.frozen);self.assertEqual(n.freeze_commands,[True,False])

    def test_downward_jet_and_immunity(self):
        b,n,g,f,p=self.make();b.tick(n,False,g,f)
        b.age=128;n.state=(160,164,False)
        g.invincible=1;b.tick(n,False,g,f)
        self.assertEqual(b.phase,'gas');self.assertFalse(f.frozen)
        g.invincible=0;b.tick(n,False,g,f)
        self.assertTrue(f.frozen)

    def test_six_hits_detach_then_two_hits_win(self):
        b,n,g,f,p=self.make();b.tick(n,False,g,f)
        for hp in range(7,1,-1):
            b.age=1;b.cooldown=0;b.touching=False
            n.state=(160,140,False)
            self.assertEqual(b.tick(n,True,g,f),(0,-5))
            self.assertEqual(b.hp,hp)
            b.tick(n,True,g,f);self.assertEqual(b.hp,hp)
            self.assertEqual(b.detached,hp==2)
        self.assertEqual(p.hidden,{1});self.assertEqual(n.commands,[(0,False),(0,True),(0,False)])
        n.state=(90,240,True)
        for _ in range(32):b.tick(n,False,g,f)
        self.assertAlmostEqual(b.y,192)
        b.age=52;b.tick(n,False,g,f)
        self.assertFalse(b.jets)
        for hp in (1,0):
            b.age=1;b.cooldown=0;b.touching=False
            n.state=(160,204,False)
            self.assertEqual(b.tick(n,True,g,f),(0,-5))
            self.assertEqual(b.hp,hp)
        self.assertEqual((g.score,g.defeated),(1000,{42}))
        for _ in range(60):b.tick(n,True,g,f)
        self.assertTrue(b.complete);self.assertEqual(g.score,1000)
        p.reset(0);b.bind(n)
        self.assertEqual(b.hp,8);self.assertFalse(b.detached)
        self.assertEqual(p.hidden,{1});self.assertEqual(n.commands[-1],(0,False))

    def test_hurt_and_invalid_arena(self):
        b,n,g,f,p=self.make();b.tick(n,False,g,f)
        n.state=(160,140,False);b.tick(n,False,g,f)
        self.assertEqual(b.hp,8);self.assertTrue(g.hits)
        with self.assertRaises(ValueError):Froster(Arena(42,64,256,400),p,0)


if __name__=='__main__':unittest.main()
