"""Indexed HCZ terrain palette from original local StageConfig and tile atlas."""
import io
from PIL import Image, ImageDraw
from export_aiz import Reader


def stage_banks(pack, folder):
    r=Reader(pack.read('Data/Stages/'+folder+'/StageConfig.bin'),b'CFG\0')
    r.u8()
    for _ in range(r.u8()):r.string()
    banks=[]
    for _ in range(8):
        mask=r.u16();colors={}
        for row in range(16):
            if mask&(1<<row):
                for i in range(16):colors[row*16+i]=tuple(r.take(3))
        banks.append(colors)
    for _ in range(r.u8()):r.string();r.u8()
    if r.pos!=len(r.data):raise ValueError('Invalid StageConfig length')
    return banks


class TerrainPalette:
    def __init__(self,pack,folder):
        self.banks=stage_banks(pack,folder)
        with Image.open(io.BytesIO(pack.read('Data/Stages/'+folder+'/16x16Tiles.gif'))) as atlas:
            if atlas.mode!='P' or atlas.size!=(16,16384):raise ValueError('Invalid indexed atlas')
            palette=atlas.getpalette()
            if len(palette)!=768:raise ValueError('Invalid atlas palette')
            # Undefined bank entries retain the dry atlas color in this preview.
            wet=atlas.copy()
            for i,rgb in self.banks[1].items():palette[i*3:i*3+3]=rgb
            wet.putpalette(palette)
            self.atlas=wet.convert('RGBA')
            self.atlas.putalpha(atlas.point([0]+[255]*255,mode='L'))
        self.cache={}

    def tile(self,value):
        key=value&4095
        if key not in self.cache:
            i=key&1023;tile=self.atlas.crop((0,i*16,16,(i+1)*16))
            if key&1024:tile=tile.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            if key&2048:tile=tile.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            self.cache[key]=tile
        return self.cache[key]

    @staticmethod
    def mask(size,cx,cy,level,pools):
        mask=Image.new('L',size);draw=ImageDraw.Draw(mask)
        def region(l,t,r,b):
            l,t=max(0,round(l-cx)),max(0,round(t-cy))
            r,b=min(size[0],round(r-cx)),min(size[1],round(b-cy))
            if l<r and t<b:draw.rectangle((l,t,r-1,b-1),fill=255)
        region(cx,level,cx+size[0],cy+size[1])
        for _,l,t,r,b in pools:region(l,t,r,b)
        return mask

    def compose(self,dry,value,mask,x,y):
        region=mask.crop((x,y,x+16,y+16))
        lo,hi=region.getextrema()
        if hi==0:return dry
        wet=self.tile(value)
        if lo==255:return wet
        return Image.composite(wet,dry,region)
