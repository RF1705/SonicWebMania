"""Shared local stage geometry for Hydrocity and Marble Garden previews."""
import io
import re
import struct
from PIL import Image
from export_aiz import Reader, md5, words
from stage_palette import TerrainPalette


def next_regular_scene(pack, folder, scene_id='1'):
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


class HydroStage:
    W,H=424,240

    def __init__(self,pack,folder='3K_HCZ1',scene_id='1'):
        carnival=bool(re.fullmatch(r'3K_CNZ(?:[12])?',folder)) and scene_id in ('1','2')
        icecap=(folder,scene_id) in (('3K_ICZ','1'),('3K_ICZ','2'),('3K_ICZ1','1'),('3K_ICZ2','1'))
        launchbase=(folder,scene_id) in (('3K_LBZ','1'),('3K_LBZ','2'),('3K_LBZ1','1'),('3K_LBZ2','1'))
        mushroom=folder=='3K_MHZ' and scene_id in ('1','2')
        flying=folder=='3K_FBZ' and scene_id in ('1','2')
        if not (carnival or icecap or launchbase or mushroom or flying) and (folder,scene_id) not in (('3K_HCZ1','1'),('3K_HCZ2','1'),('3K_MGZ','1'),('3K_MGZ','2')):
            raise ValueError('Unsupported stage preview')
        self.pack=pack;self.FOLDER=folder;self.scene_id=scene_id
        self.layers={};self.entities={}
        root='Data/Stages/'+folder+'/'
        r=Reader(pack.read(root+'Scene'+scene_id+'.bin'),b'SCN\0');r.take(16);r.take(r.u8()+1)
        for _ in range(r.u8()):
            r.u8();name=r.string();r.take(2)
            w,h,factor,scroll=r.u16(),r.u16(),r.u16()/256,r.u16()
            r.take(r.u16()*6);r.compressed();raw=r.compressed()
            if not w or not h or len(raw)!=w*h*2 or name in self.layers:raise ValueError('Invalid scene layer')
            self.layers[name]=(w,h,factor,raw)
        names={k:n for n in ('Player','Water','HCZIntroTunnel','GenericTrigger','ActClear','BigShaker','Ring','PlaneSwitch','Capsule','HCZ2WallEvent','Barrel','RotatingBarrel','CNZBarrel','Balloon','CNZBalloon','Bumper','CNZBumper','Cannon','CNZCannon','Platform','RotatingPlatform','CNZRotatingPlatform','Clamer','ClamerBot','Batbot','BatBot','Sparkle','Blaster','Blastoid','BowlingSpin','CNZ1Boss','EggGravitron','Gravitron','CNZ2Boss','Icicle','FallingIcicle','ICZIcicle','IcePlatform','ICZPlatform','Penguinator','StarPointer','BigIcedus','Icedus','ICZ1Boss','EggFroster','Froster','ICZ2Boss','Alarm','AlarmSensor','LBZAlarm','Flybot767Spawner','Cylinder','SpinTube','LBZCylinder','TransportTube','Elevator','LBZElevator','TubeElevator','TransportElevator','SpikedCylinder','SpikeCylinder','LBZSpikeCylinder','RotatingSpikes','SnailBlaster','SnaleBlaster','Orbinaut','Ribot','Corkey','Corkery','TwinHammer','LBZ1Boss','SwingingSpikes','LBZPlatform','MovingPlatform','LBZMovingPlatform','BallShooter','EggCannon','LBZ2Boss','Moeve','Denden','Uni','Keroppo','LBZFlamethrower','PneumaticTube','SlapLauncher','Teacup','PlatformNode','DoorTrigger','ExhaustPort','ReversingDoor','Zipline','CollapsingPlatform','LatchCrate','EggMobile','BeamRocket','BigArm','BoundsMarker','WaterSpout','BreakablePipe','ScanLaser','SpinLauncher','HangPoint','Fan','BGSwitch','Mushroom','PlatShroom','Fungipult','ParaShroom','PathInverter','UncurlPlant','VineTrap','FlingRamp','GymBar','HoistPulley','FlingSwing','Tonba','TefuTefu','MoguMogu','HeyHo','Kekko','JetMobile','S3K_MHZ2Outro','S3K_FBZSetup','Mine','ElectroMagnet','MagPlatform','MagSpikeBall','Propeller','PropellerShaft','FBZMissile','FlameSpring','FoldingPlatform','Launcher','TwistingDoor','Crane','TetherBall','Ponpon','Chuchu','Gapsule','BarrierEggman','FBZMovingSpring','FBZPreBoss','HangMobile','FBZEndDoor','EggRobo','Knuckles','Spring','ItemBox','StarPost','Spikes','SpecialRing','Button','ButtonDoor','BreakableWall','Decoration','FXAniTiles','InvisibleBlock','ForceUnstick','Animals','Hidden','TitleCard','Music','HUD') for k in (md5(n),words(md5(n)))}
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
        if launchbase or mushroom:
            from lbz_original import sonic_spawn
            self.spawn=sonic_spawn(self.entities['Player'])
        else:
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
        self.cache={}
        if carnival or icecap or launchbase or mushroom or flying:
            self.terrain_palette=None
            self.backgrounds=tuple(name for name in self.layers if name.startswith('BG') or name=='Background')
            self.behind=self.backgrounds+('FG Low',)+tuple(name for name in ('Platform','Move Low','Move') if name in self.layers)
            self.front=tuple(name for name in ('FG High','FG Supa High') if name in self.layers)
            return
        if folder=='3K_MGZ':
            self.terrain_palette=None
            self.backgrounds=('BG Front',)
            self.behind=self.backgrounds+('FG Low','Platform')
            if scene_id=='2':self.behind+=('Move Low','Move')
            self.front=('FG High',)
            return
        self.terrain_palette=TerrainPalette(pack,folder)
        self.backgrounds=('Background',) if folder=='3K_HCZ1' else ('BG Low','BG High')
        self.behind=self.backgrounds+('FG Low', 'Platform' if folder=='3K_HCZ1' else 'Move')
        self.front=('FG High',) if folder=='3K_HCZ1' else ('FG High','FG Supa High')

    def fixture(self,path):
        a,b=self.layers['FG Low'],self.layers['FG High']
        path.write_bytes(b'S3KGEO1\0'+struct.pack('<HHii',*a[:2],*self.spawn)+self.masks+a[3]+b[3])

    def tile(self,value):
        key=value&4095
        if key not in self.cache:
            i=key&1023;tile=self.atlas.crop((0,i*16,16,(i+1)*16))
            if key&1024:tile=tile.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            if key&2048:tile=tile.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            self.cache[key]=tile
        return self.cache[key]

    def camera(self,x,y):
        return (max(0,min(self.width-self.W,round(x)-self.W//2)),max(0,min(self.height-self.H,round(y)-self.H//2)))

    def draw_layer(self,image,name,cx,cy,mask,transform=None,bg_offset=0):
        w,h,factor,raw=self.layers[name]
        bg=name in self.backgrounds;ox=int(cx*factor+bg_offset) if bg else cx;oy=int(cy*factor) if bg else cy
        for row in range(max(0,oy//16),min(h,(oy+image.height+15)//16)):
            for col in range(ox//16,(ox+image.width+15)//16):
                if not bg and not 0<=col<w:continue
                t,=struct.unpack_from('<H',raw,2*(row*w+col%w))
                if transform is not None:t=transform(t,col,row)
                if t!=65535:
                    dx,dy=col*16-ox,row*16-oy
                    tile=self.tile(t)
                    if self.terrain_palette is not None and mask is not None:
                        tile=self.terrain_palette.compose(tile,t,mask,dx,dy)
                    image.alpha_composite(tile,(dx,dy))


def next_hydro_act(scene, factory):
    """Explicit preview handoff after boss defeat; no original cutscene claim."""
    if scene.FOLDER!='3K_HCZ1' or not scene.boss.defeated or scene.boss.explosion or scene.game.lives<=0 or scene.game.pending==4:
        raise ValueError('Act 1 must be completed before the handoff')
    folder,scene_id,_,_=next_regular_scene(scene.pack,scene.FOLDER)
    if (folder,scene_id)!=('3K_HCZ2','1'):raise ValueError('Unexpected next Hydrocity scene')
    result=factory(scene.pack,folder)
    # Preview policy: preserve score/lives, reset ring inventory and temporary powers.
    result.game.lives=scene.game.lives;result.game.score=scene.game.score
    return result
