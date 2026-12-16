"""Opt-in AIZ1 -> AIZ2 geometry handoff, not the original fire cutscene."""
import io
import math
import struct
from pathlib import Path
from PIL import Image, ImageDraw
from export_aiz import Reader, md5, words
from sprite_animation import SpriteFile, SonicAnimator
from viewer import Native, Scene, advance, W, H
from objects import GameState, Objects
from rings import RingState
from springs import Springs
from checkpoints import Checkpoints
from platforms import Platforms
from collapses import Collapses
from plane_switches import write_switches
from firebreath import FireBreath
from flamemobile import FlameMobile
from boss_bridge import BossBridge
from animated_tiles import AnimatedTiles

# The local Origins fire callback calls its entity-transfer helper with
# this fixed-point offset, then selects the next scene. The preview does
# not recreate camera/party constraints or scripted original flame effects.
OFFSET = (12032, 128)
DURATION = 60


def load_scene(pack, folder):
    r = Reader(pack.read('Data/Stages/'+folder+'/Scene1.bin'), b'SCN\0')
    r.take(16); r.take(r.u8()+1)
    layers = {}
    for _ in range(r.u8()):
        r.u8(); name = r.string(); r.take(2)
        w,h = r.u16(),r.u16(); factor=r.u16()/256; r.u16()
        r.take(r.u16()*6); r.compressed(); raw=r.compressed()
        if len(raw)!=w*h*2 or name in layers: raise ValueError('Invalid tile layout')
        layers[name]=(w,h,factor,struct.unpack('<%dH'%(w*h),raw))
    sizes={0:1,1:2,2:4,3:1,4:2,5:4,6:4,7:4,9:8,10:4,11:4}
    names={h:n for n in ('S3K_AIZFire','FireBreath','FlameMobile','Player') for h in (md5(n),words(md5(n)))}
    entities={n:[] for n in names.values()}
    for _ in range(r.u8()):
        key,n=r.take(16),r.u8()
        if not n: raise ValueError('Invalid object schema')
        fields=[(r.take(16),r.u8()) for _ in range(n-1)]
        for _ in range(r.u16()):
            slot,x,y=struct.unpack('<Hii',r.take(10))
            for _,t in fields:r.take(r.u16()*2 if t==8 else sizes[t])
            if key in names:entities[names[key]].append((slot,x/65536,y/65536))
    if r.pos!=len(r.data):raise ValueError('Invalid scene length')
    return layers,entities


