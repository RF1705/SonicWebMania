"""Original MoguMogu enemy/hole pairs and sprite metadata."""
from dataclasses import dataclass
from lbz_original import field

@dataclass(frozen=True)
class MoguMogu:
    slot: int
    x: int
    y: int
    kind: int

def placements(stage):
    rows=[]
    for slot,x,y,values in stage.entities.get('MoguMogu',[]):
        if field(values,'filter')!=255:continue
        kind=field(values,'type')
        if kind not in (0,1,2):raise ValueError(f'Unsupported MoguMogu type: {slot}')
        rows.append(MoguMogu(slot,x,y,kind))
    if len({r.slot for r in rows})!=len(rows):raise ValueError('Duplicate MoguMogu slot')
    return rows

def load_sprite(pack):
    from sprite_animation import SpriteFile
    s=SpriteFile(pack,'3K_MHZ/MoguMogu.bin')
    if list(s.animations)!=['Enemy','Hole','Shroom','ShroomOffset'] or s.hitbox_names!=('Hitbox',):
        raise ValueError('Unexpected MoguMogu sprite schema')
    if [len(a.frames) for a in s.animations.values()]!=[7,1,8,1]:
        raise ValueError('Unexpected MoguMogu animation lengths')
    for name,box in [('Enemy',(-8,-26,8,6)),('Hole',(-18,-4,18,4)),('Shroom',(-6,-6,6,6))]:
        if s.animations[name].frames[0].hitboxes!=(box,):
            raise ValueError(f'Unexpected MoguMogu {name} hitbox')
    return s
