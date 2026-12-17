"""Original VineTrap placement and resource reader."""
from dataclasses import dataclass
from lbz_original import field

@dataclass(frozen=True)
class VineTrap:
    slot: int
    x: int
    y: int
    count: int

def placements(stage):
    rows=[]
    for slot,x,y,values in stage.entities.get('VineTrap',[]):
        if field(values,'filter')!=255:continue
        count=field(values,'count')
        if not 4<=count<=255:raise ValueError(f'Unsupported VineTrap count: {slot}')
        rows.append(VineTrap(slot,x,y,count))
    if len({r.slot for r in rows})!=len(rows):raise ValueError('Duplicate VineTrap slot')
    return rows

def load_sprite(pack):
    from sprite_animation import SpriteFile
    s=SpriteFile(pack,'3K_MHZ/VineTrap.bin',animation_encoding='latin-1')
    animations=list(s.animations.values())
    if len(animations)!=3 or any(len(a.frames)!=1 for a in animations):
        raise ValueError('Unexpected VineTrap animations')
    if s.hitbox_names!=('Hitbox',) or animations[0].frames[0].hitboxes!=((-8,-8,8,8),):
        raise ValueError('Unexpected VineTrap trigger')
    return s
