"""Local Hydrocity Act 1 geometry preview; not the original entry cutscene."""
import argparse
import io
import struct
from pathlib import Path
from PIL import Image, ImageDraw
from export_aiz import Pack, Reader, md5, words
from rings import RingState
from plane_switches import write_switches
from sprite_animation import SpriteFile, SonicAnimator
from objects import GameState
from water import WaterState
from stage_palette import TerrainPalette
from hcz_current import Currents, IntroFlood
from hcz_enemies import HydroEnemies
from hcz_extra_enemies import HydroExtraEnemies
from bigshaker import BigShaker


def next_regular_scene(pack, folder, scene_id='1'):
    """Resolve progression from GameConfig, never from Boss Attack scenes."""
    r=Reader(pack.read('Data/Game/GameConfig.bin'),b'CFG\0')
    for _ in range(3):r.string()
    r.take(3)
    for _ in range(r.u8()):r.string()
    for _ in range(8):r.take(r.u16().bit_count()*48)
    for _ in range(r.u8()):r.string();r.u8()
    total=r.u16();count=0;regular=[]
    for _ in range(r.u8()):
        category=r.string()
        for _ in range(r.u8()):
            name,f,s,filter_id=r.string(),r.string(),r.string(),r.u8()
            count+=1
            if category=='Regular Stages':regular.append((f,s,name,filter_id))
    if count!=total:raise ValueError('Invalid GameConfig scene count')
    matches=[i for i,row in enumerate(regular) if row[:2]==(folder,scene_id)]
    if len(matches)!=1 or matches[0]+1>=len(regular):raise ValueError('No unique next regular scene')
    return regular[matches[0]+1]


