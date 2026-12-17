"""Read transport attributes from the original Flying Battery scenes."""
from dataclasses import dataclass
import struct
from export_aiz import md5,words
from lbz_original import field

SCHEMAS={
    'Launcher':(('direction','B'),),
    'Crane':(('direction','B'),('distance','H'),('startType','B'),('playerType','B')),
    'TetherBall':(('type','B'),('chainCount','B'),('angleStart','i'),('angleEnd','i')),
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
    if len({r.slot for r in rows})!=len(rows):raise ValueError('Duplicate transport slot')
    return rows
