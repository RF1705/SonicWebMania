"""Read AIZ1 PlaneSwitch entities into a local native-probe fixture."""
import struct
from export_aiz import Reader, md5, words


def load_switches(pack, folder='3K_AIZ1', scene_id='1'):
    r = Reader(pack.read('Data/Stages/'+folder+'/Scene'+scene_id+'.bin'), b'SCN\0')
    r.take(16); r.take(r.u8()+1)
    for _ in range(r.u8()):
        r.u8(); r.string(); r.take(10); r.take(r.u16()*6)
        r.compressed(); r.compressed()
    sizes = {0:1,1:2,2:4,3:1,4:2,5:4,6:4,7:4,9:8,10:4,11:4}
    result = []
    for _ in range(r.u8()):
        key,n = r.take(16),r.u8()
        if not n: raise ValueError('Invalid object schema')
        fields = [(r.take(16),r.u8()) for _ in range(n-1)]
        for _ in range(r.u16()):
            slot,x,y = struct.unpack('<Hii',r.take(10))
            values = {k:r.take(r.u16()*2 if t==8 else sizes[t]) for k,t in fields}
            if key not in (md5('PlaneSwitch'),words(md5('PlaneSwitch'))): continue
            def field(name):
                raw = values.get(md5(name),values.get(words(md5(name))))
                if raw is None: raise ValueError('Missing field: '+name)
                return int.from_bytes(raw,'little')
            flags,size,angle,on_path = (field(k) for k in ('flags','size','angle','onPath'))
            if field('filter')!=255 or flags>15 or not 1<=size<=255 or angle>255 or on_path>1:
                raise ValueError('Unsupported PlaneSwitch configuration')
            result.append((slot,x/65536,y/65536,flags,size,angle,on_path))
    if r.pos!=len(r.data) or len({row[0] for row in result})!=len(result):
        raise ValueError('Invalid scene object data')
    return result


def write_switches(pack,path,folder='3K_AIZ1',scene_id='1'):
    rows=load_switches(pack,folder,scene_id)
    path.write_text(''.join(' '.join(map(str,row))+'\n' for row in rows))
