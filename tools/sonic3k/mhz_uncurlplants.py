"""Original UncurlPlant placements and sprite metadata."""
from dataclasses import dataclass
from lbz_original import field

@dataclass(frozen=True)
class UncurlPlant:
    slot: int
    x: int
    y: int
    direction: int

def placements(stage):
    result=[]
    for slot,x,y,values in stage.entities.get('UncurlPlant',[]):
        if field(values,'filter')!=255:continue
        direction=field(values,'dir')
        if direction not in (0,1):raise ValueError(f'Unsupported UncurlPlant direction: {slot}')
        result.append(UncurlPlant(slot,x,y,direction))
    if len({r.slot for r in result})!=len(result):raise ValueError('Duplicate UncurlPlant slot')
    return result

def load_sprite(pack):
    from sprite_animation import SpriteFile
    s=SpriteFile(pack,'3K_MHZ/UncurlPlant.bin')
    if list(s.animations)!=['Idle'] or s.hitbox_names:
        raise ValueError('Unexpected UncurlPlant animation')
    frames=s.animations['Idle'].frames
    if len(frames)!=2 or any(f.pivot!=(-8,-8) or f.frame_id!=32 or f.rect!=(60,28,76,44) for f in frames):
        raise ValueError('Unexpected UncurlPlant segment frame')
    return s