class Hydrocity:
    FOLDER='3K_HCZ1'
    W,H=424,240

    def __init__(self,pack):
        self.pack=pack
        self.layers={};self.entities={}
        root='Data/Stages/'+self.FOLDER+'/'
        r=Reader(pack.read(root+'Scene1.bin'),b'SCN\0');r.take(16);r.take(r.u8()+1)
        for _ in range(r.u8()):
            r.u8();name=r.string();r.take(2)
            w,h,factor,scroll=r.u16(),r.u16(),r.u16()/256,r.u16()
            r.take(r.u16()*6);r.compressed();raw=r.compressed()
            if not w or not h or len(raw)!=w*h*2 or name in self.layers:raise ValueError('Invalid scene layer')
            self.layers[name]=(w,h,factor,raw)
        names={k:n for n in ('Player','Water','HCZIntroTunnel','GenericTrigger','ActClear','BigShaker','Ring','PlaneSwitch') for k in (md5(n),words(md5(n)))}
        sizes={0:1,1:2,2:4,3:1,4:2,5:4,6:4,7:4,9:8,10:4,11:4}
        self.entity_count=0
        for _ in range(r.u8()):
            key,n=r.take(16),r.u8()
            if not n:raise ValueError('Invalid object schema')
            fields=[(r.take(16),r.u8()) for _ in range(n-1)]
            for _ in range(r.u16()):
                slot,x,y=struct.unpack('<Hii',r.take(10));self.entity_count+=1
                values={k:r.take(r.u16()*2 if t==8 else sizes[t]) for k,t in fields}
                if key in names:self.entities.setdefault(names[key],[]).append((slot,x,y,values))
        if r.pos!=len(r.data):raise ValueError('Invalid scene length')
        if len(self.entities['Player'])!=1:raise ValueError('Expected one player placement')
        self.spawn=self.entities['Player'][0][1:3]
        a,b=self.layers['FG Low'],self.layers['FG High']
        if a[:2]!=b[:2]:raise ValueError('Mismatched foreground geometry')
        self.width,self.height=a[0]*16,a[1]*16
        r=Reader(pack.read(root+'TileConfig.bin'),b'TIL\0');self.masks=r.compressed()
        if len(self.masks)!=2*1024*38 or r.pos!=len(r.data):raise ValueError('Invalid collision masks')
        with Image.open(io.BytesIO(pack.read(root+'16x16Tiles.gif'))) as atlas:
            if atlas.mode!='P' or atlas.size!=(16,16384):raise ValueError('Invalid indexed atlas')
            self.atlas=atlas.convert('RGBA');self.atlas.putalpha(atlas.point([0]+[255]*255,mode='L'))
        self.cache={};self.rings=RingState(pack,self.FOLDER)
        self.sonic=SonicAnimator(SpriteFile(pack,'3K_Players/Sonic.bin'))
        self.rings_count=0
        self.game=GameState()
        self.water=WaterState(pack,self.entities["Water"])
        self.terrain_palette=TerrainPalette(pack,self.FOLDER)
        self.currents=Currents(pack)
        self.intro_flood=IntroFlood()
        self.enemies=HydroEnemies(pack)
        self.extra_enemies=HydroExtraEnemies(pack)
        self.boss=BigShaker(pack)
        self.jump_attack=False

    def fixture(self,path):
        a,b=self.layers['FG Low'],self.layers['FG High']
        path.write_bytes(b'S3KGEO1\0'+struct.pack('<HHii',*a[:2],*self.spawn)+self.masks+a[3]+b[3])

    def native_fixtures(self,directory):
        geometry,springs,platforms,switches=(directory/name for name in ('hcz1.geo','hcz1-springs','hcz1-platforms','hcz1-switches'))
        self.fixture(geometry);springs.write_text('');platforms.write_text('')
        write_switches(self.pack,switches,self.FOLDER)
        return geometry,springs,platforms,switches

    def start_native(self,probe,directory,plane=0):
        from viewer import Native
        geometry,springs,platforms,switches=self.native_fixtures(directory)
        return Native(probe,geometry,plane,springs,platforms,switches)

    def reset_currents(self):
        self.currents.reset();self.intro_flood.reset()
        self.enemies.reset();self.extra_enemies.reset();self.jump_attack=False
        if not self.boss.defeated:self.boss.reset()
        self.boss.bounce=0

    def tick_native(self,native,direction=0,jump=False,down=False,up=False):
        if self.game.lives<=0:return
        if self.game.pending==4:
            native.tick(0,action=4)
            self.game.pending=0;self.water.reset();self.reset_currents()
            self.rings_count=self.game.rings
            return
        if self.game.pending==8:
            native.tick(self.game.knock,action=8)
            self.game.pending=0;self.jump_attack=False;self.boss.bounce=0
            return
        if self.boss.bounce:
            native.tick(self.boss.bounce,action=8)
            self.boss.bounce=0;self.jump_attack=False
            return
        x,y,was_grounded=native.state
        flow=self.currents.select(x,y,native.plane,self.water.underwater,horizontal=direction,vertical=int(down)-int(up))
        if flow is None and not jump and not self.jump_attack:
            vortex=self.boss.vortex(x,y,self.water.underwater)
            if vortex is not None:flow=(self.boss.slot,*vortex)
        if flow is None:
            if was_grounded:self.jump_attack=bool(jump and not down)
            native.tick(direction,jump,down,boosted=bool(self.game.speed))
        else:
            self.jump_attack=False
            native.tick_current(flow[1],flow[2])
        if native.fallen:
            self.game.die();self.game.pending=0;self.water.reset();self.reset_currents()
            self.rings_count=self.game.rings
            return
        x,y,grounded=native.state
        if grounded:self.jump_attack=False
        self.observe(x,y,native.vx,grounded,direction,attacking=self.jump_attack or native.rolling)
        if self.water.transition is not None:
            native.set_underwater(self.water.underwater)

    def tile(self,value):
        key=value&4095
        if key not in self.cache:
            i=key&1023;tile=self.atlas.crop((0,i*16,16,(i+1)*16))
            if key&1024:tile=tile.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            if key&2048:tile=tile.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            self.cache[key]=tile
        return self.cache[key]

    def observe(self,x,y,vx=0,grounded=False,direction=0,attacking=False):
        if self.game.lives<=0 or self.game.pending==4:return
        self.game.tick()
        self.rings.tick(x,y);self.game.collect(len(self.rings.collected))
        self.water.tick(x,y,self.game)
        if self.game.pending!=4:
            self.enemies.tick(x,y,attacking,self.water.underwater,direction,self.game)
            if self.game.pending!=4:self.extra_enemies.tick(x,y,attacking,self.game)
            if not self.game.pending:self.boss.tick(x,y,attacking,self.game)
        self.rings_count=self.game.rings
        if self.game.pending!=4:
            self.currents.observe_button(x,y)
            self.intro_flood.tick(1 in self.currents.active_tags)
        self.sonic.tick(vx,grounded,direction)

    def render(self,x,y):
        cx=max(0,min(self.width-self.W,round(x)-self.W//2))
        cy=max(0,min(self.height-self.H,round(y)-self.H//2))
        image=Image.new('RGBA',(self.W,self.H),(32,64,96,255))
        mask=self.terrain_palette.mask(image.size,cx,cy,self.water.level,self.water.pools)
        def layer(name):
            w,h,factor,raw=self.layers[name]
            bg=name=='Background';ox=int(cx*factor) if bg else cx;oy=int(cy*factor) if bg else cy
            for row in range(max(0,oy//16),min(h,(oy+self.H+15)//16)):
                for col in range(ox//16,(ox+self.W+15)//16):
                    if not bg and not 0<=col<w:continue
                    t,=struct.unpack_from('<H',raw,2*(row*w+col%w))
                    if name=='FG Low':t=self.intro_flood.tile(t,col,row)
                    if t!=65535:
                        dx,dy=col*16-ox,row*16-oy
                        tile=self.terrain_palette.compose(self.tile(t),t,mask,dx,dy)
                        image.alpha_composite(tile,(dx,dy))
        for name in ('Background','FG Low','Platform'):layer(name)
        self.rings.draw(image,cx,cy);self.enemies.draw(image,cx,cy,self.game)
        self.extra_enemies.draw(image,cx,cy,self.game)
        self.boss.draw(image,cx,cy)
        self.sonic.draw(image,round(x)-cx,round(y)-cy)
        layer('FG High')
        self.water.draw(image,cx,cy,x,y,tint_enabled=False)
        d=ImageDraw.Draw(image);d.rectangle((0,0,self.W,26),fill=(12,18,30))
        d.text((5,2),'HYDROCITY 1 | water state preview',fill='white')
        d.text((5,14),f'RINGS {self.rings_count:03d} | LIVES {self.game.lives} | AIR {self.water.air/60:.1f}s',fill='white')
        if self.boss.active:
            d.text((self.W-130,14),'BIGSHAKER '+('DEFEATED' if self.boss.defeated else f'{self.boss.hp}/{self.boss.HIT_POINTS}'),fill='white')
        return image.convert('RGB')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pack',type=Path);p.add_argument('--fixture',type=Path);p.add_argument('--screenshot',type=Path);p.add_argument('--view',nargs=2,type=float)
    a=p.parse_args();h=Hydrocity(Pack(a.pack));x,y=a.view or [v/65536 for v in h.spawn]
    if a.fixture:h.fixture(a.fixture)
    if a.screenshot:h.render(x,y).resize((848,480),Image.Resampling.NEAREST).save(a.screenshot)
    print(f'{h.width}x{h.height} pixels; {h.entity_count} placements; {len(h.rings.positions)} fixed rings; original spawn {tuple(v/65536 for v in h.spawn)}')
