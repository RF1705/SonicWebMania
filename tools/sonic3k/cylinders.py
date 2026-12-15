"""Read the AIZ1 type-8 Cylinder spiral geometry from the local pack."""
import struct
from export_aiz import Reader, md5, words


def load_cylinders(pack):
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
            if key not in (md5('Cylinder'),words(md5('Cylinder'))): continue
            def field(name):
                k=md5(name)
                return int.from_bytes(values[k] if k in values else values[words(k)],'little')
            if field('filter')!=255: continue
            kind,length,radius=field('type'),field('length'),field('radius')
            if kind!=8 or not 64<=length<=1024 or not 32<=radius<=512:
                raise ValueError('Unsupported cylinder configuration')
            result.append((slot,x/65536,y/65536,kind,length,radius))
    if r.pos!=len(r.data) or len({v[0] for v in result})!=len(result): raise ValueError('Invalid scene data')
    return result


def write_cylinders(pack,path):
    path.write_text(''.join(' '.join(map(str,row))+'\n' for row in load_cylinders(pack)))
