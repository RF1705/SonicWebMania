"""Experimental HCZ2 ScrewMobile with original trigger data and boss resources."""
from dataclasses import dataclass
import math
import struct
from export_aiz import md5, words
from sprite_animation import SpriteFile


@dataclass(frozen=True)
class Arena:
    slot: int
    trigger_x: float
    trigger_y: float
    half_width: float
    half_height: float
    x: int
    water: int
    capsule: int


def load_arenas(stage):
    if stage.FOLDER!='3K_HCZ2':raise ValueError('ScrewMobile requires HCZ2')
    # Static coordinate pairs in Origins at RVAs 0x14bc4c..0x14bc61.
    anchors=((17104,2016),(18272,864))
    triggers=sorted(stage.entities['GenericTrigger'])
    capsules=sorted(stage.entities['Capsule'])
    if len(triggers)!=2 or len(capsules)!=2:raise ValueError('Unexpected HCZ2 arena data')
    rows=[]
    for (slot,x,y,values),(cx,water),(capsule,_,cy,_) in zip(triggers,anchors,capsules):
        def raw(name):
            k=md5(name);return values[k] if k in values else values[words(k)]
        w,h=struct.unpack('<ii',raw('size'))
        if raw('filter')!=b'\xff' or raw('triggerID')!=b'\x01' or w<=0 or h<=0 or cy/65536!=water:
            raise ValueError('Unexpected HCZ2 trigger or capsule')
        rows.append(Arena(slot,x/65536,y/65536,w/131072,h/131072,cx,water,capsule))
    return rows


class ScrewMobile:
    NAME='SCREWMOBILE'
    HIT_POINTS=8  # 0x14c209, decrement 0x14c63e
    HIT_DELAY=32  # 0x14c6a0
    REWARD=1000   # 0x14c7e3
    PERIOD=240    # Preview attack schedule, not recovered from EXE.
    def __init__(self,pack,stage):
        self.arenas=load_arenas(stage)
        self.sprites=SpriteFile(pack,'3K_HCZ/Boss.bin')
        self.mobile=SpriteFile(pack,'3K_Eggman/EggMobile.bin')
        self.pilot=SpriteFile(pack,'3K_Eggman/Eggman.bin')
        self.reset()

    def reset(self):
        self.arena=None;self.active=False;self.defeated=False
        self.hp=self.HIT_POINTS;self.age=self.cooldown=self.explosion=0
        self.x=self.y=0;self.bounce=0;self.touching=False
        self.bombs=[];self.plumes=[];self.phase='entry'

    def vortex(self,x,y,underwater):
        # A local rising water column can lift the player toward the mobile.
        # Preview velocity and capture bounds, not original player state logic.
        if not self.active or self.defeated:return None
        center=y-16
        for bx,by,age in self.plumes:
            if abs(x-bx)<24 and by-112<center<by+24:
                return max(-2,min(2,(bx-x)/8)),-5.0
        if self.phase=='spin' and abs(x-self.x)<24 and self.y+24<center<self.arena.water+72:
            return max(-2,min(2,(self.x-x)/8)),-4.0
        return None

    def tick(self,x,y,attacking,g):
        self.bounce=0
        if g.lives<=0 or g.pending==4:return
        if self.defeated:
            self.explosion=max(0,self.explosion-1);return
        if not self.active:
            for a in self.arenas:
                if a.slot in g.defeated:continue
                if abs(x-a.trigger_x)<a.half_width and abs(y-16-a.trigger_y)<a.half_height:
                    self.arena=a;self.active=True;self.x=a.x;self.y=a.water-192;break
            if not self.active:return
        a=self.arena;self.age+=1;self.cooldown=max(0,self.cooldown-1)
        if self.phase=='entry':
            self.y=min(a.water-64,self.y+2)
            if self.y<a.water-64:return
            self.phase='bomb'
        else:
            t=(self.age-64)%self.PERIOD
            self.phase='spin' if 120<=t<210 else 'bomb'
            self.x=a.x+96*math.sin(t*math.tau/self.PERIOD)
            self.y=a.water-64+8*math.sin(t*math.tau/120)
            if self.phase=='bomb' and t in (30,90,225):
                self.bombs.append([self.x,self.y+22,1.0,0])
        remaining=[]
        self.plumes=[(bx,by,age+1) for bx,by,age in self.plumes if age<89]
        for bx,by,vy,age in self.bombs:
            by+=vy;vy=min(5,vy+0.125);age+=1
            if abs(x-bx)<18 and y>by-8 and y-24<by+8:
                g.hurt(-1 if x<bx else 1)
            if by>=a.water+24:self.plumes.append((bx,a.water,0))
            elif age<180:remaining.append([bx,by,vy,age])
        self.bombs=remaining
        if g.pending:return
        body=abs(x-self.x)<28 and y>self.y-28 and y-24<self.y+16
        if body:
            if attacking or g.invincible:
                if not self.cooldown and not self.touching:
                    self.hp-=1;self.cooldown=self.HIT_DELAY;self.bounce=-1 if x<self.x else 1
                    if not self.hp:
                        self.defeated=True;self.explosion=48;g.defeated.add(a.slot);g.score+=self.REWARD
                        self.bombs.clear();self.plumes.clear()
            else:g.hurt(-1 if x<self.x else 1)
        self.touching=body

    def draw(self,image,cx,cy):
        if not self.active:return
        def draw(s,name,i,x,y):
            f=s.animations[name].frames[i%len(s.animations[name].frames)];im=s.image(f,1)
            if im.width and im.height:image.alpha_composite(im,(round(x)-cx+f.pivot[0],round(y)-cy+f.pivot[1]))
        if self.defeated:
            if self.explosion:
                t=48-self.explosion
                for i,dx in enumerate((-1,1)):
                    draw(self.mobile,'Debris',i,self.x+dx*t,self.y+t*t/64)
                draw(self.sprites,'DepthChargeExplosion',t//4,self.x,self.y)
            return
        if self.cooldown%2==0:
            draw(self.mobile,'EggMobiles',0,self.x,self.y)
            draw(self.pilot,'RideHurt' if self.cooldown else 'RideIdle',self.age//20,self.x,self.y)
            draw(self.mobile,'Cockpits',0,self.x,self.y)
            draw(self.sprites,'DepthChargeLauncher',0,self.x,self.y)
            draw(self.sprites,'PropellerConnection',0,self.x,self.y)
            draw(self.sprites,'Propeller',self.age//2,self.x,self.y)
        for bx,by,vy,age in self.bombs:draw(self.sprites,'DepthCharge',age//6,bx,by)
        for bx,by,age in self.plumes:
            draw(self.sprites,'DepthChargeExplosion',min(5,age//3),bx,by)
            for dy in (0,-32,-64):draw(self.sprites,'TornadoMid',age//3,bx,by+dy)
            draw(self.sprites,'Tornado Cap',age//4,bx,by-96)
        if self.phase=='spin':
            for dy in range(round(self.y+40),self.arena.water+16,32):
                draw(self.sprites,'TornadoMid',self.age//3,self.x,dy+32)
