"""Opt-in IceCap Act 2 freezing hazards and native immobilization."""
from dataclasses import dataclass
import json
import math


@dataclass(frozen=True)
class Vent:
    left: float
    top: float
    right: float
    bottom: float
    plane: int=0
    period: int=180
    warning: int=30
    active: int=48
    phase: int=0

    def __post_init__(self):
        if not all(math.isfinite(v) for v in (self.left,self.top,self.right,self.bottom)) or not 0<=self.left<self.right or not 0<=self.top<self.bottom:
            raise ValueError('Invalid freeze vent region')
        if any(type(v) is not int for v in (self.plane,self.period,self.warning,self.active,self.phase)) or self.plane not in (0,1) or not 30<=self.period<=600 or not 1<=self.warning<=120 or not 1<=self.active<=120 or self.warning+self.active>=self.period or not 0<=self.phase<self.period:
            raise ValueError('Invalid freeze vent timing')

    def state(self,clock):
        t=(clock+self.phase)%self.period
        return 'warning' if t<self.warning else 'active' if t<self.warning+self.active else 'idle'

    def touches(self,native):
        x,y,_=native.state
        return native.plane==self.plane and x+8>self.left and x-8<self.right and y>self.top and y-24<self.bottom


class Freezing:
    TIMEOUT=120
    ESCAPE_PRESSES=5
    RECOVERY=90

    def __init__(self,vents=()):
        self.vents=tuple(vents)
        if len(self.vents)>128:raise ValueError('Too many freeze vents')
        self.reset()

    @classmethod
    def load(cls,stage,path):
        specs=json.loads(path.read_text(encoding='utf-8')).get(stage.FOLDER+'/'+stage.scene_id,[])
        if specs and (stage.FOLDER,stage.scene_id) not in (('3K_ICZ','2'),('3K_ICZ2','1')):
            raise ValueError('Freeze vent configuration requires IceCap Act 2')
        vents=[Vent(**v) for v in specs]
        if any(v.right>stage.width or v.bottom>stage.height for v in vents):raise ValueError('Freeze vent outside stage')
        return cls(vents)

    def reset(self):
        self.frozen=False;self.age=0;self.presses=0;self.recovery=0
        self.last_jump=False;self.clock=0;self.plane=0

    def thaw(self,native):
        if self.frozen:native.set_frozen(False)
        self.frozen=False;self.age=0;self.presses=0;self.recovery=self.RECOVERY

    def before_tick(self,native,game,jump,action=0):
        edge=bool(jump and not self.last_jump)
        self.last_jump=bool(jump)
        self.recovery=max(0,self.recovery-1)
        if action and self.frozen:
            self.thaw(native)
        if not self.frozen:return False
        self.age+=1
        if edge:self.presses+=1
        if self.presses>=self.ESCAPE_PRESSES:
            self.thaw(native)
        elif self.age>=self.TIMEOUT:
            self.thaw(native)
            game.hurt(-1)
        # Consume input on the thaw frame as well.
        return True

    def after_tick(self,native,game):
        self.clock=native.clock;self.plane=native.plane
        if any(v.state(self.clock)=='active' and v.touches(native) for v in self.vents):
            self.try_freeze(native,game)

    def try_freeze(self,native,game):
        if self.frozen or self.recovery or game.pending or game.invincible or game.immunity:return False
        native.set_frozen(True)
        self.frozen=True;self.age=0;self.presses=0
        return True

    def draw(self,image,cx,cy,x,y):
        from PIL import Image,ImageDraw
        if not self.frozen and not self.vents:return
        overlay=Image.new('RGBA',image.size);d=ImageDraw.Draw(overlay)
        for v in self.vents:
            if v.plane!=self.plane or v.state(self.clock)=='idle':continue
            l,t,r,b=(v.left-cx,v.top-cy,v.right-cx,v.bottom-cy)
            if r<=0 or b<=0 or l>=image.width or t>=image.height:continue
            if v.state(self.clock)=='warning':
                d.rectangle((l,t,r,b),outline=(150,220,255,100),width=1)
            else:
                d.rectangle((l,t,r,b),fill=(160,230,255,55))
                for i in range(8):
                    px=l+(r-l)*(i+.5)/8
                    py=t+(b-t)*((self.clock*3+i*11)%48)/48
                    d.line((px,py,px,py-5),fill=(220,250,255,160),width=2)
        if self.frozen:
            x,y=x-cx,y-cy
            d.polygon([(x-14,y-28),(x+9,y-30),(x+16,y-18),(x+12,y+2),(x-12,y+3),(x-17,y-13)],fill=(130,205,255,110),outline=(205,245,255,230))
            for i in range(min(4,self.presses)):
                d.line((x-8+i*4,y-22,x-3+i*3,y-9,x-8+i*3,y-3),fill=(245,255,255,230),width=1)
        image.alpha_composite(overlay)
