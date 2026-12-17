"""Original TefuTefu scene vectors and sprite metadata."""
from dataclasses import dataclass
import struct
from export_aiz import md5,words
from lbz_original import field

@dataclass(frozen=True)
class TefuTefu:
    slot: int
    x: int
    y: int
    accel: tuple
    speed_cap: tuple

def vector(values,name):
    key=md5(name)
    return struct.unpack('<ii',values[key] if key in values else values[words(key)])

def placements(stage):
    rows=[]
    for slot,x,y,values in stage.entities.get('TefuTefu',[]):
        if field(values,'filter')!=255:continue
        rows.append(TefuTefu(slot,x,y,vector(values,'accel'),vector(values,'speedCap')))
    if len({r.slot for r in rows})!=len(rows):raise ValueError('Duplicate TefuTefu slot')
    return rows

def load_sprite(pack):
    from sprite_animation import SpriteFile
    s=SpriteFile(pack,'3K_MHZ/TefuTefu.bin')
    if list(s.animations)!=['Flying'] or s.hitbox_names!=('Hitbox',):
        raise ValueError('Unexpected TefuTefu sprite schema')
    a=s.animations['Flying']
    if (len(a.frames),a.speed,a.loop,a.rotation)!=(8,1,0,0):
        raise ValueError('Unexpected TefuTefu animation')
    if a.frames[0].hitboxes!=((-8,-6,8,12),):
        raise ValueError('Unexpected TefuTefu static body hitbox')
    return s
