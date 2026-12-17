"""Opt-in closed Launch Base elevators using native collision-aware transport."""
from dataclasses import dataclass
import json
import math


@dataclass(frozen=True)
class Elevator:
    slot: int
    x: float
    y: float
    end_y: float
    duration: int=120
    door_ticks: int=16
    plane: int=0
    exit_direction: int=1

    def __post_init__(self):
        if type(self.slot) is not int or self.slot<0 or any(type(v) is not int for v in (self.duration,self.door_ticks,self.plane,self.exit_direction)):
            raise ValueError('Invalid elevator identity or timing')
        if not all(math.isfinite(v) for v in (self.x,self.y,self.end_y)) or not 32<=abs(self.end_y-self.y)<=1024 or not 32<=self.duration<=600 or 1.5*(abs(self.end_y-self.y)+8)/self.duration>6:
            raise ValueError('Invalid elevator travel')
        if not 8<=self.door_ticks<=60 or self.plane not in (0,1) or self.exit_direction not in (-1,1):
            raise ValueError('Invalid elevator door or plane')


class Elevators:
    TOLERANCE=.025
    REENTRY=30

    def __init__(self,rows=(),sprites=None):
        self.rows=tuple(rows);self.sprites=sprites or {}
        if len(self.rows)>128 or len({r.slot for r in self.rows})!=len(self.rows):
            raise ValueError('Invalid or duplicate elevator')
        self.reset()

    @classmethod
    def load(cls,stage,path):
        from mgz_wheels import field
        from sprite_animation import SpriteFile
        specs=json.loads(path.read_text(encoding='utf-8')).get(stage.FOLDER+'/'+stage.scene_id,[])
        slots={}
        for name in ('Elevator','LBZElevator','TubeElevator','TransportElevator'):
            for slot,x,y,v in stage.entities.get(name,[]):
                if field(v,'filter')==255:slots[slot]=(x/65536,y/65536)
        rows=[];sprites={}
        for spec in specs:
            slot=spec['slot']
            if slot not in slots:raise ValueError('Unknown elevator slot')
            r=Elevator(slot,*slots[slot],spec['end_y'],**{k:spec[k] for k in ('duration','door_ticks','plane','exit_direction') if k in spec})
            if r.x-24<0 or r.x+24>=stage.width or min(r.y,r.end_y)<32 or max(r.y,r.end_y)+16>=stage.height:
                raise ValueError('Elevator outside stage')
            sprite=SpriteFile(stage.pack,spec['sprite'])
            animations={key:sprite.animations[spec[key]] for key in ('cabin','door')}
            if any(not a.frames or any(f.rect[2]<=f.rect[0] or f.rect[3]<=f.rect[1] for f in a.frames) for a in animations.values()):
                raise ValueError('Missing elevator frames')
            rows.append(r);sprites[slot]=(sprite,animations)
        return cls(rows,sprites)

    def reset(self):
        self.states={r.slot:dict(y=r.y,station=0,phase='idle',age=0,closed=0.,fault=False) for r in self.rows}
        self.active=None;self.cooldown=0;self.plane=0;self.result=None
        self.start=None;self.target=None

    def stop(self,result):
        if self.active is not None:
            s=self.states[self.active.slot]
            s.update(phase='idle',age=0,closed=0.,fault=result!='complete')
        self.active=None;self.cooldown=self.REENTRY;self.result=result

    def tick(self,native,up=False,down=False,action=0,allow_entry=True):
        self.plane=native.plane
        self.cooldown=max(0,self.cooldown-1)
        if action:
            if self.active:self.stop('interrupted')
            return False
        if self.active is None:
            if self.cooldown or not allow_entry or up==down:return False
            x,y,_=native.state
            for r in self.rows:
                s=self.states[r.slot]
                target=r.end_y if not s['station'] else r.y
                if s['fault'] or r.plane!=native.plane or abs(x-r.x)>8 or abs(y-s['y'])>8 or (target<y)!=bool(up):continue
                self.active=r;self.start=(x,y);self.target=target;self.result=None
                s.update(phase='closing',age=0,closed=0.)
                break
            if self.active is None:return False
        r=self.active;s=self.states[r.slot]
        if native.plane!=r.plane:
            self.stop('interrupted');return False
        s['age']+=1
        tx,ty=native.state[:2]
        if s['phase']=='closing':
            s['closed']=min(1,s['age']/r.door_ticks)
        elif s['phase']=='moving':
            u=min(1,s['age']/r.duration);v=u*u*(3-2*u)
            tx=self.start[0];ty=self.start[1]+(self.target-self.start[1])*v
        elif s['phase']=='opening':
            s['closed']=max(0,1-s['age']/r.door_ticks)
        x,y=native.state[:2]
        native.tick_current(tx-x,ty-y)
        nx,ny=native.state[:2];s['y']=ny
        if native.fallen or native.plane!=r.plane or abs(nx-tx)>self.TOLERANCE or abs(ny-ty)>self.TOLERANCE:
            self.stop('blocked');return True
        if s['phase']=='closing' and s['age']>=r.door_ticks:
            s.update(phase='moving',age=0)
        elif s['phase']=='moving' and s['age']>=r.duration:
            s.update(phase='opening',age=0,station=1-s['station'])
        elif s['phase']=='opening' and s['age']>=r.door_ticks:
            self.stop('complete');native.launch(3*r.exit_direction,0)
        return True

    def draw(self,image,cx,cy,front=False):
        for r in self.rows:
            if r.plane!=self.plane or r.slot not in self.sprites:continue
            s=self.states[r.slot];sprite,animations=self.sprites[r.slot]
            anim=animations['door' if front else 'cabin']
            index=round(s['closed']*(len(anim.frames)-1)) if front else (s['age']//4)%len(anim.frames) if s['phase']=='moving' else 0
            f=anim.frames[index];im=sprite.image(f,1)
            dx=round(r.x)-cx+f.pivot[0];dy=round(s['y'])-cy+f.pivot[1]
            if -im.width<dx<image.width and -im.height<dy<image.height:image.alpha_composite(im,(dx,dy))
