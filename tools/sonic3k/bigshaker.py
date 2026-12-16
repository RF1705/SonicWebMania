"""Experimental HCZ1 BigShaker encounter, with original boss resources."""
import math
import struct
from export_aiz import Reader, md5, words
from sprite_animation import SpriteFile


def load_bigshaker(pack):
    r=Reader(pack.read('Data/Stages/3K_HCZ1/Scene1.bin'),b'SCN\0')
    r.take(16);r.take(r.u8()+1)
    for _ in range(r.u8()):
        r.u8();r.string();r.take(10);r.take(r.u16()*6);r.compressed();r.compressed()
    sizes={0:1,1:2,2:4,3:1,4:2,5:4,6:4,7:4,9:8,10:4,11:4}
    rows=[]
    for _ in range(r.u8()):
        key,n=r.take(16),r.u8()
        if not n:raise ValueError('Invalid object schema')
        fields=[(r.take(16),r.u8()) for _ in range(n-1)]
        for _ in range(r.u16()):
            slot,x,y=struct.unpack('<Hii',r.take(10))
            values={k:r.take(r.u16()*2 if t==8 else sizes[t]) for k,t in fields}
            if key not in (md5('BigShaker'),words(md5('BigShaker'))):continue
            k=md5('filter')
            if int.from_bytes(values[k] if k in values else values[words(k)],'little')==255:
                rows.append((slot,x/65536,y/65536))
    if r.pos!=len(r.data) or len(rows)!=1:raise ValueError('Expected one BigShaker placement')
    return rows[0]


class BigShaker:
    # Local EXE RVAs 0x1420eb (HP), 0x1429b7 (cooldown), 0x142acb (reward).
    HIT_POINTS=6
    HIT_DELAY=32
    REWARD=1000
    ENTRY_OFFSET=328  # 0x1420c1..0x1420d1
    ENTRY_SPEED=3
    PERIOD=240

    def __init__(self,pack):
        self.slot,self.ox,self.oy=load_bigshaker(pack)
        self.sprites=SpriteFile(pack,'3K_HCZ/BigShaker.bin')
        self.reset()

    def reset(self):
        self.active=False;self.defeated=False;self.hp=self.HIT_POINTS
        self.age=self.cooldown=self.explosion=0;self.touching=False;self.bounce=0
        self.x=self.ox;self.y=self.oy-self.ENTRY_OFFSET
        self.phase='entry';self.phase_age=0

    def vortex(self,x,y,underwater):
        if not (self.active and not self.defeated and underwater and self.phase=='spin'):
            return None
        # Preview-only pull toward the agitator, limited to a local rectangle.
        dx=self.x-x;dy=self.y+68-(y-16)
        if abs(dx)>=144 or abs(dy)>=96:return None
        return max(-2.5,min(2.5,dx/24)),max(-1.5,min(1.5,dy/32))

    def tick(self,x,y,attacking,g):
        self.bounce=0
        if g.lives<=0 or g.pending==4:return
        if self.defeated:
            self.explosion=max(0,self.explosion-1);return
        if not self.active:
            if self.slot in g.defeated or abs(x-self.ox)>176 or abs(y-self.oy)>176:return
            self.active=True
        self.age+=1;self.cooldown=max(0,self.cooldown-1)
        if self.phase=='entry':
            self.y=min(self.oy,self.y+self.ENTRY_SPEED)
            if self.y<self.oy:return
            self.phase='hover';self.phase_age=0
        else:
            self.phase_age+=1
            t=self.phase_age%self.PERIOD
            self.phase='spin' if 80<=t<200 else 'hover'
            # Original arena anchor; approximate movement and attack schedule.
            self.x=self.ox+56*math.sin(self.phase_age*math.tau/self.PERIOD)
            self.y=self.oy+6*math.sin(self.phase_age*math.tau/120)
        body=abs(x-self.x)<32 and y>self.y-24 and y-24<self.y+24
        agitator=self.phase=='spin' and abs(x-self.x)<26 and y>self.y+24 and y-24<self.y+112
        if body:
            if attacking or g.invincible:
                if not self.cooldown and not self.touching:
                    self.hp-=1;self.cooldown=self.HIT_DELAY;self.bounce=-1 if x<self.x else 1
                    if not self.hp:
                        self.defeated=True;self.explosion=48;g.defeated.add(self.slot);g.score+=self.REWARD
            else:g.hurt(-1 if x<self.x else 1)
        elif agitator:g.hurt(-1 if x<self.x else 1)
        self.touching=body

    def draw(self,image,cx,cy):
        if not self.active:return
        def draw(name,i,x,y):
            f=self.sprites.animations[name].frames[i];img=self.sprites.image(f,1)
            if img.width and img.height:image.alpha_composite(img,(round(x)-cx+f.pivot[0],round(y)-cy+f.pivot[1]))
        if self.defeated:
            if self.explosion:
                t=48-self.explosion
                for i,(dx,dy) in enumerate(((-1,-1),(-1,1),(1,-1),(1,1))):
                    draw('Body Parts',i,self.x+dx*t*.8,self.y+dy*t*.5+t*t*.015)
            return
        if self.cooldown%2==0:
            for i,dx in enumerate((-32,32)):
                draw('Rocket',self.age//4%8,self.x+dx,self.y)
                draw('RocketFlame',(self.age//3+i)%8,self.x+dx,self.y)
            draw('Body',0,self.x,self.y);draw('Body',1,self.x,self.y)
            if self.phase=='spin':draw('Agitator',self.age//8%3,self.x,self.y+64)
        if self.phase=='spin':
            for i in range(8):
                a=self.age*.13+i*math.tau/8
                draw('Agitator Bubbles',i%4,self.x+48*math.sin(a),self.y+68+30*math.cos(a))
