"""Experimental MGZ enemy encounters using original placements where recognized."""
from dataclasses import dataclass
import math

# Japanese names are candidates for the Origins object registry, not verified
# executable names. Public gameplay references describe the three families.
FAMILIES={'Harisenbo':'bubbles','Bubbles':'bubbles','Togemane':'spiker',
          'Spiker':'spiker','Hopper':'mantis','Kamakiri':'mantis','Mantis':'mantis'}


@dataclass(frozen=True)
class Enemy:
    slot: int
    name: str
    x: float
    y: float
    direction: int = 0


def pose(row,age):
    """Approximate positions and vulnerable intervals at 60 ticks/second."""
    family=FAMILIES[row.name]
    if family=='bubbles':
        phase=age*math.tau/180
        return row.x+24*math.sin(phase),row.y+10*math.sin(phase*2),age%120<60
    if family=='spiker':
        t=age%120
        return row.x,row.y-(12 if 24<=t<84 else 0),24<=t<84
    t=age%96
    return row.x,row.y-32*math.sin(math.pi*t/48) if t<48 else row.y,True


def load(pack,act):
    from mgz_wheels import scene_rows,field
    result=[]
    for slot,(name,x,y,values) in scene_rows(pack,act,extra_names=FAMILIES).items():
        if name not in FAMILIES or field(values,'filter')!=255:continue
        try:direction=field(values,'direction')
        except KeyError:direction=0
        result.append(Enemy(slot,name,x,y,direction))
    return result


class Enemies:
    def __init__(self,rows,sprites):
        self.rows=tuple(rows);self.sprites=sprites
        # No invisible damage for unresolved resources.
        self.missing=sorted({r.name for r in self.rows if r.name not in sprites})
        self.rows=tuple(r for r in self.rows if r.name in sprites)
        self.reset()

    @classmethod
    def from_pack(cls,pack,act):
        from sprite_animation import SpriteFile
        rows=load(pack,act);sprites={}
        for name in sorted({r.name for r in rows}):
            for candidate in (name,*(n for n in FAMILIES if FAMILIES[n]==FAMILIES[name] and n!=name)):
                try:raw=pack.read('Data/Sprites/3K_MGZ/'+candidate+'.bin')
                except KeyError:continue
                if raw[:4]!=b'SPR\0':raise ValueError('Invalid MGZ sprite signature')
                sprite=SpriteFile(pack,'3K_MGZ/'+candidate+'.bin')
                if any(a.frames for a in sprite.animations.values()):
                    sprites[name]=sprite
                    break
        return cls(rows,sprites)

    def reset(self):
        self.ages={r.slot:0 for r in self.rows}

    def tick(self,x,y,attacking,rolling,g):
        if g.lives<=0 or g.pending==4:return
        for row in self.rows:
            if row.slot in g.defeated or abs(x-row.x)>240 or abs(y-row.y)>160:continue
            self.ages[row.slot]+=1
            px,py,vulnerable=pose(row,self.ages[row.slot])
            if abs(x-px)>=20 or y<=py-12 or y-24>=py+12:continue
            family=FAMILIES[row.name]
            if family=='spiker' and not vulnerable:continue # harmless disguise; bounce pending
            if g.invincible or (vulnerable and (rolling if family=='spiker' else attacking)):
                g.defeated.add(row.slot);g.score+=100
            else:g.hurt(-1 if x<px else 1)
            if g.pending==4:return

    def draw(self,image,cx,cy,g):
        for row in self.rows:
            if row.slot in g.defeated:continue
            age=self.ages[row.slot];x,y,vulnerable=pose(row,age)
            if not (-64<=x-cx<=image.width+64 and -64<=y-cy<=image.height+64):continue
            sprite=self.sprites[row.name]
            # Use named animation when available; the exact state mapping is
            # pending local archive inspection.
            options=[a for a in sprite.animations.values() if a.frames]
            anim=sprite.animations.get('Main')
            if anim is None or not anim.frames:anim=options[0]
            frame=anim.frames[(age//8)%len(anim.frames)]
            face=-1 if row.direction==0 else 1
            im=sprite.image(frame,face);px,py=frame.pivot
            if face<0:px=-px-im.width
            if im.width and im.height:image.alpha_composite(im,(round(x)-cx+px,round(y)-cy+py))
