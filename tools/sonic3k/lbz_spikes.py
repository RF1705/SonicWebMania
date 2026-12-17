"""Opt-in rotating spike hazards, with swept relative contact."""
from dataclasses import dataclass
import json
import math


@dataclass(frozen=True)
class Rotor:
    slot: int
    x: float
    y: float
    plane: int=0
    radius_x: float=32
    radius_y: float=24
    count: int=4
    period: int=96
    phase: int=0
    direction: int=1

    def __post_init__(self):
        if type(self.slot) is not int or self.slot<0 or type(self.plane) is not int or self.plane not in (0,1):
            raise ValueError('Invalid rotor slot or plane')
        if not all(math.isfinite(v) for v in (self.x,self.y,self.radius_x,self.radius_y)) or not 8<=self.radius_x<=96 or not 8<=self.radius_y<=96:
            raise ValueError('Invalid rotor geometry')
        if type(self.count) is not int or not 1<=self.count<=8 or type(self.period) is not int or not 24<=self.period<=600 or type(self.phase) is not int or not 0<=self.phase<self.period or type(self.direction) is not int or self.direction not in (-1,1):
            raise ValueError('Invalid rotor timing')

    def position(self,tick,index):
        angle=math.tau*((self.phase+self.direction*tick)%self.period/self.period+index/self.count)
        return self.x+self.radius_x*math.cos(angle),self.y+self.radius_y*math.sin(angle)


def contact(before,after,old,new,half_width=14,top=-30,bottom=6):
    """Sweep spike relative to player foot against expanded player hitbox."""
    enter,leave=0.,1.
    for p,q,a,b,lo,hi in zip(before,after,old,new,(-half_width,top),(half_width,bottom)):
        start=a-p;end=b-q;delta=end-start
        if not delta:
            if not lo<=start<=hi:return None
            continue
        t0,t1=sorted(((lo-start)/delta,(hi-start)/delta))
        enter=max(enter,t0);leave=min(leave,t1)
        if enter>leave:return None
    return enter


class Rotors:
    def __init__(self,rows=(),sprites=None):
        self.rows=tuple(rows);self.sprites=sprites or {}
        if len(self.rows)>128 or len({r.slot for r in self.rows})!=len(self.rows):
            raise ValueError('Invalid rotor count or duplicate slot')
        self.reset()

    @classmethod
    def load(cls,stage,path):
        from mgz_wheels import field
        from sprite_animation import SpriteFile
        specs=json.loads(path.read_text(encoding='utf-8')).get(stage.FOLDER+'/'+stage.scene_id,[])
        slots={}
        for name in ('SpikedCylinder','SpikeCylinder','LBZSpikeCylinder','RotatingSpikes'):
            for slot,x,y,values in stage.entities.get(name,[]):
                if field(values,'filter')==255:slots[slot]=(x/65536,y/65536)
        rows=[];sprites={};cache={}
        for spec in specs:
            slot=spec['slot']
            if slot not in slots:raise ValueError('Unknown rotating spike slot')
            r=Rotor(slot,*slots[slot],**{k:spec[k] for k in ('plane','radius_x','radius_y','count','period','phase','direction') if k in spec})
            if r.x-r.radius_x-6<0 or r.x+r.radius_x+6>=stage.width or r.y-r.radius_y-6<0 or r.y+r.radius_y+6>=stage.height:
                raise ValueError('Rotor outside stage')
            resource=spec['sprite']
            if resource not in cache:cache[resource]=SpriteFile(stage.pack,resource)
            sprite=cache[resource];animations={}
            for key in ('body','spike'):
                anim=sprite.animations[spec[key]]
                if not anim.frames or any(f.rect[2]<=f.rect[0] or f.rect[3]<=f.rect[1] for f in anim.frames):
                    raise ValueError('Missing visible rotor animation')
                animations[key]=anim
            rows.append(r);sprites[slot]=(sprite,animations)
        return cls(rows,sprites)

    def reset(self):
        self.clock=0;self.plane=0

    def tick(self,native,before,game,before_plane=None):
        previous=self.clock;self.clock+=1;self.plane=native.plane
        if game.lives<=0 or game.pending or game.invincible or getattr(game,'immunity',0):return
        after=native.state[:2]
        same_plane=before_plane in (None,self.plane)
        start=before if same_plane else after
        best=None
        for r in self.rows:
            if r.plane!=self.plane:continue
            for i in range(r.count):
                new=r.position(self.clock,i);old=r.position(previous,i) if same_plane else new
                # Linear sweep over a tick, with bounded angular speed.
                hit=contact(start,after,old,new)
                if hit is None:continue
                if best is None or hit<best[0]:
                    px=start[0]+(after[0]-start[0])*hit
                    sx=old[0]+(new[0]-old[0])*hit
                    best=(hit,-1 if px<sx else 1)
        if best is not None:game.hurt(best[1])

    def draw(self,image,cx,cy):
        def draw(r,key,x,y,index):
            if r.slot not in self.sprites:return
            sprite,animations=self.sprites[r.slot];anim=animations[key]
            f=anim.frames[index%len(anim.frames)]
            im=sprite.image(f,1);px,py=f.pivot
            dx,dy=round(x)-cx+px,round(y)-cy+py
            if -im.width<dx<image.width and -im.height<dy<image.height:image.alpha_composite(im,(dx,dy))
        for r in self.rows:
            if r.plane!=self.plane:continue
            points=[r.position(self.clock,i) for i in range(r.count)]
            for x,y in points:
                if y<r.y:draw(r,'spike',x,y,self.clock//4)
            if r.slot in self.sprites:
                frames=self.sprites[r.slot][1]['body'].frames
                index=int((r.phase+r.direction*self.clock)%r.period*len(frames)/r.period)
                draw(r,'body',r.x,r.y,index)
            for x,y in points:
                if y>=r.y:draw(r,'spike',x,y,self.clock//4)
