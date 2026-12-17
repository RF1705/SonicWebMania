"""Synthetic tests for Carnival Night enemy behavior and score guards."""
import unittest
from types import SimpleNamespace
from cnz_enemies import Enemy,Enemies


class Game:
    def __init__(self):
        self.lives=3;self.pending=0;self.invincible=0;self.immunity=0
        self.rings=10;self.score=0;self.defeated=set()
    def hurt(self,direction):
        if self.immunity or self.invincible:return
        if self.rings:
            self.rings=0;self.pending=8;self.immunity=120
        else:self.lives-=1;self.pending=4


class EnemyTests(unittest.TestCase):
    def make(self,name='Clamer',sprites=True):
        row=Enemy(1,name,100,100)
        return row,Enemies([row],{name:object()} if sprites else {}),Game()

    def test_closed_clamer_and_damage_guard(self):
        row,e,g=self.make()
        self.assertEqual(e.tick(100,112,True,g),(5,-8))
        self.assertEqual(g.rings,10)
        e.tick(100,112,False,g)
        self.assertEqual((g.rings,g.pending,g.score),(0,8,0))
        self.assertFalse(g.defeated)
        age=e.ages[1]
        e.tick(100,112,True,g)
        self.assertEqual(e.ages[1],age)
        self.assertEqual(g.lives,3)

    def test_rolling_attack_defeats_closed_clamer(self):
        row,e,g=self.make()
        e.tick(100,112,True,g,rolling=True)
        self.assertEqual(g.score,100)
        self.assertEqual(g.defeated,{1})

    def test_open_clamer_awards_once(self):
        row,e,g=self.make()
        e.ages[1]=39
        e.tick(100,112,True,g)
        self.assertEqual(g.defeated,{1})
        self.assertEqual(g.score,100)
        for _ in range(20):e.tick(100,112,True,g)
        self.assertEqual(g.score,100)
        e.reset();self.assertEqual(e.ages[1],0)

    def test_bat_swoop_and_activation(self):
        row,e,g=self.make('Batbot')
        e.tick(500,500,False,g)
        self.assertEqual(e.ages[1],0)
        x,y,v=e.pose(row,60)
        self.assertAlmostEqual(x,180);self.assertAlmostEqual(y,148)
        self.assertTrue(v)
        e.ages[1]=59
        e.tick(x,y+12,True,g)
        self.assertEqual(g.score,100)

    def test_missing_sprite_never_hurts(self):
        row,e,g=self.make(sprites=False)
        self.assertEqual(e.missing,('Clamer',))
        e.tick(100,112,False,g)
        self.assertEqual(g.rings,10)
        self.assertFalse(e.rows)

    def test_visible_clamer_projectile_and_reset(self):
        row=Enemy(1,'Clamer',100,100)
        frame=SimpleNamespace(rect=(0,0,8,8))
        anim=SimpleNamespace(frames=[frame])
        sprite=SimpleNamespace(animations={'Spikeball':anim})
        e=Enemies([row],{'Clamer':sprite});g=Game()
        e.ages[1]=55
        e.tick(40,112,False,g)
        self.assertEqual(e.shots,[('Clamer',116,96,3,0,0)])
        e.tick(119,108,False,g)
        self.assertEqual((g.rings,g.pending),(0,8))
        self.assertFalse(e.shots)
        e.reset();self.assertEqual(e.ages[1],0)

    def test_sparkle_discharge_and_missing_projectile(self):
        row=Enemy(2,'Sparkle',100,100)
        e=Enemies([row],{'Sparkle':object()});g=Game()
        e.ages[2]=47
        e.tick(40,112,False,g)
        self.assertFalse(e.shots)
        self.assertFalse(e.pose(row,48)[2])
        frame=SimpleNamespace(rect=(0,0,8,8))
        sprite=SimpleNamespace(animations={'Spark':SimpleNamespace(frames=[frame])})
        e=Enemies([row],{'Sparkle':sprite});e.ages[2]=47
        e.tick(40,112,False,g)
        self.assertEqual(len(e.shots),2)
        self.assertEqual({shot[3] for shot in e.shots},{-2.5,2.5})
        e.reset();self.assertFalse(e.shots)

    def test_invincible_defeats_protected_enemy(self):
        row,e,g=self.make();g.invincible=10
        e.tick(100,112,False,g)
        self.assertEqual(g.score,100)


if __name__=='__main__':unittest.main()
