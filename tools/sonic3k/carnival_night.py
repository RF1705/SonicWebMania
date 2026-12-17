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
from cnz_gravitron import Gravitron
from cnz_clear import Capsule
from water import WaterState
from cnz_transition import CarnivalTransition
from hcz_stage import next_regular_scene
from rings import RingState
from animated_tiles import AnimatedTiles
from sprite_animation import SpriteFile,SonicAnimator


class CarnivalNight(HydroStage):
    def __init__(self,pack,folder,scene_id,orbit_config=None,lighting=None,tiles_sprite=None,bowling_config=None,gravitron_config=None):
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
        if (folder,scene_id) in (('3K_CNZ','1'),('3K_CNZ1','1')) and bowling_config is not None:
            self.boss=BowlingSpin.load(self,bowling_config)
        elif (folder,scene_id) in (('3K_CNZ','2'),('3K_CNZ2','1')) and gravitron_config is not None:
            self.boss=Gravitron.load(self,gravitron_config)
        self.clear=Capsule.from_stage(self) if (folder,scene_id) in (('3K_CNZ','2'),('3K_CNZ2','1')) else None
        self.elapsed=0
        self.water=None;self.water_warning=None;self.jump_attack=False
        if self.entities.get('Water'):
            try:self.water=WaterState(pack,self.entities['Water'],dry_level=self.height+64)
            except (KeyError,ValueError) as exc:self.water_warning=str(exc)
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
        if self.water:self.water.reset()
        if self.clear:self.clear.reset()
        self.elapsed=0
        self.jump_attack=False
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
        if self.water:self.water.reset()
        if self.clear:self.clear.reset()
        self.elapsed=0
        self.jump_attack=False

    def tick_native(self,native,direction=0,jump=False,down=False,up=False):
        g=self.game
        if g.lives<=0:return
        if self.clear and self.clear.opened:
            self.clear.tick(*native.state[:2],self.boss,g,self.elapsed,jump)
            return
        self.elapsed+=1
        g.tick()
        action=g.pending;g.pending=0
        before=native.state[:2]
        if action==4:
            native.tick(0,action=4)
            self.reset_after_death(native,count_life=False)
        elif action==8:
            self.cannons.reset();self.jump_attack=False
            native.tick(g.knock,action=8)
        else:
            self.barrels.tick(native,up,down)
            held=self.cannons.tick(native,direction,jump,down,up)
            if not held:
                crouch=down and not 0<=native.riding<len(self.barrels.rows)
                if native.state[2]:self.jump_attack=bool(jump and not crouch)
                if isinstance(self.boss,Gravitron):
                    native.set_ground_pull(self.boss.ground_pull(native,jump))
                native.tick(direction,jump,crouch,boosted=bool(g.speed))
                if native.state[2]:self.jump_attack=False
            else:self.jump_attack=False
            if native.fallen:self.reset_after_death(native)
            else:
                if self.water:
                    self.water.tick(*native.state[:2],g)
                    if self.water.transition is not None:native.set_underwater(self.water.underwater)
            if not native.fallen and not g.pending and not held and not self.cannons.capture(native,before):
                self.bounces.tick(native,before)
                self.rings.tick(*native.state[:2])
                g.collect(len(self.rings.collected))
                recoil=self.enemies.tick(*native.state[:2],native.rolling or self.jump_attack,g,rolling=native.rolling and native.state[2])
                if recoil is not None and not g.pending:native.launch(*recoil)
                if self.boss and not g.pending:
                    bounce=self.boss.tick(native,native.rolling or self.jump_attack,g)
                    if bounce is not None and not g.pending:native.launch(*bounce)
        if self.clear and not native.fallen and action!=4:
            self.clear.tick(*native.state[:2],self.boss,g,self.elapsed)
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
        if self.clear:self.clear.draw(image,cx,cy)
        if self.cannons.active is None and (not self.game.immunity or self.game.immunity//4%2==0):
            self.sonic.draw(image,round(x)-cx,round(y)-cy,self.angle)
        self.cannons.draw(image,cx,cy)
        for name in self.front:
            self.draw_layer(image,name,cx,cy,None,transform=transform if name=='FG High' else None)
        if self.water:self.water.draw(image,cx,cy,x,y)
        image=self.lighting.apply(image)
        d=ImageDraw.Draw(image)
        d.text((5,5),f'CARNIVAL NIGHT | RINGS {self.game.rings} LIVES {self.game.lives} SCORE {self.game.score}',fill='white',stroke_width=1,stroke_fill='black')
        if self.water and self.water.underwater:
            d.text((self.W-90,18),f'AIR {self.water.air/60:.1f}s',fill='white',stroke_width=1,stroke_fill='black')
        if self.boss and self.boss.active and not self.boss.complete:
            d.text((5,18),f'{getattr(self.boss,"NAME","BOWLING SPIN")} | HP {self.boss.hp}',fill='white',stroke_width=1,stroke_fill='black')
        image=image.convert('RGB')
        if self.clear and self.clear.opened:self.clear.results.draw(image)
        return image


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
    p.add_argument('--gravitron',type=Path,help='Local Egg Gravitron arena configuration')
    p.add_argument('--icz-froster',type=Path,help='Local Egg Froster arena configuration')
    p.add_argument('--icz-freeze',type=Path,help='Local IceCap freezing hazard configuration')
    p.add_argument('--icz-icedus',type=Path,help='Local Big Icedus arena configuration')
    p.add_argument('--icz-enemies',type=Path,help='Local IceCap enemy configuration')
    p.add_argument('--icz-weather',type=Path,help='Local IceCap weather configuration')
    p.add_argument('--icz-platforms',type=Path,help='Local IceCap moving platform configuration')
    p.add_argument('--icz-icicles',type=Path,help='Local IceCap falling icicle configuration')
    p.add_argument('--icz-blocks',type=Path,help='Local IceCap breakable block configuration')
    p.add_argument('--icz-ice',type=Path,help='Local IceCap ice surface configuration')
    p.add_argument('--icz-snowboard',type=Path,help='Local IceCap snowboard route configuration')
    p.add_argument('--lbz-ball-shooter',type=Path,help='Local Egg Cannon arena configuration')
    p.add_argument('--lbz-platforms',type=Path,help='Local Launch Base moving platform configuration')
    p.add_argument('--lbz-hammer',type=Path,help='Local Twin Hammer arena configuration')
    p.add_argument('--lbz-enemies',type=Path,help='Local Launch Base enemy configuration')
    p.add_argument('--lbz-spikes',type=Path,help='Local rotating spike configuration')
    p.add_argument('--lbz-elevators',type=Path,help='Local Launch Base elevator configuration')
    p.add_argument('--lbz-cylinders',type=Path,help='Local Launch Base spiral transport configuration')
    p.add_argument('--lbz-security',type=Path,help='Local Launch Base alarm configuration')
    a=p.parse_args()
    def factory(pack,folder,act):
        config=Orbits.load(a.orbits,folder,act) if a.orbits else None
        lighting=Lighting.load(a.lighting,folder,act) if a.lighting else None
        scene=CarnivalNight(pack,folder,act,config,lighting,a.tiles_sprite,a.bowling,a.gravitron)
        if scene.animation_warning:print('Animated tiles unavailable:',scene.animation_warning)
        if scene.water_warning:print('Water unavailable:',scene.water_warning)
        return scene
    scene=factory(Pack(a.pack),a.folder,a.act)
    with tempfile.TemporaryDirectory() as tmp:
        native=scene.start_native(a.probe,Path(tmp))
        from icecap import IceCap
        def ice_factory(pack,folder,act):return IceCap(pack,folder,act,a.icz_snowboard,a.icz_ice,a.icz_blocks,a.icz_icicles,a.icz_platforms,a.icz_weather,a.icz_enemies,a.icz_icedus,a.icz_freeze,a.icz_froster)
        from launch_base import LaunchBase
        def launch_factory(pack,folder,act):return LaunchBase(pack,folder,act,a.lbz_security,a.lbz_cylinders,a.lbz_elevators,a.lbz_spikes,a.lbz_enemies,a.lbz_hammer,a.lbz_platforms,a.lbz_ball_shooter)
        transition=CarnivalTransition(scene,native,a.probe,Path(tmp),factory,next_regular_scene,ice_factory=ice_factory,launch_factory=launch_factory)
        try:interactive(scene,native,transition,flight_controls=True)
        finally:transition.close()


if __name__=='__main__':main()
