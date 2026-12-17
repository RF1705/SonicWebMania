"""Original GymBar placements and sprite metadata."""
from dataclasses import dataclass
from lbz_original import field

@dataclass(frozen=True)
class GymBar:
    slot: int
    x: int
    y: int
    type: int
    size: int
    animation: int
    no_swing: bool

def placements(stage):
    rows=[]
    for slot,x,y,values in stage.entities.get('GymBar',[]):
        if field(values,'filter')!=255:continue
        t,n,a,no=(field(values,k) for k in ('type','size','aniID','noSwing'))
        if t not in (0,1) or not 3<=n<=255 or not 0<=a<=3 or no not in (0,1):
            raise ValueError(f'Unsupported GymBar placement: {slot}')
        rows.append(GymBar(slot,x,y,t,n,a,bool(no)))
    if len({r.slot for r in rows})!=len(rows):raise ValueError('Duplicate GymBar slot')
    return rows

def load_sprite(pack):
    from sprite_animation import SpriteFile
    s=SpriteFile(pack,'3K_MHZ/GymBar.bin')
    if list(s.animations)!=['Left','Right','Up','Down'] or s.hitbox_names:
        raise ValueError('Unexpected GymBar resource')
    for anim in s.animations.values():
        if len(anim.frames)!=3 or any(f.pivot!=(-4,-4) or (f.rect[2]-f.rect[0],f.rect[3]-f.rect[1])!=(8,8) for f in anim.frames):
            raise ValueError('Unexpected GymBar frame')
    return s
