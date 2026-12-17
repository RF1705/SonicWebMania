"""Original PlatShroom placements and sprite metadata."""
from dataclasses import dataclass
from lbz_original import field

BOXES=((-15,-12,15,-4),(-18,-11,18,-3),(-21,-10,21,-2),(-23,-9,23,-1),
       (-24,-8,24,0),(-26,-7,26,1),(-27,-6,27,2),(-28,-5,28,3))

@dataclass(frozen=True)
class PlatShroom:
    slot: int
    x: int
    y: int
    animation: int
    direction: int
    falls: bool


def placements(stage):
    rows=[]
    for slot,x,y,values in stage.entities.get('PlatShroom',[]):
        if field(values,'filter')!=255:continue
        aid,direction,falls=(field(values,k) for k in ('aniID','dir','falls'))
        if aid!=0 or direction not in (0,1) or falls not in (0,1):
            raise ValueError(f'Unsupported PlatShroom placement {slot}')
        rows.append(PlatShroom(slot,x,y,aid,direction,bool(falls)))
    if len({r.slot for r in rows})!=len(rows):raise ValueError('Duplicate PlatShroom slot')
    return rows


def load_sprite(pack):
    from sprite_animation import SpriteFile
    s=SpriteFile(pack,'3K_MHZ/PlatShroom.bin')
    if list(s.animations)!=['Platform','Stem']:raise ValueError('Unexpected PlatShroom animations')
    cap,stem=s.animations.values()
    if len(cap.frames)!=1 or len(stem.frames)!=1 or cap.frames[0].hitboxes!=BOXES:
        raise ValueError('Unexpected PlatShroom hitbox layout')
    return s
