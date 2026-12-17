"""Original PathInverter placements and trigger resource."""
from dataclasses import dataclass
from lbz_original import field

@dataclass(frozen=True)
class PathInverter:
    slot: int
    x: int
    y: int
    animation: int
    direction: int

def placements(stage):
    rows=[]
    for slot,x,y,values in stage.entities.get('PathInverter',[]):
        if field(values,'filter')!=255:continue
        aid,direction=(field(values,k) for k in ('aniID','dir'))
        if aid!=0 or direction not in (0,1,2,3):
            raise ValueError(f'Unsupported PathInverter placement {slot}')
        rows.append(PathInverter(slot,x,y,aid,direction))
    if len({r.slot for r in rows})!=len(rows):raise ValueError('Duplicate PathInverter slot')
    return rows

def load_sprite(pack):
    from sprite_animation import SpriteFile
    s=SpriteFile(pack,'3K_MHZ/PathInverter.bin')
    if list(s.animations)!=['Horizontal'] or s.hitbox_names!=('Trigger',):
        raise ValueError('Unexpected PathInverter resource')
    frames=s.animations['Horizontal'].frames
    if len(frames)!=1 or frames[0].hitboxes!=((-56,-16,56,16),):
        raise ValueError('Unexpected PathInverter trigger')
    return s
