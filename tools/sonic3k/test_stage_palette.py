#!/usr/bin/env python3
"""Original HCZ1 palette entries, indexed pixels, clipping and tile flips."""
import argparse
import io
from pathlib import Path
from PIL import Image
from export_aiz import Pack
from stage_palette import TerrainPalette


def main(pack):
    folder='3K_HCZ1';p=TerrainPalette(pack,folder)
    assert [len(bank) for bank in p.banks]==[0,160,64,0,0,0,0,0]
    assert set(p.banks[1])=={i for row in (0,1,4,5,8,9,10,11,13,14) for i in range(row*16,row*16+16)}
    with Image.open(io.BytesIO(pack.read('Data/Stages/'+folder+'/16x16Tiles.gif'))) as atlas:
        dry=atlas.convert('RGBA');dry.putalpha(atlas.point([0]+[255]*255,mode='L'))
        changed=0
        for y in range(atlas.height):
            for x in range(16):
                i=atlas.getpixel((x,y));a=dry.getpixel((x,y));b=p.atlas.getpixel((x,y))
                assert b[:3]==p.banks[1].get(i,a[:3]) and a[3]==b[3]
                changed+=int(a[3]>0 and a!=b)
        assert changed>0
        tile=next(i for i in range(1024) if dry.crop((0,i*16,16,(i+1)*16)).tobytes()!=p.tile(i).tobytes() and p.tile(i).getbbox())
        a=dry.crop((0,tile*16,16,(tile+1)*16));b=p.tile(tile)
        for flag,flip in ((1024,Image.Transpose.FLIP_LEFT_RIGHT),(2048,Image.Transpose.FLIP_TOP_BOTTOM),(3072,Image.Transpose.ROTATE_180)):
            assert p.tile(tile|flag).tobytes()==b.transpose(flip).tobytes()
        mask=p.mask((16,16),0,100,108,[])
        c=p.compose(a,tile,mask,0,0)
        assert c.crop((0,0,16,8)).tobytes()==a.crop((0,0,16,8)).tobytes()
        assert c.crop((0,8,16,16)).tobytes()==b.crop((0,8,16,16)).tobytes()
        assert p.compose(a,tile,p.mask((16,16),0,100,116,[]),0,0).tobytes()==a.tobytes()
        assert p.compose(a,tile,p.mask((16,16),0,100,100,[]),0,0).tobytes()==b.tobytes()
        pool=p.mask((32,32),380,1270,2000,[(3,384,1280,2688,1568)])
        assert pool.getpixel((3,10))==0 and pool.getpixel((4,9))==0 and pool.getpixel((4,10))==255
        assert p.mask((16,16),640,1568,2000,[(3,384,1280,2688,1568)]).getbbox() is None
    print(f'HCZ1: 160 bank-1 colors, {changed} changed opaque atlas pixels; all indexed colors, transparency, flips, waterline and pool clipping OK')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pack',type=Path)
    main(Pack(p.parse_args().pack))
