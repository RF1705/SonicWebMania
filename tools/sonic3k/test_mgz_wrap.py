#!/usr/bin/env python3
"""Verify original MGZ1 seam metadata, copied collision tiles and initial fall."""
import argparse
import struct
from pathlib import Path
from export_aiz import Pack,Reader
from mgz_wrap import VerticalSeam


def read_layers(pack):
    r=Reader(pack.read('Data/Stages/3K_MGZ/Scene1.bin'),b'SCN\0')
    r.take(16);r.take(r.u8()+1);layers={}
    for _ in range(r.u8()):
        r.u8();name=r.string().rstrip('\0');r.take(2)
        w,h,factor,scroll=r.u16(),r.u16(),r.u16()/256,r.u16()
        r.take(r.u16()*6);r.compressed();layers[name]=(w,h,factor,r.compressed())
    return layers


def floor_between(layers,masks,x,y,end,plane):
    # Match the existing C++ geometry floor-mask query for this local regression.
    for row in range(max(y,0)//16,min(end,4607)//16+1):
        best=None
        for name in ('FG Low','FG High'):
            w,h,_,data=layers[name];v=struct.unpack_from('<H',data,2*(row*w+x//16))[0]
            if v==65535 or not v&(1<<(12+2*plane)):continue
            m=masks[(plane*1024+(v&1023))*38:][:38]
            col=15-x%16 if v&1024 else x%16
            if not m[16+col] or m[col]>15:continue
            f,roof=(0,m[col]) if m[32] else (m[col],15)
            hit=row*16+(15-roof if v&2048 else f)
            if y<=hit<=end:best=hit if best is None else min(best,hit)
        if best is not None:return best
    return None


def main(pack):
    layers=read_layers(pack);s=VerticalSeam.load(pack,layers)
    assert (s.slot,s.copy_slot,s.width,s.height,s.buffer,s.period)==(739,1114,768,288,512,4096)
    assert s.source==(0,0) and s.target==(0,256) and s.extent==(768,32)
    fixed=s.apply(layers);assert s.apply(fixed)==fixed
    changed=0
    for name in ('FG Low','FG High'):
        w,h,_,before=layers[name];after=fixed[name][3];i=w*256*2
        assert before[:i]==after[:i] and after[i:]==before[:w*32*2]
        changed+=sum(a!=b for (a,),(b,) in zip(struct.iter_unpack('<H',before[i:]),struct.iter_unpack('<H',after[i:])))
    assert changed>0
    assert fixed['BG Front']==layers['BG Front'] and fixed['Platform']==layers['Platform']
    r=Reader(pack.read('Data/Stages/3K_MGZ/TileConfig.bin'),b'TIL\0');masks=r.compressed()
    assert len(masks)==2*1024*38
    for plane in (0,1):
        assert floor_between(layers,masks,192,3840,4607,plane) is None
        assert floor_between(fixed,masks,192,3840,4607,plane)==4512
        assert floor_between(fixed,masks,192,0,511,plane)==416
        y=3840.;vy=0.;wraps=0
        for frame in range(1,181):
            vy+=.21875;next_y=y+vy
            hit=floor_between(fixed,masks,192,int(-(-y//1)),int(next_y),plane)
            if hit is not None:
                y=hit;break
            y=next_y
            if y-16>=s.period+s.buffer/2:y-=s.period;wraps+=1
            elif y-16<s.buffer/2:y+=s.period;wraps-=1
        assert y==416 and wraps==1 and frame==78,(plane,y,wraps,frame)
        print(f'Plane {plane}: original spawn -> wrap -> floor y={y}, {frame} frames')
    print(f'MGZ1: 2 x 768 x 32 copied tiles; {changed} changed entries; original scene unchanged')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pack',type=Path)
    main(Pack(p.parse_args().pack))
