#!/usr/bin/env python3
"""Read-only local MGZ scene inventory for reconstructing original events."""
import argparse
import json
import struct
from pathlib import Path
from export_aiz import Pack, Reader, md5, words


def inventory(pack,act,names):
    r=Reader(pack.read('Data/Stages/3K_MGZ/Scene'+act+'.bin'),b'SCN\0')
    r.take(16);r.take(r.u8()+1)
    layers=[]
    for _ in range(r.u8()):
        r.u8();name=r.string();r.take(2)
        w,h=r.u16(),r.u16();r.take(4)
        r.take(r.u16()*6);r.compressed();raw=r.compressed()
        if not w or not h or len(raw)!=2*w*h:
            raise ValueError('Invalid tile layer')
        points=[(i%w,i//w) for i,(v,) in enumerate(struct.iter_unpack('<H',raw)) if v!=65535]
        bounds=[min(p[0] for p in points),min(p[1] for p in points),
                max(p[0] for p in points)+1,max(p[1] for p in points)+1] if points else None
        layers.append(dict(name=name,width=w,height=h,occupied=len(points),tile_bounds=bounds))
    lookup={k:n for n in names for k in (md5(n),words(md5(n)))}
    sizes={0:1,1:2,2:4,3:1,4:2,5:4,6:4,7:4,9:8,10:4,11:4}
    objects=[]
    for _ in range(r.u8()):
        key,n=r.take(16),r.u8()
        if not n:raise ValueError('Invalid object schema')
        fields=[(r.take(16),r.u8()) for _ in range(n-1)]
        rows=[]
        for _ in range(r.u16()):
            slot,x,y=struct.unpack('<Hii',r.take(10))
            values=[r.take(r.u16()*2 if t==8 else sizes[t]).hex() for _,t in fields]
            rows.append(dict(slot=slot,x=x/65536,y=y/65536,values=values))
        objects.append(dict(name=lookup.get(key),hash=key.hex(),
                            fields=[dict(hash=k.hex(),type=t) for k,t in fields],rows=rows))
    if r.pos!=len(r.data):raise ValueError('Invalid scene length')
    return dict(act=act,layers=layers,objects=objects)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('pack',type=Path)
    p.add_argument('--registry',type=Path,help='Local JSON from inspect_callbacks.py')
    a=p.parse_args()
    names=['Player','GenericTrigger','Koma','DashWheel','Platform','PlatformControl','PlatformNode']
    if a.registry:
        names.extend(r['name'] for r in json.loads(a.registry.read_text())['records'])
    pack=Pack(a.pack)
    print(json.dumps([inventory(pack,act,names) for act in ('1','2')],indent=2))
