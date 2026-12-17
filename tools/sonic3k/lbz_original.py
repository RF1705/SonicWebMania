"""Read verified Launch Base placements from a user-owned RSDK archive.

The object names match the original registration inventory. No executable
or extracted asset is required by this reader.
"""
import struct
from collections import defaultdict
from export_aiz import md5,words


def field(values,name):
    key=md5(name)
    return int.from_bytes(values[key] if key in values else values[words(key)],'little')


def sonic_spawn(rows):
    # The characterID field is a bit mask, not a single character ordinal.
    matches=[(x,y) for _,x,y,v in rows if field(v,'filter')==255 and field(v,'characterID')&1]
    if len(matches)!=1:raise ValueError('Expected one unfiltered Sonic spawn')
    return matches[0]


def cannon_layout(entities,slot=None):
    rows=[(s,x/65536,y/65536,v) for s,x,y,v in entities.get('BallShooter',[]) if field(v,'filter')==255]
    bases=[r for r in rows if field(r[3],'type')==0 and (slot is None or r[0]==slot)]
    if len(bases)!=1:raise ValueError('Expected one BallShooter base (type 0)')
    base=bases[0]
    backing=[r for r in rows if field(r[3],'type')==1]
    eggman=[r for r in rows if field(r[3],'type')==2]
    if len(backing)!=1 or len(eggman)!=1:raise ValueError('Expected BallShooter backing and Eggman')
    groups=defaultdict(list)
    for s,x,y,v in entities.get('Platform',[]):
        if field(v,'filter')!=255 or field(v,'type')!=3:continue
        x,y=x/65536,y/65536
        if abs(x-base[1])>128 or abs(y-base[2])>128:continue
        k=md5('amplitude')
        ax,ay=struct.unpack('<ii',v[k] if k in v else v[words(k)])
        groups[x,y].append((s,ax/65536,ay/65536,field(v,'angle'),field(v,'frameID')))
    matches=[(point,sorted(group)) for point,group in groups.items()
             if len(group)==4 and sorted((r[1],r[2]) for r in group)==[(-48,-48),(-32,-32),(-16,-16),(0,0)]
             and all(r[3]==192 and r[4]==4 for r in group)]
    if len(matches)!=1:raise ValueError('Expected one four-segment BallShooter hatch')
    (hx,hy),segments=matches[0]
    return dict(base=base[:3],backing=backing[0][:3],eggman=eggman[0][:3],anchor=(hx,hy),segments=segments)
