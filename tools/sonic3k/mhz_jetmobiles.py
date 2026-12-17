"""Original JetMobile object schema and sprite metadata."""
from dataclasses import dataclass
import struct
from export_aiz import md5,words
from lbz_original import field

@dataclass(frozen=True)
class JetMobile:
    slot: int
    x: int
    y: int
    kind: int
    subtype: int
    zdepth: int
    offset: tuple

def raw(values,name):
    key=md5(name)
    return values[key] if key in values else values[words(key)]

def placements(stage):
    rows=[]
    for slot,x,y,values in stage.entities.get('JetMobile',[]):
        if field(values,'filter')!=255:continue
        kind,subtype=(struct.unpack('<b',raw(values,n))[0] for n in ('type','subtype'))
        if kind not in range(4):raise ValueError(f'Unsupported JetMobile type: {slot}')
        rows.append(JetMobile(slot,x,y,kind,subtype,struct.unpack('<i',raw(values,'zdepth'))[0],
                              struct.unpack('<ii',raw(values,'offset'))))
    if len({r.slot for r in rows})!=len(rows):raise ValueError('Duplicate JetMobile slot')
    return rows

def load_sprite(pack):
    from sprite_animation import SpriteFile
    s=SpriteFile(pack,'3K_MHZ/JetMobile.bin')
    if list(s.animations)!=['Body','Backing','Dish','Pulse','Coil','Beam','BG','Debris','Propellers'] or s.hitbox_names!=('Hitbox',):
        raise ValueError('Unexpected JetMobile sprite schema')
    if [len(a.frames) for a in s.animations.values()]!=[3,2,1,5,6,4,4,6,3]:
        raise ValueError('Unexpected JetMobile animation lengths')
    if s.animations['Body'].frames[0].hitboxes!=((12,-54,36,-28),):
        raise ValueError('Unexpected JetMobile first body hitbox')
    return s
