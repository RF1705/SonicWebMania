#!/usr/bin/env python3
"""Synthetic floor-angle, slope acceleration and sprite rotation checks."""
import argparse
import struct
import tempfile
from pathlib import Path
from PIL import Image
from viewer import Native
from export_aiz import Pack
from sprite_animation import SpriteFile, SonicAnimator


def main(probe, pack):
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)/'slope.geo'
        w,h=32,32
        masks=bytearray(2*1024*38)
        for p in (0,1):
            for i in range(2):
                off=(p*1024+i)*38
                masks[off:off+16]=bytes(i*8+c//2 for c in range(16))
                masks[off+16:off+32]=bytes([1]*16)
                masks[off+33]=19
        def fixture(flip):
            layer=[0xffff]*(w*h)
            for col in range(w):
                c=w-1-col if flip else col
                row=8+c//2
                layer[row*w+col]=0x5000+(c%2)+(0x400 if flip else 0)
            x=160+8 if not flip else w*16-1-(160+8)
            y=(8+10//2)*16+4
            f.write_bytes(b'S3KGEO1\0'+struct.pack('<HHii',w,h,x*65536,y*65536)+masks+struct.pack('<%dH'%(2*w*h),*(layer+[0xffff]*(w*h))))
        for plane in (0,1):
            for flip in (False,True):
                fixture(flip)
                speeds=[]
                for direction in (1,-1):
                    n=Native(probe,f,plane)
                    try:
                        n.tick(0)
                        assert n.state[2] and n.angle==(-19 if flip else 19),(n.state,n.angle)
                        for _ in range(12): n.tick(direction)
                        assert n.state[2] and n.angle==(-19 if flip else 19),(n.state,n.angle)
                        speeds.append(abs(n.vx))
                        n.tick(direction,True)
                        assert not n.state[2] and n.angle==0
                        n.tick(0,action=4); assert n.angle==0
                    finally: n.close()
                downhill,uphill=speeds[::-1] if flip else speeds
                assert downhill>uphill+0.5,(downhill,uphill)
                print(f'Plane {plane}, flip={flip}: downhill={downhill:.5f}, uphill={uphill:.5f}')
    animator=SonicAnimator(SpriteFile(pack,'3K_Players/Sonic.bin'))
    animator.tick(3,True,1)
    images=[]
    for angle in (0,19,-19):
        image=Image.new('RGBA',(100,100));animator.draw(image,50,65,angle)
        assert image.getbbox() is not None
        images.append(image.tobytes())
    assert len(set(images))==3
    print('Original sprite: level and both slope rotations OK')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('probe',type=Path);p.add_argument('pack',type=Path)
    a=p.parse_args();main(a.probe.resolve(),Pack(a.pack))
