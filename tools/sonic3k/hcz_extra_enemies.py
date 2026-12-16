"""Experimental HCZ1 flying families and shell-launching enemies."""
import math
import struct
from export_aiz import Reader, md5, words
from sprite_animation import SpriteFile


def load_extra(pack,folder='3K_HCZ1'):
    r=Reader(pack.read('Data/Stages/'+folder+'/Scene1.bin'),b'SCN\0')
    r.take(16);r.take(r.u8()+1)
    for _ in range(r.u8()):
        r.u8();r.string();r.take(10);r.take(r.u16()*6);r.compressed();r.compressed()
    sizes={0:1,1:2,2:4,3:1,4:2,5:4,6:4,7:4,9:8,10:4,11:4}
    names={k:n for n in ('Bunbun','YadorinJet') for k in (md5(n),words(md5(n)))}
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
            name=names[key];direction=field('direction')
            kind,timer=(field('type'),field('timer')) if name=='YadorinJet' else (0,0)
            if direction not in (0,1) or kind not in (0,1) or (name=='YadorinJet' and not timer):
                raise ValueError('Unsupported extra enemy')
            rows.append((slot,name,x/65536,y/65536,direction,kind,timer))
    if r.pos!=len(r.data) or len({row[0] for row in rows})!=len(rows):
        raise ValueError('Invalid extra enemy scene')
    return rows


class HydroExtraEnemies:
    def __init__(self,pack,folder='3K_HCZ1'):
        self.rows=load_extra(pack,folder)
        self.sprites={n:SpriteFile(pack,'3K_HCZ/'+n+'.bin') for n in ('Bunbun','YadorinJet')}
        self.reset()

    def reset(self):
        self.ages={r[0]:0 for r in self.rows};self.launched=set();self.shots=[]

    def pose(self,row,lag=0):
        slot,name,x,y,direction,kind,_=row
        age=self.ages[slot]-lag;sign=1 if direction else -1
        if name=='Bunbun':
            a=age*math.tau/180
            return x+sign*44*math.sin(a),y+12*math.sin(a*2),sign if math.cos(a)>=0 else -sign
        a=age*math.tau/192
        return x+sign*20*math.sin(a),y,sign if math.cos(a)>=0 else -sign

    @staticmethod
    def touch(x,y,px,py,hw,hh):
        return abs(x-px)<hw+8 and y>py-hh and y-24<py+hh

    def tick(self,x,y,attacking,g):
        if g.lives<=0 or g.pending==4:return
        for row in self.rows:
            slot,name,ox,oy,_,kind,timer=row
            if slot in g.defeated or abs(x-ox)>240 or abs(y-oy)>160:continue
            self.ages[slot]+=1;age=self.ages[slot]
            px,py,face=self.pose(row)
            if name=='Bunbun':
                if self.touch(x,y,px,py,11,8):
                    if attacking or g.invincible:g.defeated.add(slot);g.score+=100
                    else:g.hurt(-1 if x<px else 1)
                elif any(self.touch(x,y,*self.pose(row,lag)[:2],7,6) for lag in (18,36)):
                    g.hurt(-1 if x<px else 1)
            else:
                # Approximate type-specific launch; original type and timer retained.
                if slot not in self.launched and age>=timer:
                    self.launched.add(slot)
                    self.shots.append([slot,px-face*8,py-12,0 if kind==0 else -face*2,-6,0])
                shell=slot not in self.launched
                back=shell and self.touch(x,y,px-face*8,py-15,10,10)
                # Front/low side attack avoids the mounted shell.
                if back and not g.invincible:g.hurt(-1 if x<px else 1)
                elif self.touch(x,y,px,py,17,11):
                    if attacking or g.invincible:g.defeated.add(slot);g.score+=100
                    else:g.hurt(-1 if x<px else 1)
            if g.pending==4:return
        remaining=[]
        for slot,px,py,vx,vy,age in self.shots:
            px+=vx;py+=vy;vy+=.125;age+=1
            if self.touch(x,y,px,py,9,16):g.hurt(-1 if x<px else 1)
            elif age<96:remaining.append([slot,px,py,vx,vy,age])
        self.shots=remaining

    def draw(self,image,cx,cy,g):
        def draw(name,anim,index,x,y,facing=1):
            if not (-64<=x-cx<=image.width+64 and -64<=y-cy<=image.height+64):return
            s=self.sprites[name];f=s.animations[anim].frames[index];img=s.image(f,facing)
            if not img.width or not img.height:return
            px,py=f.pivot
            if facing<0:px=-px-img.width
            image.alpha_composite(img,(round(x)-cx+px,round(y)-cy+py))
        for row in self.rows:
            slot,name,*_=row
            if slot in g.defeated:continue
            age=self.ages[slot];x,y,face=self.pose(row)
            if name=='Bunbun':
                for lag in (36,18):
                    a,b,f=self.pose(row,lag);draw(name,'Child',0,a,b,f);draw(name,'WingsChild',age%3,a,b,f)
                draw(name,'Main',0,x,y,face);draw(name,'WingsMain',age%3,x,y,face)
            else:
                draw(name,'Main',age//6%3,x,y,face)
                if slot not in self.launched:draw(name,'Shell',0,x-face*8,y,face)
        for _,x,y,vx,vy,age in self.shots:
            draw('YadorinJet','Shell',0,x,y)
            if vy<0:draw('YadorinJet','Thrust',age%2,x,y)
