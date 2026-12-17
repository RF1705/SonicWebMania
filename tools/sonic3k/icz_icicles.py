"""Opt-in falling IceCap hazards with live native floor collision."""
from dataclasses import dataclass
import json
import math


@dataclass(frozen=True)
class Icicle:
    slot: int
    x: float
    y: float
    tip: float
    half_width: float=7
    range_x: float=48
    range_y: float=160
    delay: int=20
    plane: int=0

    def __post_init__(self):
        if type(self.slot) is not int or self.slot<0 or not all(math.isfinite(v) for v in (self.x,self.y,self.tip,self.half_width,self.range_x,self.range_y)):
            raise ValueError('Invalid icicle placement')
        if not 0<self.tip<=96 or not 1<=self.half_width<=24 or not 8<=self.range_x<=128 or not 16<=self.range_y<=512:
            raise ValueError('Invalid icicle shape or trigger')
        if type(self.delay) is not int or not 0<=self.delay<=120 or type(self.plane) is not int or self.plane not in (0,1):
            raise ValueError('Invalid icicle delay or plane')


class Icicles:
    GRAVITY=.375
    MAX_SPEED=14
    SHATTER_TICKS=36

    def __init__(self,rows=(),sprites=None):
        self.rows=tuple(rows)
        if len(self.rows)>256 or len({r.slot for r in self.rows})!=len(self.rows):
            raise ValueError('Invalid icicle count or duplicate slot')
        self.sprites=sprites or {}
        self.reset()

    @classmethod
    def load(cls,stage,path):
        from sprite_animation import SpriteFile
        from mgz_wheels import field
        data=json.loads(path.read_text(encoding='utf-8')).get(stage.FOLDER+'/'+stage.scene_id,[])
        slots={}
        for name in ('Icicle','FallingIcicle','ICZIcicle'):
            for slot,x,y,values in stage.entities.get(name,[]):
                if field(values,'filter')==255:slots[slot]=(x/65536,y/65536)
        rows=[];sprites={}
        for item in data:
            spec=dict(item)
            slot=spec['slot']
            if slot not in slots:raise ValueError('Unknown icicle slot')
            sprite=SpriteFile(stage.pack,spec.pop('sprite'))
            anim=sprite.animations[spec.pop('animation')]
            if not anim.frames or any(f.rect[2]<=f.rect[0] or f.rect[3]<=f.rect[1] for f in anim.frames):
                raise ValueError('Missing visible icicle frames')
            row=Icicle(x=slots[slot][0],y=slots[slot][1],**spec)
            if not 0<=row.x<stage.width or not 0<=row.y+row.tip<stage.height:
                raise ValueError('Icicle outside stage')
            rows.append(row);sprites[slot]=(sprite,anim)
        return cls(rows,sprites)

    def reset(self):
        self.states={r.slot:dict(phase='hanging',y=r.y,vy=0.0,age=0,hit=False) for r in self.rows}

    def tick(self,native,game,stage_height):
        if game.lives<=0 or game.pending==4:return
        x,y=native.state[:2]
        for r in self.rows:
            s=self.states[r.slot];phase=s['phase']
            if phase=='gone':continue
            if phase=='shatter':
                s['age']+=1
                if s['age']>=self.SHATTER_TICKS:s['phase']='gone'
                continue
            if phase=='hanging':
                if native.plane==r.plane and abs(x-r.x)<=r.range_x and 0<=y-r.y-r.tip<=r.range_y:
                    s['phase']='warning';s['age']=0
                else:continue
            if s['phase']=='warning':
                if s['age']<r.delay:
                    s['age']+=1
                    continue
                s['phase']='falling';s['age']=0
            old=s['y'];s['vy']=min(self.MAX_SPEED,s['vy']+self.GRAVITY)
            target=old+s['vy']
            top=max(0,math.ceil(old+r.tip));bottom=math.floor(target+r.tip)
            floor=native.hazard_floor(math.floor(r.x),top,bottom,r.plane) if bottom>=top else None
            if floor is not None:target=floor-r.tip
            s['y']=target;s['age']+=1
            if native.plane==r.plane and not s['hit'] and abs(x-r.x)<r.half_width+8 and y>=old and y-24<=target+r.tip:
                game.hurt(-1 if x<r.x else 1);s['hit']=True
            if floor is not None:
                s['phase']='shatter';s['age']=0
            elif target>stage_height+96:s['phase']='gone'

    def draw(self,image,cx,cy):
        for r in self.rows:
            s=self.states[r.slot];phase=s['phase']
            if phase=='gone' or r.slot not in self.sprites:continue
            sprite,anim=self.sprites[r.slot]
            f=anim.frames[(s['age']//5)%len(anim.frames)]
            im=sprite.image(f,1)
            px,py=f.pivot
            x=round(r.x)-cx+px;y=round(s['y'])-cy+py
            if phase=='warning':x+=(-1 if s['age']%2 else 1)
            if phase!='shatter':
                if -im.width<x<image.width and -im.height<y<image.height:image.alpha_composite(im,(x,y))
                continue
            age=s['age']
            for j in range(4):
                l=j%2*im.width//2;t=j//2*im.height//2
                right=(j%2+1)*im.width//2;bottom=(j//2+1)*im.height//2
                if right<=l or bottom<=t:continue
                piece=im.crop((l,t,right,bottom))
                dx=x+l+round((1 if j%2 else -1)*age*.8)
                dy=y+t+round(age*age*.12-age*(2+j%2))
                if -piece.width<dx<image.width and -piece.height<dy<image.height:image.alpha_composite(piece,(dx,dy))
