"""Original MHZ2 outro scene parameters."""
from dataclasses import dataclass
import struct
from export_aiz import md5,words
from lbz_original import field

@dataclass(frozen=True)
class Outro:
    slot: int
    x: int
    y: int
    layer: int
    front_size: int
    prop_count: int
    prop_spacing: int
    player_target: tuple

def raw(values,name):
    key=md5(name)
    return values[key] if key in values else values[words(key)]

def placements(stage):
    rows=[]
    for slot,x,y,values in stage.entities.get('S3K_MHZ2Outro',[]):
        if field(values,'filter')!=255:continue
        fields=[struct.unpack('<H',raw(values,n))[0] for n in ('targetLayer.id','frontSize','propCount','propSpacing')]
        rows.append(Outro(slot,x,y,*fields,struct.unpack('<ii',raw(values,'playerTarget'))))
    if len({r.slot for r in rows})!=len(rows):raise ValueError('Duplicate MHZ2 outro slot')
    return rows
