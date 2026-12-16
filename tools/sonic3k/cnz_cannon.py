"""Experimental CNZ cannon capture, aim and launch; not verified Origins logic."""
from dataclasses import dataclass
import math
from cnz_bounce import contact


@dataclass(frozen=True)
class Cannon:
    slot: int
    x: float
    y: float
    angle: int = 0
    radius: float = 10

    def __post_init__(self):
        if not all(math.isfinite(v) for v in (self.x,self.y,self.radius)) or not 1<=self.radius<=32 or self.angle not in range(8):
            raise ValueError('Invalid cannon placement')


class Cannons:
    SPEED=12
    AIM_INTERVAL=8
    REENTRY_DELAY=24

    def __init__(self,rows,sprite=None):
        self.rows=tuple(rows);self.sprite=sprite
        self.reset()

    def reset(self):
        self.active=None;self.angle=0;self.aim_delay=0
        self.cooldown=0;self.blocked=set()

    @classmethod
    def from_stage(cls,stage):
        from mgz_wheels import field
        from sprite_animation import SpriteFile
        names=('Cannon','CNZCannon')
        placements=[(slot,x,y,v) for name in names for slot,x,y,v in stage.entities.get(name,[])]
        if not placements:return cls([])
        for name in names:
            try:sprite=SpriteFile(stage.pack,'3K_CNZ/'+name+'.bin')
            except KeyError:continue
            anim=next((a for a in sprite.animations.values() if a.frames and a.frames[0].rect[2]>a.frames[0].rect[0] and a.frames[0].rect[3]>a.frames[0].rect[1]),None)
            if anim is not None:
                rows=[Cannon(slot,x/65536,y/65536) for slot,x,y,v in placements if field(v,'filter')==255]
                return cls(rows,(sprite,anim))
        return cls([])

    def capture(self,native,before):
        """One capture per entry. Keep the actual native contact position."""
        if self.active is not None:return False
        self.cooldown=max(0,self.cooldown-1)
        after=native.state[:2]
        self.blocked={r.slot for r in self.rows if r.slot in self.blocked and contact(r,after,after)}
        if self.cooldown:return False
        for row in self.rows:
            if row.slot in self.blocked or not contact(row,before,after):continue
            # A swept contact alone could be far outside the barrel at high speed.
            if not contact(row,after,after):continue
            self.active=row;self.angle=row.angle;self.aim_delay=0
            native.launch(0,0)
            return True
        return False

    def tick(self,native,direction=0,jump=False,down=False,up=False):
        if self.active is None:return False
        # Freeze at the capture point but keep the native simulation clock
        # advancing, including scheduled platform positions.
        native.tick_current(0,0)
        if native.fallen:
            self.reset()
            return True
        self.aim_delay=max(0,self.aim_delay-1)
        if up and not down:self.angle=0
        elif down and not up:self.angle=4
        elif direction and not self.aim_delay:
            self.angle=(self.angle+direction)%8
            self.aim_delay=self.AIM_INTERVAL
        if jump:
            a=self.angle*math.tau/8
            native.launch(self.SPEED*math.sin(a),-self.SPEED*math.cos(a))
            self.blocked.add(self.active.slot)
            self.active=None;self.cooldown=self.REENTRY_DELAY
        return True

    def draw(self,image,cx,cy):
        if self.sprite is None:return
        from PIL import ImageDraw
        s,a=self.sprite
        for row in self.rows:
            if not (-64<=row.x-cx<=image.width+64 and -64<=row.y-cy<=image.height+64):continue
            angle=self.angle if row is self.active else row.angle
            # Use original resource frame; direction mapping awaits verification.
            f=a.frames[0];im=s.image(f,1)
            if im.width and im.height:
                image.alpha_composite(im,(round(row.x)-cx+f.pivot[0],round(row.y)-cy+f.pivot[1]))
            if row is self.active:
                t=angle*math.tau/8
                x,y=row.x-cx,row.y-cy
                ImageDraw.Draw(image).line((x,y,x+30*math.sin(t),y-30*math.cos(t)),fill='white',width=2)
