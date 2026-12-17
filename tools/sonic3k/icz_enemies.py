"""Opt-in IceCap enemy preview with local sprite mappings and live ground queries."""
from dataclasses import dataclass
import json
import math


@dataclass(frozen=True)
class Enemy:
    slot: int
    family: str
    x: float
    y: float
    plane: int=0
    facing: int=1
    travel: float=48
    foot: float=12

    def __post_init__(self):
        if type(self.slot) is not int or self.slot<0 or self.family not in ('penguin','star') or self.plane not in (0,1) or self.facing not in (-1,1):
            raise ValueError('Invalid IceCap enemy')
        if not all(math.isfinite(v) for v in (self.x,self.y,self.travel,self.foot)) or not 8<=self.travel<=128 or not 0<=self.foot<=32:
            raise ValueError('Invalid IceCap enemy geometry')


class Enemies:
    def __init__(self,rows=(),sprites=None):
        self.rows=tuple(rows);self.sprites=sprites or {}
        if len(self.rows)>256 or len({r.slot for r in self.rows})!=len(self.rows):
            raise ValueError('Invalid IceCap enemy count')
        self.reset()

    @classmethod
    def load(cls,stage,path):
        from mgz_wheels import field
        from sprite_animation import SpriteFile
        specs=json.loads(path.read_text(encoding='utf-8')).get(stage.FOLDER+'/'+stage.scene_id,[])
        slots={}
        for name,family in (('Penguinator','penguin'),('StarPointer','star')):
            for slot,x,y,v in stage.entities.get(name,[]):
                if field(v,'filter')==255:slots[slot]=(family,x/65536,y/65536)
        rows=[];sprites={};cache={}
        for spec in specs:
            slot=spec['slot']
            if slot not in slots:raise ValueError('Unknown IceCap enemy slot')
            family,x,y=slots[slot]
            r=Enemy(slot,family,x,y,**{k:spec[k] for k in ('plane','facing','travel','foot') if k in spec})
            if not 0<=x<stage.width or not 0<=y<stage.height or (family=='penguin' and (x-r.travel<0 or x+r.travel>=stage.width)):
                raise ValueError('Enemy outside stage')
            resource=spec['sprite']
            if resource not in cache:cache[resource]=SpriteFile(stage.pack,resource)
            sprite=cache[resource]
            animations={}
            for key in (('walk','slide') if family=='penguin' else ('body','ball')):
                anim=sprite.animations[spec[key]]
                if not anim.frames or any(f.rect[2]<=f.rect[0] or f.rect[3]<=f.rect[1] for f in anim.frames):
                    raise ValueError('Missing visible enemy frames')
                animations[key]=anim
            sprites[slot]=(sprite,animations);rows.append(r)
        return cls(rows,sprites)

    def reset(self):
        self.states={r.slot:dict(x=r.x,y=r.y,age=0,facing=r.facing,balls=set(range(4))) for r in self.rows}
        self.shots=[]

    @staticmethod
    def touches(x,y,px,py,radius):
        return abs(x-px)<radius+8 and y>=py-radius and y-24<=py+radius

    @staticmethod
    def orbit(s,i):
        angle=s['age']*math.tau/96+i*math.tau/4
        return s['x']+24*math.cos(angle),s['y']+24*math.sin(angle)

    def tick(self,native,game,attacking=False):
        if game.lives<=0 or game.pending:return None
        x,y=native.state[:2]
        shots=[]
        for slot,plane,px,py,vx,vy,age in self.shots:
            px+=vx;py+=vy;age+=1
            if age>=96:continue
            if native.plane==plane and self.touches(x,y,px,py,6):
                if not game.shield:game.hurt(-1 if x<px else 1)
            else:shots.append((slot,plane,px,py,vx,vy,age))
        self.shots=shots
        if game.pending:return None
        for r in self.rows:
            if r.slot in game.defeated or native.plane!=r.plane or abs(x-r.x)>240 or abs(y-r.y)>176:continue
            s=self.states[r.slot];s['age']+=1
            if r.family=='penguin':
                slide=48<=s['age']%96<80
                speed=2.75 if slide else .75
                nx=s['x']+s['facing']*speed
                foot=s['y']+r.foot
                top=max(0,math.ceil(foot-3));bottom=math.floor(foot+4)
                floor=native.hazard_floor(math.floor(nx),top,bottom,r.plane) if abs(nx-r.x)<=r.travel and nx>=0 and top<=bottom else None
                if floor is None:s['facing']*=-1
                else:s['x']=nx;s['y']=floor-r.foot
            else:
                if s['balls'] and s['age']%48==0:
                    i=max(s['balls']);px,py=self.orbit(s,i)
                    dx=x-px;dy=y-12-py;length=max(1,math.hypot(dx,dy))
                    self.shots.append((r.slot,r.plane,px,py,3*dx/length,3*dy/length,0))
                    s['balls'].remove(i)
                hit_ball=False
                for i in sorted(s['balls'],reverse=True):
                    px,py=self.orbit(s,i)
                    if self.touches(x,y,px,py,6):
                        if game.shield or game.invincible:s['balls'].remove(i)
                        else:game.hurt(-1 if x<px else 1)
                        hit_ball=True;break
                if hit_ball:
                    if game.pending:return None
                    continue
            if self.touches(x,y,s['x'],s['y'],12):
                if game.invincible or (attacking and (r.family=='penguin' or not s['balls'])):
                    game.defeated.add(r.slot);game.score+=100
                    return (native.vx,-5) if not native.state[2] else None
                game.hurt(-1 if x<s['x'] else 1)
                if game.pending:return None
        return None

    def draw(self,image,cx,cy,game,plane):
        def draw(slot,key,x,y,facing,age):
            if slot not in self.sprites:return
            sprite,animations=self.sprites[slot];anim=animations[key]
            f=anim.frames[(age//5)%len(anim.frames)]
            im=sprite.image(f,facing);px,py=f.pivot
            if facing<0:px=-px-im.width
            dx,dy=round(x)-cx+px,round(y)-cy+py
            if -im.width<dx<image.width and -im.height<dy<image.height:image.alpha_composite(im,(dx,dy))
        for r in self.rows:
            if r.slot in game.defeated or r.plane!=plane:continue
            s=self.states[r.slot]
            if r.family=='penguin':
                draw(r.slot,'slide' if 48<=s['age']%96<80 else 'walk',s['x'],s['y'],s['facing'],s['age'])
            else:
                draw(r.slot,'body',s['x'],s['y'],s['facing'],s['age'])
                for i in sorted(s['balls']):
                    draw(r.slot,'ball',*self.orbit(s,i),1,s['age'])
        for slot,pl,x,y,vx,vy,age in self.shots:
            if pl==plane:draw(slot,'ball',x,y,1,age)
