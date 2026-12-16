"""Experimental AIZ1 monitors, static spikes and Cyclone contacts."""
import struct
from export_aiz import Reader, md5, words
from sprite_animation import SpriteFile
from enemies import Enemies
from meramora import Meramora
from extra_spikes import ExtraSpikes


def load_objects(pack, folder='3K_AIZ1'):
    r = Reader(pack.read('Data/Stages/'+folder+'/Scene1.bin'), b'SCN\0')
    r.take(16); r.take(r.u8()+1)
    for _ in range(r.u8()):
        r.u8(); r.string(); r.take(10); r.take(r.u16()*6)
        r.compressed(); r.compressed()
    sizes = {0:1,1:2,2:4,3:1,4:2,5:4,6:4,7:4,9:8,10:4,11:4}
    names = {h:name for name in ('ItemBox','Spikes','Cyclone') for h in (md5(name),words(md5(name)))}
    result = {name:[] for name in names.values()}
    for _ in range(r.u8()):
        key,n = r.take(16),r.u8()
        if not n: raise ValueError('Invalid object schema')
        fields = [(r.take(16),r.u8()) for _ in range(n-1)]
        for _ in range(r.u16()):
            slot,x,y = struct.unpack('<Hii',r.take(10))
            values = {k:r.take(r.u16()*2 if t==8 else sizes[t]) for k,t in fields}
            if key not in names: continue
            def field(name):
                raw = values.get(md5(name),values.get(words(md5(name))))
                if raw is None: raise ValueError('Missing field: '+name)
                return int.from_bytes(raw,'little')
            if field('filter')!=255: continue
            name=names[key]
            if name=='ItemBox':
                kind=field('type')
                if kind not in (0,1,2,3,4,5,6,7) or any(field(k) for k in ('hidden','isFalling','direction','planeFilter')): continue
                params=(kind,)
            elif name=='Spikes':
                if field('moving') or field('type')!=0 or field('planeFilter') or field('count')!=2: continue
                params=()
            else: params=(field('direction'),)
            result[name].append((slot,x/65536,y/65536,*params))
    if r.pos!=len(r.data): raise ValueError('Invalid scene length')
    return result


class GameState:
    def __init__(self):
        self.rings=0; self.lives=3; self.score=0
        self.shield=0; self.invincible=0; self.speed=0; self.immunity=0
        self.broken=set(); self.defeated=set(); self.collected_count=0
        self.pending=0; self.knock=0

    def tick(self):
        for k in ('invincible','speed','immunity'):
            setattr(self,k,max(0,getattr(self,k)-1))

    def collect(self,total):
        self.rings+=max(0,total-self.collected_count)
        self.collected_count=total

    def powerup(self,slot,kind):
        if slot in self.broken: return
        self.broken.add(slot)
        if kind==0: self.rings+=10
        elif 1<=kind<=4: self.shield=kind
        elif kind==5: self.invincible=1200
        elif kind==6: self.speed=1200
        elif kind==7: self.lives+=1

    def die(self):
        if self.lives<=0 or self.pending==4: return
        self.lives-=1; self.rings=0; self.shield=0; self.invincible=0; self.speed=0
        self.pending=4; self.immunity=120

    def hurt(self,direction):
        if self.invincible or self.immunity or self.lives<=0: return
        if self.shield: self.shield=0
        elif self.rings: self.rings=0
        else:
            self.die()
            return
        self.immunity=120; self.pending=8; self.knock=direction


class Objects:
    def __init__(self,pack, folder='3K_AIZ1'):
        self.data=load_objects(pack,folder)
        self.game=GameState()
        self.extra=Enemies(pack,folder)
        self.meramora=Meramora(pack,folder)
        self.enemies={slot:[x,y,-1 if direction else 1,0] for slot,x,y,direction in self.data['Cyclone']}
        self.sprites={name:SpriteFile(pack,path) for name,path in (
            ('ItemBox','3K_Global/ItemBox.bin'),('Spikes','3K_Global/Spikes.bin'),('Cyclone','3K_AIZ/Cyclone.bin'))}
        self.extra_spikes=ExtraSpikes(pack,folder,self.sprites['Spikes'])

    def tick(self,x,y,attacking,ring_total):
        g=self.game; g.tick(); g.collect(ring_total)
        for slot,ox,oy,kind in self.data['ItemBox']:
            if attacking and abs(x-ox)<=24 and y-30<=oy+16 and y>=oy-16:
                g.powerup(slot,kind)
        for slot,origin,oy,_ in self.data['Cyclone']:
            if slot in g.defeated: continue
            enemy=self.enemies[slot]
            # Preview patrol, active near the player. Original Cyclone AI is not reconstructed.
            if abs(x-origin)<=240 and abs(y-oy)<=160:
                if enemy[3]:
                    enemy[3]-=1
                    if not enemy[3]: enemy[2]*=-1
                else:
                    enemy[0]+=enemy[2]*0.75
                    if abs(enemy[0]-origin)>=24:
                        enemy[0]=origin+enemy[2]*24
                        enemy[3]=16
            ox=enemy[0]
            if slot in g.defeated or abs(x-ox)>25 or not y-30<=oy+12 or y<oy-12: continue
            if attacking or g.invincible:
                g.defeated.add(slot); g.score+=100
            else: g.hurt(-1 if x<ox else 1)
        for _,ox,oy in self.data['Spikes']:
            if abs(x-ox)<=21 and y>=oy-16 and y-24<=oy+12:
                g.hurt(-1 if x<ox else 1)

        self.extra_spikes.tick(x,y,g)
        self.extra.tick(x,y,attacking,g)
        self.meramora.tick(x,y,attacking,g)

    def draw(self,image,cx,cy):
        def frame(name,animation,index,x,y,facing=1):
            if not (-48<=x-cx<=image.width+48 and -48<=y-cy<=image.height+48): return
            sprites=self.sprites[name]; f=sprites.animations[animation].frames[index]
            img=sprites.image(f,facing); px,py=f.pivot
            if facing<0: px=-px-img.width
            image.alpha_composite(img,(round(x)-cx+px,round(y)-cy+py))
        for slot,x,y,kind in self.data['ItemBox']:
            if slot in self.game.broken: frame('ItemBox','Broken',0,x,y)
            else:
                frame('ItemBox','Normal',0,x,y); frame('ItemBox','Powerups',kind,x,y-4)
        for _,x,y in self.data['Spikes']: frame('Spikes','Spikes V',0,x,y)
        for slot,x,y,direction in self.data['Cyclone']:
            if slot not in self.game.defeated:
                ox,oy,facing,turn=self.enemies[slot]
                frame('Cyclone','Turning' if turn else 'Main',min(2,(16-turn)//6) if turn else 0,ox,oy,facing)
        self.extra_spikes.draw(image,cx,cy)
        self.extra.draw(image,cx,cy,self.game)
        self.meramora.draw(image,cx,cy,self.game)
