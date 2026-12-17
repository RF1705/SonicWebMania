"""Original ParaShroom placements and sprite metadata."""
from dataclasses import dataclass
from lbz_original import field

@dataclass(frozen=True)
class ParaShroom:
    slot: int
    x: int
    y: int
    start_dir: int

def placements(stage):
    rows=[]
    for slot,x,y,values in stage.entities.get('ParaShroom',[]):
        if field(values,'filter')!=255:continue
        direction=field(values,'startDir')
        if direction not in (0,1):raise ValueError(f'Unsupported ParaShroom direction: {slot}')
        rows.append(ParaShroom(slot,x,y,direction))
    if len({r.slot for r in rows})!=len(rows):raise ValueError('Duplicate ParaShroom slot')
    return rows

def load_sprite(pack):
    from sprite_animation import SpriteFile
    s=SpriteFile(pack,'3K_MHZ/ParaShroom.bin')
    if list(s.animations)!=['Idle'] or s.hitbox_names!=('Solid','Handle'):
        raise ValueError('Unexpected ParaShroom animations')
    frames=s.animations['Idle'].frames
    if len(frames)!=1 or frames[0].hitboxes!=((-32,-24,32,0),(-8,19,8,27)):
        raise ValueError('Unexpected ParaShroom hitbox layout')
    return s
