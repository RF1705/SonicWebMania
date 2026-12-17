"""Deterministic IceCap visual effects; no original weather data is inferred."""
from dataclasses import dataclass
import json
import math
import random


@dataclass(frozen=True)
class SnowRegion:
    left: float
    top: float
    right: float
    bottom: float
    intensity: float=1.0

    def __post_init__(self):
        if not all(math.isfinite(v) for v in (self.left,self.top,self.right,self.bottom,self.intensity)) or not 0<=self.left<self.right or not 0<=self.top<self.bottom or not 0<=self.intensity<=1:
            raise ValueError('Invalid snow region')

    def contains(self,x,y):
        return self.left<=x<self.right and self.top<=y<self.bottom


class Weather:
    # Screen-space particles with different world-camera parallax factors.
    LAYERS=((48,.20,.55,1),(32,.55,.95,1),(24,1.0,1.5,2))
    MAX_TRAIL=120

    def __init__(self,regions=(),wind=0.8,seed=3,drift=None,tiles_sprite=None):
        self.regions=tuple(regions)
        if len(self.regions)>128 or not math.isfinite(wind) or abs(wind)>4 or type(seed) is not int:
            raise ValueError('Invalid weather configuration')
        self.wind=wind;self.seed=seed;self.drift=drift or {};self.tiles_sprite=tiles_sprite
        for name,value in self.drift.items():
            if not isinstance(name,str) or not math.isfinite(value) or abs(value)>2:
                raise ValueError('Invalid background drift')
        rng=random.Random(seed)
        self.flakes=tuple(tuple((rng.random(),rng.random(),rng.uniform(.8,1.2),rng.random()*math.tau)
                                for _ in range(count)) for count,_,_,_ in self.LAYERS)
        self.reset()

    @classmethod
    def load(cls,stage,path):
        spec=json.loads(path.read_text(encoding='utf-8')).get(stage.FOLDER+'/'+stage.scene_id,{})
        regions=[SnowRegion(**r) for r in spec.get('regions',[])]
        if any(r.right>stage.width or r.bottom>stage.height for r in regions):raise ValueError('Snow region outside stage')
        drift=spec.get('drift',{})
        if any(name not in stage.backgrounds for name in drift):raise ValueError('Drift requires existing background layer')
        return cls(regions,spec.get('wind',.8),spec.get('seed',3),drift,spec.get('tiles_sprite'))

    def reset(self):
        self.age=0;self.intensity=0.0;self.trail=[]
        self.rng=random.Random(self.seed+1)

    def target(self,x,y):
        return max((r.intensity for r in self.regions if r.contains(x,y)),default=0)

    def tick(self,x,y,vx,grounded,boarding=False):
        self.age+=1
        target=self.target(x,y)
        self.intensity+=max(-1/30,min(1/30,target-self.intensity))
        self.trail=[(px+dx,py+dy,dx*.97,dy+.12,age+1,life) for px,py,dx,dy,age,life in self.trail if age+1<life]
        if boarding and grounded and abs(vx)>2 and self.intensity>0:
            n=min(4,int(abs(vx)/3)+1)
            direction=1 if vx>0 else -1
            for _ in range(n):
                self.trail.append((x-direction*8,y-2,-direction*self.rng.uniform(.6,2.4)-vx*.25,
                                   -self.rng.uniform(.5,2.0),0,self.rng.randint(12,30)))
            self.trail=self.trail[-self.MAX_TRAIL:]

    def particles(self,layer,width,height,cx,cy):
        count,depth,fall,size=self.LAYERS[layer]
        for u,v,rate,phase in self.flakes[layer][:round(count*self.intensity)]:
            # Continuous world-camera offset; wind gust adds a smooth drift.
            t=self.age
            x=(u*(width+8)+self.wind*rate*t*depth+9*math.sin(t/45+phase)-cx*depth)%(width+8)-4
            y=(v*(height+8)+fall*rate*t-cy*depth)%(height+8)-4
            yield x,y,size

    def draw(self,image,cx,cy,layer):
        from PIL import Image,ImageDraw
        overlay=Image.new('RGBA',image.size);d=ImageDraw.Draw(overlay)
        for x,y,size in self.particles(layer,*image.size,cx,cy):
            d.rectangle((round(x),round(y),round(x)+size-1,round(y)+size-1),fill=(240,249,255,(110,160,220)[layer]))
        image.alpha_composite(overlay)

    def draw_trail(self,image,cx,cy):
        from PIL import Image,ImageDraw
        if not self.trail:return
        overlay=Image.new('RGBA',image.size);d=ImageDraw.Draw(overlay)
        for x,y,dx,dy,age,life in self.trail:
            x,y=round(x)-cx,round(y)-cy
            if -3<=x<image.width and -3<=y<image.height:
                d.rectangle((x,y,x+1,y+1),fill=(235,248,255,round(210*(1-age/life))))
        image.alpha_composite(overlay)
