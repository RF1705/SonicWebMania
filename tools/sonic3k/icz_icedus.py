"""Opt-in Big Icedus preview: orbiting shield and falling snowball attack."""
from dataclasses import dataclass
import json
import math


@dataclass(frozen=True)
class Arena:
    slot: int
    x: float
    floor: float
    left: float
    right: float
    plane: int=0

    def __post_init__(self):
        if type(self.slot) is not int or self.slot<0 or self.plane not in (0,1):
            raise ValueError('Invalid Icedus slot or plane')
        if not all(math.isfinite(v) for v in (self.x,self.floor,self.left,self.right)) or not 0<=self.left<self.x-48<self.x+48<self.right or self.floor<144:
            raise ValueError('Invalid Icedus arena')


class Icedus:
    NAME='BIG ICEDUS'
    HP=6
    PERIOD=240

    def __init__(self,arena,sprite=None,body=None,ball=None):
        self.arena=arena;self.sprite=sprite;self.body=body;self.ball=ball
        self.reset()

    @classmethod
    def load(cls,stage,path):
        spec=json.loads(path.read_text(encoding='utf-8')).get(stage.FOLDER+'/'+stage.scene_id)
        if spec is None:return None
        if (stage.FOLDER,stage.scene_id) not in (('3K_ICZ','1'),('3K_ICZ1','1')):
            raise ValueError('Icedus requires IceCap Act 1')
        from sprite_animation import SpriteFile
        from mgz_wheels import field
        slot=spec['slot']
        matches=[(x,v) for name in ('BigIcedus','Icedus','ICZ1Boss') for s,x,y,v in stage.entities.get(name,[]) if s==slot]
        if len(matches)!=1 or field(matches[0][1],'filter')!=255:raise ValueError('Unknown Icedus slot')
        a=Arena(slot,matches[0][0]/65536,spec['floor'],spec['left'],spec['right'],spec.get('plane',0))
        if a.right>=stage.width or a.floor>=stage.height:raise ValueError('Arena outside stage')
        sprite=SpriteFile(stage.pack,spec['sprite'])
        body=sprite.animations[spec['body']];ball=sprite.animations[spec['ball']]
        if not all(anim.frames and all(f.rect[2]>f.rect[0] and f.rect[3]>f.rect[1] for f in anim.frames) for anim in (body,ball)):
            raise ValueError('Missing visible Icedus frames')
        return cls(a,sprite,body,ball)

    def reset(self):
        self.active=self.defeated=False
        self.age=self.explosion=self.cooldown=0
        self.hp=self.HP;self.touching=False
        self.phase='gather';self.x=self.arena.x;self.y=self.arena.floor-76
        self.balls=[];self.fragments=[]

    @property
    def complete(self):
        return self.defeated and not self.explosion

    def tick(self,native,attacking,g):
        if g.lives<=0 or g.pending:return None
        x,y=native.state[:2];a=self.arena
        if not self.active:
            if native.plane!=a.plane or not a.left<=x<=a.right or abs(y-a.floor)>110:return None
            self.active=True
        if self.defeated:
            self.explosion=max(0,self.explosion-1)
            return None
        self.age+=1;self.cooldown=max(0,self.cooldown-1)
        self.fragments=[(px,py,age+1) for px,py,age in self.fragments if age<23]
        t=(self.age-1)%self.PERIOD
        self.x=a.x+24*math.sin(t*math.tau/self.PERIOD)
        if t<48:
            self.phase='gather';self.y=a.floor-76
        elif t<120:
            self.phase='shield';self.y=a.floor-76
        elif t<144:
            self.phase='throw';self.y=a.floor-76+44*(t-120)/24
        elif t<216:
            self.phase='exposed';self.y=a.floor-32
        else:
            self.phase='recover';self.y=a.floor-32-44*(t-216)/24
        if t==0:self.balls=[]
        if t<120:
            radius=44*min(1,(t+1)/48)
            self.balls=[(self.x+radius*math.cos(t*math.tau/64+i*math.tau/8),
                         self.y+radius*math.sin(t*math.tau/64+i*math.tau/8),0,0) for i in range(8)]
        elif t==120:
            self.balls=[(px,py,(a.left+20+(a.right-a.left-40)*i/7-px)/38,-11-i%3)
                        for i,(px,py,_,_) in enumerate(self.balls)]
        elif self.balls:
            remaining=[]
            for px,py,vx,vy in self.balls:
                nx=max(a.left+8,min(a.right-8,px+vx));vy=min(12,vy+.42);ny=py+vy
                floor=None
                if vy>=0:
                    top=max(0,math.ceil(py+8));bottom=math.floor(ny+8)
                    if top<=bottom:floor=native.hazard_floor(math.floor(nx),top,bottom,a.plane)
                if floor is not None:
                    self.fragments.append((nx,floor-8,0))
                elif ny<=a.floor+96:
                    remaining.append((nx,ny,vx,vy))
            self.balls=remaining
        if native.plane!=a.plane:
            self.touching=False;return None
        center=y-12
        if any(abs(x-px)<16 and abs(center-py)<18 for px,py,_,_ in self.balls):
            g.hurt(-1 if x<self.x else 1);self.touching=False
            return None
        contact=abs(x-self.x)<26 and abs(center-self.y)<23
        if contact:
            if self.phase=='exposed' and (attacking or g.invincible):
                if not self.touching and not self.cooldown:
                    self.hp-=1;self.cooldown=32;self.touching=True
                    if self.hp==0:
                        self.defeated=True;self.explosion=60;self.balls=[];self.fragments=[]
                        g.defeated.add(a.slot);g.score+=1000
                    return (0,-5)
            else:g.hurt(-1 if x<self.x else 1)
        self.touching=contact
        return None

    def draw(self,image,cx,cy):
        if not self.active or self.complete or self.sprite is None:return
        from PIL import ImageDraw
        def draw(anim,x,y):
            f=anim.frames[(self.age//5)%len(anim.frames)]
            im=self.sprite.image(f,1)
            image.alpha_composite(im,(round(x)-cx+f.pivot[0],round(y)-cy+f.pivot[1]))
        if not self.cooldown%2 or self.defeated:draw(self.body,self.x,self.y)
        for x,y,_,_ in self.balls:draw(self.ball,x,y)
        d=ImageDraw.Draw(image)
        for x,y,age in self.fragments:
            for i in range(4):
                px=x-cx+(i-1.5)*age*.8;py=y-cy-age*1.5+age*age*.10
                d.rectangle((px,py,px+2,py+2),fill='#d8f6ff')
        if self.defeated:
            for i in range(6):
                a=i*math.tau/6;radius=60-self.explosion
                x=self.x-cx+radius*math.cos(a);y=self.y-cy+radius*math.sin(a)
                d.ellipse((x-3,y-3,x+3,y+3),fill='#ffb844')
