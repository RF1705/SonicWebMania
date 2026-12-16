"""Marble Garden 1 vertical seam: original scene metadata and initial tile copy."""
from dataclasses import dataclass
import struct
from export_aiz import Reader, md5, words


def load_wrap_entities(pack):
    r=Reader(pack.read('Data/Stages/3K_MGZ/Scene1.bin'),b'SCN\0')
    r.take(16);r.take(r.u8()+1)
    for _ in range(r.u8()):
        r.u8();r.string();r.take(10);r.take(r.u16()*6);r.compressed();r.compressed()
    sizes={0:1,1:2,2:4,3:1,4:2,5:4,6:4,7:4,9:8,10:4,11:4}
    names={k:n for n in ('ScreenWrap','FXTileModifier') for k in (md5(n),words(md5(n)))}
    result={name:[] for name in names.values()}
    for _ in range(r.u8()):
        key,n=r.take(16),r.u8()
        if not n:raise ValueError('Invalid object schema')
        fields=[(r.take(16),r.u8()) for _ in range(n-1)]
        for _ in range(r.u16()):
            slot,x,y=struct.unpack('<Hii',r.take(10))
            values={k:r.take(r.u16()*2 if t==8 else sizes[t]) for k,t in fields}
            if key in names:result[names[key]].append((slot,x,y,values))
    if r.pos!=len(r.data):raise ValueError('Invalid scene length')
    return result


def raw(values,name):
    key=md5(name)
    return values[key] if key in values else values[words(key)]


def integer(values,name,signed=False):return int.from_bytes(raw(values,name),'little',signed=signed)


def vector(values,name):
    x,y=struct.unpack('<ii',raw(values,name))
    if x%65536 or y%65536:raise ValueError('Noninteger seam coordinates')
    return x//65536,y//65536


def string(values,name):return raw(values,name).decode('utf-16le').rstrip('\0')


@dataclass(frozen=True)
class VerticalSeam:
    slot: int
    copy_slot: int
    width: int
    height: int
    buffer: int
    period: int
    pairs: tuple
    source: tuple
    target: tuple
    extent: tuple

    @classmethod
    def load(cls,pack,layers):
        rows=load_wrap_entities(pack)
        if len(rows['ScreenWrap'])!=1 or len(rows['FXTileModifier'])!=1:
            raise ValueError('Unexpected MGZ1 seam entities')
        slot,_,_,v=rows['ScreenWrap'][0]
        if integer(v,'filter')!=255 or integer(v,'type')!=0 or integer(v,'deactivated'):
            raise ValueError('Unsupported ScreenWrap')
        bx,by=vector(v,'buffer')
        w,h=layers['FG High'][:2];period=h*16-by
        if bx or by<=0 or by%32 or period<=by or period%16:
            raise ValueError('Invalid vertical seam buffer')
        copy_slot,x,y,v=rows['FXTileModifier'][0]
        if integer(v,'filter')!=255 or integer(v,'activated')!=1 or any(integer(v,k) for k in ('activationTime','activationCount','parameter')) or vector(v,'activationAddOffset')!=(0,0):
            raise ValueError('Unsupported initial tile modifier')
        if x%1048576 or y%1048576:raise ValueError('Unaligned seam destination')
        pairs=tuple((string(v,'src'+str(i)),string(v,'dst'+str(i))) for i in (1,2))
        origin=vector(v,'copyOrigin');extent=vector(v,'copyRange');target=(x//1048576,y//1048576)
        if pairs!=(('FG Low','FG Low'),('FG High','FG High')) or origin!=(0,0) or extent!=(w,by//16) or target!=(0,period//16):
            raise ValueError('Unexpected seam copy geometry')
        return cls(slot,copy_slot,w,h,by,period,pairs,origin,target,extent)

    def apply(self,layers):
        """Copy source rows into the overlap, leaving input bytes unchanged."""
        result=dict(layers)
        for src,dst in self.pairs:
            w,h,factor,data=layers[src]
            dw,dh,df,old=layers[dst]
            if (w,h)!=(self.width,self.height) or (dw,dh)!=(w,h) or len(data)!=w*h*2 or len(old)!=dw*dh*2:
                raise ValueError('Invalid seam layer size')
            sx,sy=self.source;dx,dy=self.target;cw,ch=self.extent
            if min(sx,sy,dx,dy)<0 or sx+cw>w or sy+ch>h or dx+cw>dw or dy+ch>dh:
                raise ValueError('Invalid seam copy bounds')
            out=bytearray(old)
            for i in range(ch):
                a=2*((sy+i)*w+sx);b=2*((dy+i)*dw+dx)
                out[b:b+cw*2]=data[a:a+cw*2]
            result[dst]=(dw,dh,df,bytes(out))
        return result
