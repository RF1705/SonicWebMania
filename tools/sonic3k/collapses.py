"""Experimental AIZ1 collapsing ledges backed by original Platform-layer tiles."""
import struct
from export_aiz import Reader, md5, words


def load_regions(pack):
    r = Reader(pack.read('Data/Stages/3K_AIZ1/Scene1.bin'), b'SCN\0')
    r.take(16); r.take(r.u8()+1)
    layers = {}
    for _ in range(r.u8()):
        r.u8(); name = r.string(); r.take(2)
        w,h = r.u16(),r.u16(); r.take(4); r.take(r.u16()*6)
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
            if key not in (md5('CollapsingPlatform'),words(md5('CollapsingPlatform'))): continue
            def raw(name):
                k=md5(name)
                return values[k] if k in values else values[words(k)]
            def field(name): return int.from_bytes(raw(name),'little')
            # This build's layer-ID field is identified by its serialized hash.
            layer=int.from_bytes(values[bytes.fromhex('b17d223fc444076be96b33d8c14ddaf6')],'little')
            if field('filter')!=255 or layer!=3 or field('type') not in (0,1) or field('eventOnly') or field('mightyOnly'):
                raise ValueError('Unsupported collapse configuration')
            sx,sy=struct.unpack('<ii',raw('size')); cols,rows=sx//1048576,sy//1048576
            tx,ty=x//1048576-cols//2,y//1048576-rows//2
            if not (cols>0 and rows>0 and 0<=tx<=w-cols and 0<=ty<=h-rows): raise ValueError('Invalid region')
            block=tuple(tiles[(ty+j)*w+tx+i] for j in range(rows) for i in range(cols))
            result.append((slot,tx,ty,cols,rows,field('type'),field('delay'),field('respawn'),block))
    if r.pos!=len(r.data): raise ValueError('Invalid scene length')
    return result


class Collapses:
    def __init__(self,pack):
        self.regions=load_regions(pack)
        self.ages=[-1]*len(self.regions)
        self.lookup={}
        for k,(_,tx,ty,w,h,*_) in enumerate(self.regions):
            for j in range(h):
                for i in range(w):
                    if (tx+i,ty+j) in self.lookup: raise ValueError('Overlapping collapse regions')
                    self.lookup[(tx+i,ty+j)]=(k,i,j)

    def write(self,path):
        path.write_text(''.join(' '.join(map(str,(*r[:-1],*r[-1])))+'\n' for r in self.regions))

    def elapsed(self,col,row):
        if (col,row) not in self.lookup: return -1
        k,i,j=self.lookup[(col,row)]
        _,_,_,w,h,kind,delay,_,_=self.regions[k]
        age=self.ages[k]
        return -1 if age<0 else age-delay-3*(h+2*(w-1-i if kind else i)-j)

    def draw_debris(self,image,cx,cy,tile_image):
        for (col,row) in self.lookup:
            elapsed=self.elapsed(col,row)
            if not 0<=elapsed<45: continue
            k,i,j=self.lookup[(col,row)]
            tile=self.regions[k][-1][j*self.regions[k][3]+i]
            if tile!=65535:
                x,y=col*16-cx,row*16-cy+round(elapsed*elapsed*.12)
                if -16<x<image.width and -16<y<image.height:
                    image.alpha_composite(tile_image(tile),(x,y))
