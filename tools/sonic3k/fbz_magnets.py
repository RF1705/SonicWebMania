"""Original ElectroMagnet settings and sprite metadata."""
from dataclasses import dataclass
import struct
from export_aiz import md5,words
from lbz_original import field

@dataclass(frozen=True)
class Magnet:
    slot: int
    x: int
    y: int
    interval: int
    interval_offset: int
    duration: int
    height: int
    shield_range: int
    invisible: bool

def raw(values,name):
    key=md5(name)
    return values[key] if key in values else values[words(key)]

def placements(stage):
    rows=[]
    for slot,x,y,values in stage.entities.get('ElectroMagnet',[]):
        if field(values,'filter')!=255:continue
        timing=[struct.unpack('<H',raw(values,n))[0] for n in ('interval','intervalOffset','duration')]
        sizes=[struct.unpack('<i',raw(values,n))[0] for n in ('height','shieldRange')]
        rows.append(Magnet(slot,x,y,*timing,*sizes,bool(struct.unpack('<I',raw(values,'invisible'))[0])))
    if len({r.slot for r in rows})!=len(rows):raise ValueError('Duplicate ElectroMagnet slot')
    return rows

def load_sprite(pack):
    from sprite_animation import SpriteFile
    s=SpriteFile(pack,'3K_FBZ/ElectroMagnet.bin')
    if list(s.animations)!=['Main'] or s.hitbox_names!=() or s.frame_count!=6:
        raise ValueError('Unexpected ElectroMagnet sprite schema')
    a=s.animations['Main']
    if (len(a.frames),a.speed,a.loop,a.rotation)!=(6,0,0,0):
        raise ValueError('Unexpected ElectroMagnet animation')
    return s
