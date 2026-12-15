"""AIZ1 breakable walls using local Platform tiles and character restriction."""
import struct
from export_aiz import Reader, md5, words


def load_walls(pack):
    r=Reader(pack.read('Data/Stages/3K_AIZ1/Scene1.bin'),b'SCN\0')
    r.take(16); r.take(r.u8()+1)
    layers={}
    for _ in range(r.u8()):
        r.u8(); name=r.string(); r.take(2)
        w,h=r.u16(),r.u16(); r.take(4); r.take(r.u16()*6)
        r.compressed(); raw=r.compressed()
        if len(raw)!=w*h*2: raise ValueError('Invalid tile layout')
        layers[name]=(w,h,struct.unpack('<%dH'%(w*h),raw))
    sizes={0:1,1:2,2:4,3:1,4:2,5:4,6:4,7:4,9:8,10:4,11:4}
    result=[]
    w,h,tiles=layers['Platform']
    for _ in range(r.u8()):
        key,n=r.take(16),r.u8()
        if not n: raise ValueError('Invalid object schema')
        fields=[(r.take(16),r.u8()) for _ in range(n-1)]
        for _ in range(r.u16()):
            slot,x,y=struct.unpack('<Hii',r.take(10))
            values={k:r.take(r.u16()*2 if t==8 else sizes[t]) for k,t in fields}
            if key not in (md5('BreakableWall'),words(md5('BreakableWall'))): continue
            def raw(name):
                k=md5(name)
                return values[k] if k in values else values[words(k)]
            def field(name): return int.from_bytes(raw(name),'little')
            # Serialized priority/layer selector is build-specific; the actual
            # removable tiles are on the Platform layer, not FG High.
            layer=int.from_bytes(values[bytes.fromhex('b17d223fc444076be96b33d8c14ddaf6')],'little')
            cols,rows=struct.unpack('<ii',raw('size')); cols//=65536; rows//=65536
            tx=(x-cols*8*65536)//1048576; ty=(y-rows*8*65536)//1048576
            restricted=field('onlyKnux')
            if field('filter')!=255 or field('type')!=1 or layer!=2 or restricted not in (0,1) or not (cols>0 and rows>0 and 0<=tx<=w-cols and 0<=ty<=h-rows):
                raise ValueError('Unsupported breakable wall')
            block=tuple(tiles[(ty+j)*w+tx+i] for j in range(rows) for i in range(cols))
            result.append((slot,tx,ty,cols,rows,restricted,block))
    if r.pos!=len(r.data): raise ValueError('Invalid scene length')
    return result


class Walls:
    def __init__(self,pack):
        self.rows=load_walls(pack)
        self.ages=[-1]*len(self.rows)
        self.lookup={}
        for k,(_,tx,ty,w,h,_,_) in enumerate(self.rows):
            for j in range(h):
                for i in range(w):
                    if (tx+i,ty+j) in self.lookup: raise ValueError('Overlapping walls')
                    self.lookup[(tx+i,ty+j)]=k

    def write(self,path,knuckles=False):
        path.write_text(str(int(knuckles))+'\n'+''.join(' '.join(map(str,row[:-1]))+'\n' for row in self.rows))

    def removed(self,col,row):
        k=self.lookup.get((col,row))
        return k is not None and self.ages[k]>=0

    def draw_debris(self,image,cx,cy,tile_image):
        for k,(_,tx,ty,w,h,_,tiles) in enumerate(self.rows):
            age=self.ages[k]
            if not 0<=age<45: continue
            for j in range(h):
                for i in range(w):
                    tile=tiles[j*w+i]
                    if tile==65535: continue
                    x=16*(tx+i)-cx+round((i-(w-1)/2)*age*2)
                    y=16*(ty+j)-cy+round(age*age*.12-age*2)
                    if -16<x<image.width and -16<y<image.height:
                        image.alpha_composite(tile_image(tile),(x,y))
