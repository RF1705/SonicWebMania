"""Asset-free experimental Sonic/Tails air battle in screen coordinates.

Independent from the terrain probe; arena trigger and landing handoff are
not reconstructed. All movement constants are preview tuning.
"""
import math


def clamp(v,lo,hi):
    return min(hi,max(lo,v))


class Flight:
    W,H=424,240
    def __init__(self):
        self.reset()

    def reset(self):
        self.x=90.0;self.y=115.0
        self.vx=self.vy=0.0
        self.sx=self.x;self.sy=self.y+24
        self.svx=self.svy=0.0
        self.age=0;self.attack_age=0
        self.carried=True;self.facing=1

    def tick(self,direction=0,up=False,down=False,jump=False):
        if direction not in (-1,0,1):raise ValueError('Invalid flight direction')
        self.age+=1
        if direction:
            self.facing=direction
            self.vx=clamp(self.vx+direction*.25,-4,4)
        else:self.vx*=.9
        self.vy=clamp(self.vy+(.25 if down else .10)-(.65 if up else 0),-3.5,2.5)
        self.x=clamp(self.x+self.vx,16,self.W-16)
        self.y=clamp(self.y+self.vy,16,self.H-48)
        if self.carried and jump:
            self.carried=False;self.attack_age=0
            self.svx=self.vx+self.facing*2;self.svy=-5
        if self.carried:
            self.sx=self.x;self.sy=self.y+24
        else:
            self.attack_age+=1
            if self.attack_age<32:
                self.sx=clamp(self.sx+self.svx,8,self.W-8)
                self.sy=clamp(self.sy+self.svy,8,self.H-8)
                self.svy+=.28
            else:
                # Assist recovery after the attack; move rather than teleport.
                dx=self.x-self.sx;dy=self.y+24-self.sy
                d=math.hypot(dx,dy)
                if d<=8:
                    self.carried=True;self.attack_age=0
                    self.sx=self.x;self.sy=self.y+24
                    self.svx=self.svy=0
                else:
                    self.sx+=dx*8/d;self.sy+=dy*8/d

    @property
    def attacking(self):
        return not self.carried and self.attack_age<32


class Drillster:
    HP=8
    HIT_DELAY=32
    REWARD=1000
    PERIOD=240

    def __init__(self):
        self.reset()

    def reset(self):
        self.age=self.cooldown=self.explosion=0
        self.hp=self.HP;self.defeated=False;self.touching=False
        self.x=340.0;self.y=80.0
        self.phase='horizontal';self.dx=-1;self.dy=0

    def tick(self,flight,g):
        if g.lives<=0 or g.pending==4:return
        if self.defeated:
            self.explosion=max(0,self.explosion-1);return
        self.age+=1;self.cooldown=max(0,self.cooldown-1)
        t=(self.age-1)%self.PERIOD
        if t<100:
            self.phase='horizontal';self.x=440-4.6*t;self.y=85
            self.dx=-1;self.dy=0
        elif t<120:
            self.phase='turn';self.x=-40;self.y=85
        elif t<220:
            self.phase='vertical';self.x=260;self.y=270-3.1*(t-120)
            self.dx=0;self.dy=-1
        else:
            self.phase='turn';self.x=440;self.y=-40
        if self.phase=='turn':
            self.touching=False;return
        sx,sy=flight.sx,flight.sy-10
        drill_x=self.x+self.dx*34;drill_y=self.y+self.dy*34
        danger=math.hypot(sx-drill_x,sy-drill_y)<19
        body=abs(sx-self.x)<26 and abs(sy-self.y)<18
        tails=math.hypot(flight.x-drill_x,flight.y-drill_y)<19
        if danger or tails:
            g.hurt(-1 if sx<self.x else 1)
        elif body:
            if flight.attacking or g.invincible:
                if not self.cooldown and not self.touching:
                    self.hp-=1;self.cooldown=self.HIT_DELAY
                    if not self.hp:
                        self.defeated=True;self.explosion=60;g.score+=self.REWARD
            else:g.hurt(-1 if sx<self.x else 1)
        self.touching=body

    @property
    def complete(self):
        return self.defeated and not self.explosion
