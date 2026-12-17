"""Opt-in Launch Base Badnik behavior previews."""
from dataclasses import dataclass
import json
import math
from lbz_spikes import contact


@dataclass(frozen=True)
class Enemy:
    slot: int
    family: str
    x: float
    y: float
    plane: int=0
    facing: int=1
    travel: float=48
    phase: int=0

    def __post_init__(self):
        if type(self.slot) is not int or self.slot<0 or self.family not in ('snail','orb','ribot','corkey') or type(self.plane) is not int or self.plane not in (0,1) or type(self.facing) is not int or self.facing not in (-1,1):
            raise ValueError('Invalid Launch Base enemy')
        if not all(math.isfinite(v) for v in (self.x,self.y,self.travel)) or not 8<=self.travel<=128 or type(self.phase) is not int or not 0<=self.phase<120:
            raise ValueError('Invalid enemy geometry or phase')


class Enemies:
    MAX_SHOTS=128

    def __init__(self,rows=(),sprites=None,width=4096,height=2048):
        self.rows=tuple(rows);self.sprites=sprites or {}
        self.width=width;self.height=height
        if len(self.rows)>256 or len({r.slot for r in self.rows})!=len(self.rows):
            raise ValueError('Invalid or duplicate enemy placement')
        self.reset()

    @classmethod
    def load(cls,stage,path):
        from mgz_wheels import field
        from sprite_animation import SpriteFile
        specs=json.loads(path.read_text(encoding='utf-8')).get(stage.FOLDER+'/'+stage.scene_id,[])
        slots={}
        for name,family in (('SnailBlaster','snail'),('SnaleBlaster','snail'),('Orbinaut','orb'),('Ribot','ribot'),('Corkey','corkey'),('Corkery','corkey')):
            for slot,x,y,values in stage.entities.get(name,[]):
                if field(values,'filter')==255:slots[slot]=(family,x/65536,y/65536)
        rows=[];sprites={};cache={}
        for spec in specs:
            slot=spec['slot']
            if slot not in slots:raise ValueError('Unknown Launch Base enemy slot')
            r=Enemy(slot,*slots[slot],**{k:spec[k] for k in ('plane','facing','travel','phase') if k in spec})
            mx=r.travel+32 if r.family in ('orb','corkey') else 32
            my=r.travel+16 if r.family=='snail' else 40
            if r.x-mx<0 or r.x+mx>=stage.width or r.y-my<0 or r.y+my>=stage.height:
                raise ValueError('Enemy travel outside stage')
            resource=spec['sprite']
            if resource not in cache:cache[resource]=SpriteFile(stage.pack,resource)
            sprite=cache[resource];animations={}
            for key in (('body','open','shot') if r.family=='snail' else ('body','warning','fire') if r.family=='corkey' else ('body','weight')):
                anim=sprite.animations[spec[key]]
                if not anim.frames or any(f.rect[2]<=f.rect[0] or f.rect[3]<=f.rect[1] for f in anim.frames):
                    raise ValueError('Missing visible Launch Base enemy frames')
                animations[key]=anim
            sprites[slot]=(sprite,animations);rows.append(r)
        return cls(rows,sprites,stage.width,stage.height)

    def reset(self):
        self.states={r.slot:dict(x=r.x,y=r.y,age=r.phase,facing=r.facing,beam=None) for r in self.rows}
        self.shots=[]

    @staticmethod
    def weights(r,s):
        if r.family=='orb':
            return [(s['x']+24*math.cos(s['age']*math.tau/48+i*math.tau/4),s['y']+24*math.sin(s['age']*math.tau/48+i*math.tau/4)) for i in range(4)]
        if r.family=='ribot':
            swing=math.sin(s['age']*math.tau/80)*math.pi/2
            return [(s['x']+side*(12+24*math.sin(abs(swing))),s['y']+24*math.cos(swing)) for side in (-1,1)]
        return []

    @staticmethod
    def exposed(r,s):
        return r.family in ('ribot','corkey') or (r.family=='snail' and 60<=s['age']%120<96)

    def beam_floor(self,native,r,s):
        # The probe accepts intervals up to 64 pixels. Query in order so
        # the first solid floor terminates the beam, not a lower surface.
        x=math.floor(s['x']);top=max(0,math.ceil(s['y']+12))
        end=min(self.height-1,top+256)
        while top<=end:
            bottom=min(top+64,end)
            floor=native.hazard_floor(x,top,bottom,r.plane)
            if floor is not None:return floor
            top=bottom+1
        return end

    @staticmethod
    def beam_hit(before,after,x,top,bottom):
        if bottom<=top:return False
        # Sweep the player's foot, with a 24 px body and 8 px half-width.
        enter,leave=0.,1.
        for a,b,lo,hi in zip(before,after,(x-12,top),(x+12,bottom+24)):
            delta=b-a
            if not delta:
                if not lo<=a<=hi:return False
                continue
            t0,t1=sorted(((lo-a)/delta,(hi-a)/delta))
            enter=max(enter,t0);leave=min(leave,t1)
            if enter>leave:return False
        return True

    def tick(self,native,before,game,attacking=False,before_plane=None):
        if game.lives<=0 or game.pending:return None
        x,y=native.state[:2];after=(x,y);plane=native.plane
        same=before_plane in (None,plane)
        start=before if same else after
        def hit(old,new):
            return contact(start,after,old if same else new,new) is not None
        def hurt(px):
            game.hurt(-1 if x<px else 1)
        remaining=[]
        for slot,pl,px,py,vx,vy,age in self.shots:
            old=(px,py);px+=vx;py+=vy;age+=1
            if age>=100 or not 0<=px<self.width or not 0<=py<self.height:continue
            if pl==plane and not game.pending and hit(old,(px,py)):
                hurt(px);continue
            remaining.append((slot,pl,px,py,vx,vy,age))
        self.shots=remaining
        if game.pending:return None
        for r in self.rows:
            if r.family=='corkey':self.states[r.slot]['beam']=None
        for r in self.rows:
            if r.slot in game.defeated or r.plane!=plane or abs(x-r.x)>256 or abs(y-r.y)>(320 if r.family=='corkey' else 224):continue
            s=self.states[r.slot];old=(s['x'],s['y']);old_weights=self.weights(r,s)
            s['age']+=1
            if r.family=='snail':
                if not self.exposed(r,s):
                    ny=s['y']+s['facing']*.5
                    if abs(ny-r.y)>r.travel:s['facing']*=-1
                    else:s['y']=ny
                if s['age']%120==76 and len(self.shots)<=self.MAX_SHOTS-2:
                    for vy in (-2.5,2.5):
                        self.shots.append((r.slot,plane,s['x']+r.facing*12,s['y'],r.facing*2.5,vy,0))
            elif r.family=='corkey':
                phase=s['age']%120
                if phase<60 or phase>=96:
                    nx=s['x']+s['facing']*1.25
                    if abs(nx-r.x)>r.travel:s['facing']*=-1
                    else:s['x']=nx
                elif phase>=76:
                    top=s['y']+12
                    s['beam']=(top,self.beam_floor(native,r,s))
            elif r.family=='orb' and same and math.hypot(x-start[0],y-start[1])>.05:
                dx=x-s['x']
                s['x']=max(r.x-r.travel,min(r.x+r.travel,s['x']+max(-1.,min(1.,dx))))
            new=(s['x'],s['y'])
            body=hit(old,new)
            if body and (game.invincible or (attacking and self.exposed(r,s))):
                # Ribot's weights take priority unless invincible.
                if game.invincible or not any(hit(a,b) for a,b in zip(old_weights,self.weights(r,s))):
                    game.defeated.add(r.slot);game.score+=100
                    return (native.vx,-5) if not native.state[2] else None
            if not game.invincible:
                if s['beam'] is not None and self.beam_hit(start,after,s['x'],*s['beam']):
                    hurt(s['x'])
                    if game.pending:return None
                for a,b in zip(old_weights,self.weights(r,s)):
                    if hit(a,b):
                        hurt(b[0]);break
                else:
                    if body:hurt(s['x'])
                if game.pending:return None
        return None

    def draw(self,image,cx,cy,game,plane):
        def draw(slot,key,x,y,age,facing=1):
            if slot not in self.sprites:return
            sprite,animations=self.sprites[slot];anim=animations[key]
            f=anim.frames[(age//5)%len(anim.frames)]
            im=sprite.image(f,facing);px,py=f.pivot
            if facing<0:px=-px-im.width
            dx,dy=round(x)-cx+px,round(y)-cy+py
            if -im.width<dx<image.width and -im.height<dy<image.height:image.alpha_composite(im,(dx,dy))
        for r in self.rows:
            if r.slot in game.defeated or r.plane!=plane:continue
            s=self.states[r.slot];age=s['age']
            key='open' if r.family=='snail' and self.exposed(r,s) else 'body'
            if r.family=='corkey':
                phase=age%120
                if s['beam'] is not None:
                    from PIL import ImageDraw
                    top,bottom=s['beam'];px=round(s['x'])-cx
                    if bottom>top:
                        d=ImageDraw.Draw(image)
                        d.rectangle((px-3,round(top)-cy,px+3,round(bottom)-cy),fill='#f97050')
                        d.line((px,round(top)-cy,px,round(bottom)-cy),fill='#fff9ce',width=2)
                    key='fire'
                elif 60<=phase<76:key='warning'
            draw(r.slot,key,s['x'],s['y'],age,s['facing'] if r.family=='corkey' else r.facing)
            for x,y in self.weights(r,s):draw(r.slot,'weight',x,y,age)
        for slot,pl,x,y,vx,vy,age in self.shots:
            if pl==plane:draw(slot,'shot',x,y,age)
