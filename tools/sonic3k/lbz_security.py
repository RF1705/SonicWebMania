"""Opt-in Launch Base alarm sensors and Flybot767 interception preview."""
from dataclasses import dataclass
import json
import math


@dataclass(frozen=True)
class Sensor:
    slot: int
    x: float
    y: float
    plane: int=0
    half_width: float=12
    height: float=32
    range_x: float=160
    interval: int=90

    def __post_init__(self):
        if type(self.slot) is not int or self.slot<0 or type(self.plane) is not int or self.plane not in (0,1):
            raise ValueError('Invalid alarm slot or plane')
        if not all(math.isfinite(v) for v in (self.x,self.y,self.half_width,self.height,self.range_x)) or not 4<=self.half_width<=32 or not 8<=self.height<=96 or not 64<=self.range_x<=256 or type(self.interval) is not int or not 30<=self.interval<=300:
            raise ValueError('Invalid alarm dimensions or interval')

    def crossed(self,before,after):
        # Swept foot position against a sensor expanded by the player hitbox.
        enter,exit_=0.,1.
        for start,end,lo,hi in zip(before,after,(self.x-self.half_width-8,self.y-self.height),(self.x+self.half_width+8,self.y+24)):
            delta=end-start
            if not delta:
                if not lo<=start<=hi:return False
                continue
            t0,t1=sorted(((lo-start)/delta,(hi-start)/delta))
            enter=max(enter,t0);exit_=min(exit_,t1)
            if enter>exit_:return False
        return True


class Security:
    MAX_BOTS=16
    BOT_LIFE=240

    def __init__(self,rows=(),sprites=None,width=4096,height=2048):
        self.rows=tuple(rows);self.sprites=sprites or {}
        self.width=width;self.height=height
        if len(self.rows)>128 or len({r.slot for r in self.rows})!=len(self.rows):
            raise ValueError('Invalid or duplicate alarm placement')
        self.reset()

    @classmethod
    def load(cls,stage,path):
        from mgz_wheels import field
        from sprite_animation import SpriteFile
        specs=json.loads(path.read_text(encoding='utf-8')).get(stage.FOLDER+'/'+stage.scene_id,[])
        slots={}
        for name in ('Alarm','AlarmSensor','LBZAlarm','Flybot767Spawner'):
            for slot,x,y,v in stage.entities.get(name,[]):
                if field(v,'filter')==255:slots[slot]=(x/65536,y/65536)
        rows=[];sprites={};cache={}
        for spec in specs:
            slot=spec['slot']
            if slot not in slots:raise ValueError('Unknown Launch Base alarm slot')
            r=Sensor(slot,*slots[slot],**{k:spec[k] for k in ('plane','half_width','height','range_x','interval') if k in spec})
            if not 0<=r.x<stage.width or not 0<=r.y<stage.height:
                raise ValueError('Alarm outside stage')
            animations={}
            for key,resource,name in (('idle',spec['sprite'],spec['idle']),('alarm',spec['sprite'],spec['alarm']),('bot',spec['bot_sprite'],spec['bot'])):
                if resource not in cache:cache[resource]=SpriteFile(stage.pack,resource)
                sprite=cache[resource];anim=sprite.animations[name]
                if not anim.frames or any(f.rect[2]<=f.rect[0] or f.rect[3]<=f.rect[1] for f in anim.frames):
                    raise ValueError('Missing visible alarm or Flybot frame')
                animations[key]=(sprite,anim)
            rows.append(r);sprites[slot]=animations
        return cls(rows,sprites,stage.width,stage.height)

    def reset(self):
        self.clock=0;self.alarms={r.slot:False for r in self.rows}
        self.cooldowns={r.slot:0 for r in self.rows};self.bots=[];self.plane=0

    @property
    def active(self):
        return any(self.alarms.values())

    def tick(self,native,before,game,attacking=False,before_plane=None):
        self.clock+=1;self.plane=native.plane
        if game.lives<=0 or game.pending:return None
        x,y=native.state[:2]
        for r in self.rows:
            slot=r.slot
            near=self.plane==r.plane and abs(x-r.x)<=r.range_x and abs(y-r.y)<=128
            if not near:
                self.alarms[slot]=False;self.cooldowns[slot]=0
                continue
            start=before if before_plane in (None,self.plane) else (x,y)
            if r.crossed(start,(x,y)):self.alarms[slot]=True
            if not self.alarms[slot]:continue
            self.cooldowns[slot]=max(0,self.cooldowns[slot]-1)
            if not self.cooldowns[slot] and len(self.bots)<self.MAX_BOTS and not any(b['slot']==slot for b in self.bots):
                bx=max(0,min(self.width-1,x+(48 if x<r.x else -48)))
                self.bots.append(dict(slot=slot,plane=r.plane,x=bx,y=max(0,y-100),vx=0.,vy=0.,age=0))
                self.cooldowns[slot]=r.interval
        remaining=[];bounce=None
        for b in self.bots:
            b['age']+=1
            if b['age']>=self.BOT_LIFE or abs(b['x']-x)>320 or abs(b['y']-y)>240:continue
            if b['plane']==self.plane:
                dx=x-b['x'];dy=y-12-b['y'];distance=max(1.,math.hypot(dx,dy))
                b['vx']+=(3.5*dx/distance-b['vx'])*.12
                b['vy']+=(3.5*dy/distance-b['vy'])*.12
            b['x']+=b['vx'];b['y']+=b['vy']
            if not 0<=b['x']<self.width or not 0<=b['y']<self.height:continue
            if b['plane']==self.plane and not game.pending and abs(x-b['x'])<19 and y>=b['y']-10 and y-24<=b['y']+10:
                if attacking or game.invincible:
                    game.score+=100
                    if not native.state[2]:bounce=(native.vx,-5)
                else:game.hurt(-1 if x<b['x'] else 1)
                continue
            remaining.append(b)
        self.bots=remaining
        return bounce if not game.pending else None

    def draw(self,image,cx,cy):
        def draw(slot,key,x,y,age,facing=1):
            if slot not in self.sprites:return
            sprite,anim=self.sprites[slot][key];f=anim.frames[(age//5)%len(anim.frames)]
            im=sprite.image(f,facing);px,py=f.pivot
            if facing<0:px=-px-im.width
            dx,dy=round(x)-cx+px,round(y)-cy+py
            if -im.width<dx<image.width and -im.height<dy<image.height:image.alpha_composite(im,(dx,dy))
        for r in self.rows:
            if r.plane==self.plane:
                key='alarm' if self.alarms[r.slot] and self.clock//6%2==0 else 'idle'
                draw(r.slot,key,r.x,r.y,self.clock)
        for b in self.bots:
            if b['plane']==self.plane:draw(b['slot'],'bot',b['x'],b['y'],b['age'],1 if b['vx']>=0 else -1)
