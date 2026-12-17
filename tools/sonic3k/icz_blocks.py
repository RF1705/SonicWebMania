"""Locally configured breakable IceCap terrain, synchronized with native collision."""
from dataclasses import dataclass
import json
import struct


@dataclass(frozen=True)
class IceBlock:
    col: int
    row: int
    width: int
    height: int
    attacks: int=3

    def __post_init__(self):
        if any(type(v) is not int for v in (self.col,self.row,self.width,self.height,self.attacks)):
            raise ValueError('Ice block requires integer tile coordinates and attack mask')
        if min(self.col,self.row)<0 or not 1<=self.width<=16 or not 1<=self.height<=16 or not 1<=self.attacks<=7:
            raise ValueError('Invalid ice block bounds or attack mask')

    def cells(self):
        return ((c,r) for r in range(self.row,self.row+self.height) for c in range(self.col,self.col+self.width))

    def native_row(self):
        return self.col,self.row,self.width,self.height,self.attacks


class IceBlocks:
    def __init__(self,blocks=(),tiles=None):
        self.blocks=tuple(blocks)
        if len(self.blocks)>256:raise ValueError('Too many ice blocks')
        self.lookup={}
        for i,b in enumerate(self.blocks):
            for cell in b.cells():
                if cell in self.lookup:raise ValueError('Overlapping ice blocks')
                self.lookup[cell]=i
        self.tiles=tiles or {}
        self.reset()

    @classmethod
    def load(cls,stage,path):
        data=json.loads(path.read_text(encoding='utf-8')).get(stage.FOLDER+'/'+stage.scene_id,[])
        blocks=[IceBlock(**r) for r in data]
        tiles={}
        for b in blocks:
            if b.col+b.width>stage.width//16 or b.row+b.height>stage.height//16:
                raise ValueError('Ice block outside stage')
            for col,row in b.cells():
                words=[]
                for name in ('FG Low','FG High'):
                    w,h,_,raw=stage.layers[name]
                    words.append(struct.unpack_from('<H',raw,2*(row*w+col))[0])
                if not any(t!=65535 and t&0xf000 for t in words):
                    raise ValueError('Ice block cell has no original collision tile')
                tiles[col,row]=next(t for t in reversed(words) if t!=65535)
        return cls(blocks,tiles)

    def reset(self):
        self.ages=[-1]*len(self.blocks)

    def configure(self,native):
        if self.blocks:native.configure_ice_blocks(b.native_row() for b in self.blocks)
        self.reset()

    def observe(self,native):
        if len(native.ice_block_ages)!=len(self.blocks):raise ValueError('Native ice block state mismatch')
        self.ages=list(native.ice_block_ages)

    def transform(self,tile,col,row):
        i=self.lookup.get((col,row))
        return 65535 if i is not None and self.ages[i]>=0 else tile

    def draw(self,image,cx,cy,tile_image):
        for (col,row),i in self.lookup.items():
            age=self.ages[i]
            if not 0<=age<45 or (col,row) not in self.tiles:continue
            im=tile_image(self.tiles[col,row])
            for j in range(4):
                dx=j%2*8;dy=j//2*8
                piece=im.crop((dx,dy,dx+8,dy+8))
                x=col*16+dx-cx+round((1 if dx else -1)*age*.65)
                y=row*16+dy-cy+round(age*age*.10-age*(1+j%2))
                if -8<x<image.width and -8<y<image.height:image.alpha_composite(piece,(x,y))
