"""AIZ1 ZipRope preview; route estimated from the original foreground tiles."""
import struct
from export_aiz import Reader, md5, words


def load_zips(pack):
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
    for _ in range(r.u8()):
        key,n=r.take(16),r.u8()
        if not n: raise ValueError('Invalid object schema')
        fields=[(r.take(16),r.u8()) for _ in range(n-1)]
        for _ in range(r.u16()):
            slot,x,y=struct.unpack('<Hii',r.take(10))
            values={k:r.take(r.u16()*2 if t==8 else sizes[t]) for k,t in fields}
            if key not in (md5('ZipRope'),words(md5('ZipRope'))): continue
            def field(name):
                k=md5(name)
                return int.from_bytes(values[k] if k in values else values[words(k)],'little')
            if field('filter')!=255: continue
            # The two other serialized fields are not identified. Do not assign
            # them speculative meanings. Trace the visible cable in FG Low.
            x,y=x/65536,y/65536
            w,h,tiles=layers['FG Low']; col,row=int(x)//16,int(y)//16
            last=None; gaps=0
            for i in range(col,min(col+128,w)):
                cy=row+(i-col)//4
                if any(0x25f<=(tiles[j*w+i]&1023)<=0x275 for j in range(max(0,cy-1),min(h,cy+2))):
                    last=i; gaps=0
                else:
                    gaps+=1
                    if gaps>2: break
            if last is None or last-col<4: raise ValueError('Zip cable tiles not found')
            end=(last+1)*16
            result.append((slot,x,y,end,y+(end-x)/4))
    if r.pos!=len(r.data) or len({v[0] for v in result})!=len(result): raise ValueError('Invalid scene data')
    return result


class Zips:
    def __init__(self,pack):
        self.rows=load_zips(pack)
        self.hanging=-1
        self.position=None

    def write(self,path):
        path.write_text(''.join(' '.join(map(str,row))+'\n' for row in self.rows))

    def draw(self,image,cx,cy,sprites):
        # Cable graphics are already in the scene. The SwingRope handle is
        # a temporary stand-in until the original ZipRope resource is identified.
        frame=sprites.animations['Handle'].frames[0]
        for slot,x,y,_,_ in self.rows:
            if slot==self.hanging and self.position is not None:
                x,y=self.position[0],self.position[1]-34
            if -32<x-cx<image.width+32 and -32<y-cy<image.height+32:
                image.alpha_composite(sprites.image(frame,1),(round(x)-cx+frame.pivot[0],round(y)-cy+frame.pivot[1]))
