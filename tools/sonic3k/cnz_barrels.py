"""Experimental player-controlled Carnival Night barrel platforms."""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Barrel:
    slot: int
    x: float
    y: float
    box: tuple = (-24,-24,24,24)
    travel: int = 96

    def __post_init__(self):
        if not 0<self.travel<=128 or self.box[0]>=self.box[2]:
            raise ValueError('Invalid barrel geometry')


class Barrels:
    def __init__(self,rows,sprite=None):
        self.rows=tuple(rows);self.sprite=sprite
        self.reset()

    def reset(self):
        self.offsets=[0.0]*len(self.rows)
        self.speeds=[0.0]*len(self.rows)
        self.clock=0

    @classmethod
    def from_stage(cls,stage):
        from sprite_animation import SpriteFile
        from mgz_wheels import field
        rows=[]
        for name in ('Barrel','RotatingBarrel','CNZBarrel'):
            for slot,x,y,values in stage.entities.get(name,[]):
                if field(values,'filter')==255:rows.append((slot,x/65536,y/65536))
        if not rows:return cls([])
        # Resource names and type-specific movement ranges require archive verification.
        for path in ('3K_CNZ/Barrel.bin','3K_CNZ/RotatingBarrel.bin','3K_CNZ/CNZBarrel.bin'):
            try:sprite=SpriteFile(stage.pack,path)
            except KeyError:continue
            anim=next((a for a in sprite.animations.values() if a.frames and a.frames[0].hitboxes),None)
            if anim is not None:
                box=anim.frames[0].hitboxes[0]
                if box[0]<box[2] and box[1]<box[3]:
                    return cls([Barrel(slot,x,y,box) for slot,x,y in sorted(rows)],sprite)
        return cls([])

    def write(self,path):
        path.write_text(''.join(f'{r.slot} {r.x} {r.y} 0 0 0 {r.box[0]} {r.box[1]} {r.box[2]}\n' for r in self.rows))

    def tick(self,native,up=False,down=False):
        self.clock=native.clock+1
        direction=int(down)-int(up)
        for i,row in enumerate(self.rows):
            old=self.offsets[i]
            if native.riding==i and native.state[2] and direction:
                speed=max(-4,min(4,self.speeds[i]+direction*.35))
            else:
                speed=self.speeds[i]*.80-old*.012
                speed=max(-4,min(4,speed))
                if abs(old)<.1 and abs(speed)<.1:speed=-old
            offset=max(-row.travel,min(row.travel,old+speed))
            self.offsets[i]=offset
            self.speeds[i]=speed if abs(offset)<row.travel else 0
            if offset!=old:native.schedule_platform_y(i,offset)

    def draw(self,image,cx,cy):
        if self.sprite is None:return
        anim=next(a for a in self.sprite.animations.values() if a.frames and a.frames[0].hitboxes)
        for i,r in enumerate(self.rows):
            f=anim.frames[(self.clock//4)%len(anim.frames)]
            im=self.sprite.image(f,1)
            if im.width and im.height:
                image.alpha_composite(im,(round(r.x)-cx+f.pivot[0],round(r.y+self.offsets[i])-cy+f.pivot[1]))
