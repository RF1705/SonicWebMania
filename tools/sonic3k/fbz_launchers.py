"""Original FBZ missile and flame spring metadata."""
from dataclasses import dataclass
import struct
from export_aiz import md5,words
from lbz_original import field

@dataclass(frozen=True)
class Placement:
    slot: int
    x: int
    y: int
    settings: tuple

def placements(stage,name):
    schema={'FBZMissile':(('type','i'),('interval','B'),('intervalOffset','B'),('direction','B'),('missileCount','B'),('missileDelay','B')),
            'FlameSpring':(('type','i'),('force','i'),('playerAni','B'),('offset','B'))}[name]
    rows=[]
    for slot,x,y,values in stage.entities.get(name,[]):
        if field(values,'filter')!=255:continue
        fields=[]
        for n,t in schema:
            k=md5(n)
            fields.append(struct.unpack('<'+t,values[k] if k in values else values[words(k)])[0])
        rows.append(Placement(slot,x,y,tuple(fields)))
    if len({r.slot for r in rows})!=len(rows):raise ValueError('Duplicate launcher slot')
    return rows

def load_sprites(pack):
    from sprite_animation import SpriteFile
    for name,expected in [('Missile',[('Launcher',7),('Horizonal',2),('Vertical',6),('Hull',1)]),
                          ('FlameSpring',[('Main',3),('Nozzle',2),('Flame',17)])]:
        s=SpriteFile(pack,'3K_FBZ/'+name+'.bin')
        if [(n,len(a.frames)) for n,a in s.animations.items()]!=expected or s.hitbox_names!=():
            raise ValueError('Unexpected '+name+' animation schema')
