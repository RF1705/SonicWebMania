"""Hydrocity water preview, using original placements and related Mania rules."""
import math
import struct
from export_aiz import md5, words


def load_sprites(pack):
    from sprite_animation import SpriteFile
    return SpriteFile(pack,'3K_Global/Water.bin')


class WaterState:
    AIR=1800
    COUNTDOWN_START=1080
    BUBBLE_SPEED=0x8800/65536

    def __init__(self,pack,rows,dry_level=None):
        self.pools=[];self.sources=[];self.triggers=[];levels=[]
        for slot,fx,fy,values in rows:
            def raw(name):
                k=md5(name)
                return values[k] if k in values else values[words(k)]
            def field(name):return int.from_bytes(raw(name),'little')
            def vector(name):return tuple(v/65536 for v in struct.unpack('<ii',raw(name)))
            if field('filter')!=255:continue
            x,y=fx/65536,fy/65536;kind=field('type')
            w,h=vector('size')
            if kind==0:levels.append(y)
            elif kind==1:
                if w<=0 or h<=0:raise ValueError('Invalid water pool')
                self.pools.append((slot,x-w/2,y-h/2,x+w/2,y+h/2))
            elif kind==2:self.sources.append((slot,x,y))
            elif kind==3:
                if w<=0 or h<=0 or not field('speed') or field('buttonTag') or field('destroyOnTrigger'):
                    raise ValueError('Unsupported water height trigger')
                self.triggers.append((slot,x,y,w/2,h/2,*vector('height'),field('speed')/2))
            else:raise ValueError('Unsupported water entity')
        if len(levels)>1 or (not levels and dry_level is None):raise ValueError('Expected one global water level')
        if dry_level is not None and not math.isfinite(dry_level):raise ValueError('Invalid dry level')
        self.initial_level=levels[0] if levels else dry_level
        self.sprites=load_sprites(pack)
        self.reset()

    def reset(self):
        self.level=self.target=self.initial_level;self.rate=0
        self.clock=self.elapsed=0;self.underwater=False;self.transition=None
        self.bubbles=[];self.splashes=[]
        self.timers={slot:0 for slot,_,_ in self.sources}

    def surface_at(self,x,y):
        surfaces=[top for _,left,top,right,bottom in self.pools if left<=x<right and top<y<bottom]
        if y>self.level:surfaces.append(self.level)
        return min(surfaces) if surfaces else None

    @property
    def air(self):return max(0,self.AIR-self.elapsed)

    @property
    def countdown(self):
        if self.underwater and self.COUNTDOWN_START<=self.elapsed<self.AIR:
            return 5-(self.elapsed-self.COUNTDOWN_START)//120
        return None

    @staticmethod
    def crossing_velocity(vx,vy,transition):
        """Related Mania entry/exit factors; future native controller hook."""
        if transition=='enter':return vx/2,vy/4
        if transition=='exit' and vy>=-4:return vx,max(-16,vy*2)
        return vx,vy

    def tick(self,x,feet_y,game):
        self.transition=None
        if game.lives<=0 or game.pending==4:return
        self.clock+=1
        center=feet_y-16
        for _,tx,ty,hw,hh,left,right,rate in self.triggers:
            if abs(x-tx)<hw and abs(center-ty)<hh:
                self.target=left if x<=tx else right;self.rate=rate
        delta=self.target-self.level
        self.level+=max(-self.rate,min(self.rate,delta))
        surface=self.surface_at(x,center);wet=surface is not None
        if wet!=self.underwater:
            self.transition='enter' if wet else 'exit'
            if wet:self.splashes.append((x,surface,self.clock))
            self.elapsed=0;self.underwater=wet
        elif wet:self.elapsed+=1
        else:self.elapsed=0
        # Deterministic preview schedule instead of original random bubble bursts.
        for slot,bx,by in self.sources:
            if self.surface_at(bx,by) is None or abs(x-bx)>320 or abs(center-by)>240:continue
            self.timers[slot]+=1;t=self.timers[slot]
            if t%60==0:self.bubbles.append((bx,by-2,0,t%180==0))
        remaining=[]
        for bx,by,age,large in self.bubbles:
            by-=self.BUBBLE_SPEED;age+=1
            px=bx+4*math.sin(age/12)
            if self.surface_at(px,by) is None or abs(x-px)>480 or abs(center-by)>480:continue
            if wet and large and age>=60 and abs(x-px)<=16 and abs(feet_y-18-by)<=16:
                self.elapsed=0;continue
            remaining.append((bx,by,age,large))
        self.bubbles=remaining
        self.splashes=[s for s in self.splashes if self.clock-s[2]<40]
        if wet and self.elapsed>=self.AIR:game.die()

    def observe_native(self,native,game):
        """Advance water once per simulation tick and synchronize native physics."""
        self.tick(*native.state[:2],game)
        if self.transition is not None:native.set_underwater(self.underwater)

    def draw(self,image,cx,cy,px,py,tint_enabled=True):
        from PIL import Image, ImageDraw
        if tint_enabled:
            # Preview tint, not the original indexed water palette.
            mask=Image.new('L',image.size);d=ImageDraw.Draw(mask)
            def region(l,t,r,b):
                l,t=max(0,round(l-cx)),max(0,round(t-cy))
                r,b=min(image.width,round(r-cx)),min(image.height,round(b-cy))
                if l<r and t<b:d.rectangle((l,t,r-1,b-1),fill=84)
            region(cx,self.level,cx+image.width,cy+image.height)
            for _,l,t,r,b in self.pools:region(l,t,r,b)
            tint=Image.new('RGBA',image.size,(24,91,173));tint.putalpha(mask);image.alpha_composite(tint)
        def sprite(name,index,x,y):
            a=self.sprites.animations[name];f=a.frames[index%len(a.frames)];img=self.sprites.image(f,1)
            if img.width and img.height:image.alpha_composite(img,(round(x)-cx+f.pivot[0],round(y)-cy+f.pivot[1]))
        def waves(left,right,top):
            if not cy-16<=top<=cy+image.height+16:return
            start=max(left,cx-32);end=min(right,cx+image.width+32)
            for x in range(math.ceil(start/32)*32,math.ceil(end),32):sprite('Waves',self.clock//10,x,top)
        waves(cx-32,cx+image.width+32,self.level)
        for _,l,t,r,_ in self.pools:
            if t<self.level:waves(l+16,r,t)
        for _,x,y in self.sources:
            if self.surface_at(x,y) is not None and cx-32<=x<=cx+image.width+32 and cy-32<=y<=cy+image.height+32:
                sprite('Bubbler',self.clock//16,x,y)
        for x,y,age,large in self.bubbles:
            name='Large Bubble' if large else 'Small Bubble'
            sprite(name,min(len(self.sprites.animations[name].frames)-1,age//15),x+4*math.sin(age/12),y)
        for x,y,start in self.splashes:sprite('Splash',(self.clock-start)//4,x,y)
        if self.countdown is not None:
            name=f'Countdown {self.countdown}'
            sprite(name,(self.elapsed-self.COUNTDOWN_START)%120//8,px,py-48)
