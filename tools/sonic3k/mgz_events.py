"""Local preview event regions; no inferred Origins trigger coordinates."""
from dataclasses import dataclass
import json
import math


@dataclass(frozen=True)
class Region:
    name: str
    left: float
    top: float
    right: float
    bottom: float
    duration: int = 60
    amplitude: int = 4
    descend_to: int = 0
    flight: bool = False

    def __post_init__(self):
        if not self.name or not all(math.isfinite(v) for v in (self.left,self.top,self.right,self.bottom)):
            raise ValueError('Invalid event region')
        if self.left >= self.right or self.top >= self.bottom:
            raise ValueError('Empty event region')
        if type(self.duration) is not int or type(self.amplitude) is not int or not 1 <= self.duration <= 600 or not 1 <= self.amplitude <= 16:
            raise ValueError('Invalid quake parameters')
        if type(self.descend_to) is not int or not 0 <= self.descend_to <= 1536:
            raise ValueError('Invalid terrain descent target')
        if type(self.flight) is not bool:raise ValueError('Invalid flight event flag')

    def contains(self,x,y):
        return self.left <= x < self.right and self.top <= y < self.bottom


class Events:
    def __init__(self, regions=()):
        self.regions=tuple(regions)
        if len({r.name for r in self.regions}) != len(self.regions):
            raise ValueError('Duplicate event name')
        self.reset()

    @classmethod
    def load(cls,path,act):
        data=json.loads(path.read_text(encoding='utf-8'))
        return cls(Region(**r) for r in data.get(act,[]))

    def reset(self):
        self.fired=set()

    def tick(self,x,y,clock,quake):
        # Ordered regions, at most one new event per tick; avoid interrupting
        # an active quake. These are explicit local research fixtures.
        if quake.active(clock):
            return None
        for r in self.regions:
            if r.name not in self.fired and r.contains(x,y):
                quake.trigger(clock,r.duration,r.amplitude)
                self.fired.add(r.name)
                return r.name
        return None
