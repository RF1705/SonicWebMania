"""Opt-in IceCap snowboard route using the native movement controller."""
from dataclasses import dataclass
import json
import math


@dataclass(frozen=True)
class Route:
    start: float
    end: float
    top: float
    bottom: float

    def __post_init__(self):
        if not all(math.isfinite(v) for v in (self.start,self.end,self.top,self.bottom)) or not 0<=self.start<self.end or not 0<=self.top<self.bottom:
            raise ValueError('Invalid snowboard route')


class Snowboard:
    def __init__(self,route,sprite=None,ride=None,jump=None):
        self.route=route;self.sprite=sprite;self.ride=ride;self.jump=jump
        self.reset()

    @classmethod
    def load(cls,stage,path):
        spec=json.loads(path.read_text(encoding='utf-8')).get(stage.FOLDER+'/'+stage.scene_id)
        if spec is None:return None
        if (stage.FOLDER,stage.scene_id) not in (('3K_ICZ','1'),('3K_ICZ1','1')):
            raise ValueError('Snowboard route requires IceCap Act 1')
        r=Route(spec['start'],spec['end'],spec['top'],spec['bottom'])
        if r.end>=stage.width or r.bottom>stage.height:raise ValueError('Snowboard route outside stage')
        from sprite_animation import SpriteFile
        sprite=SpriteFile(stage.pack,spec['sprite'])
        ride=sprite.animations[spec['ride']]
        jump=sprite.animations[spec.get('jump',spec['ride'])]
        if not all(a.frames and all(f.rect[2]>f.rect[0] and f.rect[3]>f.rect[1] for f in a.frames) for a in (ride,jump)):
            raise ValueError('Snowboard requires visible rider animation frames')
        return cls(r,sprite,ride,jump)

    def reset(self):
        self.active=False;self.finished=False;self.age=0;self.grounded=False

    def before_tick(self,native):
        if self.active or self.finished:return
        x,y,_=native.state;r=self.route
        if r.start<=x<r.end and r.top<=y<=r.bottom:
            native.set_snowboard(True)
            self.active=True

    def after_tick(self,native):
        if not self.active:return
        self.age+=1
        x,y,self.grounded=native.state
        # The board remains attached through jumps; only the configured end
        # or leaving the route vertically switches back to regular movement.
        if x>=self.route.end or not self.route.top<=y<=self.route.bottom:
            native.set_snowboard(False)
            self.active=False;self.finished=True

    def draw(self,image,x,y,angle):
        if not self.active or self.sprite is None:return False
        from PIL import Image
        anim=self.ride if self.grounded else self.jump
        f=anim.frames[(self.age//5)%len(anim.frames)]
        im=self.sprite.image(f,1)
        px,py=f.pivot;bottom=f.hitboxes[0][3] if f.hitboxes else 0
        if angle and self.grounded and abs(angle)<48:
            pad=max(64,abs(px)+im.width+2,abs(py-bottom)+im.height+2)
            canvas=Image.new('RGBA',(2*pad,2*pad))
            canvas.alpha_composite(im,(pad+px,pad+py-bottom))
            canvas=canvas.rotate(-angle*360/256,resample=Image.Resampling.NEAREST)
            image.alpha_composite(canvas,(round(x)-pad,round(y)-pad))
        else:image.alpha_composite(im,(round(x)+px,round(y)+py-bottom))
        return True
