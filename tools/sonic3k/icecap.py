"""Initial IceCap terrain preview; snowboard sequence not implemented."""
from pathlib import Path
from PIL import Image,ImageDraw
from hcz_stage import HydroStage
from objects import GameState
from rings import RingState
from sprite_animation import SpriteFile,SonicAnimator


class IceCap(HydroStage):
    def __init__(self,pack,folder,scene_id):
        super().__init__(pack,folder,scene_id)
        self.game=GameState()
        self.rings=RingState(pack,folder,scene_id)
        self.sonic=SonicAnimator(SpriteFile(pack,'3K_Players/Sonic.bin'))
        self.angle=0;self.boss=None

    def start_native(self,probe,directory,plane=0):
        from viewer import Native
        fixture=Path(directory)/'icz.geo'
        self.fixture(fixture)
        return Native(probe,fixture,plane)

    def tick_native(self,native,direction=0,jump=False,down=False,up=False):
        g=self.game
        if g.lives<=0:return
        g.tick()
        action=g.pending;g.pending=0
        native.tick(direction,jump,down,action=action)
        if native.fallen or action==4:
            if action!=4:g.die()
            g.pending=0
            self.rings.collected.clear();self.rings.sparkles.clear()
            g.collected_count=0
        else:
            self.rings.tick(*native.state[:2])
            g.collect(len(self.rings.collected))
        self.sonic.tick(native.vx,native.state[2],direction,native.charge,native.crouch,native.rolling)
        self.angle=native.angle if native.state[2] else 0

    def render(self,x,y):
        cx,cy=self.camera(x,y)
        image=Image.new('RGBA',(self.W,self.H),(112,160,208,255))
        for name in self.behind:self.draw_layer(image,name,cx,cy,None)
        self.rings.draw(image,cx,cy)
        self.sonic.draw(image,round(x)-cx,round(y)-cy,self.angle)
        for name in self.front:self.draw_layer(image,name,cx,cy,None)
        ImageDraw.Draw(image).text((5,5),f'ICECAP | RINGS {self.game.rings} LIVES {self.game.lives} SCORE {self.game.score}',fill='white',stroke_width=1,stroke_fill='black')
        return image.convert('RGB')


def main():
    import argparse
    import tempfile
    from export_aiz import Pack
    from viewer import interactive
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('pack',type=Path)
    p.add_argument('probe',type=Path)
    p.add_argument('--folder',required=True)
    p.add_argument('--act',default='1',choices=('1','2'))
    a=p.parse_args()
    scene=IceCap(Pack(a.pack),a.folder,a.act)
    with tempfile.TemporaryDirectory() as tmp:
        native=scene.start_native(a.probe,Path(tmp))
        class Preview:
            def tick(self,direction,jump=False,down=False,up=False):
                scene.tick_native(native,direction,jump,down,up)
            def render(self):return scene.render(*native.state[:2])
        try:interactive(scene,native,Preview(),flight_controls=True)
        finally:native.close()


if __name__=='__main__':main()
