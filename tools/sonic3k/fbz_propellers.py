"""Original Flying Battery Propeller and PropellerShaft metadata."""
from dataclasses import dataclass
import struct
from export_aiz import md5,words
from lbz_original import field

@dataclass(frozen=True)
class Placement:
    slot: int
    x: int
    y: int
    value: int

def placements(stage,name):
    attr={'Propeller':'fanEnabled','PropellerShaft':'size'}[name]
    rows=[]
    for slot,x,y,values in stage.entities.get(name,[]):
        if field(values,'filter')!=255:continue
        k=md5(attr)
        rows.append(Placement(slot,x,y,struct.unpack('<i',values[k] if k in values else values[words(k)])[0]))
    if len({r.slot for r in rows})!=len(rows):raise ValueError('Duplicate propeller slot')
    return rows

def load_sprite(pack):
    from sprite_animation import SpriteFile
    s=SpriteFile(pack,'3K_FBZ/Propeller.bin')
    if list(s.animations)!=['Main','Shaft'] or s.frame_count!=5 or s.hitbox_names!=('Harmful',):
        raise ValueError('Unexpected Propeller sprite schema')
    if [len(a.frames) for a in s.animations.values()]!=[4,1]:
        raise ValueError('Unexpected Propeller animation counts')
    if s.animations['Main'].frames[0].hitboxes!=((-104,-8,104,0),):
        raise ValueError('Unexpected Propeller hitbox')
    return s
