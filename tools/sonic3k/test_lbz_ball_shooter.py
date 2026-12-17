"""Asset-free Egg Cannon attack and hatch control regression."""
import tempfile
import unittest
from pathlib import Path
from lbz_ball_shooter import Arena,BallShooter
from lbz_cannon_logic import HatchCycle,DESTROY_TICKS


class Native:
    plane=0
    state=(65,200,True)
    def __init__(self):self.platforms=[];self.queries=[]
    def set_platform_enabled(self,index,enabled):self.platforms.append((index,enabled))
    def hazard_floor(self,x,top,bottom,plane):
        self.queries.append((x,top,bottom,plane))
        return 200 if top<=200<=bottom else None


class Game:
    lives=3
    pending=0
    invincible=0
    def __init__(self):self.hits=[];self.score=0;self.defeated=set()
    def hurt(self,direction):self.hits.append(direction)


class CannonTests(unittest.TestCase):
    def make(self):
        b=BallShooter(Arena(42,200,200,48,272),2);n=Native();g=Game()
        b.bind(n)
        return b,n,g

    def test_hatch_fixture_and_cycle(self):
        b,n,g=self.make()
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'platforms';p.write_text('')
            b.append(p)
            self.assertEqual(p.read_text(),'42 200 152 0 0 0 -64 0 -12\n')
        n.plane=1;b.tick(n,n.state[:2],False,g);self.assertFalse(b.active)
        n.plane=0
        for _ in range(330):
            b.tick(n,n.state[:2],False,g)
            if b.open:break
        self.assertTrue(b.open);self.assertEqual(n.platforms,[(2,False),(2,True)])
        self.assertTrue(any(vx==-6 for _,_,vx,*_ in b.balls))
        for _ in range(130):b.tick(n,n.state[:2],False,g)
        self.assertFalse(b.open);self.assertEqual(n.platforms[-1],(2,False))
        b.bind(n);self.assertFalse(b.balls);self.assertEqual(n.platforms[-1],(2,False))

    def test_eight_distinct_hits_and_reward(self):
        b,n,g=self.make();b.active=True
        b.cycle=HatchCycle(phase='waiting',angle=256,rise=56)
        n.state=(b.x,b.initial_y-56+12,False)
        for hp in range(7,-1,-1):
            b.cooldown=0;b.touching=False
            self.assertEqual(b.tick(n,n.state[:2],True,g),(0,-5))
            self.assertEqual(b.hp,hp)
            b.tick(n,n.state[:2],True,g);self.assertEqual(b.hp,hp)
        self.assertFalse(b.open);self.assertEqual(n.platforms[-1],(2,False))
        self.assertEqual((g.score,g.defeated),(1000,{42}))
        for _ in range(DESTROY_TICKS):b.tick(n,n.state[:2],True,g)
        self.assertTrue(b.complete);self.assertEqual(g.score,1000)

    def test_closed_and_wrong_plane(self):
        b,n,g=self.make();b.active=True
        n.state=(b.x,b.y+12,False)
        b.tick(n,n.state[:2],True,g);self.assertEqual(b.hp,8);self.assertTrue(g.hits)
        b.cycle=HatchCycle(phase='waiting',angle=256,rise=56);n.plane=1;g.hits.clear()
        b.tick(n,n.state[:2],True,g);self.assertEqual(b.hp,8);self.assertFalse(g.hits)

    def test_projectile_sweep(self):
        b,n,g=self.make();b.active=True;b.age=30
        b.balls=[(120,188,-4,0,0,True)]
        n.state=(160,200,True)
        b.tick(n,(80,200),False,g)
        self.assertTrue(g.hits);self.assertEqual(b.balls[0][1],188)
        self.assertTrue(n.queries)
        g.hits.clear();b.balls=[(120,188,-4,0,0,True)]
        b.tick(n,(80,200),False,g,before_plane=1);self.assertFalse(g.hits)

    def test_bad_arena(self):
        with self.assertRaises(ValueError):Arena(42,160,200,140,180)


if __name__=='__main__':unittest.main()
