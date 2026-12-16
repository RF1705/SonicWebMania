"""Directional and retractable AIZ spike preview, using local stage data."""
import struct
from PIL import Image
from export_aiz import Reader, md5, words


def load_extra_spikes(pack, folder='3K_AIZ1'):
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
            if key not in (md5('Spikes'),words(md5('Spikes'))):continue
            def field(name):
                k=md5(name)
                return int.from_bytes(values[k] if k in values else values[words(k)],'little')
            if field('filter')!=255:continue
            kind,moving,count,plane,stagger,timer=(field(k) for k in ('type','moving','count','planeFilter','stagger','timer'))
            if not moving and kind==0:continue  # Existing upward-static path.
            if kind not in range(4) or count!=2 or plane or moving not in (0,1) or stagger not in (0,1) or timer>=64:
                raise ValueError('Unsupported extra spike configuration')
            rows.append((slot,x/65536,y/65536,kind,moving,stagger,timer))
    if r.pos!=len(r.data) or len({row[0] for row in rows})!=len(rows):
        raise ValueError('Invalid spike scene data')
    return rows


class ExtraSpikes:
    # Serialized direction: up, down, right, left. The base sprites face up/right.
    directions=((0,-1),(0,1),(1,0),(-1,0))

    def __init__(self,pack,folder,sprites):
        self.rows=load_extra_spikes(pack,folder)
        self.clock=0
        self.images=[]
        for name in ('Spikes V','Spikes H'):
            img=sprites.image(sprites.animations[name].frames[0],1)
            self.images.extend((img,img.transpose(Image.Transpose.FLIP_TOP_BOTTOM if name=='Spikes V' else Image.Transpose.FLIP_LEFT_RIGHT)))

    def extension(self,row):
        _,_,_,_,moving,stagger,timer=row
        if not moving:return 32
        # Preview cycle inspired by the Mania spike state machine: four
        # 8px steps, a shown interval, and four retraction steps. Timing
        # has not been verified frame-for-frame against Origins.
        phase=(self.clock-1-timer-64*stagger)%128
        if phase<4:return (phase+1)*8
        if phase<64:return 32
        if phase<68:return (67-phase)*8
        return 0

    def position(self,row):
        _,x,y,kind,_,_,_=row
        extension=self.extension(row)
        dx,dy=self.directions[kind]
        return x-dx*(32-extension),y-dy*(32-extension),extension

    def tick(self,x,y,g):
        self.clock+=1
        if g.lives<=0 or g.pending==4:return
        for row in self.rows:
            ox,oy,extension=self.position(row)
            if not extension:continue
            kind=row[3]
            # Test the exposed tip half, clipped to the original mounting
            # face while moving. This is a damage preview, not solid-body
            # collision or a recovered native player hitbox.
            l,t,r,b=((-16,-16,16,0),(-16,0,16,16),(0,-16,16,16),(-16,-16,0,16))[kind]
            l,t,r,b=ox+l,oy+t,ox+r,oy+b
            _,sx,sy,_,_,_,_=row
            if kind==0:b=min(b,sy+16)
            elif kind==1:t=max(t,sy-16)
            elif kind==2:l=max(l,sx-16)
            else:r=min(r,sx+16)
            if l<r and t<b and x+8>l and x-8<r and y>t and y-24<b:
                g.hurt(-1 if x<ox else 1)
                if g.pending==4:return

    def draw(self,image,cx,cy):
        for row in self.rows:
            ox,oy,extension=self.position(row)
            if not extension or not (-32<=ox-cx<=image.width+32 and -32<=oy-cy<=image.height+32):continue
            kind=row[3];img=self.images[kind]
            # Draw only the portion outside the mounting surface.
            if kind==0:box=(0,0,32,extension)
            elif kind==1:box=(0,32-extension,32,32)
            elif kind==2:box=(32-extension,0,32,32)
            else:box=(0,0,extension,32)
            image.alpha_composite(img.crop(box),(round(ox)-cx-16+box[0],round(oy)-cy-16+box[1]))
