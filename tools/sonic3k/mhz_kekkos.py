"""Original Kekko scene parameters and sprite metadata."""
from dataclasses import dataclass
from lbz_original import field

@dataclass(frozen=True)
class Kekko:
    slot: int
    x: int
    y: int
    direction: int
    parameter: int

def placements(stage):
    rows=[]
    for slot,x,y,values in stage.entities.get('Kekko',[]):
        if field(values,'filter')!=255:continue
        direction,parameter=field(values,'dir'),field(values,'parameter')
        if direction not in (0,1) or parameter not in range(4):
            raise ValueError(f'Unsupported Kekko fields: {slot}')
        rows.append(Kekko(slot,x,y,direction,parameter))
    if len({r.slot for r in rows})!=len(rows):raise ValueError('Duplicate Kekko slot')
    return rows

def load_sprite(pack):
    from sprite_animation import SpriteFile
    s=SpriteFile(pack,'3K_MHZ/Kekko.bin')
    if list(s.animations)!=['Idle','Inhale','Exhale','Vane'] or s.hitbox_names!=('Hitbox',):
        raise ValueError('Unexpected Kekko sprite schema')
    if [len(a.frames) for a in s.animations.values()]!=[1,5,11,1]:
        raise ValueError('Unexpected Kekko animation lengths')
    if s.animations['Idle'].frames[0].hitboxes!=((-8,-10,8,10),):
        raise ValueError('Unexpected Kekko idle hitbox')
    return s
