"""Experimental HCZ1 Puff and Kapukapu encounters using local Origins data."""
import math
import struct
from export_aiz import Reader, md5, words
from sprite_animation import SpriteFile


def load_enemies(pack,folder='3K_HCZ1'):
    r=Reader(pack.read('Data/Stages/'+folder+'/Scene1.bin'),b'SCN\0')
    r.take(16);r.take(r.u8()+1)
    for _ in range(r.u8()):
        r.u8();r.string();r.take(10);r.take(r.u16()*6);r.compressed();r.compressed()
    sizes={0:1,1:2,2:4,3:1,4:2,5:4,6:4,7:4,9:8,10:4,11:4}
    names={k:n for n in ('Puff','Kapukapu') for k in (md5(n),words(md5(n)))}
    rows=[]
    for _ in range(r.u8()):
        key,n=r.take(16),r.u8()
        if not n:raise ValueError('Invalid object schema')
        fields=[(r.take(16),r.u8()) for _ in range(n-1)]
        for _ in range(r.u16()):
            slot,x,y=struct.unpack('<Hii',r.take(10))
            values={k:r.take(r.u16()*2 if t==8 else sizes[t]) for k,t in fields}
            if key not in names:continue
            def field(name):
                k=md5(name)
                return int.from_bytes(values[k] if k in values else values[words(k)],'little')
            if field('filter')!=255:continue
            direction=field('direction')
            if direction not in (0,1):raise ValueError('Unsupported enemy direction')
            rows.append((slot,names[key],x/65536,y/65536,direction))
    if r.pos!=len(r.data) or len({row[0] for row in rows})!=len(rows):
        raise ValueError('Invalid HCZ enemy scene')
    return rows


class HydroEnemies:
    DRAIN_INTERVAL=60
    ESCAPE_REVERSALS=6

    def __init__(self,pack,folder='3K_HCZ1'):
        self.rows=load_enemies(pack,folder)
        self.sprites={name:SpriteFile(pack,'3K_HCZ/'+name+'.bin') for name in ('Puff','Kapukapu')}
        self.reset()

    def reset(self):
        self.ages={row[0]:0 for row in self.rows}
        self.attached=None;self.attach_age=0;self.reversals=0;self.last_direction=0
        self.cooldowns={};self.player=(0,0)

    def pose(self,row):
        slot,name,x,y,direction=row;age=self.ages[slot];sign=1 if direction else -1
        # Approximate patrol; only placements, sprite sequence and durations are original.
        phase=age*math.tau/192
        px=x+sign*24*math.sin(phase);py=y+4*math.sin(phase*2)
        facing=sign if math.cos(phase)>=0 else -sign
        a=self.sprites[name].animations['Main']
        t=age%sum(max(1,f.duration) for f in a.frames)
        for i,f in enumerate(a.frames):
            if t<max(1,f.duration):break
            t-=max(1,f.duration)
        return px,py,facing,i

    def release(self):
        if self.attached is not None:self.cooldowns[self.attached]=90
        self.attached=None;self.attach_age=self.reversals=self.last_direction=0

    def tick(self,x,y,attacking,underwater,direction,g):
        self.player=(x,y)
        if g.lives<=0 or g.pending==4:return
        self.cooldowns={s:t-1 for s,t in self.cooldowns.items() if t>1}
        if self.attached is not None:
            if not underwater or g.invincible:self.release()
            else:
                if direction:
                    if self.last_direction and self.last_direction!=direction:self.reversals+=1
                    self.last_direction=direction
                if self.reversals>=self.ESCAPE_REVERSALS:self.release()
                else:
                    self.attach_age+=1
                    if self.attach_age%self.DRAIN_INTERVAL==0:
                        if g.rings:g.rings-=1
                        else:g.hurt(1);self.release()
        for row in self.rows:
            slot,name,ox,oy,_=row
            if slot in g.defeated or slot==self.attached or slot in self.cooldowns or abs(x-ox)>240 or abs(y-oy)>160:continue
            self.ages[slot]+=1
            px,py,_,frame=self.pose(row)
            hw,hh=(18,(7,11,16,11)[frame]) if name=='Puff' else (11,8)
            if abs(x-px)>=hw+8 or y<=py-hh or y-24>=py+hh:continue
            if g.invincible or (attacking and (name!='Puff' or frame==0)):
                g.defeated.add(slot);g.score+=100
            elif name=='Puff':g.hurt(-1 if x<px else 1)
            elif underwater and self.attached is None and not g.immunity and not g.pending:
                self.attached=slot;self.attach_age=self.reversals=self.last_direction=0
            if g.pending==4:return

    def draw(self,image,cx,cy,g):
        for row in self.rows:
            slot,name,_,_,_=row
            if slot in g.defeated:continue
            x,y,facing,index=self.pose(row);animation='Main'
            if slot==self.attached:
                x,y=self.player[0]-10,self.player[1]-14
                facing=-1;animation='Chomp';index=self.attach_age//3%2
            if not (-48<=x-cx<=image.width+48 and -48<=y-cy<=image.height+48):continue
            s=self.sprites[name];f=s.animations[animation].frames[index];img=s.image(f,facing)
            px,py=f.pivot
            if facing<0:px=-px-img.width
            image.alpha_composite(img,(round(x)-cx+px,round(y)-cy+py))
