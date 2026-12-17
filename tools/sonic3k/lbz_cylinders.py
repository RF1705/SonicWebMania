"""Opt-in Launch Base spiral transport routes using native swept collision."""
from dataclasses import dataclass
import json
import math


@dataclass(frozen=True)
class Route:
    slot: int
    x: float
    y: float
    end_y: float
    radius: float=16
    duration: int=96
    turns: int=2
    plane: int=0
    exit_direction: int=1

    def __post_init__(self):
        if type(self.slot) is not int or self.slot<0 or any(type(v) is not int for v in (self.duration,self.turns,self.plane,self.exit_direction)):
            raise ValueError('Invalid transport slot or motion')
        if not all(math.isfinite(v) for v in (self.x,self.y,self.end_y,self.radius)) or not 8<=self.radius<=48 or not 32<=self.duration<=600 or not 1<=self.turns<=6 or self.plane not in (0,1) or self.exit_direction not in (-1,1):
            raise ValueError('Invalid transport dimensions')
        if not 24<=abs(self.end_y-self.y)<=1024 or abs(self.end_y-self.y)/self.duration>6 or self.radius*math.pi*(2*self.turns+1)/self.duration>6:
            raise ValueError('Transport motion too fast')

    def point(self,age,start):
        u=max(0,min(1,age/self.duration))
        # Smooth entry/exit at the capture point; no teleport to the axis.
        return (start[0]+self.radius*math.sin(math.pi*u)*math.sin(math.tau*self.turns*u),
                start[1]+(self.end_y-start[1])*u)


class Cylinders:
    REENTRY=30
    TOLERANCE=.025

    def __init__(self,routes=(),sprites=None):
        self.routes=tuple(routes);self.sprites=sprites or {}
        if len(self.routes)>128 or len({r.slot for r in self.routes})!=len(self.routes):
            raise ValueError('Invalid or duplicate transport route')
        self.reset()

    @classmethod
    def load(cls,stage,path):
        from mgz_wheels import field
        from sprite_animation import SpriteFile
        specs=json.loads(path.read_text(encoding='utf-8')).get(stage.FOLDER+'/'+stage.scene_id,[])
        slots={}
        for name in ('Cylinder','SpinTube','LBZCylinder','TransportTube'):
            for slot,x,y,v in stage.entities.get(name,[]):
                if field(v,'filter')==255:slots[slot]=(x/65536,y/65536)
        routes=[];sprites={}
        for spec in specs:
            slot=spec['slot']
            if slot not in slots:raise ValueError('Unknown transport cylinder slot')
            x,y=slots[slot]
            route=Route(slot,x,y,spec['end_y'],**{k:spec[k] for k in ('radius','duration','turns','plane','exit_direction') if k in spec})
            if x-route.radius-16<0 or x+route.radius+16>=stage.width or min(y,route.end_y)<32 or max(y,route.end_y)+16>=stage.height:
                raise ValueError('Transport route outside stage')
            sprite=SpriteFile(stage.pack,spec['sprite']);anim=sprite.animations[spec['animation']]
            if not anim.frames or any(f.rect[2]<=f.rect[0] or f.rect[3]<=f.rect[1] for f in anim.frames):
                raise ValueError('Missing visible cylinder frames')
            routes.append(route);sprites[slot]=(sprite,anim)
        return cls(routes,sprites)

    def reset(self):
        self.active=None;self.age=0;self.clock=0;self.cooldown=0;self.start=None
        self.plane=0;self.result=None

    def stop(self,result):
        self.active=None;self.cooldown=self.REENTRY;self.result=result

    def tick(self,native,direction,jump,action=0):
        """Return True only when a native movement tick was consumed."""
        self.clock+=1;self.plane=native.plane
        self.cooldown=max(0,self.cooldown-1)
        if action:
            if self.active:self.stop('interrupted')
            return False
        if self.active is None:
            if self.cooldown or jump:return False
            x,y,grounded=native.state
            if not grounded:return False
            for r in self.routes:
                if r.plane==native.plane and abs(x-r.x)<=8 and abs(y-r.y)<=8 and direction:
                    self.active=r;self.start=(x,y);self.age=0;self.result=None
                    break
            if self.active is None:return False
        r=self.active
        if native.plane!=r.plane or jump:
            self.stop('interrupted')
            if jump:
                native.launch(3*r.exit_direction,-5)
            # Ordinary movement handles this frame after release.
            return False
        self.age+=1
        tx,ty=r.point(self.age,self.start);x,y=native.state[:2]
        native.tick_current(tx-x,ty-y)
        nx,ny=native.state[:2]
        if native.fallen or native.plane!=r.plane or abs(nx-tx)>self.TOLERANCE or abs(ny-ty)>self.TOLERANCE:
            self.stop('blocked')
        elif self.age>=r.duration:
            self.stop('complete')
            native.launch(3*r.exit_direction,0)
        return True

    def draw(self,image,cx,cy,front=False):
        for r in self.routes:
            if r.plane!=self.plane or r.slot not in self.sprites:continue
            # The rider passes behind the cylinder in the back half of each turn.
            if front!=(self.active is r and math.cos(math.tau*r.turns*self.age/r.duration)<0):continue
            sprite,anim=self.sprites[r.slot]
            f=anim.frames[(self.clock//5)%len(anim.frames)]
            im=sprite.image(f,1)
            x=round(r.x)-cx+f.pivot[0];y=round(r.y)-cy+f.pivot[1]
            if -im.width<x<image.width and -im.height<y<image.height:image.alpha_composite(im,(x,y))
