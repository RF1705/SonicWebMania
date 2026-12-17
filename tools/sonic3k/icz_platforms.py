"""Locally configured IceCap moving platforms, synchronized to native clock."""
from dataclasses import dataclass
import json
import math


@dataclass(frozen=True)
class IcePlatform:
    slot: int
    x: float
    y: float
    ax: float
    ay: float
    rate: int
    box: tuple

    def __post_init__(self):
        if type(self.slot) is not int or self.slot<0 or not all(math.isfinite(v) for v in (self.x,self.y,self.ax,self.ay)):
            raise ValueError('Invalid ice platform placement')
        if type(self.rate) is not int or not 1<=self.rate<=16 or not 0<max(abs(self.ax),abs(self.ay))<=128:
            raise ValueError('Invalid ice platform motion')
        if math.hypot(self.ax,self.ay)*self.rate*math.tau/1024>4:
            raise ValueError('Ice platform moves too quickly')
        if len(self.box)!=4 or any(type(v) is not int for v in self.box) or self.box[0]>=self.box[2] or self.box[1]>=self.box[3]:
            raise ValueError('Invalid ice platform hitbox')

    def position(self,clock,epoch=0):
        wave=math.sin((max(0,clock-epoch)*self.rate%1024)*math.tau/1024)
        return self.x+self.ax*wave,self.y+self.ay*wave

    def native_row(self):
        return self.slot,self.x,self.y,self.ax,self.ay,self.rate,*self.box[:3]


class IcePlatforms:
    PLACEMENT_NAMES=('Platform','IcePlatform','ICZPlatform')

    @staticmethod
    def load_sprite(pack,resource):
        from sprite_animation import SpriteFile
        return SpriteFile(pack,resource)

    def __init__(self,rows=(),sprites=None):
        self.rows=tuple(rows);self.sprites=sprites or {}
        if len(self.rows)>256 or len({r.slot for r in self.rows})!=len(self.rows):
            raise ValueError('Invalid or duplicate ice platform')
        self.reset()

    @classmethod
    def load(cls,stage,path):
        from mgz_wheels import field
        specs=json.loads(path.read_text(encoding='utf-8')).get(stage.FOLDER+'/'+stage.scene_id,[])
        slots={slot:(x/65536,y/65536,v) for name in cls.PLACEMENT_NAMES for slot,x,y,v in stage.entities.get(name,[])}
        rows=[];sprites={};cache={}
        for spec in specs:
            slot=spec['slot']
            if slot not in slots:raise ValueError('Unknown ice platform slot')
            x,y,v=slots[slot]
            if field(v,'filter')!=255:raise ValueError('Filtered ice platform slot')
            resource=spec['sprite']
            if resource not in cache:cache[resource]=cls.load_sprite(stage.pack,resource)
            sprite=cache[resource]
            anim=sprite.animations[spec['animation']]
            index=spec.get('frame',0)
            if type(index) is not int or not 0<=index<len(anim.frames):raise ValueError('Invalid platform frame index')
            frame=anim.frames[index]
            if not frame.hitboxes or frame.rect[0]>=frame.rect[2] or frame.rect[1]>=frame.rect[3]:
                raise ValueError('Ice platform requires visible sprite and hitbox')
            r=IcePlatform(slot,x,y,spec['ax'],spec['ay'],spec['rate'],frame.hitboxes[0])
            if x-abs(r.ax)+r.box[0]<0 or x+abs(r.ax)+r.box[2]>=stage.width or y-abs(r.ay)+r.box[1]<0 or y+abs(r.ay)+r.box[3]>=stage.height:
                raise ValueError('Ice platform travel outside stage')
            rows.append(r);sprites[slot]=(sprite,frame)
        return cls(rows,sprites)

    def write(self,path):
        path.write_text(''.join(' '.join(map(str,r.native_row()))+'\n' for r in self.rows))

    def configure(self,native):
        self.reset(native.clock)
        for i in range(len(self.rows)):native.configure_ice_platform(i)

    def reset(self,clock=0):
        self.epoch=self.clock=clock
        self.hidden=set()

    def draw(self,image,cx,cy):
        for r in self.rows:
            if r.slot not in self.sprites or r.slot in self.hidden:continue
            sprite,frame=self.sprites[r.slot]
            x,y=r.position(self.clock,self.epoch)
            im=sprite.image(frame,1)
            px=round(x)-cx+frame.pivot[0];py=round(y)-cy+frame.pivot[1]
            if -im.width<px<image.width and -im.height<py<image.height:image.alpha_composite(im,(px,py))
