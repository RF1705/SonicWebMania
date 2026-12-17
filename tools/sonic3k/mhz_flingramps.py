"""Original invisible FlingRamp trigger placements."""
from dataclasses import dataclass
from lbz_original import field

@dataclass(frozen=True)
class FlingRamp:
    slot: int
    x: int
    y: int
    direction: int

def placements(stage):
    rows=[]
    for slot,x,y,values in stage.entities.get('FlingRamp',[]):
        if field(values,'filter')!=255:continue
        direction=field(values,'direction')
        if direction not in (0,1,2):
            raise ValueError(f'Unsupported FlingRamp direction: {slot}')
        rows.append(FlingRamp(slot,x,y,direction))
    if len({r.slot for r in rows})!=len(rows):raise ValueError('Duplicate FlingRamp slot')
    return rows
