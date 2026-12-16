"""Experimental AIZ2 end boss. Original placements, sprites and verified hit constants."""
import math
import struct
from export_aiz import Reader, md5, words
from sprite_animation import SpriteFile


def load_flame_arena(pack):
    r=Reader(pack.read('Data/Stages/3K_AIZ2/Scene1.bin'),b'SCN\0')
    r.take(16);r.take(r.u8()+1)
    for _ in range(r.u8()):
        r.u8();r.string();r.take(10);r.take(r.u16()*6);r.compressed();r.compressed()
    sizes={0:1,1:2,2:4,3:1,4:2,5:4,6:4,7:4,9:8,10:4,11:4}
    names={h:n for n in ('FlameMobile','BossBridge') for h in (md5(n),words(md5(n)))}
    bosses=[];bridges=[]
    for _ in range(r.u8()):
        key,n=r.take(16),r.u8()
        if not n:raise ValueError('Invalid object schema')
        fields=[(r.take(16),r.u8()) for _ in range(n-1)]
        for _ in range(r.u16()):
            slot,x,y=struct.unpack('<Hii',r.take(10))
            values={k:r.take(r.u16()*2 if t==8 else sizes[t]) for k,t in fields}
            if key not in names:continue
            def field(k):return int.from_bytes(values[k] if k in values else values[words(k)],'little')
            if field(md5('filter'))!=255:continue
            row=(slot,x/65536,y/65536)
            if names[key]=='FlameMobile':bosses.append(row)
            else:bridges.append((*row,field(bytes.fromhex('dcf3e36ee8115282aad46485cab6a4be'))))
    if r.pos!=len(r.data) or len({v[0] for v in bosses+bridges})!=len(bosses)+len(bridges):
        raise ValueError('Invalid FlameMobile arena data')
    return bosses,bridges


class FlameMobile:
    # Origins build: initialization RVA 0x272fde; hit test 0x271f75..0x271fa9;
    # reward 0x271fe7; cooldown 0x27221c. Other behavior is preview-only.
    HIT_POINTS=8
    HIT_DELAY=32
    REWARD=1000
    HALF_BOX=24
    ATTACKS=('Angled','Down','Forward')

    def __init__(self,pack):
        self.placements,self.bridges=load_flame_arena(pack)
        self.sprites=SpriteFile(pack,'3K_AIZ/FlameMobile.bin')
        self.explosions=SpriteFile(pack,'3K_AIZ/FireBreath.bin')
        self.reset()

    def reset(self):
        self.active=None;self.hp=self.HIT_POINTS
        self.age=self.cooldown=self.explosion=0
        self.defeated=False;self.touching=False;self.shots=[]
        self.x=self.y=0;self.facing=-1;self.attack='Angled'

    def tick(self,x,y,attacking,g,enabled=True):
        if g.lives<=0 or g.pending==4 or not enabled:return 0
        if self.defeated:
            self.explosion=max(0,self.explosion-1)
            return 0
        if self.active is None:
            candidates=[p for p in self.placements if abs(x-p[1])<=192 and abs(y-p[2])<=128 and p[0] not in g.defeated]
            if not candidates:return 0
            self.active=min(candidates,key=lambda p:abs(y-p[2]))
        slot,ox,oy=self.active
        self.age+=1;self.cooldown=max(0,self.cooldown-1)
        # The original init shifts x by 32. The patrol around that anchor
        # and the subsequent attack scheduler are not recovered state code.
        self.x=ox+32+48*math.sin(self.age*math.tau/180)
        self.y=oy+10*math.sin(self.age*math.tau/120)
        self.facing=1 if x>=self.x else -1
        phase=(self.age-1)%120
        self.attack=self.ATTACKS[((self.age-1)//120)%len(self.ATTACKS)]
        contact=abs(x-self.x)<self.HALF_BOX+8 and y>self.y-self.HALF_BOX and y-24<self.y+self.HALF_BOX
        bounce=0
        if contact:
            if attacking or g.invincible:
                if not self.cooldown and not self.touching:
                    self.hp-=1;self.cooldown=self.HIT_DELAY
                    bounce=-1 if x<self.x else 1
                    if not self.hp:
                        self.defeated=True;self.explosion=48;self.shots.clear()
                        g.defeated.add(slot);g.score+=self.REWARD
            else:g.hurt(-1 if x<self.x else 1)
        self.touching=contact
        if self.defeated or g.pending==4:return bounce
        # Pair of shots; direction and initial +/-3px/frame diagonal and
        # 3px/frame downward speeds follow the inspected launch callback.
        # The forward shot, lifetime and schedule are preview choices.
        if phase in (5,55):
            if self.attack=='Down':vx,vy=0,3
            elif self.attack=='Angled':vx,vy=3*self.facing,3
            else:vx,vy=4*self.facing,0
            self.shots.append([self.attack,self.x+20*self.facing,self.y+16,vx,vy,0,self.facing])
        remaining=[]
        for kind,sx,sy,vx,vy,age,face in self.shots:
            sx+=vx;sy+=vy;age+=1
            if abs(x-sx)<20 and y>sy-12 and y-24<sy+12:
                # Shield IDs are not independently decoded here; use the
                # common damage path, not a guessed flame-shield ID.
                g.hurt(-1 if x<sx else 1)
            elif age<96:remaining.append([kind,sx,sy,vx,vy,age,face])
        self.shots=remaining
        return bounce

    def draw(self,image,cx,cy):
        if self.active is None:return
        def draw(sprites,name,index,x,y,facing=1):
            f=sprites.animations[name].frames[index];img=sprites.image(f,facing)
            if not img.width or not img.height:return
            px,py=f.pivot
            if facing<0:px=-px-img.width
            image.alpha_composite(img,(round(x)-cx+px,round(y)-cy+py))
        if self.defeated:
            if self.explosion:draw(self.explosions,'FullExplosion',min(7,(48-self.explosion)//6),self.x,self.y)
            return
        if self.cooldown%2==0:
            # Original drawing offsets: cannon origins x +/-20, y -4.
            # Frame 3 is the final body/cannon frame of the entry sequence.
            draw(self.sprites,'Cannon',3,self.x-20,self.y-4,self.facing)
            draw(self.sprites,'Body',3,self.x,self.y,self.facing)
            draw(self.sprites,'Cannon',3,self.x+20,self.y-4,self.facing)
        for kind,x,y,_,_,age,face in self.shots:
            draw(self.sprites,'Fire'+kind,age//2%4,x,y,face)
