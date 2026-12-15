"""AIZ1 WaterfallLog preview using original sprite and fallSpeed field."""
import struct
from export_aiz import Reader, md5, words
from sprite_animation import SpriteFile


class Logs:
    def __init__(self, pack):
        self.sprites = SpriteFile(pack, '3K_AIZ/WaterfallLog.bin')
        r = Reader(pack.read('Data/Stages/3K_AIZ1/Scene1.bin'), b'SCN\0')
        r.take(16); r.take(r.u8()+1)
        for _ in range(r.u8()):
            r.u8(); r.string(); r.take(10); r.take(r.u16()*6)
            r.compressed(); r.compressed()
        sizes = {0:1,1:2,2:4,3:1,4:2,5:4,6:4,7:4,9:8,10:4,11:4}
        self.rows = []
        self.positions = []
        self.clock = 0
        for _ in range(r.u8()):
            key,n = r.take(16),r.u8()
            if not n: raise ValueError('Invalid object schema')
            fields = [(r.take(16),r.u8()) for _ in range(n-1)]
            for _ in range(r.u16()):
                slot,x,y = struct.unpack('<Hii',r.take(10))
                values = {k:r.take(r.u16()*2 if t==8 else sizes[t]) for k,t in fields}
                if key not in (md5('WaterfallLog'),words(md5('WaterfallLog'))): continue
                def raw(name):
                    k=md5(name)
                    return values[k] if k in values else values[words(k)]
                if int.from_bytes(raw('filter'),'little')!=255: continue
                vx,vy=struct.unpack('<ii',raw('fallSpeed'))
                if vx or not 0<vy<=8*65536: raise ValueError('Unsupported log speed')
                left,top,right,bottom=self.sprites.animations['Idle'].frames[0].hitboxes[0]
                self.rows.append((slot,x/65536,y/65536,vy/65536,left,top,right,bottom))
                self.positions.append(y/65536)
        if r.pos!=len(r.data): raise ValueError('Invalid scene length')

    def write(self,path):
        path.write_text(''.join(' '.join(map(str,row))+'\n' for row in self.rows))

    def draw(self,image,cx,cy):
        for row,y in zip(self.rows,self.positions):
            _,x,origin,*_=row
            if not (-48<=x-cx<=image.width+48 and -48<=y-cy<=image.height+48): continue
            frame=self.sprites.animations['Idle'].frames[0]
            image.alpha_composite(self.sprites.image(frame,1),(round(x)-cx+frame.pivot[0],round(y)-cy+frame.pivot[1]))
            if y>origin:
                frame=self.sprites.animations['Splash1'].frames[self.clock//4%4]
                image.alpha_composite(self.sprites.image(frame,1),(round(x)-cx+frame.pivot[0],round(y)-cy+frame.pivot[1]))
