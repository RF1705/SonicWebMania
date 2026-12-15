"""AIZ1 swing-rope placements and articulated sprite preview."""
import math
import struct
from export_aiz import Reader, md5, words
from sprite_animation import SpriteFile


def load_ropes(pack):
    r=Reader(pack.read('Data/Stages/3K_AIZ1/Scene1.bin'),b'SCN\0')
    r.take(16); r.take(r.u8()+1)
    for _ in range(r.u8()):
        r.u8(); r.string(); r.take(10); r.take(r.u16()*6)
        r.compressed(); r.compressed()
    sizes={0:1,1:2,2:4,3:1,4:2,5:4,6:4,7:4,9:8,10:4,11:4}
    result=[]
    for _ in range(r.u8()):
        key,n=r.take(16),r.u8()
        if not n: raise ValueError('Invalid object schema')
        fields=[(r.take(16),r.u8()) for _ in range(n-1)]
        for _ in range(r.u16()):
            slot,x,y=struct.unpack('<Hii',r.take(10))
            values={k:r.take(r.u16()*2 if t==8 else sizes[t]) for k,t in fields}
            if key not in (md5('SwingRope'),words(md5('SwingRope'))): continue
            def field(name):
                k=md5(name)
                return int.from_bytes(values[k] if k in values else values[words(k)],'little')
            if field('filter')!=255: continue
            length,phase=field('ropeSize'),field('angleOffset')
            if not 1<=length<=32 or phase>511: raise ValueError('Unsupported rope')
            result.append((slot,x/65536,y/65536,length,phase))
    if r.pos!=len(r.data) or len({v[0] for v in result})!=len(result): raise ValueError('Invalid scene data')
    return result


def points(row,clock):
    _,x,y,length,phase=row
    # Articulated approximation based on the Mania SwingRope reference.
    wave=11*int(512*math.sin((phase+3*clock)%512*math.tau/512))
    offset=wave//8
    for _ in range(length+1):
        angle=wave//64%512
        yield x,y,angle
        a=angle*math.tau/512
        x-=16*math.sin(a); y+=16*math.cos(a)
        wave+=offset
    yield x,y,angle


class Ropes:
    def __init__(self,pack):
        self.rows=load_ropes(pack)
        self.sprites=SpriteFile(pack,'3K_AIZ/SwingRope.bin')
        self.clock=0

    def write(self,path):
        path.write_text(''.join(' '.join(map(str,row))+'\n' for row in self.rows))

    def draw(self,image,cx,cy):
        def draw(name,index,x,y):
            f=self.sprites.animations[name].frames[index]
            image.alpha_composite(self.sprites.image(f,1),(round(x)-cx+f.pivot[0],round(y)-cy+f.pivot[1]))
        for row in self.rows:
            _,x,y,length,_=row
            if abs(x-cx-image.width/2)>image.width/2+16*(length+1) or abs(y-cy-image.height/2)>image.height/2+16*(length+1):continue
            chain=list(points(row,self.clock))
            for px,py,angle in chain[:-1]:draw('Rope',angle//16,px,py)
            draw('Handle',0,*chain[-1][:2])
            draw('Pivot',0,x,y)
