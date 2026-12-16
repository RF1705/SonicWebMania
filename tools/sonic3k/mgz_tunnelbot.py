"""Experimental Tunnelbot arena and attack cycle; no original timing claim."""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Arena:
    slot: int
    x: float
    y: float

    def __post_init__(self):
        if type(self.slot) is not int or self.slot<0 or not all(math.isfinite(v) for v in (self.x,self.y)):
            raise ValueError('Invalid Tunnelbot arena')


class Tunnelbot:
    HP=6
    COOLDOWN=32
    REWARD=1000
    PERIOD=240

    def __init__(self,arena,sprite):
        self.arena=arena
        self.sprite=sprite
        self.reset()

    def reset(self):
        self.active=False;self.defeated=False;self.hp=self.HP
        self.age=self.cooldown=self.explosion=0
        self.touching=False;self.debris=[]
        self.x=self.arena.x;self.y=self.arena.y-120
        self.phase='hidden';self.quake=False

    @classmethod
    def from_pack(cls,pack,act):
        if act!='1':return None
        from mgz_wheels import scene_rows,field
        from sprite_animation import SpriteFile
        # These registry/resource candidates require verification against the local archive.
        names=('Tunnelbot','TunnelBot','DrillBot','Drillbot')
        rows=[]
        for slot,(name,x,y,values) in scene_rows(pack,act,extra_names=names).items():
            if name in names and field(values,'filter')==255:rows.append((slot,name,x,y))
        # Never choose an earlier scripted appearance as the arena by guesswork.
        if len(rows)!=1:return None
        slot,name,x,y=rows[0]
        for candidate in (name,*(n for n in names if n!=name)):
            path='3K_MGZ/'+candidate+'.bin'
            try: sprite=SpriteFile(pack,path)
            except KeyError:continue
            if any(a.frames for a in sprite.animations.values()):return cls(Arena(slot,x,y),sprite)
        return None

    def tick(self,x,y,attacking,g):
        self.quake=False
        if g.lives<=0 or g.pending==4:return
        if self.defeated:
            self.explosion=max(0,self.explosion-1);return
        a=self.arena
        if not self.active:
            if a.slot in g.defeated or abs(x-a.x)>96 or abs(y-a.y)>96:return
            self.active=True
        self.age+=1;self.cooldown=max(0,self.cooldown-1)
        t=(self.age-1)%self.PERIOD
        self.x=a.x+48*math.sin(self.age*math.tau/self.PERIOD)
        if t<40:
            self.phase='ceiling_drill';self.y=a.y-120+2*t
            if t==0:self.quake=True
        elif t<80:
            self.phase='upper_exposed';self.y=a.y-40
        elif t<120:
            self.phase='retreat';self.y=a.y-40-2*(t-80)
        elif t<160:
            self.phase='floor_drill';self.y=a.y+120-2*(t-120)
            if t==120:self.quake=True
        elif t<200:
            self.phase='lower_exposed';self.y=a.y+40
        else:
            self.phase='retreat';self.y=a.y+40+2*(t-200)
        # Debris is a separate preview hazard during the overhead drilling pass.
        if t<40 and t%10==0:
            self.debris.append([self.x+(t%30-15),a.y-112,0.0])
        body=abs(x-self.x)<28 and y>self.y-18 and y-24<self.y+18
        exposed=self.phase in ('upper_exposed','lower_exposed')
        if body:
            if exposed and (attacking or g.invincible):
                if not self.cooldown and not self.touching:
                    self.hp-=1;self.cooldown=self.COOLDOWN
                    if not self.hp:
                        self.defeated=True;self.explosion=48;self.debris=[]
                        g.defeated.add(a.slot);g.score+=self.REWARD
            else:g.hurt(-1 if x<self.x else 1)
        self.touching=body
        if self.defeated:return
        debris=[]
        for px,py,vy in self.debris:
            vy+=.18;py+=vy
            if abs(x-px)<13 and y>py-5 and y-24<py+5:g.hurt(-1 if x<px else 1)
            elif py<a.y+128:debris.append([px,py,vy])
        self.debris=debris

    def draw(self,image,cx,cy):
        if not self.active or (self.defeated and not self.explosion):return
        from PIL import ImageDraw
        options=[a for a in self.sprite.animations.values() if a.frames]
        anim=self.sprite.animations.get('Main')
        if anim is None or not anim.frames:anim=options[0]
        if self.cooldown%2==0 or self.defeated:
            f=anim.frames[(self.age//5)%len(anim.frames)]
            im=self.sprite.image(f,1)
            if im.width and im.height:image.alpha_composite(im,(round(self.x)-cx+f.pivot[0],round(self.y)-cy+f.pivot[1]))
        draw=ImageDraw.Draw(image)
        for x,y,_ in self.debris:
            draw.rectangle((round(x)-cx-3,round(y)-cy-3,round(x)-cx+3,round(y)-cy+3),fill='#b49b72')
        if self.defeated:
            t=48-self.explosion
            for i in range(6):
                a=i*math.tau/6
                x=self.x-cx+math.cos(a)*t;y=self.y-cy+math.sin(a)*t
                draw.ellipse((x-3,y-3,x+3,y+3),fill='#ffb844')
