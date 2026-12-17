"""Regression for EXE-observed BallShooter timing and shot parameters."""
import unittest
from lbz_cannon_logic import HatchCycle,SHOT_ORDER,SHOT_PARAMS,GRAVITY,BALL_GRACE,HP,HIT_COOLDOWN,DESTROY_TICKS


class CannonLogicTests(unittest.TestCase):
    def test_rise_and_initial_open_delay(self):
        c=HatchCycle()
        for clock in range(1,224):self.assertIsNone(c.tick(clock))
        self.assertEqual((c.phase,c.rise),('rise',55.75))
        c.tick(224);self.assertEqual((c.phase,c.rise),('opening',56))
        for clock in range(225,242):c.tick(clock)
        self.assertEqual((c.timer,c.angle),(17,192))
        c.tick(242);self.assertEqual(c.angle,193)

    def test_angle_bonus_wait_and_close(self):
        c=HatchCycle(phase='opening',angle=254,timer=17)
        self.assertEqual(c.tick(32),0)
        self.assertEqual((c.angle,c.phase,c.timer),(256,'waiting',0))
        for clock in range(33,160):self.assertIsNone(c.tick(clock))
        self.assertEqual(c.phase,'waiting')
        c.tick(160);self.assertEqual(c.phase,'closing')
        c.tick(161);self.assertEqual(c.angle,255)
        c.angle=193;c.tick(176)
        self.assertEqual((c.phase,c.angle,c.timer),('opening',192,0))

    def test_full_pattern_repeats(self):
        c=HatchCycle();shots=[]
        for clock in range(1,3000):
            shot=c.tick(clock)
            if shot is not None:shots.append(shot)
            if len(shots)==9:break
        self.assertEqual(tuple(shots),SHOT_ORDER+(SHOT_ORDER[0],))

    def test_parameters(self):
        self.assertEqual(SHOT_PARAMS,((8,-24,-6,-2),(8,-24,-4,-1),(8,24,-4,0)))
        self.assertEqual((HP,HIT_COOLDOWN,DESTROY_TICKS,BALL_GRACE,GRAVITY),(8,32,161,15,.125))


if __name__=='__main__':unittest.main()
