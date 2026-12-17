"""Original FlingSwing placements and ordered sprite animations."""
from dataclasses import dataclass
from lbz_original import field

@dataclass(frozen=True)
class FlingSwing:
    slot: int
    x: int
    y: int
    direction: int

def placements(stage):
    rows=[]
    for slot,x,y,values in stage.entities.get('FlingSwing',[]):
        if field(values,'filter')!=255:continue
        direction=field(values,'dir')
        if direction not in (0,1):raise ValueError(f'Unsupported FlingSwing direction: {slot}')
        rows.append(FlingSwing(slot,x,y,direction))
    if len({r.slot for r in rows})!=len(rows):raise ValueError('Duplicate FlingSwing slot')
    return rows

def load_sprite(pack):
    from sprite_animation import SpriteFile
    s=SpriteFile(pack,'3K_MHZ/FlingSwing.bin',animation_aliases={3:'RopeMirrored'})
    if tuple(s.animation_names)!=('Rope','Handle','Pivot','Rope') or list(s.animations)!=['Rope','Handle','Pivot','RopeMirrored']:
        raise ValueError('Unexpected FlingSwing animation names')
    if [len(a.frames) for a in s.animations.values()]!=[32,1,1,32] or s.hitbox_names!=('Hitbox',):
        raise ValueError('Unexpected FlingSwing sprite')
    if s.animations['Handle'].frames[0].hitboxes!=((-8,0,8,8),):
        raise ValueError('Unexpected FlingSwing handle')
    return s
