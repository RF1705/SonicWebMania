"""Asset-free tests for experimental MGZ enemy state and contact."""
import unittest
from types import SimpleNamespace
from mgz_enemies import Enemy, Enemies, pose


class Game:
    def __init__(self):
        self.lives=3;self.pending=0;self.invincible=0
        self.defeated=set();self.score=0;self.hits=[]
    def hurt(self,direction):
        self.hits.append(direction)


class EnemyTests(unittest.TestCase):
    def make(self,name):
        return Enemies([Enemy(1,name,100,100)],{name:SimpleNamespace()})

    def test_bubbles_vulnerable_and_protected(self):
        e=self.make('Harisenbo');g=Game()
        e.tick(100,100,True,False,g)
        self.assertEqual((g.defeated,g.score),({1},100))
        e.tick(100,100,True,False,g)
        self.assertEqual(g.score,100)
        e.reset();g=Game();e.ages[1]=60
        x,y,_=pose(e.rows[0],61)
        e.tick(x,y,True,True,g)
        self.assertEqual(len(g.hits),1)

    def test_spiker_disguise_and_rolling(self):
        e=self.make('Togemane');g=Game()
        e.tick(100,100,False,False,g)
        self.assertFalse(g.hits)
        e.ages[1]=24
        e.tick(100,88,True,False,g)
        self.assertEqual(len(g.hits),1)
        e.tick(100,88,True,True,g)
        self.assertEqual(g.score,100)

    def test_mantis_jump_and_activation_range(self):
        e=self.make('Hopper');g=Game()
        e.tick(900,900,True,True,g)
        self.assertEqual(e.ages[1],0)
        self.assertLess(pose(e.rows[0],24)[1],100)
        e.tick(100,100,True,False,g)
        self.assertEqual(g.score,100)

    def test_missing_sprite_cannot_hurt(self):
        e=Enemies([Enemy(1,'Harisenbo',100,100)],{})
        g=Game();e.tick(100,100,False,False,g)
        self.assertEqual(e.missing,['Harisenbo'])
        self.assertFalse(g.hits)


if __name__=='__main__':
    unittest.main()
