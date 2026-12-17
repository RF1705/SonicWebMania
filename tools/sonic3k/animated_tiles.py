"""Local FXAniTiles substitutions with stage-palette indexed pixels."""
import io
import struct
from PIL import Image
from export_aiz import Reader, md5, words
from sprite_animation import SpriteFile


def load_animations(pack, folder, scene_id='1'):
    r=Reader(pack.read('Data/Stages/'+folder+'/Scene'+scene_id+'.bin'),b'SCN\0')
    r.take(16);r.take(r.u8()+1)
    for _ in range(r.u8()):
        r.u8();r.string();r.take(10);r.take(r.u16()*6)
        r.compressed();r.compressed()
    sizes={0:1,1:2,2:4,3:1,4:2,5:4,6:4,7:4,9:8,10:4,11:4}
    rows=[]
    for _ in range(r.u8()):
        key,n=r.take(16),r.u8()
        if not n:raise ValueError('Invalid object schema')
        fields=[(r.take(16),r.u8()) for _ in range(n-1)]
        for _ in range(r.u16()):
            slot,_,_=struct.unpack('<Hii',r.take(10))
            values={k:r.take(r.u16()*2 if t==8 else sizes[t]) for k,t in fields}
            if key not in (md5('FXAniTiles'),words(md5('FXAniTiles'))):continue
            def field(name):
                k=md5(name)
                return int.from_bytes(values[k] if k in values else values[words(k)],'little')
            if field('filter')!=255 or field('disable'):continue
            rows.append((slot,field('aniID'),field('frameID'),field('tileID'),bool(field('animate'))))
    if r.pos!=len(r.data):raise ValueError('Invalid scene length')
    return rows


class AnimatedTiles:
    def __init__(self,pack,folder,palette,scene_id='1',sprite_path='3K_AIZ/AniTiles.bin'):
        self.rows=load_animations(pack,folder,scene_id)
        self.clock=0
        self.sprites=SpriteFile(pack,sprite_path)
        animations=list(self.sprites.animations.values())
        r=Reader(pack.read('Data/Sprites/'+sprite_path),b'SPR\0')
        r.u32();names=[r.string() for _ in range(r.u8())]
        sheets={}
        self.mapping={};self.frames={};self.cache={}
        for slot,ani,start,target,animate in self.rows:
            if not 0<=ani<len(animations):raise ValueError('Invalid tile animation ID')
            a=animations[ani]
            if not 0<=start<len(a.frames) or a.speed!=1 or a.loop!=0:raise ValueError('Unsupported tile animation timing')
            f=a.frames[0];w,h=f.rect[2]-f.rect[0],f.rect[3]-f.rect[1]
            if w!=16 or h<=0 or h%16 or target+h//16>1024:raise ValueError('Invalid tile animation dimensions')
            for i,frame in enumerate(a.frames):
                if frame.rect[2]-frame.rect[0]!=w or frame.rect[3]-frame.rect[1]!=h or frame.duration<1:
                    raise ValueError('Inconsistent animated tile frame')
                if frame.sheet not in sheets:
                    with Image.open(io.BytesIO(pack.read('Data/Sprites/'+names[frame.sheet]))) as img:
                        if img.mode!='P':raise ValueError('Expected indexed animation sheet')
                        indexed=img.copy();indexed.putpalette(palette)
                        rgba=indexed.convert('RGBA');rgba.putalpha(indexed.point([0]+[255]*255,mode='L'))
                        sheets[frame.sheet]=rgba
                strip=sheets[frame.sheet].crop(frame.rect)
                self.frames[slot,i]=tuple(strip.crop((0,j*16,16,(j+1)*16)) for j in range(h//16))
            for j in range(h//16):
                if target+j in self.mapping:raise ValueError('Overlapping animated tiles')
                self.mapping[target+j]=(slot,j,a,start,animate)

    @staticmethod
    def frame_index(a,start,animate,clock):
        if not animate:return start
        # Match the preview animator's strict timer > duration rule. All
        # seven AIZ animations have unit speed and loop at frame zero.
        offset=sum(f.duration for f in a.frames[:start])
        t=(offset+max(0,clock-1))%sum(f.duration for f in a.frames)
        for i,f in enumerate(a.frames):
            if t<f.duration:return i
            t-=f.duration
        raise AssertionError('Invalid animation phase')

    def tile(self,value):
        if value==65535 or (value&1023) not in self.mapping:return None
        slot,j,a,start,animate=self.mapping[value&1023]
        index=self.frame_index(a,start,animate,self.clock)
        key=(value&4095,index)
        if key not in self.cache:
            tile=self.frames[slot,index][j]
            if value&1024:tile=tile.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            if value&2048:tile=tile.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            self.cache[key]=tile
        return self.cache[key]
