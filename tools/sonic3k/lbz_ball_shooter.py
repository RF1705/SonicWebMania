"""Launch Base Act 2 Egg Cannon preview with a real native hatch platform."""
from dataclasses import dataclass
import json
import math
from lbz_spikes import contact
from lbz_cannon_logic import HatchCycle,SHOT_PARAMS,GRAVITY,BALL_GRACE,HP,HIT_COOLDOWN,DESTROY_TICKS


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
    HP=HP
    RADIUS=12

    def __init__(self,arena,index,sprite=None,animations=None,layout=None,hatch_sprite=None):
        self.arena=arena;self.index=index;self.sprite=sprite;self.animations=animations or {}
        self.layout=layout;self.hatch_sprite=hatch_sprite
        self.reset()

    @classmethod
    def load(cls,stage,path,index):
        spec=json.loads(path.read_text(encoding='utf-8')).get(stage.FOLDER+'/'+stage.scene_id)
        if spec is None:return None
        if (stage.FOLDER,stage.scene_id) not in (('3K_LBZ','2'),('3K_LBZ2','1')):
            raise ValueError('Egg Cannon requires Launch Base Act 2')
        from sprite_animation import SpriteFile
        from lbz_original import cannon_layout
        layout=cannon_layout(stage.entities,spec.get('slot'))
        slot,x,_=layout['base']
        a=Arena(slot,x,spec['floor'],spec['left'],spec['right'],spec.get('plane',0))
        if a.right>=stage.width or a.floor>=stage.height:raise ValueError('Egg Cannon arena outside stage')
        sprite=SpriteFile(stage.pack,'3K_LBZ/BallShooter.bin')
        hatch=SpriteFile(stage.pack,'3K_LBZ/Platform.bin')
        animations={key:sprite.animations[name] for key,name in (('body','Base'),('ball','Ball'),('threads','Threads'))}
        if not all(anim.frames for anim in animations.values()) or not hatch.animations['Hatch'].frames:
            raise ValueError('Missing original Egg Cannon frames')
        return cls(a,index,sprite,animations,layout,hatch)

    def append(self,path):
        a=self.arena
        # Static one-way hatch, enabled only when visibly open.
        with path.open('a') as f:
            if self.layout:
                x,y=self.layout['anchor']
                f.write(f'{a.slot} {x} {y} 0 0 0 -56 -8 8\n')
            else:f.write(f'{a.slot} {a.x} {a.floor-48} 0 0 0 -64 0 -12\n')

    def reset(self):
        self.active=self.defeated=self.open=False
        self.age=self.cooldown=self.explosion=0;self.hp=self.HP
        self.touching=False;self.cycle=HatchCycle();self.phase=self.cycle.phase;self.balls=[]
        self.x=self.arena.x if self.layout else self.arena.x-8
        self.initial_y=self.layout['base'][2] if self.layout else self.arena.floor-44
        self.y=self.initial_y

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
            if nx<max(0,a.left-8) or nx>a.right or age>=180:continue
            vy=min(10.,vy+(GRAVITY if age>BALL_GRACE else 0));ny=py+vy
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
        self.age+=1;self.cooldown=max(0,self.cooldown-1)
        shot=self.cycle.tick(getattr(native,'clock',self.age))
        self.phase=self.cycle.phase;self.y=self.initial_y-self.cycle.rise
        self.set_open(native,self.cycle.open)
        if shot is not None:
            dx,dy,vx,vy=SHOT_PARAMS[shot]
            hx,hy=self.layout['anchor'] if self.layout else (a.x-12,a.floor-48)
            # At angle 256 the first hatch segment is horizontal at -48px.
            self.balls.append((hx-48+dx,hy+dy,vx,vy,0,False))
        same=before_plane in (None,native.plane)
        start=before if same else (x,y)
        danger=self.advance_balls(native,start,(x,y),same,g)
        if native.plane!=a.plane:
            self.touching=False;return None
        body=abs(x-self.x)<=24 and abs(y-12-self.y)<=20
        if danger:
            self.touching=body;return None
        if body:
            if self.cycle.vulnerable and (attacking or g.invincible):
                if not self.touching and not self.cooldown:
                    self.hp-=1;self.cooldown=HIT_COOLDOWN;self.touching=True
                    if not self.hp:
                        self.defeated=True;self.explosion=DESTROY_TICKS;self.balls=[]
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
        if self.layout and not self.defeated:
            hx,hy=self.layout['anchor']
            angle=self.cycle.angle*math.tau/256
            frame=self.hatch_sprite.animations['Hatch'].frames[0]
            im=self.hatch_sprite.image(frame,1)
            for _,ax,ay,_,_ in self.layout['segments']:
                x=hx+ax*math.cos(angle);y=hy+ay*math.sin(angle)
                image.alpha_composite(im,(round(x)-cx+frame.pivot[0],round(y)-cy+frame.pivot[1]))
            anim=self.animations['threads']
            for f in anim.frames[:3]:
                image.alpha_composite(self.sprite.image(f,1),(round(self.x)-cx+f.pivot[0],round(self.y)-cy+f.pivot[1]))
        if not self.cooldown%2 or self.defeated:draw('body',self.x,self.y)
        for x,y,*_ in self.balls:draw('ball',x,y)
        if self.defeated:
            d=ImageDraw.Draw(image);radius=min(60,(DESTROY_TICKS-self.explosion)*.5)
            for i in range(6):
                angle=i*math.tau/6;x=self.x-cx+radius*math.cos(angle);y=self.y-cy+radius*math.sin(angle)
                d.ellipse((x-3,y-3,x+3,y+3),fill='#ffb844')
