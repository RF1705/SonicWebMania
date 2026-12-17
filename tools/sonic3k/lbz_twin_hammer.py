"""Single Twin Hammer encounter preview for Sonic's Launch Base Act 1."""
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
            raise ValueError('Invalid Twin Hammer slot or plane')
        if not all(math.isfinite(v) for v in (self.x,self.floor,self.left,self.right)) or not 0<=self.left<=self.x-80 or not self.x+80<=self.right or self.floor<140:
            raise ValueError('Invalid Twin Hammer arena')


class TwinHammer:
    NAME='TWIN HAMMER'
    HP=6
    PERIOD=240

    def __init__(self,arena,sprite=None,animations=None):
        self.arena=arena;self.sprite=sprite;self.animations=animations or {}
        self.reset()

    @classmethod
    def load(cls,stage,path):
        spec=json.loads(path.read_text(encoding='utf-8')).get(stage.FOLDER+'/'+stage.scene_id)
        if spec is None:return None
        if (stage.FOLDER,stage.scene_id) not in (('3K_LBZ','1'),('3K_LBZ1','1')):
            raise ValueError('Twin Hammer requires Launch Base Act 1')
        from sprite_animation import SpriteFile
        from mgz_wheels import field
        slot=spec['slot']
        matches=[(x,v) for name in ('TwinHammer','LBZ1Boss','SwingingSpikes') for s,x,y,v in stage.entities.get(name,[]) if s==slot]
        if len(matches)!=1 or field(matches[0][1],'filter')!=255:raise ValueError('Unknown Twin Hammer slot')
        a=Arena(slot,matches[0][0]/65536,spec['floor'],spec['left'],spec['right'],spec.get('plane',0))
        if a.right>=stage.width or a.floor>=stage.height:raise ValueError('Twin Hammer arena outside stage')
        sprite=SpriteFile(stage.pack,spec['sprite']);animations={}
        for key in ('body','link','ball'):
            anim=sprite.animations[spec[key]]
            if not anim.frames or any(f.rect[2]<=f.rect[0] or f.rect[3]<=f.rect[1] for f in anim.frames):
                raise ValueError('Missing visible Twin Hammer frames')
            animations[key]=anim
        return cls(a,sprite,animations)

    def reset(self):
        self.active=self.defeated=False;self.age=self.cooldown=self.explosion=0
        self.hp=self.HP;self.touching=False;self.phase='enter'
        self.x=self.arena.x;self.y=self.arena.floor-100
        self.chains=[];self.drops=[]

    @property
    def complete(self):
        return self.defeated and self.explosion==0

    def pose(self,t):
        a=self.arena
        self.x=a.x+24*math.sin(t*math.tau/self.PERIOD)
        self.y=a.floor-60
        if t<30:
            self.phase='enter';self.y-=40*(1-t/30);radius=20
        elif t<120:
            self.phase='swing';radius=20+30*min(1,(t-30)/18)
        elif t<144:
            self.phase='retract';radius=50-30*(t-120)/24
        elif t<204:
            self.phase='exposed';radius=20
        else:
            self.phase='recover';radius=20
        self.chains=[]
        for i in range(2):
            angle=(t*math.tau/64+i*math.pi) if self.phase in ('swing','retract') else math.pi/2+(i*2-1)*.25
            self.chains.append([(self.x+radius*f*math.cos(angle),self.y+radius*f*math.sin(angle)) for f in (.35,.65,1.)])

    def tick(self,native,before,attacking,g,before_plane=None):
        if g.lives<=0 or g.pending:return None
        a=self.arena;x,y=native.state[:2]
        if not self.active:
            if native.plane!=a.plane or not a.left<=x<=a.right or abs(y-a.floor)>116:return None
            self.active=True
        if self.defeated:
            self.explosion=max(0,self.explosion-1);return None
        old=(self.x,self.y);old_chains=self.chains
        t=self.age%self.PERIOD;self.age+=1;self.cooldown=max(0,self.cooldown-1)
        self.pose(t)
        if t==0:self.drops=[]
        # Alternate released iron balls during the swing; use live floor
        # collision when descending rather than letting them tunnel.
        if t in (64,96):
            px,py=self.chains[0 if t==64 else 1][-1]
            self.drops.append((px,py,0.))
        same=before_plane in (None,native.plane)
        start=before if same else (x,y)
        def hit(p,q):
            return contact(start,(x,y),p if same else q,q) is not None
        danger=False;remaining=[]
        for px,py,vy in self.drops:
            vy=min(10.,vy+.4);ny=py+vy
            top=max(0,math.ceil(py+8));bottom=math.floor(ny+8)
            floor=native.hazard_floor(math.floor(px),top,bottom,a.plane) if top<=bottom else None
            end=min(ny,floor-8) if floor is not None else ny
            if native.plane==a.plane and hit((px,py),(px,end)):danger=True
            if floor is None and ny<a.floor+96:remaining.append((px,ny,vy))
        self.drops=remaining
        if native.plane!=a.plane:
            self.touching=False;return None
        for i,chain in enumerate(self.chains):
            prev=old_chains[i] if old_chains else chain
            # The compact lower tips still hurt in the exposed phase.
            if hit(prev[-1],chain[-1]):danger=True
        body=abs(x-self.x)<=26 and abs(y-12-self.y)<=22
        if danger and not g.invincible:
            g.hurt(-1 if x<self.x else 1);self.touching=body;return None
        if body:
            if self.phase=='exposed' and (attacking or g.invincible):
                if not self.touching and not self.cooldown:
                    self.hp-=1;self.cooldown=32;self.touching=True
                    if not self.hp:
                        self.defeated=True;self.explosion=60;self.chains=[];self.drops=[]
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
        for chain in self.chains:
            for x,y in chain[:-1]:draw('link',x,y)
            draw('ball',*chain[-1])
        for x,y,_ in self.drops:draw('ball',x,y)
        if not self.cooldown%2 or self.defeated:draw('body',self.x,self.y)
        if self.defeated:
            d=ImageDraw.Draw(image);radius=60-self.explosion
            for i in range(6):
                a=i*math.tau/6;x=self.x-cx+radius*math.cos(a);y=self.y-cy+radius*math.sin(a)
                d.ellipse((x-3,y-3,x+3,y+3),fill='#ffb844')
