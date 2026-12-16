"""HCZ Jawzun preview with recovered horizontal trigger and swim speed."""
import struct
from export_aiz import Reader, md5, words
from sprite_animation import SpriteFile


def load_jawzun(pack,folder='3K_HCZ2'):
    r=Reader(pack.read('Data/Stages/'+folder+'/Scene1.bin'),b'SCN\0')
    r.take(16);r.take(r.u8()+1)
    for _ in range(r.u8()):
        r.u8();r.string();r.take(10);r.take(r.u16()*6);r.compressed();r.compressed()
    sizes={0:1,1:2,2:4,3:1,4:2,5:4,6:4,7:4,9:8,10:4,11:4};rows=[]
    for _ in range(r.u8()):
        key,n=r.take(16),r.u8()
        if not n:raise ValueError('Invalid object schema')
        fields=[(r.take(16),r.u8()) for _ in range(n-1)]
        for _ in range(r.u16()):
            slot,x,y=struct.unpack('<Hii',r.take(10))
            values={k:r.take(r.u16()*2 if t==8 else sizes[t]) for k,t in fields}
            if key not in (md5('Jawzun'),words(md5('Jawzun'))):continue
            def field(name):
                k=md5(name);return int.from_bytes(values[k] if k in values else values[words(k)],'little')
            if field('filter')!=255:continue
            direction=field('triggerDir')
            if direction not in (0,1,2):raise ValueError('Invalid Jawzun trigger direction')
            rows.append((slot,x/65536,y/65536,direction))
    if r.pos!=len(r.data) or len({row[0] for row in rows})!=len(rows):raise ValueError('Invalid Jawzun scene')
    return rows


class Jawzun:
    RANGE=384  # local EXE RVA 0x128611
    SPEED=2    # 0x128633, 0x128678
    def __init__(self,pack,folder='3K_HCZ2'):
        self.rows=load_jawzun(pack,folder)
        self.sprites=SpriteFile(pack,'3K_HCZ/Jawzun.bin') if self.rows else None
        self.reset()

    def reset(self):
        self.swimming={};self.spent=set()

    def tick(self,x,y,attacking,g):
        if g.lives<=0 or g.pending==4:return
        for slot,ox,oy,trigger in self.rows:
            if slot in g.defeated or slot in self.spent:continue
            if slot not in self.swimming:
                # Horizontal trigger in the original; vertical culling is a preview approximation.
                if abs(x-ox)>=self.RANGE or abs(y-oy)>160:continue
                sign=-1 if x<ox else 1
                if trigger and sign!=(-1 if trigger==1 else 1):continue
                self.swimming[slot]=(ox,sign,0)
            px,sign,age=self.swimming[slot];px+=sign*self.SPEED;age+=1
            self.swimming[slot]=(px,sign,age)
            if abs(x-px)<30 and y>oy-12 and y-24<oy+12:
                if attacking or g.invincible:
                    g.defeated.add(slot);g.score+=100
                else:
                    g.hurt(-1 if x<px else 1)
                    # Remove this charge on contact; the original callback destroys the entity.
                    self.spent.add(slot)
                self.swimming.pop(slot)
            elif abs(px-ox)>self.RANGE+128 and abs(x-px)>self.RANGE:
                # Approximate the original offscreen reset without camera dependencies.
                self.swimming.pop(slot)
            if g.pending==4:return

    def draw(self,image,cx,cy,g):
        for slot,ox,oy,_ in self.rows:
            if slot in g.defeated or slot in self.spent or slot not in self.swimming:continue
            x,sign,age=self.swimming[slot]
            if not (-64<=x-cx<=image.width+64 and -32<=oy-cy<=image.height+32):continue
            f=self.sprites.animations['Main'].frames[age%2];img=self.sprites.image(f,-sign)
            px,py=f.pivot
            if sign>0:px=-px-img.width
            image.alpha_composite(img,(round(x)-cx+px,round(oy)-cy+py))
