"""Original Mushroom serialized fields and sprite definitions."""
from dataclasses import dataclass
from lbz_original import field


@dataclass(frozen=True)
class Mushroom:
    slot: int
    x: int
    y: int
    ani_id: int
    tile_link: int
    draw_group: int
    ignore: bool


def placements(stage):
    rows=[]
    for slot,x,y,values in stage.entities.get('Mushroom',[]):
        if field(values,'filter')!=255:continue
        aid,link,dg,ignore=(field(values,k) for k in ('aniID','aniTileCF','dg','ignore'))
        if aid not in (0,1) or ignore not in (0,1):
            raise ValueError(f'Unsupported Mushroom configuration: {slot}')
        rows.append(Mushroom(slot,x,y,aid,link,dg,bool(ignore)))
    if len({r.slot for r in rows})!=len(rows):raise ValueError('Duplicate Mushroom slot')
    return rows


def load_sprite(pack):
    from sprite_animation import SpriteFile
    s=SpriteFile(pack,'3K_MHZ/Mushroom.bin')
    for variant in (1,2):
        idle=s.animations[f'Idle{variant}']
        bounce=s.animations[f'Bounce{variant}']
        if (len(idle.frames),len(bounce.frames),bounce.loop)!=(1,20,19):
            raise ValueError('Unexpected Mushroom animation layout')
        if idle.frames[0].hitboxes[0]!=(-16,-8,16,2):
            raise ValueError('Unexpected Mushroom hitbox')
        if [f.frame_id for f in bounce.frames[:3]]!=[32,50,49]:
            raise ValueError('Unexpected Mushroom contact frame IDs')
    return s
