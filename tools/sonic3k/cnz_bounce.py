"""Preview Carnival Night balloons and bumpers; original parameters unverified."""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class BounceObject:
    slot: int
    kind: str
    x: float
    y: float
    radius: float = 14

    def __post_init__(self):
        if self.kind not in ('balloon','bumper') or not all(math.isfinite(v) for v in (self.x,self.y,self.radius)) or not 1<=self.radius<=64:
            raise ValueError('Invalid bounce object')


def contact(row,before,after):
    """Sweep the approximate body center through the object's contact circle."""
    x,y=before[0],before[1]-12
    dx,dy=after[0]-x,after[1]-12-y
    denom=dx*dx+dy*dy
    t=max(0,min(1,((row.x-x)*dx+(row.y-y)*dy)/denom)) if denom else 0
    return math.hypot(x+t*dx-row.x,y+t*dy-row.y)<row.radius+8


def impulse(row,position,previous):
    dx=position[0]-row.x;dy=position[1]-12-row.y
    if row.kind=='balloon':
        return max(-4,min(4,dx*.15)),-9
    # If a fast player crosses the center, reflect at the entry side,
    # rather than incorrectly launching onward from the far side.
    ox=previous[0]-row.x;oy=previous[1]-12-row.y
    mx=dx-ox;my=dy-oy;length=mx*mx+my*my
    radius=row.radius+8
    if length and ox*ox+oy*oy>=radius*radius:
        dot=ox*mx+oy*my
        disc=dot*dot-length*(ox*ox+oy*oy-radius*radius)
        if disc>=0:
            t=max(0,min(1,(-dot-math.sqrt(disc))/length))
            dx,dy=ox+t*mx,oy+t*my
    d=math.hypot(dx,dy)
    if d<.01:
        dx=previous[0]-row.x;dy=previous[1]-12-row.y
        d=math.hypot(dx,dy)
    return (8*dx/d,8*dy/d) if d>=.01 else (0,-8)


class BounceObjects:
    def __init__(self,rows,sprites=None):
        self.rows=tuple(rows);self.sprites=sprites or {}
        self.reset()

    def reset(self):
        self.popped=set();self.latched=set();self.flash={}

    @classmethod
    def from_stage(cls,stage):
        from mgz_wheels import field
        from sprite_animation import SpriteFile
        rows=[];sprites={}
        for kind,names in (('balloon',('Balloon','CNZBalloon')),('bumper',('Bumper','CNZBumper'))):
            placements=[(slot,x,y,v) for name in names for slot,x,y,v in stage.entities.get(name,[])]
            if not placements:continue
            for name in names:
                try:s=SpriteFile(stage.pack,'3K_CNZ/'+name+'.bin')
                except KeyError:continue
                a=next((a for a in s.animations.values() if a.frames and a.frames[0].rect[2]>a.frames[0].rect[0] and a.frames[0].rect[3]>a.frames[0].rect[1]),None)
                if a is None:continue
                sprites[kind]=(s,a)
                for slot,x,y,v in placements:
                    if field(v,'filter')==255:rows.append(BounceObject(slot,kind,x/65536,y/65536))
                break
        return cls(rows,sprites)

    def tick(self,native,before):
        self.flash={s:t-1 for s,t in self.flash.items() if t>1}
        after=native.state[:2]
        current={r.slot for r in self.rows if contact(r,after,after)}
        for row in self.rows:
            if row.slot in self.popped or row.slot in self.latched or not contact(row,before,after):continue
            native.launch(*impulse(row,after,before))
            if row.kind=='balloon':self.popped.add(row.slot)
            else:self.flash[row.slot]=8
            current.add(row.slot)
            break
        self.latched=current

    def draw(self,image,cx,cy):
        for row in self.rows:
            if row.slot in self.popped or row.kind not in self.sprites:continue
            s,a=self.sprites[row.kind]
            if not (-64<=row.x-cx<=image.width+64 and -64<=row.y-cy<=image.height+64):continue
            index=min(1,len(a.frames)-1) if row.slot in self.flash else 0
            f=a.frames[index];im=s.image(f,1)
            if not im.width or not im.height:continue
            image.alpha_composite(im,(round(row.x)-cx+f.pivot[0],round(row.y)-cy+f.pivot[1]))
