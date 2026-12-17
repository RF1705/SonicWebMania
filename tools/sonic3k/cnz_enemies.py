"""Experimental Carnival Night enemies, not original AI reconstruction."""
from dataclasses import dataclass
import math

FAMILIES={'Clamer':'clam','ClamerBot':'clam','Batbot':'bat','BatBot':'bat','Sparkle':'spark','Blaster':'spark','Blastoid':'spark'}


@dataclass(frozen=True)
class Enemy:
    slot: int
    name: str
    x: float
    y: float
    facing: int=1

    def __post_init__(self):
        if self.name not in FAMILIES or self.facing not in (-1,1):
            raise ValueError('Invalid CNZ enemy')
        if not math.isfinite(self.x) or not math.isfinite(self.y):
            raise ValueError('Invalid CNZ enemy position')


class Enemies:
    def __init__(self,rows,sprites):
        self.missing=tuple(sorted({r.name for r in rows if r.name not in sprites}))
        self.rows=tuple(r for r in rows if r.name in sprites)
        self.sprites=sprites
        # Only use a projectile animation with visible frames. A generic
        # body animation must never be mistaken for an armed projectile.
        self.projectiles={}
        for name,sprite in sprites.items():
            names=('Spikeball','Spike Ball','SpikeBall','Projectile','Shot','Bullet') if FAMILIES.get(name)=='clam' else ('Spark','Sparks','Electricity','Projectile','Energy Ball')
            animations=getattr(sprite,'animations',{})
            for n in names:
                a=animations.get(n)
                if a and a.frames and all(f.rect[2]>f.rect[0] and f.rect[3]>f.rect[1] for f in a.frames):
                    self.projectiles[name]=a
                    break
        self.reset()

    @classmethod
    def from_stage(cls,stage):
        from mgz_wheels import field
        from sprite_animation import SpriteFile
        rows=[];sprites={}
        for name,family in FAMILIES.items():
            placements=stage.entities.get(name,[])
            if not placements:continue
            for slot,x,y,v in placements:
                if field(v,'filter')!=255:continue
                try:facing=1 if field(v,'direction') else -1
                except KeyError:facing=1
                rows.append(Enemy(slot,name,x/65536,y/65536,facing))
            for candidate in (name,*(n for n,f in FAMILIES.items() if f==family and n!=name)):
                try:s=SpriteFile(stage.pack,'3K_CNZ/'+candidate+'.bin')
                except KeyError:continue
                if any(a.frames for a in s.animations.values()):
                    sprites[name]=s
                    break
        return cls(rows,sprites)

    def reset(self):
        self.ages={r.slot:0 for r in self.rows}
        self.shots=[]

    @staticmethod
    def pose(row,age):
        if FAMILIES[row.name]=='clam':
            return row.x,row.y,40<=age%120<88
        if FAMILIES[row.name]=='spark':
            # Without verified floor/ceiling links, retain the original anchor.
            return row.x,row.y,not 48<=age%120<72
        t=age%120
        # Preview swoop, then return to the original anchor.
        f=math.sin(math.pi*t/120)
        return row.x+row.facing*80*f,row.y+48*f,True

    @staticmethod
    def touches(x,y,px,py,hw=12,hh=12):
        return abs(x-px)<hw+8 and y>py-hh and y-24<py+hh

    def tick(self,x,y,attacking,g,rolling=False):
        if g.lives<=0 or g.pending:return
        remaining=[]
        for name,px,py,vx,vy,age in self.shots:
            px+=vx;py+=vy;age+=1
            if age>=96:continue
            if self.touches(x,y,px,py,6,6):
                g.hurt(-1 if x<px else 1)
            else:remaining.append((name,px,py,vx,vy,age))
        self.shots=remaining
        if g.pending:return
        for row in self.rows:
            if row.slot in g.defeated or abs(x-row.x)>240 or abs(y-row.y)>176:continue
            self.ages[row.slot]+=1
            age=self.ages[row.slot]
            px,py,open_=self.pose(row,age)
            family=FAMILIES[row.name]
            if row.name in self.projectiles:
                if family=='clam' and age%120==56:
                    self.shots.append((row.name,px+row.facing*16,py-4,row.facing*3,0,0))
                elif family=='spark' and age%120==48:
                    for side in (-1,1):
                        self.shots.append((row.name,px+side*14,py-12,side*2.5,-2.5,0))
            if self.touches(x,y,px,py):
                if g.invincible or (attacking and (open_ or (FAMILIES[row.name]=='clam' and rolling))):
                    g.defeated.add(row.slot);g.score+=100
                elif FAMILIES[row.name]=='clam' and not open_ and attacking:
                    return (-5 if x<px else 5,-8)
                else:g.hurt(-1 if x<px else 1)
            if g.pending:return
        # Shot trajectories and timings are preview approximations.

    def draw(self,image,cx,cy,g):
        for row in self.rows:
            if row.slot in g.defeated:continue
            age=self.ages[row.slot]
            x,y,open_=self.pose(row,age)
            if not (-64<=x-cx<=image.width+64 and -64<=y-cy<=image.height+64):continue
            sprite=self.sprites[row.name]
            if FAMILIES[row.name]=='spark':
                candidates=('Idle','Main') if open_ else ('Electricity','Attack','Main')
            else:candidates=('Open','Attack','Main') if open_ else ('Closed','Idle','Main')
            anim=next((sprite.animations[n] for n in candidates if n in sprite.animations and sprite.animations[n].frames),None)
            if anim is None:anim=next(a for a in sprite.animations.values() if a.frames)
            f=anim.frames[(age//6)%len(anim.frames)]
            im=sprite.image(f,row.facing);px,py=f.pivot
            if row.facing<0:px=-px-im.width
            if im.width and im.height:image.alpha_composite(im,(round(x)-cx+px,round(y)-cy+py))

        for name,x,y,vx,vy,age in self.shots:
            if not (-32<=x-cx<=image.width+32 and -32<=y-cy<=image.height+32):continue
            a=self.projectiles[name];f=a.frames[(age//5)%len(a.frames)]
            im=self.sprites[name].image(f,1)
            image.alpha_composite(im,(round(x)-cx+f.pivot[0],round(y)-cy+f.pivot[1]))
