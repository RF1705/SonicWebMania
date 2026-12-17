"""Local Carnival Night lighting preview. No original trigger coordinates inferred."""
from dataclasses import dataclass
import json
import math


@dataclass(frozen=True)
class LightRegion:
    name: str
    left: float
    top: float
    right: float
    bottom: float
    brightness: float
    duration: int = 24

    def __post_init__(self):
        if not self.name or not all(math.isfinite(v) for v in (self.left,self.top,self.right,self.bottom,self.brightness)):
            raise ValueError('Invalid light region')
        if self.left>=self.right or self.top>=self.bottom or not 0<=self.brightness<=1:
            raise ValueError('Invalid light bounds or brightness')
        if type(self.duration) is not int or not 0<=self.duration<=600:
            raise ValueError('Invalid light transition duration')

    def contains(self,x,y):
        return self.left<=x<self.right and self.top<=y<self.bottom


class Lighting:
    def __init__(self,regions=(),initial=1.0):
        self.regions=tuple(regions)
        if len({r.name for r in self.regions})!=len(self.regions) or not math.isfinite(initial) or not 0<=initial<=1:
            raise ValueError('Invalid lighting configuration')
        self.initial=initial
        self.reset()

    @classmethod
    def load(cls,path,folder,act):
        data=json.loads(path.read_text(encoding='utf-8')).get(folder+'/'+act,{})
        return cls([LightRegion(**r) for r in data.get('regions',[])],data.get('initial',1.0))

    def reset(self):
        self.fired=set();self.source=self.target=self.initial
        self.start=0;self.duration=0;self.clock=0

    def value(self,clock=None):
        clock=self.clock if clock is None else clock
        if not self.duration:return self.target
        t=max(0,min(1,(clock-self.start)/self.duration))
        return self.source+(self.target-self.source)*t

    def tick(self,x,y,clock):
        self.clock=clock
        for r in self.regions:
            if r.name in self.fired or not r.contains(x,y):continue
            self.source=self.value(clock);self.target=r.brightness
            self.start=clock;self.duration=r.duration
            self.fired.add(r.name)
            return r.name
        return None

    def apply(self,image):
        # A temporary screen-space approximation, not the original palette effect.
        from PIL import ImageEnhance
        brightness=self.value()
        if brightness==1:return image
        return ImageEnhance.Brightness(image).enhance(brightness)
