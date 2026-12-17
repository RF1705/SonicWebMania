"""Original MagPlatform lengths and MagSpikeBall placement metadata."""
from dataclasses import dataclass
import struct
from export_aiz import md5,words
from lbz_original import field

@dataclass(frozen=True)
class Placement:
    slot: int
    x: int
    y: int
    length: int|None

def placements(stage,name):
    if name not in ('MagPlatform','MagSpikeBall'):raise ValueError('Unknown magnetic object')
    rows=[]
    for slot,x,y,values in stage.entities.get(name,[]):
        if field(values,'filter')!=255:continue
        length=None
        if name=='MagPlatform':
            key=md5('length')
            length=struct.unpack('<i',values[key] if key in values else values[words(key)])[0]
        rows.append(Placement(slot,x,y,length))
    if len({r.slot for r in rows})!=len(rows):raise ValueError('Duplicate magnetic object slot')
    return rows

def load_ball_sprite(pack):
    from sprite_animation import SpriteFile
    s=SpriteFile(pack,'3K_FBZ/MagSpikeBall.bin')
    if list(s.animations)!=['SpikeBall'] or s.hitbox_names!=() or s.frame_count!=1:
        raise ValueError('Unexpected MagSpikeBall sprite schema')
    return s
