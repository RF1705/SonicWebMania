"""Original Fungipult manager placements and sprite metadata."""
from dataclasses import dataclass
from lbz_original import field
from mhz_platshrooms import BOXES

@dataclass(frozen=True)
class Fungipult:
    slot: int
    x: int
    y: int
    direction: int
    extent: int
    speed: int
    has_weight: bool

def placements(stage):
    rows=[]
    for slot,x,y,values in stage.entities.get('Fungipult',[]):
        if field(values,'filter')!=255:continue
        direction,extent,speed,weight=(field(values,k) for k in ('dir','extent','speed','hasWeight'))
        if direction not in (0,1) or weight not in (0,1) or not 1<=speed<=extent<=32767:
            raise ValueError(f'Unsupported Fungipult placement {slot}')
        rows.append(Fungipult(slot,x,y,direction,extent,speed,bool(weight)))
    if len({r.slot for r in rows})!=len(rows):raise ValueError('Duplicate Fungipult slot')
    return rows

def load_sprite(pack):
    from sprite_animation import SpriteFile
    s=SpriteFile(pack,'3K_MHZ/Fungipult.bin')
    if list(s.animations)!=['Platform','Weight']:
        raise ValueError('Unexpected Fungipult animations')
    cap,weight=s.animations.values()
    if len(cap.frames)!=2 or len(weight.frames)!=1 or any(f.hitboxes!=BOXES for f in cap.frames):
        raise ValueError('Unexpected Fungipult cap geometry')
    if weight.frames[0].hitboxes[0]!=(-10,-6,10,8):
        raise ValueError('Unexpected Fungipult weight geometry')
    return s
