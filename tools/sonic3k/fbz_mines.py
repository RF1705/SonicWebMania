"""Original Flying Battery mine placements and animation metadata."""
from dataclasses import dataclass
from lbz_original import field

@dataclass(frozen=True)
class Mine:
    slot: int
    x: int
    y: int

def placements(stage):
    rows=[Mine(slot,x,y) for slot,x,y,values in stage.entities.get('Mine',[])
          if field(values,'filter')==255]
    if len({r.slot for r in rows})!=len(rows):raise ValueError('Duplicate Mine slot')
    return rows

def load_sprite(pack):
    from sprite_animation import SpriteFile
    s=SpriteFile(pack,'3K_FBZ/Mine.bin')
    if list(s.animations)!=['Idle'] or s.hitbox_names!=() or s.frame_count!=2:
        raise ValueError('Unexpected Mine sprite schema')
    a=s.animations['Idle']
    if (len(a.frames),a.speed,a.loop,a.rotation)!=(2,0,0,0):
        raise ValueError('Unexpected Mine animation')
    return s
