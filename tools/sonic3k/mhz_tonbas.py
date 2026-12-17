"""Original Tonba placements and sprite metadata (user-owned archive)."""
from dataclasses import dataclass
from lbz_original import field

@dataclass(frozen=True)
class Tonba:
    slot: int
    x: int
    y: int
    direction: int
    distance: int
    speed: int

def placements(stage):
    rows=[]
    for slot,x,y,values in stage.entities.get('Tonba',[]):
        if field(values,'filter')!=255:continue
        direction,dist,speed=(field(values,n) for n in ('dir','dist','speed'))
        if direction not in (0,1) or not all(0<=v<=255 for v in (dist,speed)):
            raise ValueError(f'Unsupported Tonba fields: {slot}')
        rows.append(Tonba(slot,x,y,direction,dist,speed))
    if len({r.slot for r in rows})!=len(rows):raise ValueError('Duplicate Tonba slot')
    return rows

def load_sprite(pack):
    from sprite_animation import SpriteFile
    s=SpriteFile(pack,'3K_MHZ/Tonba.bin')
    if list(s.animations)!=['Down','Up','Wings','Tail'] or s.hitbox_names!=('Hitbox',):
        raise ValueError('Unexpected Tonba sprite schema')
    if [len(a.frames) for a in s.animations.values()]!=[5,5,4,2]:
        raise ValueError('Unexpected Tonba animation lengths')
    if s.animations['Down'].frames[0].hitboxes!=((-8,-8,8,8),):
        raise ValueError('Unexpected Tonba body hitbox')
    if s.animations['Tail'].frames[0].hitboxes!=((-4,-2,4,3),):
        raise ValueError('Unexpected Tonba tail hitbox')
    return s
