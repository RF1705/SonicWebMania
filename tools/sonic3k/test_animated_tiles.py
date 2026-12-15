#!/usr/bin/env python3
"""Original FXAniTiles placement, indexed palette, frame timing and render checks."""
import argparse
import io
from pathlib import Path
from PIL import Image
from export_aiz import Pack
from act_transition import Act2Geometry
from viewer import Scene
from objects import GameState


def main(pack,screenshot=None):
    a,b=Scene(pack),Act2Geometry(pack,GameState())
    expected=[[(143,0,0,704,True),(144,1,0,701,True),(145,2,0,707,True)],
              [(454,3,0,121,True),(455,4,0,124,True),(456,5,0,127,True),(457,6,0,114,True)]]
    for i,scene in enumerate((a,b)):
        animated=scene.animated
        assert animated.rows==expected[i]
        assert set(animated.mapping)==set(range(701,709) if i==0 else range(114,137))
        palette=Image.open(io.BytesIO(pack.read(f'Data/Stages/3K_AIZ{i+1}/16x16Tiles.gif'))).getpalette()
        for slot,ani,start,target,animate in animated.rows:
            anim=list(animated.sprites.animations.values())[ani]
            f=anim.frames[0];sheet=Image.open(io.BytesIO(pack.read('Data/Sprites/3K_AIZ/'+('AniTiles.gif' if f.sheet==0 else 'AniTiles2.gif'))))
            animated.clock=0
            for j in range((f.rect[3]-f.rect[1])//16):
                tile=scene.tile(target+j);x,y=f.rect[:2]
                indexed=sheet.crop((x,y+j*16,x+16,y+(j+1)*16));indexed.putpalette(palette)
                reference=indexed.convert('RGBA');reference.putalpha(indexed.point([0]+[255]*255,mode='L'))
                assert tile.tobytes()==reference.tobytes()
                assert scene.tile((target+j)|1024|2048).tobytes()==reference.transpose(Image.Transpose.ROTATE_180).tobytes()
            before=tuple(scene.tile(t).tobytes() for t in animated.mapping if animated.mapping[t][0]==slot)
            animated.clock=anim.frames[0].duration+1
            after=tuple(scene.tile(t).tobytes() for t in animated.mapping if animated.mapping[t][0]==slot)
            assert before!=after,(i,slot)
            animated.clock=sum(f.duration for f in anim.frames)+1
            assert before==tuple(scene.tile(t).tobytes() for t in animated.mapping if animated.mapping[t][0]==slot)
        assert animated.tile(0) is None and animated.tile(65535) is None
        assert scene.tile(0).tobytes()==scene.tiles[0].tobytes()
        print(f'Act {i+1}: {len(animated.rows)} original animations, {len(animated.mapping)} destination tiles; indexed palette, flips, frame change, loop and static fallback OK')
    # Render a real Act 2 view at the upper FireBreath placement.
    b.boss.tick(4400,860,False,b.game)
    b.animated.clock=0;first=b.render(4400,860,True)
    b.animated.clock=5;second=b.render(4400,860,True)
    assert first.tobytes()!=second.tobytes()
    if screenshot:
        first.resize((848,480),Image.Resampling.NEAREST).save(screenshot)
    print('Act 2 real scene: fire animation changes rendered pixels')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pack',type=Path);p.add_argument('--screenshot',type=Path)
    a=p.parse_args();main(Pack(a.pack),a.screenshot)
