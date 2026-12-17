"""Explicit local IceCap ground regions; no inferred original ice boundaries."""
from dataclasses import dataclass
import json
import math


@dataclass(frozen=True)
class IceRegion:
    left: float
    top: float
    right: float
    bottom: float
    planes: int=3

    def __post_init__(self):
        if not all(math.isfinite(v) for v in (self.left,self.top,self.right,self.bottom)):
            raise ValueError('Nonfinite ice bounds')
        if not 0<=self.left<self.right or not 0<=self.top<self.bottom or type(self.planes) is not int or self.planes not in (1,2,3):
            raise ValueError('Invalid ice region')

    def native_row(self):
        return self.left,self.top,self.right,self.bottom,self.planes

    def contains(self,x,y,plane):
        return plane in (0,1) and bool(self.planes&(1<<plane)) and self.left<=x<self.right and self.top<=y<self.bottom


class IceTerrain:
    def __init__(self,regions=()):
        self.regions=tuple(regions)
        if len(self.regions)>256:raise ValueError('Too many ice regions')

    @classmethod
    def load(cls,stage,path):
        data=json.loads(path.read_text(encoding='utf-8')).get(stage.FOLDER+'/'+stage.scene_id,[])
        regions=[IceRegion(**r) for r in data]
        if any(r.right>stage.width or r.bottom>stage.height for r in regions):raise ValueError('Ice region outside stage')
        return cls(regions)

    def configure(self,native):
        if self.regions:native.configure_ice(r.native_row() for r in self.regions)
