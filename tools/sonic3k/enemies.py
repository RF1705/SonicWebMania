"""Experimental Saruder and Tulippon encounters, using original AIZ1 assets."""
import struct
from export_aiz import Reader, md5, words
from sprite_animation import SpriteFile


def load_enemies(pack, folder='3K_AIZ1'):
    r=Reader(pack.read('Data/Stages/'+folder+'/Scene1.bin'),b'SCN\0')
    r.take(16); r.take(r.u8()+1)
    for _ in range(r.u8()):
        r.u8(); r.string(); r.take(10); r.take(r.u16()*6)
        r.compressed(); r.compressed()
    sizes={0:1,1:2,2:4,3:1,4:2,5:4,6:4,7:4,9:8,10:4,11:4}
    names={h:n for n in ('Saruder','Tulippon') for h in (md5(n),words(md5(n)))}
    rows=[]
    for _ in range(r.u8()):
        key,n=r.take(16),r.u8()
        if not n: raise ValueError('Invalid object schema')
        fields=[(r.take(16),r.u8()) for _ in range(n-1)]
        for _ in range(r.u16()):
            slot,x,y=struct.unpack('<Hii',r.take(10))
            values={k:r.take(r.u16()*2 if t==8 else sizes[t]) for k,t in fields}
            if key not in names: continue
            def field(name):
                k=md5(name); raw=values[k] if k in values else values[words(k)]
                return int.from_bytes(raw,'little')
            if field('filter')!=255: continue
            kind=names[key]
            direction=field('direction') if kind=='Saruder' else 0
            if direction not in (0,1): raise ValueError('Invalid enemy direction')
            rows.append((slot,kind,x/65536,y/65536,direction))
    if r.pos!=len(r.data) or len({v[0] for v in rows})!=len(rows): raise ValueError('Invalid scene data')
    return rows


class Enemies:
    def __init__(self,pack, folder='3K_AIZ1'):
        self.rows=load_enemies(pack,folder)
        self.sprites={n:SpriteFile(pack,'3K_AIZ/'+n+'.bin') for n in ('Saruder','Tulippon')}
        self.timers={r[0]:0 for r in self.rows}
        self.shots=[]

    def tick(self,x,y,attacking,g):
        for slot,kind,ox,oy,direction in self.rows:
            if slot in g.defeated: continue
            if abs(x-ox)<=22 and y>=oy-20 and y-30<=oy+20:
                if attacking or g.invincible:
                    g.defeated.add(slot); g.score+=100; continue
                g.hurt(-1 if x<ox else 1)
            if abs(x-ox)>180 or abs(y-oy)>128:
                self.timers[slot]=0; continue
            age=(self.timers[slot]+1)%120
            self.timers[slot]=age
            if age==40:
                face=1 if x>=ox else -1
                self.shots.append([kind,ox,oy-16,face*(2.5 if kind=='Saruder' else 1.5),-2 if kind=='Saruder' else -5,0])
        remaining=[]
        for shot in self.shots:
            kind,sx,sy,vx,vy,age=shot
            sx+=vx; sy+=vy; vy+=.18; age+=1
            if abs(x-sx)<=14 and y-32<=sy<=y+6:
                g.hurt(-1 if x<sx else 1); continue
            if age<100: remaining.append([kind,sx,sy,vx,vy,age])
        self.shots=remaining

    def draw(self,image,cx,cy,g):
        def draw(kind,name,index,x,y,facing=1):
            if not (-48<=x-cx<=image.width+48 and -48<=y-cy<=image.height+48): return
            s=self.sprites[kind]; f=s.animations[name].frames[index]; img=s.image(f,facing)
            px,py=f.pivot
            if facing<0: px=-px-img.width
            image.alpha_composite(img,(round(x)-cx+px,round(y)-cy+py))
        for slot,kind,x,y,direction in self.rows:
            if slot in g.defeated: continue
            age=self.timers[slot]; facing=-1 if direction else 1
            if kind=='Saruder':
                draw(kind,'Tail',0,x,y,facing)
                draw(kind,'Body',int(30<=age<50),x,y,facing)
                draw(kind,'Arm',0,x-12*facing,y-8,facing)
                draw(kind,'Hand',int(30<=age<50),x-17*facing,y-8,facing)
            else:
                firing=30<=age<51
                draw(kind,'Firing' if firing else 'Idle',min(3,(age-30)//6) if firing else 0,x,y)
        for kind,x,y,*_ in self.shots:
            draw(kind,'Coconut' if kind=='Saruder' else 'Spike',0,x,y)
