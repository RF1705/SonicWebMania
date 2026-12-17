"""Opt-in Egg Froster encounter with a native, detachable rideable platform."""
from dataclasses import dataclass
import json
import math


@dataclass(frozen=True)
class Arena:
    slot: int
    left: float
    right: float
    floor: float
    gap: float=56
    plane: int=0

    def __post_init__(self):
        if type(self.slot) is not int or self.slot<0 or type(self.plane) is not int or self.plane not in (0,1):
            raise ValueError('Invalid Froster slot or plane')
        if not all(math.isfinite(v) for v in (self.left,self.right,self.floor,self.gap)) or not 0<=self.left<self.right or self.right-self.left<120 or self.floor<144 or not 40<=self.gap<=72:
            raise ValueError('Invalid Froster arena')


class Froster:
    NAME='EGG FROSTER'
    HP=8
    PERIOD=180

    def __init__(self,arena,platforms,index,sprite=None,body=None):
        self.arena=arena;self.platforms=platforms;self.index=index
        if not 0<=index<len(platforms.rows):raise ValueError('Unknown Froster platform')
        self.platform=platforms.rows[index]
        p=self.platform;a=self.arena
        top=p.y+p.box[1]
        if (p.x-abs(p.ax)+p.box[0]<a.left or p.x+abs(p.ax)+p.box[2]>a.right
            or top-abs(p.ay)-a.gap<24 or top+abs(p.ay)>a.floor-20
            or top-abs(p.ay)<a.floor-85):
            raise ValueError('Froster platform travel incompatible with arena')
        self.sprite=sprite;self.body=body
        self.reset()

    @classmethod
    def load(cls,stage,path,platforms):
        spec=json.loads(path.read_text(encoding='utf-8')).get(stage.FOLDER+'/'+stage.scene_id)
        if spec is None:return None
        if (stage.FOLDER,stage.scene_id) not in (('3K_ICZ','2'),('3K_ICZ2','1')):
            raise ValueError('Froster requires IceCap Act 2')
        from sprite_animation import SpriteFile
        from mgz_wheels import field
        slot=spec['slot']
        matches=[v for name in ('EggFroster','Froster','ICZ2Boss') for s,x,y,v in stage.entities.get(name,[]) if s==slot]
        if len(matches)!=1 or field(matches[0],'filter')!=255:raise ValueError('Unknown Froster slot')
        a=Arena(slot,spec['left'],spec['right'],spec['floor'],spec.get('gap',56),spec.get('plane',0))
        if a.right>=stage.width or a.floor>=stage.height:raise ValueError('Arena outside stage')
        indices=[i for i,p in enumerate(platforms.rows) if p.slot==spec['platform_slot']]
        if len(indices)!=1:raise ValueError('Froster requires one configured native ice platform')
        sprite=SpriteFile(stage.pack,spec['sprite']);body=sprite.animations[spec['body']]
        if not body.frames or any(f.rect[2]<=f.rect[0] or f.rect[3]<=f.rect[1] for f in body.frames):
            raise ValueError('Missing visible Froster frames')
        return cls(a,platforms,indices[0],sprite,body)

    def reset(self):
        self.active=self.defeated=self.detached=False
        self.age=self.explosion=self.cooldown=self.detach_age=0
        self.hp=self.HP;self.touching=False
        self.phase='safe';self.jets=[];self.debris=None
        self.x=self.platform.x;self.y=self.platform.y+self.platform.box[1]-self.arena.gap
        self.platforms.hidden.add(self.platform.slot)

    def bind(self,native):
        self.reset()
        native.set_platform_enabled(self.index,False)

    @property
    def complete(self):
        return self.defeated and not self.explosion

    def pose(self,clock):
        px,py=self.platform.position(clock,self.platforms.epoch)
        high=py+self.platform.box[1]-self.arena.gap
        low=self.arena.floor-48
        blend=min(1,self.detach_age/30) if self.detached else 0
        return px,high+(low-high)*blend,px,py

    def set_jets(self,px,py):
        t=(self.age-1)%self.PERIOD
        self.jets=[]
        self.phase='safe'
        if not self.detached and 36<=t<88:
            self.phase='warning' if t<52 else 'gas'
            top=py+self.platform.box[1]
            l=px+self.platform.box[0];r=px+self.platform.box[2]
            self.jets=[(l-48,top-12,l,top+12),(r,top-12,r+48,top+12)]
        elif 112<=t<160:
            self.phase='warning' if t<128 else 'gas'
            self.jets=[(self.x-16,self.y+12,self.x+16,min(self.arena.floor,self.y+92))]

    def tick(self,native,attacking,g,freezing):
        if g.lives<=0 or g.pending:return None
        x,y=native.state[:2];a=self.arena
        if not self.active:
            if native.plane!=a.plane or not a.left<=x<=a.right or abs(y-a.floor)>100:return None
            self.active=True;self.platforms.hidden.discard(self.platform.slot)
            native.set_platform_enabled(self.index,True)
        if self.defeated:
            self.explosion=max(0,self.explosion-1)
            return None
        self.age+=1;self.cooldown=max(0,self.cooldown-1)
        if self.detached:self.detach_age+=1
        self.x,self.y,px,py=self.pose(native.clock)
        self.set_jets(px,py)
        if native.plane!=a.plane:
            self.touching=False;return None
        if self.phase=='gas' and any(x+8>l and x-8<r and y>t and y-24<b for l,t,r,b in self.jets):
            if freezing.try_freeze(native,g):
                self.touching=False
                return None
        # The platform is one-way for riding; the underside is hazardous.
        if not self.detached:
            underside=py+self.platform.box[3]
            if px+self.platform.box[0]-8<x<px+self.platform.box[2]+8 and y-24<underside+5 and y>underside:
                g.hurt(-1 if x<px else 1)
                if g.pending:return None
        contact=abs(x-self.x)<26 and abs(y-12-self.y)<21
        if contact:
            if self.phase=='safe' and not freezing.frozen and (attacking or g.invincible):
                if not self.touching and not self.cooldown:
                    self.hp-=1;self.cooldown=32;self.touching=True
                    if self.hp==2 and not self.detached:
                        self.detached=True;self.detach_age=0;self.debris=(px,py)
                        native.set_platform_enabled(self.index,False)
                        self.platforms.hidden.add(self.platform.slot)
                    if self.hp==0:
                        self.defeated=True;self.explosion=60;self.jets=[]
                        g.defeated.add(a.slot);g.score+=1000
                    return (0,-5)
            else:g.hurt(-1 if x<self.x else 1)
        self.touching=contact
        return None

    def draw(self,image,cx,cy):
        if not self.active or self.complete or self.sprite is None:return
        from PIL import Image,ImageDraw
        d=ImageDraw.Draw(image)
        if not self.detached:
            px,py=self.platform.position(self.platforms.clock,self.platforms.epoch)
            d.line((round(self.x)-cx,round(self.y+10)-cy,round(px)-cx,round(py+self.platform.box[1])-cy),fill='#a8b8c5',width=4)
        if self.jets:
            overlay=Image.new('RGBA',image.size);od=ImageDraw.Draw(overlay)
            for l,t,r,b in self.jets:
                if self.phase=='warning':
                    od.rectangle((l-cx,t-cy,r-cx,b-cy),outline=(185,234,255,140))
                else:
                    od.rectangle((l-cx,t-cy,r-cx,b-cy),fill=(160,230,255,60))
                    for i in range(10):
                        u=(i*17+self.age*5)%100/100
                        v=(i*31)%100/100
                        x=l+(r-l)*u-cx;y=t+(b-t)*v-cy
                        od.rectangle((x,y,x+2,y+2),fill=(230,250,255,200))
            image.alpha_composite(overlay)
        f=self.body.frames[(self.age//5)%len(self.body.frames)]
        if not self.cooldown%2 or self.defeated:
            im=self.sprite.image(f,1)
            image.alpha_composite(im,(round(self.x)-cx+f.pivot[0],round(self.y)-cy+f.pivot[1]))
        if self.debris and self.detach_age<45 and self.platform.slot in self.platforms.sprites:
            sprite,frame=self.platforms.sprites[self.platform.slot]
            im=sprite.image(frame,1);a=self.detach_age
            for i in range(2):
                l=i*im.width//2;r=(i+1)*im.width//2
                if r<=l:continue
                piece=im.crop((l,0,r,im.height))
                dx=round(self.debris[0])+frame.pivot[0]+l-cx+round((2*i-1)*a*.6)
                dy=round(self.debris[1])+frame.pivot[1]-cy+round(a*a*.13)
                if -piece.width<dx<image.width and -piece.height<dy<image.height:image.alpha_composite(piece,(dx,dy))
        if self.defeated:
            for i in range(6):
                a=i*math.tau/6;radius=60-self.explosion
                x=self.x-cx+radius*math.cos(a);y=self.y-cy+radius*math.sin(a)
                d.ellipse((x-3,y-3,x+3,y+3),fill='#ffb844')
