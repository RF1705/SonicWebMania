"""Original FoldingPlatform and TwistingDoor serialized attributes."""
from dataclasses import dataclass
import struct
from export_aiz import md5,words
from lbz_original import field

SCHEMAS={
    'FoldingPlatform':(('childCount','i'),('interval','H'),('intervalOffset','H'),('direction','B'),('duration','H')),
    'TwistingDoor':(('type','i'),('buttonTag','i'),('autoOpen','B'),('direction','B'),('close','I'),('mirror','I')),
}

@dataclass(frozen=True)
class Placement:
    slot: int
    x: int
    y: int
    settings: tuple

def placements(stage,name):
    rows=[]
    for slot,x,y,values in stage.entities.get(name,[]):
        if field(values,'filter')!=255:continue
        fields=[]
        for n,t in SCHEMAS[name]:
            k=md5(n)
            fields.append(struct.unpack('<'+t,values[k] if k in values else values[words(k)])[0])
        rows.append(Placement(slot,x,y,tuple(fields)))
    if len({r.slot for r in rows})!=len(rows):raise ValueError('Duplicate folding/door slot')
    return rows

def load_sprites(pack):
    from sprite_animation import SpriteFile
    p=SpriteFile(pack,'3K_FBZ/Platform.bin')
    if p.hitbox_names!=('Platform','Solid') or len(p.animations['Folding'].frames)!=5:
        raise ValueError('Unexpected folding platform resource')
    if p.animations['Folding'].frames[4].hitboxes!=((-16,-16,16,-8),(-16,-16,16,16)):
        raise ValueError('Unexpected folding platform hitboxes')
    d=SpriteFile(pack,'3K_FBZ/TwistingDoor.bin')
    if d.hitbox_names!=('Platform','Solid') or [(n,len(a.frames)) for n,a in d.animations.items()]!=[
        ('Vertical',4),('Horizonal',4),('Horizonal Long',4),('Vertical Long',0)]:
        raise ValueError('Unexpected twisting door resource')
    return p,d
