"""Launch Base Act 2 Egg Cannon preview with a real native hatch platform."""
from dataclasses import dataclass
import json
import math
from lbz_spikes import contact


@dataclass(frozen=True)
class Arena:
    slot: int
    x: float
    floor: float
    left: float
    right: float
    plane: int=0

    def __post_init__(self):
        if type(self.slot) is not int or self.slot<0 or type(self.plane) is not int or self.plane not in (0,1):
            raise ValueError('Invalid Egg Cannon slot or plane')
        if not all(math.isfinite(v) for v in (self.x,self.floor,self.left,self.right)) or not 0<=self.left<=self.x-128 or not self.x+16<=self.right or self.floor<144:
            raise ValueError('Invalid Egg Cannon arena')


class BallShooter:
    NAME='BALL SHOOTER'
    HP=8
    PERIOD=144
    RADIUS=12

    def __init__(self,arena,index,sprite=None,animations=None):
        self.arena=arena;self.index=index;self.sprite=sprite;self.animations=animations or {}
        self.reset()

    @classmethod
    def load(cls,stage,path,index):
        spec=json.loads(path.read_text(encoding='utf-8')).get(stage.FOLDER+'/'+stage.scene_id)
        if spec is None:return None
        if (stage.FOLDER,stage.scene_id) not in (('3K_LBZ','2'),('3K_LBZ2','1')):
            raise ValueError('Egg Cannon requires Launch Base Act 2')
        from mgz_wheels import field
        from sprite_animation import SpriteFile
        slot=spec['slot']
        matches=[(x,v) for name in ('BallShooter','EggCannon','LBZ2Boss') for s,x,y,v in stage.entities.get(name,[]) if s==slot]
        if len(matches)!=1 or field(matches[0][1],'filter')!=255:raise ValueError('Unknown Egg Cannon slot')
        a=Arena(slot,matches[0][0]/65536,spec['floor'],spec['left'],spec['right'],spec.get('plane',0))
        if a.right>=stage.width or a.floor>=stage.height:raise ValueError('Egg Cannon arena outside stage')
        sprite=SpriteFile(stage.pack,spec['sprite']);animations={}
        for key in ('body','closed','open','ball'):
            anim=sprite.animations[spec[key]]
            if not anim.frames or any(f.rect[2]<=f.rect[0] or f.rect[3]<=f.rect[1] for f in anim.frames):
                raise ValueError('Missing visible Egg Cannon frames')
            animations[key]=anim
        return cls(a,index,sprite,animations)

    def append(self,path):
        a=self.arena
        # Static one-way hatch, enabled only when visibly open.
        with path.open('a') as f:
            f.write(f'{a.slot} {a.x} {a.floor-48} 0 0 0 -64 0 -12\n')

    def reset(self):
        self.active=self.defeated=self.open=False
        self.age=self.cooldown=self.explosion=0;self.hp=self.HP
        self.touching=False;self.phase='closed';self.balls=[]
        self.x=self.arena.x-8;self.y=self.arena.floor-100

    def bind(self,native):
        self.reset()
        native.set_platform_enabled(self.index,False)

    def set_open(self,native,value):
        if value!=self.open:
            native.set_platform_enabled(self.index,value)
            self.open=value

    @property
    def complete(self):
        return self.defeated and not self.explosion

    def advance_balls(self,native,start,after,same,g):
        a=self.arena;remaining=[];danger=False
        for px,py,vx,vy,age,rolling in self.balls:
            nx=px+vx;age+=1
            if nx<a.left-8 or nx>a.right or age>=180:continue
            vy=min(10.,vy+.35);ny=py+vy
            floor=None
            if vy>=0:
                top=max(0,math.ceil(py+self.RADIUS-(4 if rolling else 0)))
                bottom=math.floor(ny+self.RADIUS+ (4 if rolling else 0))
                if top<=bottom:floor=native.hazard_floor(math.floor(nx),top,bottom,a.plane)
            if floor is not None:
                ny=floor-self.RADIUS
                vy=0.;rolling=True
            else:rolling=False
            if ny>a.floor+80:continue
            if native.plane==a.plane:
                # Broad projectile contact, expanded by the player's body.
                if contact(start,after,(px,py) if same else (nx,ny),(nx,ny),half_width=20,top=-36,bottom=12) is not None:
                    danger=True
            remaining.append((nx,ny,vx,vy,age,rolling))
        self.balls=remaining
        if danger and not g.invincible:
            g.hurt(-1 if after[0]<self.x else 1)
        return danger and not g.invincible

    def tick(self,native,before,attacking,g,before_plane=None):
        if g.lives<=0 or g.pending:return None
        a=self.arena;x,y=native.state[:2]
        if not self.active:
            if native.plane!=a.plane or not a.left<=x<=a.right or abs(y-a.floor)>120:return None
            self.active=True
        if self.defeated:
            self.explosion=max(0,self.explosion-1);return None
        t=self.age%self.PERIOD;self.age+=1;self.cooldown=max(0,self.cooldown-1)
        # Lower shot, hatch open, upper shot, hatch closed.
        self.phase='lower' if t<24 else 'open' if t<88 else 'upper' if t<112 else 'closed'
        self.set_open(native,24<=t<88)
        if t==12:self.balls.append((a.x-24,a.floor-12,-4.,0.,0,True))
        if t==94:self.balls.append((a.x-24,a.floor-80,-6.,-2.,0,False))
        same=before_plane in (None,native.plane)
        start=before if same else (x,y)
        danger=self.advance_balls(native,start,(x,y),same,g)
        if native.plane!=a.plane:
            self.touching=False;return None
        body=abs(x-self.x)<=24 and abs(y-12-self.y)<=20
        if danger:
            self.touching=body;return None
        if body:
            if self.open and (attacking or g.invincible):
                if not self.touching and not self.cooldown:
                    self.hp-=1;self.cooldown=32;self.touching=True
                    if not self.hp:
                        self.defeated=True;self.explosion=60;self.balls=[]
                        self.set_open(native,False)
                        g.defeated.add(a.slot);g.score+=1000
                    return (0,-5)
            elif not g.invincible:g.hurt(-1 if x<self.x else 1)
        self.touching=body
        return None

    def draw(self,image,cx,cy):
        if not self.active or self.complete or self.sprite is None:return
        from PIL import ImageDraw
        def draw(key,x,y):
            anim=self.animations[key];f=anim.frames[(self.age//5)%len(anim.frames)]
            im=self.sprite.image(f,1)
            image.alpha_composite(im,(round(x)-cx+f.pivot[0],round(y)-cy+f.pivot[1]))
        a=self.arena
        if not self.defeated:draw('open' if self.open else 'closed',a.x,a.floor-48)
        if not self.cooldown%2 or self.defeated:draw('body',self.x,self.y)
        for x,y,*_ in self.balls:draw('ball',x,y)
        if self.defeated:
            d=ImageDraw.Draw(image);radius=60-self.explosion
            for i in range(6):
                angle=i*math.tau/6;x=self.x-cx+radius*math.cos(angle);y=self.y-cy+radius*math.sin(angle)
                d.ellipse((x-3,y-3,x+3,y+3),fill='#ffb844')
