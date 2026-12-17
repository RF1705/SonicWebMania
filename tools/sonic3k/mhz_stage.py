"""Original-archive Mushroom Hill geometry and limited movement preview.

No original boss, seasonal palette, intro or object behavior is implied.
The engine must supply a verified exit signal from Launch Base.
"""
from pathlib import Path
from PIL import Image,ImageDraw
from hcz_stage import HydroStage
from objects import GameState
from rings import RingState
from springs import Springs
from plane_switches import write_switches
from sprite_animation import SpriteFile,SonicAnimator


class MushroomHill(HydroStage):
    def __init__(self,pack,folder='3K_MHZ',scene_id='1'):
        if (folder,scene_id) not in (('3K_MHZ','1'),('3K_MHZ','2')):
            raise ValueError('Not a Mushroom Hill scene')
        super().__init__(pack,folder,scene_id)
        self.game=GameState()
        self.rings=RingState(pack,folder,scene_id)
        self.springs=Springs(pack,folder,scene_id)
        self.sonic=SonicAnimator(SpriteFile(pack,'3K_Players/Sonic.bin'))
        self.angle=0

    def start_native(self,probe,directory,plane=0):
        from viewer import Native
        fixture,springs,platforms,switches=(Path(directory)/n for n in ('mhz.geo','mhz-springs','mhz-platforms','mhz-switches'))
        self.fixture(fixture);self.springs.write(springs);platforms.write_text('')
        write_switches(self.pack,switches,self.FOLDER,self.scene_id)
        return Native(probe,fixture,plane,springs,platforms,switches)

    def tick_native(self,native,direction=0,jump=False,down=False,up=False):
        g=self.game
        if g.lives<=0:return
        g.tick()
        action=g.pending;g.pending=0
        native.tick(g.knock if action==8 else direction,jump,down,action=action,boosted=bool(g.speed))
        if native.fallen or action==4:
            if action!=4:g.die()
            g.pending=0
            self.rings.collected.clear();self.rings.sparkles.clear()
            g.collected_count=0;g.defeated.clear()
            self.springs.age=0;self.springs.active.clear()
        else:
            self.rings.tick(*native.state[:2]);g.collect(len(self.rings.collected))
            self.springs.tick(native.fired)
        self.sonic.tick(native.vx,native.state[2],direction,native.charge,native.crouch,native.rolling)
        self.angle=native.angle if native.state[2] else 0

    def render(self,x,y):
        cx,cy=self.camera(x,y)
        im=Image.new('RGBA',(self.W,self.H),(88,136,188,255))
        for name in self.behind:self.draw_layer(im,name,cx,cy,None)
        self.rings.draw(im,cx,cy);self.springs.draw(im,cx,cy)
        self.sonic.draw(im,round(x)-cx,round(y)-cy,self.angle)
        for name in self.front:self.draw_layer(im,name,cx,cy,None)
        ImageDraw.Draw(im).text((5,5),f'MUSHROOM HILL {self.scene_id} | GEOMETRY PREVIEW',fill='white',stroke_width=1,stroke_fill='black')
        return im.convert('RGB')


def main():
    import argparse
    import tempfile
    from export_aiz import Pack
    from viewer import interactive
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('pack',type=Path);p.add_argument('probe',nargs='?',type=Path)
    p.add_argument('--act',default='1',choices=('1','2'))
    p.add_argument('--screenshot',type=Path)
    a=p.parse_args()
    scene=MushroomHill(Pack(a.pack),scene_id=a.act)
    if a.screenshot:
        scene.render(*(v/65536 for v in scene.spawn)).save(a.screenshot)
    elif a.probe:
        with tempfile.TemporaryDirectory() as tmp:
            native=scene.start_native(a.probe,Path(tmp))
            try:interactive(scene,native)
            finally:native.close()
    else:p.error('Provide a native probe or --screenshot')


if __name__=='__main__':main()
