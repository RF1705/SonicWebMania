"""Original HeyHo encounter placements and ordered sprite metadata."""
from dataclasses import dataclass
from lbz_original import field

@dataclass(frozen=True)
class HeyHo:
    slot: int
    x: int
    y: int
    kind: int
    test_mode: bool

def placements(stage):
    rows=[]
    for slot,x,y,values in stage.entities.get('HeyHo',[]):
        if field(values,'filter')!=255:continue
        kind,test=field(values,'type'),field(values,'testMode')
        if kind not in (0,1,2,3) or test not in (0,1):
            raise ValueError(f'Unsupported HeyHo fields: {slot}')
        rows.append(HeyHo(slot,x,y,kind,bool(test)))
    if len({r.slot for r in rows})!=len(rows):raise ValueError('Duplicate HeyHo slot')
    return rows

def load_sprite(pack):
    from sprite_animation import SpriteFile
    s=SpriteFile(pack,'3K_MHZ/HeyHo.bin')
    groups=['Idle','Idle Headless','Turnaround','Turnaround Headless','Chop Prep','Chop Move',
            'Chop Wait','Chop In','Chop Out','Chop Stuck','Chop Head']
    names=[name for i,body in enumerate(groups) for name in (body,f'Flame Back {i}',f'Flame Front {i}')]
    names+=['Head','Head Flame','Log','Tree','Debris']
    if list(s.animations)!=names or s.hitbox_names!=('Hitbox',) or s.frame_count!=351:
        raise ValueError('Unexpected HeyHo sprite schema')
    if [len(s.animations[n].frames) for n in groups]!=[8,8,6,6,10,2,1,11,7,32,11]:
        raise ValueError('Unexpected HeyHo body animation lengths')
    for n,box in [('Idle',(-18,-20,18,20)),('Head',(-7,-12,7,8)),('Log',(-11,-11,11,11))]:
        if s.animations[n].frames[0].hitboxes!=(box,):raise ValueError(f'Unexpected HeyHo {n} hitbox')
    return s
