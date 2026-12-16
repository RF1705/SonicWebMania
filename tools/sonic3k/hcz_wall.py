"""HCZ2 moving layer event: original offsets, visual sweep and mask queries."""
import math
import struct


class MovingWall:
    # Local EXE 0x149084, 0x149147, 0x149219..0x149283.
    LIMIT=1536*65536
    SLOW=0xe000
    FAST=0x14000
    SPEED_X=2696
    def __init__(self,stage):
        self.stage=stage
        rows=stage.entities.get('HCZ2WallEvent',[])
        if len(rows)!=1:raise ValueError('Expected one wall event')
        self.slot,x,y,_=rows[0];self.x=x/65536;self.y=y/65536
        self.w,self.h,_,raw=stage.layers['Move']
        self.tiles={(i%self.w,i//self.w):v for i,(v,) in enumerate(struct.iter_unpack('<H',raw)) if v!=65535}
        if not self.tiles:raise ValueError('Empty moving layer')
        self.reset()

    def reset(self):self.offset=0;self.active=False;self.finished=False

    @property
    def pixels(self):return self.offset/65536

    def tick(self,x,feet_y):
        if self.finished:return
        y=feet_y-16
        if not self.active:
            if not (abs(x-self.x)<1040 and abs(y-self.y)<288 and y>=1664):return
            self.active=True
        self.offset=min(self.LIMIT,self.offset+(self.FAST if x>=self.SPEED_X else self.SLOW))
        if self.offset==self.LIMIT:self.finished=True;self.active=False

    def solid_at(self,x,y,plane):
        """Original Move-layer wall/roof mask at the current integer raster offset."""
        if plane not in (0,1):raise ValueError('Invalid collision plane')
        x=math.floor(x)-math.floor(self.pixels);y=math.floor(y)
        tile=self.tiles.get((x//16,y//16),65535)
        if tile==65535 or not tile&(1<<(13+2*plane)):return False
        col,row=x%16,y%16
        if tile&1024:col=15-col
        if tile&2048:row=15-row
        m=self.stage.masks[(plane*1024+(tile&1023))*38:][:38]
        return bool(m[16+col] and m[col]<=15 and (row<=m[col] if m[32] else row>=m[col]))

    def draw(self,image,cx,cy,mask):
        for (col,row),tile in self.tiles.items():
            dx=math.floor(col*16+self.pixels)-cx;dy=row*16-cy
            if dx<=-16 or dy<=-16 or dx>=image.width or dy>=image.height:continue
            img=self.stage.terrain_palette.compose(self.stage.tile(tile),tile,mask,dx,dy)
            image.alpha_composite(img,(dx,dy))
