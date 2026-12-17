"""Experimental indirect-damage Bowling Spin arena with local configuration."""
from dataclasses import dataclass
import json
import math


@dataclass(frozen=True)
class Arena:
    slot: int
    x: float
    y: float
    left: float
    right: float
    segments: tuple

    def __post_init__(self):
        if not all(math.isfinite(v) for v in (self.x,self.y,self.left,self.right)) or not self.left+32<self.x<self.right-32:
            raise ValueError('Invalid bowling arena bounds')
        if not 1<=len(self.segments)<=64:raise ValueError('Invalid floor segment count')
        cells=set()
        for col,row,width in self.segments:
            if not all(type(v) is int for v in (col,row,width)) or col<0 or row<0 or not 1<=width<=64:
                raise ValueError('Invalid bowling floor segment')
            new={(c,row) for c in range(col,col+width)}
            if cells&new:raise ValueError('Overlapping bowling floor segments')
            cells.update(new)


class BowlingSpin:
    HP=5
    PERIOD=144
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
        matches=[(x,y,v) for name in ('BowlingSpin','CNZ1Boss') for s,x,y,v in stage.entities.get(name,[]) if s==slot]
        if len(matches)!=1 or field(matches[0][2],'filter')!=255:raise ValueError('Unknown Bowling Spin slot')
        x,y,_=matches[0]
        a=Arena(slot,x/65536,y/65536,spec['left'],spec['right'],tuple(tuple(v) for v in spec['segments']))
        if a.left<0 or a.right>=stage.width:raise ValueError('Arena outside stage')
        import struct
        for col,row,width in a.segments:
            if col+width>stage.width//16 or row>=stage.height//16:raise ValueError('Floor segment outside stage')
            for c in range(col,col+width):
                if not any((t:=struct.unpack_from('<H',stage.layers[n][3],2*(row*stage.layers[n][0]+c))[0])!=65535 and t&0xf000 for n in ('FG Low','FG High')):
                    raise ValueError('Floor segment has no original collision tile')
        sprite=SpriteFile(stage.pack,spec['sprite'])
        body=sprite.animations[spec['body']]
        ball=sprite.animations[spec['ball']]
        if not all(a.frames and all(f.rect[2]>f.rect[0] and f.rect[3]>f.rect[1] for f in a.frames) for a in (body,ball)):
            raise ValueError('Missing visible boss frames')
        return cls(a,sprite,body,ball)

    def reset(self):
        self.active=False;self.defeated=False;self.hp=self.HP
        self.age=self.explosion=0;self.open=False;self.touching=False
        self.ball_pos=None;self.broken=set();self.debris=[]
        self.next_segment=0;self.resolved=False

    @property
    def complete(self):
        return self.defeated and not self.explosion

    def transform(self,tile,col,row):
        return 65535 if (col,row) in self.broken else tile

    def break_next(self,native):
        if self.next_segment>=len(self.arena.segments):return
        col,row,width=self.arena.segments[self.next_segment]
        native.break_floor(col,row,width)
        self.next_segment+=1
        for c in range(col,col+width):
            self.broken.add((c,row));self.debris.append((c,row,self.age))

    def tick(self,native,attacking,g):
        if g.lives<=0 or g.pending:return
        x,y=native.state[:2];a=self.arena
        if not self.active:
            if not a.left<=x<=a.right or abs(y-a.y)>96:return
            self.active=True
        self.age+=1
        self.debris=[d for d in self.debris if self.age-d[2]<45]
        if self.defeated:
            self.explosion=max(0,self.explosion-1)
            return
        t=(self.age-1)%self.PERIOD
        if t==0:
            self.open=False;self.resolved=False
        # The machine is vulnerable to its own detached top, never to the
        # player's direct attack. Player contact opens the lower mechanism.
        contact=abs(x-a.x)<26 and y>a.y-18 and y-24<a.y+18
        if contact and not self.touching and attacking and not self.resolved:
            self.open=True
        elif contact and not attacking:g.hurt(-1 if x<a.x else 1)
        self.touching=contact
        if g.pending:return
        if 24<=t<=120:
            # Closed path: center -> left -> right -> center, with a low
            # middle pass. Original motion and timing remain unverified.
            u=(t-24)/96
            bx=a.x+(a.left+16-a.x)*(4*u) if u<.25 else (
                a.left+16+(a.right-a.left-32)*((u-.25)*2) if u<.75 else
                a.right-16+(a.x-a.right+16)*((u-.75)*4))
            by=a.y+34*math.sin(math.pi*u)
            self.ball_pos=(bx,by)
            if t==120 and not self.resolved:
                self.resolved=True
                if self.open:
                    self.hp-=1;self.open=False
                    if not self.hp:
                        self.defeated=True;self.explosion=60;self.ball_pos=None
                        g.defeated.add(a.slot);g.score+=self.REWARD
                else:self.break_next(native)
            elif abs(x-bx)<18 and y>by-12 and y-24<by+12:
                g.hurt(-1 if x<bx else 1)
        else:self.ball_pos=None

    def draw(self,image,cx,cy,tile_at=None):
        if not self.active:return
        from PIL import ImageDraw
        d=ImageDraw.Draw(image)
        for col,row,start in self.debris:
            age=self.age-start
            if tile_at is not None and 0<=age<45:
                tile=tile_at(col,row)
                if tile is not None:image.alpha_composite(tile,(col*16-cx,row*16-cy+round(age*age*.12)))
        if self.complete:return
        a=self.arena
        if self.sprite is not None:
            def frame(anim,x,y):
                f=anim.frames[(self.age//5)%len(anim.frames)]
                im=self.sprite.image(f,1)
                image.alpha_composite(im,(round(x)-cx+f.pivot[0],round(y)-cy+f.pivot[1]))
            frame(self.body,a.x,a.y)
            if self.ball_pos:frame(self.ball,*self.ball_pos)
        if self.open:
            d.rectangle((a.x-cx-8,a.y-cy+8,a.x-cx+8,a.y-cy+18),outline='#ffff80',width=2)
        if self.defeated:
            for i in range(6):
                t=i*math.tau/6;radius=60-self.explosion
                x=a.x-cx+radius*math.cos(t);y=a.y-cy+radius*math.sin(t)
                d.ellipse((x-3,y-3,x+3,y+3),fill='#ffb844')
