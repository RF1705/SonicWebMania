"""Locally configured CNZ orbital platforms; no inferred Origins parameters."""
from dataclasses import dataclass
import math
import json


@dataclass(frozen=True)
class Orbit:
    slot: int
    x: float
    y: float
    rx: float
    ry: float
    rate: int
    phase: int
    box: tuple

    def __post_init__(self):
        if not all(math.isfinite(v) for v in (self.x,self.y,self.rx,self.ry)):
            raise ValueError('Nonfinite orbit')
        if not 0<self.rx<=128 or not 0<self.ry<=128 or type(self.rate) is not int or not 0<abs(self.rate)<=16 or type(self.phase) is not int or not 0<=self.phase<1024:
            raise ValueError('Invalid orbit dimensions or phase')
        if max(self.rx,self.ry)*abs(self.rate)*math.tau/1024>4 or len(self.box)!=4 or self.box[0]>=self.box[2] or self.box[1]>=self.box[3]:
            raise ValueError('Invalid orbit speed or hitbox')

    def position(self,clock,epoch=0):
        a=self.phase*math.tau/1024
        b=(self.phase+max(0,clock-epoch)%1024*self.rate)*math.tau/1024
        return self.x+self.rx*(math.cos(b)-math.cos(a)),self.y+self.ry*(math.sin(b)-math.sin(a))


class Orbits:
    def __init__(self,rows=(),sprites=None):
        self.rows=tuple(rows);self.sprites=sprites or {}
        if len({r.slot for r in self.rows})!=len(self.rows):raise ValueError('Duplicate orbit slot')
        self.reset()

    def reset(self,clock=0):
        self.epoch=self.clock=clock

    @classmethod
    def from_stage(cls,stage,config=None):
        if config is None:return cls()
        from mgz_wheels import field
        from sprite_animation import SpriteFile
        placements={slot:(x/65536,y/65536,v) for name in ('Platform','RotatingPlatform','CNZRotatingPlatform') for slot,x,y,v in stage.entities.get(name,[])}
        rows=[];sprites={};cache={}
        for spec in config:
            slot=spec['slot']
            if slot not in placements:raise ValueError(f'Unknown orbit placement {slot}')
            x,y,v=placements[slot]
            if field(v,'filter')!=255:raise ValueError(f'Filtered orbit placement {slot}')
            path=spec['sprite']
            if path not in cache:cache[path]=SpriteFile(stage.pack,path)
            sprite=cache[path];frame=sprite.animations[spec['animation']].frames[spec.get('frame',0)]
            if not frame.hitboxes or frame.rect[0]>=frame.rect[2] or frame.rect[1]>=frame.rect[3]:
                raise ValueError('Orbit sprite needs visible frame and hitbox')
            rows.append(Orbit(slot,x,y,spec['rx'],spec['ry'],spec['rate'],spec.get('phase',0),frame.hitboxes[0]))
            sprites[slot]=(sprite,frame)
        return cls(rows,sprites)

    @staticmethod
    def load(path,folder,act):
        return json.loads(path.read_text(encoding='utf-8')).get(folder+'/'+act,[])

    def append(self,path):
        with path.open('a') as f:
            for r in self.rows:
                f.write(f'{r.slot} {r.x} {r.y} 0 0 0 {r.box[0]} {r.box[1]} {r.box[2]}\n')

    def configure(self,native,first):
        self.reset(native.clock)
        for i,r in enumerate(self.rows):
            native.configure_orbit(first+i,r.rx,r.ry,r.rate,r.phase)

    def draw(self,image,cx,cy):
        for r in self.rows:
            if r.slot not in self.sprites:continue
            sprite,frame=self.sprites[r.slot]
            x,y=r.position(self.clock,self.epoch)
            if not (-96<=x-cx<=image.width+96 and -96<=y-cy<=image.height+96):continue
            im=sprite.image(frame,1)
            image.alpha_composite(im,(round(x)-cx+frame.pivot[0],round(y)-cy+frame.pivot[1]))
