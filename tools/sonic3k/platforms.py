"""AIZ1 linear platforms: original positions and sprite hitboxes, preview motion."""
import math
import struct
from export_aiz import Reader, md5, words
from sprite_animation import SpriteFile


class Platforms:
    def __init__(self, pack, folder='3K_AIZ1'):
        r = Reader(pack.read('Data/Stages/'+folder+'/Scene1.bin'), b'SCN\0')
        r.take(16); r.take(r.u8()+1)
        for _ in range(r.u8()):
            r.u8(); r.string(); r.take(10); r.take(r.u16()*6)
            r.compressed(); r.compressed()
        sizes = {0:1,1:2,2:4,3:1,4:2,5:4,6:4,7:4,9:8,10:4,11:4}
        self.sprites = SpriteFile(pack, '3K_AIZ/Platform.bin')
        self.rows = []
        self.clock = 0
        for _ in range(r.u8()):
            key,n = r.take(16),r.u8()
            if not n: raise ValueError('Invalid object schema')
            fields = [(r.take(16),r.u8()) for _ in range(n-1)]
            for _ in range(r.u16()):
                slot,x,y = struct.unpack('<Hii',r.take(10))
                values = {k:r.take(r.u16()*2 if t==8 else sizes[t]) for k,t in fields}
                if key not in (md5('Platform'),words(md5('Platform'))): continue
                def raw(name):
                    return values.get(md5(name),values.get(words(md5(name))))
                def field(name): return int.from_bytes(raw(name),'little')
                if field('filter')!=255 or field('type')!=2 or any(field(k) for k in ('hasTension','childCount','collision','angle')):
                    continue
                ax,ay = struct.unpack('<ii',raw('amplitude'))
                frame = field('frameID')
                left,top,right,_ = self.sprites.animations['Platform'].frames[frame].hitboxes[0]
                self.rows.append((slot,x/65536,y/65536,ax/65536,ay/65536,field('speed'),left,top,right,frame))
        if r.pos != len(r.data): raise ValueError('Invalid scene length')

    def write(self,path):
        path.write_text(''.join(' '.join(map(str,row[:-1]))+'\n' for row in self.rows))

    @staticmethod
    def position(row, clock):
        _,x,y,ax,ay,speed,*_ = row
        f = math.sin((clock*speed%1024)*math.tau/1024)
        return x+ax*f,y+ay*f

    def draw(self,image,cx,cy):
        for row in self.rows:
            x,y = self.position(row,self.clock)
            frame = self.sprites.animations['Platform'].frames[row[-1]]
            sprite = self.sprites.image(frame,1)
            image.alpha_composite(sprite,(round(x)-cx+frame.pivot[0],round(y)-cy+frame.pivot[1]))
