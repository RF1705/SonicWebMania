"""Portable BallShooter state model from static Origins PE analysis.

No PE or machine code is needed at runtime. See README for evidence and
remaining gaps between this model and the complete original entity.
"""
from dataclasses import dataclass

# StaticLoad initializes bytes at static object offset 0x0c (RVA 0x2490c0).
SHOT_ORDER=(0,2,1,2,0,1,2,1)
# State_Base_HatchOpen (RVA 0x24a210): spawn offset from first Platform
# entity, then signed 16.16 velocity's integer high word.
SHOT_PARAMS=(
    (8,-24,-6,-2),
    (8,-24,-4,-1),
    (8,24,-4,0),
)
GRAVITY=0x2000/65536
BALL_GRACE=15
HP=8
HIT_COOLDOWN=32
DESTROY_TICKS=161


@dataclass
class HatchCycle:
    phase: str='rise'
    angle: int=192
    timer: int=0
    rise: float=0
    shot_index: int=0

    def tick(self,stage_clock):
        """One original-style state tick; returns a shot type on firing."""
        step=1+int(stage_clock%16==0)
        if self.phase=='rise':
            self.rise=min(56,self.rise+.25)
            if self.rise==56:self.phase='opening';self.timer=0
        elif self.phase=='closing':
            self.angle=max(192,self.angle-step)
            if self.angle==192:self.phase='opening';self.timer=0
        elif self.phase=='opening':
            old=self.timer;self.timer+=1
            if old>=17:
                self.angle=min(256,self.angle+step)
                if self.angle==256:
                    shot=SHOT_ORDER[self.shot_index]
                    self.shot_index=(self.shot_index+1)%len(SHOT_ORDER)
                    self.phase='waiting';self.timer=0
                    return shot
        elif self.phase=='waiting':
            self.timer+=1
            if self.timer>=128:self.phase='closing';self.timer=0
        else:raise ValueError('Unknown cannon hatch state')
        return None

    @property
    def open(self):
        return self.angle==256 and self.phase in ('waiting','closing')

    @property
    def vulnerable(self):
        return self.phase!='rise'
