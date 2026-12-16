"""Initial Carnival Night terrain preview, using only local game resources."""
from pathlib import Path
from PIL import Image,ImageDraw
from hcz_stage import HydroStage
from objects import GameState
from cnz_barrels import Barrels
from cnz_bounce import BounceObjects
from cnz_cannon import Cannons
from sprite_animation import SpriteFile,SonicAnimator


class CarnivalNight(HydroStage):
    def __init__(self,pack,folder,scene_id):
        super().__init__(pack,folder,scene_id)
        self.game=GameState()
        self.sonic=SonicAnimator(SpriteFile(pack,'3K_Players/Sonic.bin'))
        self.angle=0;self.boss=None
        self.barrels=Barrels.from_stage(self)
        self.bounces=BounceObjects.from_stage(self)
        self.cannons=Cannons.from_stage(self)

    def start_native(self,probe,directory,plane=0):
        from viewer import Native
        fixture=Path(directory)/'cnz.geo'
        self.fixture(fixture)
        springs=Path(directory)/'cnz-springs';springs.write_text('')
        platforms=Path(directory)/'cnz-barrels';self.barrels.write(platforms)
        self.barrels.reset();self.bounces.reset();self.cannons.reset()
        return Native(probe,fixture,plane,springs,platforms)

    def tick_native(self,native,direction=0,jump=False,down=False,up=False):
        if self.game.lives<=0:return
        self.game.tick()
        before=native.state[:2]
        self.barrels.tick(native,up,down)
        held=self.cannons.tick(native,direction,jump,down,up)
        if not held:native.tick(direction,jump,down and native.riding<0)
        if native.fallen:
            self.game.die();self.game.pending=0
            self.barrels.reset();self.bounces.reset();self.cannons.reset()
        elif not held and not self.cannons.capture(native,before):
            self.bounces.tick(native,before)
        self.sonic.tick(native.vx,native.state[2],direction,native.charge,native.crouch,native.rolling)
        self.angle=native.angle if native.state[2] else 0

    def render(self,x,y):
        cx,cy=self.camera(x,y)
        image=Image.new('RGBA',(self.W,self.H),(32,24,64,255))
        for name in self.behind:self.draw_layer(image,name,cx,cy,None)
        self.barrels.draw(image,cx,cy)
        self.bounces.draw(image,cx,cy)
        if self.cannons.active is None:self.sonic.draw(image,round(x)-cx,round(y)-cy,self.angle)
        self.cannons.draw(image,cx,cy)
        for name in self.front:self.draw_layer(image,name,cx,cy,None)
        d=ImageDraw.Draw(image)
        d.text((5,5),f'CARNIVAL NIGHT | RINGS {self.game.rings} LIVES {self.game.lives} SCORE {self.game.score}',fill='white',stroke_width=1,stroke_fill='black')
        return image.convert('RGB')
