"""Initial Carnival Night terrain preview, using only local game resources."""
from pathlib import Path
from PIL import Image,ImageDraw
from hcz_stage import HydroStage
from objects import GameState
from cnz_barrels import Barrels
from cnz_bounce import BounceObjects
from cnz_cannon import Cannons
from cnz_orbits import Orbits
from cnz_lighting import Lighting
from cnz_enemies import Enemies
from cnz_bowling import BowlingSpin
from rings import RingState
from animated_tiles import AnimatedTiles
from sprite_animation import SpriteFile,SonicAnimator


class CarnivalNight(HydroStage):
    def __init__(self,pack,folder,scene_id,orbit_config=None,lighting=None,tiles_sprite=None,bowling_config=None):
        super().__init__(pack,folder,scene_id)
        self.game=GameState()
        self.sonic=SonicAnimator(SpriteFile(pack,'3K_Players/Sonic.bin'))
        self.angle=0;self.boss=None
        self.barrels=Barrels.from_stage(self)
        self.bounces=BounceObjects.from_stage(self)
        self.cannons=Cannons.from_stage(self)
        self.enemies=Enemies.from_stage(self)
        self.rings=RingState(pack,folder,scene_id)
        self.orbits=Orbits.from_stage(self,orbit_config)
        self.lighting=lighting if lighting is not None else Lighting()
        if bowling_config is not None:self.boss=BowlingSpin.load(self,bowling_config)
        self.animated=None
        self.animation_warning=None
        import io
        path=tiles_sprite or '3K_CNZ/AniTiles.bin'
        try:
            pack.read('Data/Sprites/'+path)
            with Image.open(io.BytesIO(pack.read('Data/Stages/'+folder+'/16x16Tiles.gif'))) as atlas:
                self.animated=AnimatedTiles(pack,folder,atlas.getpalette(),scene_id,path)
        except (KeyError,ValueError) as exc:
            if tiles_sprite is not None:raise
            self.animation_warning=str(exc)

    def tile(self,value):
        if self.animated is not None:
            tile=self.animated.tile(value)
            if tile is not None:return tile
        return super().tile(value)

    def start_native(self,probe,directory,plane=0):
        from viewer import Native
        fixture=Path(directory)/'cnz.geo'
        self.fixture(fixture)
        springs=Path(directory)/'cnz-springs';springs.write_text('')
        platforms=Path(directory)/'cnz-barrels';self.barrels.write(platforms)
        self.orbits.append(platforms)
        self.barrels.reset();self.bounces.reset();self.cannons.reset()
        self.lighting.reset();self.enemies.reset()
        if self.boss:self.boss.reset()
        if self.animated is not None:self.animated.clock=0
        native=Native(probe,fixture,plane,springs,platforms)
        try:self.orbits.configure(native,len(self.barrels.rows))
        except Exception:
            native.close()
            raise
        return native

    def reset_after_death(self,native,count_life=True):
        if count_life:self.game.die()
        self.game.pending=0
        self.barrels.reset();self.bounces.reset();self.cannons.reset()
        self.orbits.reset(native.clock)
        self.lighting.reset();self.enemies.reset()
        self.rings.collected.clear();self.rings.sparkles.clear()
        self.game.collected_count=0
        self.game.defeated.clear()
        if self.boss:self.boss.reset()

    def tick_native(self,native,direction=0,jump=False,down=False,up=False):
        g=self.game
        if g.lives<=0:return
        g.tick()
        action=g.pending;g.pending=0
        before=native.state[:2]
        if action==4:
            native.tick(0,action=4)
            self.reset_after_death(native,count_life=False)
        elif action==8:
            self.cannons.reset()
            native.tick(g.knock,action=8)
        else:
            self.barrels.tick(native,up,down)
            held=self.cannons.tick(native,direction,jump,down,up)
            if not held:native.tick(direction,jump,down and not 0<=native.riding<len(self.barrels.rows),boosted=bool(g.speed))
            if native.fallen:self.reset_after_death(native)
            elif not held and not self.cannons.capture(native,before):
                self.bounces.tick(native,before)
                self.rings.tick(*native.state[:2])
                g.collect(len(self.rings.collected))
                recoil=self.enemies.tick(*native.state[:2],native.rolling or not native.state[2],g,rolling=native.rolling and native.state[2])
                if recoil is not None and not g.pending:native.launch(*recoil)
                if self.boss and not g.pending:
                    self.boss.tick(native,native.rolling or not native.state[2],g)
        self.orbits.clock=native.clock
        if not native.fallen and action!=4:self.lighting.tick(*native.state[:2],native.clock)
        if self.animated is not None:self.animated.clock=native.clock
        self.sonic.tick(native.vx,native.state[2],direction,native.charge,native.crouch,native.rolling)
        self.angle=native.angle if native.state[2] else 0

    def floor_tile(self,col,row):
        import struct
        for name in ('FG High','FG Low'):
            w,h,_,raw=self.layers[name]
            tile=struct.unpack_from('<H',raw,2*(row*w+col))[0]
            if tile!=65535:return self.tile(tile)
        return None

    def render(self,x,y):
        cx,cy=self.camera(x,y)
        image=Image.new('RGBA',(self.W,self.H),(32,24,64,255))
        transform=self.boss.transform if self.boss else None
        for name in self.behind:
            self.draw_layer(image,name,cx,cy,None,transform=transform if name=='FG Low' else None)
        self.barrels.draw(image,cx,cy)
        self.orbits.draw(image,cx,cy)
        self.bounces.draw(image,cx,cy)
        self.rings.draw(image,cx,cy)
        self.enemies.draw(image,cx,cy,self.game)
        if self.boss:self.boss.draw(image,cx,cy,self.floor_tile)
        if self.cannons.active is None and (not self.game.immunity or self.game.immunity//4%2==0):
            self.sonic.draw(image,round(x)-cx,round(y)-cy,self.angle)
        self.cannons.draw(image,cx,cy)
        for name in self.front:
            self.draw_layer(image,name,cx,cy,None,transform=transform if name=='FG High' else None)
        image=self.lighting.apply(image)
        d=ImageDraw.Draw(image)
        d.text((5,5),f'CARNIVAL NIGHT | RINGS {self.game.rings} LIVES {self.game.lives} SCORE {self.game.score}',fill='white',stroke_width=1,stroke_fill='black')
        if self.boss and self.boss.active and not self.boss.complete:
            d.text((5,18),f'BOWLING SPIN | HP {self.boss.hp}',fill='white',stroke_width=1,stroke_fill='black')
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
    p.add_argument('--orbits',type=Path,help='Local JSON orbital platform configuration')
    p.add_argument('--lighting',type=Path,help='Local JSON blackout/restoration regions')
    p.add_argument('--tiles-sprite',help='Explicit local animated tile sprite resource path')
    p.add_argument('--bowling',type=Path,help='Local Bowling Spin arena configuration')
    a=p.parse_args()
    config=Orbits.load(a.orbits,a.folder,a.act) if a.orbits else None
    lighting=Lighting.load(a.lighting,a.folder,a.act) if a.lighting else None
    scene=CarnivalNight(Pack(a.pack),a.folder,a.act,config,lighting,a.tiles_sprite,a.bowling)
    if scene.animation_warning:print('Animated tiles unavailable:',scene.animation_warning)
    with tempfile.TemporaryDirectory() as tmp:
        native=scene.start_native(a.probe,Path(tmp))
        class Preview:
            def tick(self,direction,jump=False,down=False,up=False):
                scene.tick_native(native,direction,jump,down,up)
            def render(self):return scene.render(*native.state[:2])
        try:interactive(scene,native,Preview(),flight_controls=True)
        finally:native.close()


if __name__=='__main__':main()
