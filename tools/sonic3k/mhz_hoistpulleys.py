"""Original HoistPulley placements, including signed vector fields."""
from dataclasses import dataclass
import struct
from lbz_original import field
from export_aiz import md5,words

@dataclass(frozen=True)
class HoistPulley:
    slot: int
    x: int
    y: int
    limit: int
    pull: int
    move: int
    roots: tuple
    extents: tuple
    teeth: tuple

def vector(values,name):
    k=md5(name)
    return struct.unpack('<ii',values[k] if k in values else values[words(k)])

def placements(stage):
    rows=[]
    for slot,x,y,values in stage.entities.get('HoistPulley',[]):
        if field(values,'filter')!=255:continue
        limit,pull,move=(field(values,k) for k in ('limit','speedPull','speedMove'))
        roots=tuple(vector(values,f'root[{i}]') for i in range(3))
        extents=tuple(vector(values,f'extent[{i}]') for i in range(3))
        teeth=tuple(field(values,f'teeth[{i}]') for i in range(3))
        if not (1<=limit<=32767 and 1<=pull<=255 and 1<=move<=255) or any(y<0 for x,y in extents) or any(not 1<=t<=255 for t in teeth):
            raise ValueError(f'Unsupported HoistPulley configuration: {slot}')
        rows.append(HoistPulley(slot,x,y,limit,pull,move,roots,extents,teeth))
    if len({r.slot for r in rows})!=len(rows):raise ValueError('Duplicate HoistPulley slot')
    return rows

def load_sprite(pack):
    from sprite_animation import SpriteFile
    s=SpriteFile(pack,'3K_MHZ/HoistPulley.bin')
    if list(s.animations)!=['Body','Handle','Clamp','Rope'] or [len(a.frames) for a in s.animations.values()]!=[1,2,3,3]:
        raise ValueError('Unexpected HoistPulley sprite')
    if any(f.hitboxes!=((-8,34,8,42),) for f in s.animations['Handle'].frames):
        raise ValueError('Unexpected HoistPulley handle geometry')
    return s
