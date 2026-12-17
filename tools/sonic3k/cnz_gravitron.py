"""Experimental Egg Gravitron encounter, driven by local arena configuration."""
from dataclasses import dataclass
import math
import json


@dataclass(frozen=True)
class Arena:
    slot: int
    x: float
    floor: float
    left: float
    right: float

    def __post_init__(self):
        if not all(math.isfinite(v) for v in (self.x,self.floor,self.left,self.right)) or not self.left+48<self.x<self.right-48 or self.floor<100:
            raise ValueError('Invalid Gravitron arena')


class Gravitron:
    NAME='EGG GRAVITRON'
    HP=8
    PERIOD=240
    REWARD=1000

    def __init__(self,arena,sprite=None,body=None,ball=None):
        self.arena=arena;self.sprite=sprite;self.body=body;self.ball=ball
        self.reset()

    @classmethod
    def load(cls,stage,path):
        spec=json.loads(path.read_text(encoding='utf-8')).get(stage.FOLDER+'/'+stage.scene_id)
        if spec is None:return None
        from sprite_animation import SpriteFile
        from mgz_wheels import field
        slot=spec['slot']
        matches=[(x,y,v) for name in ('EggGravitron','Gravitron','CNZ2Boss') for s,x,y,v in stage.entities.get(name,[]) if s==slot]
        if len(matches)!=1 or field(matches[0][2],'filter')!=255:raise ValueError('Unknown Gravitron slot')
        x,_,_=matches[0]
        a=Arena(slot,x/65536,spec['floor'],spec['left'],spec['right'])
        if a.left<0 or a.right>=stage.width or a.floor>=stage.height:raise ValueError('Arena outside stage')
        sprite=SpriteFile(stage.pack,spec['sprite'])
        body=sprite.animations[spec['body']];ball=sprite.animations[spec['ball']]
        if not all(anim.frames and all(f.rect[2]>f.rect[0] and f.rect[3]>f.rect[1] for f in anim.frames) for anim in (body,ball)):
            raise ValueError('Missing visible Gravitron frames')
        return cls(a,sprite,body,ball)

    def reset(self):
        self.active=self.defeated=False
        self.age=self.explosion=self.cooldown=0
        self.hp=self.HP;self.touching=False
        self.phase='hover';self.ball_pos=None
        self.x=self.arena.x;self.y=self.arena.floor-100

    @property
    def complete(self):
        return self.defeated and not self.explosion

    def transform(self,tile,col,row):
        return tile

    def ground_pull(self,native,jump=False):
        if not self.active or self.defeated or self.phase!='field' or jump or not native.state[2]:return 0
        x,y=native.state[:2];a=self.arena
        if not a.left<=x<=a.right or abs(y-a.floor)>12:return 0
        return max(-.45,min(.45,(a.x-x)*.025))

    def tick(self,native,attacking,g):
        if g.lives<=0 or g.pending:return
        x,y=native.state[:2];a=self.arena
        if not self.active:
            if not a.left<=x<=a.right or abs(y-a.floor)>100:return
            self.active=True
        if self.defeated:
            self.explosion=max(0,self.explosion-1);return
        self.age+=1;self.cooldown=max(0,self.cooldown-1)
        t=(self.age-1)%self.PERIOD
        self.x=a.x;self.ball_pos=None
        if t<36:
            self.phase='hover';self.y=a.floor-100
        elif t<84:
            self.phase='drop';self.y=a.floor-100
            u=(t-36)/48
            self.ball_pos=(a.x,a.floor-14-68*(1-u)**2)
        elif t<168:
            self.phase='field';self.y=a.floor-100
            self.ball_pos=(a.x,a.floor-14)
        elif t<216:
            self.phase='pickup'
            self.y=a.floor-100+68*min(1,(t-168)/16)
            self.ball_pos=(a.x,a.floor-14)
        else:
            self.phase='retreat';self.y=a.floor-32-68*(t-216)/24
        center=y-12
        body=abs(x-self.x)<27 and abs(center-self.y)<21
        if self.ball_pos and math.hypot(x-self.ball_pos[0],center-self.ball_pos[1])<19:
            g.hurt(-1 if x<a.x else 1)
        elif self.phase=='field' and abs(x-a.x)<29 and a.floor-100<center<a.floor:
            g.hurt(-1 if x<a.x else 1)
        elif body:
            if self.phase=='pickup' and (attacking or g.invincible):
                if not self.touching and not self.cooldown:
                    self.hp-=1;self.cooldown=32
                    if not self.hp:
                        self.defeated=True;self.explosion=60;self.ball_pos=None
                        g.defeated.add(a.slot);g.score+=self.REWARD
                    self.touching=True
                    return (0,-5)
            else:g.hurt(-1 if x<a.x else 1)
        self.touching=body

    def draw(self,image,cx,cy,tile_at=None):
        if not self.active or self.complete:return
        from PIL import ImageDraw
        d=ImageDraw.Draw(image)
        a=self.arena
        if self.phase=='field' and not self.defeated:
            points=[]
            for i in range(13):
                y=a.floor-100+i*86/12
                x=a.x+18*math.sin(i*2.7+self.age*.6)
                points.append((x-cx,y-cy))
            d.line(points,fill='#a8eaff',width=3)
            d.line([(2*(a.x-cx)-x,y) for x,y in points],fill='#ffffaa',width=2)
        if self.sprite is not None:
            def frame(anim,x,y):
                f=anim.frames[(self.age//5)%len(anim.frames)]
                im=self.sprite.image(f,1)
                image.alpha_composite(im,(round(x)-cx+f.pivot[0],round(y)-cy+f.pivot[1]))
            if not self.cooldown%2 or self.defeated:frame(self.body,self.x,self.y)
            if self.ball_pos:frame(self.ball,*self.ball_pos)
        if self.defeated:
            for i in range(6):
                angle=i*math.tau/6;radius=60-self.explosion
                x=self.x-cx+radius*math.cos(angle);y=self.y-cy+radius*math.sin(angle)
                d.ellipse((x-3,y-3,x+3,y+3),fill='#ffb844')
