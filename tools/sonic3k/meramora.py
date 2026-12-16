"""Experimental AIZ Meramora: vulnerable head, hazardous segmented body."""
import math
import struct
from export_aiz import Reader, md5, words
from sprite_animation import SpriteFile


def load_meramora(pack, folder='3K_AIZ1'):
    r=Reader(pack.read('Data/Stages/'+folder+'/Scene1.bin'),b'SCN\0')
    r.take(16);r.take(r.u8()+1)
    for _ in range(r.u8()):
        r.u8();r.string();r.take(10);r.take(r.u16()*6)
        r.compressed();r.compressed()
    sizes={0:1,1:2,2:4,3:1,4:2,5:4,6:4,7:4,9:8,10:4,11:4}
    rows=[]
    for _ in range(r.u8()):
        key,n=r.take(16),r.u8()
        if not n:raise ValueError('Invalid object schema')
        fields=[(r.take(16),r.u8()) for _ in range(n-1)]
        for _ in range(r.u16()):
            slot,x,y=struct.unpack('<Hii',r.take(10))
            values={k:r.take(r.u16()*2 if t==8 else sizes[t]) for k,t in fields}
            if key not in (md5('Meramora'),words(md5('Meramora'))):continue
            def field(name):
                k=md5(name)
                return int.from_bytes(values[k] if k in values else values[words(k)],'little')
            if field('filter')!=255:continue
            direction=field('direction')
            if direction not in (0,1):raise ValueError('Unsupported Meramora direction')
            rows.append((slot,x/65536,y/65536,direction))
    if r.pos!=len(r.data) or len({row[0] for row in rows})!=len(rows):
        raise ValueError('Invalid Meramora scene data')
    return rows


class Meramora:
    """Approximate hovering patrol; sprite layout and placements are original."""
    def __init__(self,pack,folder='3K_AIZ1'):
        self.rows=load_meramora(pack,folder)
        self.sprites=SpriteFile(pack,'3K_AIZ/Meramora.bin') if self.rows else None
        self.ages={row[0]:0 for row in self.rows}

    @staticmethod
    def segments(row,age):
        _,x,y,direction=row
        sign=1 if direction else -1
        # Elliptical patrol and a delayed, articulated trail. This is a
        # preview approximation, not the recovered Origins movement code.
        def point(t):
            a=t*math.tau/192
            return x+sign*64*math.sin(a),y+12*math.sin(2*a)
        return [point(age-lag) for lag in (0,8,16,24,32)]

    def tick(self,x,y,attacking,g):
        if g.lives<=0 or g.pending==4:return
        for row in self.rows:
            slot,ox,oy,_=row
            if slot in g.defeated or abs(x-ox)>240 or abs(y-oy)>160:continue
            self.ages[slot]+=1
            points=self.segments(row,self.ages[slot])
            def touch(p,r):
                px,py=p
                return abs(x-px)<=r+8 and y>=py-r and y-24<=py+r
            hx,hy=points[0]
            # Head wins over overlapping body boxes, but attacks on the
            # body alone are hazardous even while rolling or jumping.
            if touch(points[0],7):
                if attacking or g.invincible:
                    g.defeated.add(slot);g.score+=100
                else:g.hurt(-1 if x<hx else 1)
            elif any(touch(p,r) for p,r in zip(points[1:],(8,8,6,4))):
                g.hurt(-1 if x<hx else 1)
            if g.pending==4:return

    def draw(self,image,cx,cy,g):
        for row in self.rows:
            slot,x,y,_=row
            if slot in g.defeated or not (-150<=x-cx<=image.width+150 and -80<=y-cy<=image.height+80):continue
            age=self.ages[slot]
            points=self.segments(row,age)
            facing=-1 if points[0][0]<points[1][0] else 1
            def draw(name,index,p):
                f=self.sprites.animations[name].frames[index]
                img=self.sprites.image(f,facing)
                if not img.width or not img.height:return
                px,py=f.pivot
                if facing<0:px=-px-img.width
                image.alpha_composite(img,(round(p[0])-cx+px,round(p[1])-cy+py))
            for i in range(4,0,-1):
                draw(('Body 3','Body 2','Body 1','Body 1')[4-i],0,points[i])
            # Animate the original exhaust strip along the body. The
            # exhaust is visual only; body contact is handled above.
            cycle=age%26
            frame=0 if cycle<4 else 1 if cycle<8 else 2 if cycle<14 else 3
            draw('Exhaust',frame,points[2])
            draw('Head',0,points[0])