class Act2Geometry:
    """Render real Act 2 terrain, without loading Act 1 objects into it."""
    tile=Scene.tile
    camera=Scene.camera
    def __init__(self,pack,game):
        self.layers,self.entities=load_scene(pack,'3K_AIZ2')
        w,h,_,_=self.layers['FG Low'];self.width=w*16;self.height=h*16
        atlas=Image.open(io.BytesIO(pack.read('Data/Stages/3K_AIZ2/16x16Tiles.gif')))
        if atlas.mode!='P' or atlas.size!=(16,16384):raise ValueError('Unexpected tile atlas')
        self.animated=AnimatedTiles(pack,'3K_AIZ2',atlas.getpalette())
        atlas=atlas.convert('RGBA') if atlas.info.get('transparency')==0 else Scene.transparent(atlas)
        self.tiles=[atlas.crop((0,i*16,16,(i+1)*16)) for i in range(1024)]
        self.cache={};self.game=game
        folder="3K_AIZ2"
        self.rings=RingState(pack,folder)
        self.springs=Springs(pack,folder)
        self.platforms=Platforms(pack,folder)
        self.collapses=Collapses(pack,folder)
        self.checkpoints=Checkpoints(pack,folder)
        self.objects=Objects(pack,folder)
        self.objects.game=game
        self.pack=pack
        self.boss=FireBreath(pack,self.entities["FireBreath"])
        self.flame=FlameMobile(pack)
        self.bridge=BossBridge(pack,self.flame)
        self.bounce=0
        self.sonic=SonicAnimator(SpriteFile(pack,'3K_Players/Sonic.bin'))
        r=Reader(pack.read('Data/Stages/3K_AIZ2/TileConfig.bin'),b'TIL\0')
        self.masks=r.compressed()
        if len(self.masks)!=2*1024*38 or r.pos!=len(r.data):raise ValueError('Invalid tile config')

    def fixture(self,path,x,y):
        a,b=self.layers['FG Low'],self.layers['FG High']
        if a[:2]!=b[:2] or not (0<=x<self.width and 0<=y<self.height):raise ValueError('Invalid mapped spawn')
        path.write_bytes(b'S3KGEO1\0'+struct.pack('<HHii',*a[:2],round(x*65536),round(y*65536))+self.masks+b''.join(struct.pack('<%dH'%len(v[3]),*v[3]) for v in (a,b)))

    def start_native(self,probe,directory,x,y,plane):
        f,s,p,t=(Path(directory)/name for name in ("aiz2.geo","aiz2-springs","aiz2-platforms","aiz2-switches"))
        self.fixture(f,x,y)
        self.springs.write(s);self.platforms.write(p);write_switches(self.pack,t,"3K_AIZ2")
        self.bridge.write(p)
        c=Path(directory)/"aiz2-collapses"
        self.collapses.write(c)
        return Native(probe,f,plane,s,p,t,surface=True,collapses=c)

    def reset_bridge(self,native):
        for i in self.bridge.reset():
            native.set_platform_enabled(len(self.platforms.rows)+i,True)

    def tick(self,native,direction,jump=False,down=False):
        if self.game.lives<=0:return
        g=self.game
        action=g.pending;g.pending=0
        if action==4:
            self.reset_bridge(native)
            if not self.boss.defeated:self.boss.reset()
            if not self.flame.defeated:self.flame.reset()
            self.bounce=0
        if not action and self.bounce:
            action=8;direction=self.bounce
        elif action==8:
            direction=g.knock
        self.bounce=0
        native.tick(direction,jump,down,action=action,boosted=bool(g.speed))
        self.animated.clock=native.clock
        if native.collapse_ages:self.collapses.ages=native.collapse_ages
        self.platforms.clock=native.clock
        self.springs.tick(native.fired)
        if native.fallen:
            g.die();g.pending=0
            self.reset_bridge(native)
            if not self.boss.defeated:self.boss.reset()
            if not self.flame.defeated:self.flame.reset()
            return
        self.sonic.tick(native.vx,native.state[2],direction,native.charge,native.crouch,native.rolling)
        x,y,grounded=native.state
        if native.surface_active:
            a=native.angle*math.tau/256
            x+=12*math.sin(a);y+=12*(1-math.cos(a))
        self.checkpoints.tick(x,y,native)
        self.rings.tick(x,y)
        attacking=self.sonic.name=="Jump" and not g.immunity
        self.objects.tick(x,y,attacking,len(self.rings.collected))
        if g.pending!=4:self.bounce=self.boss.tick(x,y,attacking,g)
        if g.pending!=4:
            flame_bounce=self.flame.tick(x,y,attacking,g,enabled=self.boss.defeated)
            if flame_bounce:self.bounce=flame_bounce
        for i in self.bridge.tick(self.flame.active,self.flame.shots):
            native.set_platform_enabled(len(self.platforms.rows)+i,False)

    def render(self,x,y,grounded):
        cx,cy=self.camera(x,y)
        image=Image.new('RGBA',(W,H),(32,64,96,255))
        def layer(name):
            w,h,factor,tiles=self.layers[name]
            ox=int(cx*factor) if name=='Background' else cx
            oy=int(cy*factor) if name=='Background' else cy
            for row in range(max(0,oy//16),min(h,(oy+H+15)//16)):
                for col in range(ox//16,(ox+W+15)//16):
                    if name!='Background' and not 0<=col<w:continue
                    t=tiles[row*w+col%w]
                    if name=="Platform" and self.collapses.elapsed(col,row)>=0:continue
                    if t!=65535:image.alpha_composite(self.tile(t),(col*16-ox,row*16-oy))
        for name in ('Background','FG Low','Platform'):layer(name)
        self.platforms.draw(image,cx,cy)
        self.bridge.draw(image,cx,cy)
        self.collapses.draw_debris(image,cx,cy,self.tile)
        self.checkpoints.draw(image,cx,cy)
        self.rings.draw(image,cx,cy)
        self.springs.draw(image,cx,cy)
        self.objects.draw(image,cx,cy)
        self.boss.draw(image,cx,cy)
        self.flame.draw(image,cx,cy)
        if not self.game.immunity or self.game.immunity//4%2==0:
            self.sonic.draw(image,round(x)-cx,round(y)-cy)
        layer('FG High')
        d=ImageDraw.Draw(image);d.rectangle((0,0,W,26),fill=(12,18,30))
        d.text((5,2),'AIZ2 | experimental boss encounters',fill='white')
        g=self.game;d.text((5,14),f'RINGS {g.rings:03d} | LIVES {g.lives} | SCORE {g.score}',fill='white')
        if self.flame.active is not None:
            d.text((W-140,14),'FLAMEMOBILE '+('DEFEATED' if self.flame.defeated else f'{self.flame.hp}/{self.flame.HIT_POINTS}'),fill='white')
        elif self.boss.active is not None:
            d.text((W-140,14),'FIREBREATH '+('DEFEATED' if self.boss.defeated else f'{self.boss.hp}/{self.boss.HIT_POINTS}'),fill='white')
        if g.lives<=0:d.text((W//2-30,H//2),'GAME OVER',fill='white')
        return image.convert('RGB')


class Transition:
    """One-way preview handoff. No forced movement or synthetic bridge."""
    def __init__(self,pack,probe,directory,scene,native):
        _,entities=load_scene(pack,'3K_AIZ1')
        posts=entities['S3K_AIZFire']
        if len(posts)!=1:raise ValueError('Unexpected fire trigger count')
        self.marker=posts[0];self.pack=pack;self.probe=probe;self.directory=Path(directory)
        self.scene=scene;self.native=native;self.act=1;self.age=None;self.source=None
        self.target=None

    def observe(self):
        if self.act!=1 or self.age is not None:return False
        x,y,grounded=self.native.state;_,mx,my=self.marker
        # Approximate trigger: grounded crossing 128 px past the marker.
        # Original event is camera/bounds based; this gate is preview-only.
        if not (grounded and mx+128<=x<mx+384 and abs(y-my)<=128 and self.scene.objects.game.lives>0 and not self.scene.objects.game.pending):return False
        self.source=(x,y,self.native.plane);self.age=0;return True

    def tick(self,direction,jump=False,down=False):
        if self.act==2:
            self.scene.tick(self.native,direction,jump,down);return
        if self.age is None:
            advance(self.scene,self.native,direction,jump,down);self.observe();return
        self.age+=1
        if self.age<DURATION:return
        x,y,plane=self.source;g=self.scene.objects.game
        carried=GameState()
        for name in ('rings','lives','score','shield','invincible','speed','immunity'):
            setattr(carried,name,getattr(g,name))
        next_scene=Act2Geometry(self.pack,carried)
        target=(x-OFFSET[0],y-OFFSET[1])
        next_native=next_scene.start_native(self.probe,self.directory,*target,plane)
        # Existing player progress survives; local stage/checkpoint/objects do not.
        self.native.close();self.native=next_native;self.scene=next_scene
        self.target=target;self.act=2

    def render(self):
        image=self.scene.render(*self.native.state)
        if self.act==1 and self.age is not None:
            # Deliberately a placeholder fade, not original cutscene artwork.
            alpha=min(1,self.age/DURATION)*.85
            image=Image.blend(image,Image.new('RGB',image.size,(255,86,20)),alpha)
            ImageDraw.Draw(image).text((5,H-15),'Fire transition preview',fill='white',stroke_width=1,stroke_fill='black')
        return image

    def close(self):self.native.close()
