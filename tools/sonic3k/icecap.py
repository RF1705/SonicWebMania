"""IceCap terrain and opt-in snowboard preview."""
from pathlib import Path
from PIL import Image,ImageDraw
from hcz_stage import HydroStage
from objects import GameState
from icz_snowboard import Snowboard
from icz_ice import IceTerrain
from icz_blocks import IceBlocks
from icz_icicles import Icicles
from icz_platforms import IcePlatforms
from icz_weather import Weather
from icz_enemies import Enemies
from icz_icedus import Icedus
from icz_freeze import Freezing
from icz_froster import Froster
from cnz_clear import Capsule
from rings import RingState
from sprite_animation import SpriteFile,SonicAnimator


class IceCap(HydroStage):
    def __init__(self,pack,folder,scene_id,snowboard_config=None,ice_config=None,blocks_config=None,icicles_config=None,platforms_config=None,weather_config=None,enemies_config=None,icedus_config=None,freeze_config=None,froster_config=None):
        super().__init__(pack,folder,scene_id)
        self.game=GameState()
        self.rings=RingState(pack,folder,scene_id)
        self.sonic=SonicAnimator(SpriteFile(pack,'3K_Players/Sonic.bin'))
        self.angle=0;self.boss=Icedus.load(self,icedus_config) if icedus_config is not None else None;self.jump_attack=False;self.plane=0
        self.enemies=Enemies.load(self,enemies_config) if enemies_config is not None else Enemies()
        self.snowboard=Snowboard.load(self,snowboard_config) if snowboard_config is not None else None
        self.ice=IceTerrain.load(self,ice_config) if ice_config is not None else IceTerrain()
        self.blocks=IceBlocks.load(self,blocks_config) if blocks_config is not None else IceBlocks()
        self.icicles=Icicles.load(self,icicles_config) if icicles_config is not None else Icicles()
        self.platforms=IcePlatforms.load(self,platforms_config) if platforms_config is not None else IcePlatforms()
        if froster_config is not None and (folder,scene_id) in (('3K_ICZ','2'),('3K_ICZ2','1')):
            self.boss=Froster.load(self,froster_config,self.platforms)
        self.weather=Weather.load(self,weather_config) if weather_config is not None else Weather()
        self.freezing=Freezing.load(self,freeze_config) if freeze_config is not None else Freezing()
        self.clear=Capsule.from_stage(self) if (folder,scene_id) in (('3K_ICZ','2'),('3K_ICZ2','1')) else None
        self.elapsed=0
        self.animated=None
        if self.weather.tiles_sprite:
            import io
            from animated_tiles import AnimatedTiles
            with Image.open(io.BytesIO(pack.read('Data/Stages/'+folder+'/16x16Tiles.gif'))) as atlas:
                self.animated=AnimatedTiles(pack,folder,atlas.getpalette(),scene_id,self.weather.tiles_sprite)

    def tile(self,value):
        if self.animated is not None:
            tile=self.animated.tile(value)
            if tile is not None:return tile
        return super().tile(value)

    def start_native(self,probe,directory,plane=0):
        from viewer import Native
        fixture=Path(directory)/'icz.geo'
        self.fixture(fixture)
        springs=Path(directory)/'icz-springs';springs.write_text('')
        platforms=Path(directory)/'icz-platforms';self.platforms.write(platforms)
        native=Native(probe,fixture,plane,springs,platforms)
        try:
            self.ice.configure(native)
            self.blocks.configure(native)
            self.platforms.configure(native)
        except Exception:
            native.close()
            raise
        if self.snowboard:self.snowboard.reset()
        self.icicles.reset()
        self.weather.reset();self.freezing.reset()
        self.elapsed=0
        if self.clear:self.clear.reset()
        self.enemies.reset();self.jump_attack=False;self.plane=plane
        if isinstance(self.boss,Froster):self.boss.bind(native)
        elif self.boss:self.boss.reset()
        if self.animated is not None:self.animated.clock=0
        return native

    def tick_native(self,native,direction=0,jump=False,down=False,up=False):
        g=self.game
        if g.lives<=0:return
        if self.clear and self.clear.opened:
            self.clear.tick(*native.state[:2],self.boss,g,self.elapsed,jump)
            return
        self.elapsed+=1
        g.tick()
        action=g.pending;g.pending=0
        blocked=self.freezing.before_tick(native,g,jump,action)
        if blocked:direction=0;jump=down=False;self.jump_attack=False
        if g.pending:
            action=g.pending;g.pending=0
        if self.snowboard and not action:self.snowboard.before_tick(native)
        if action:self.jump_attack=False
        elif native.state[2]:self.jump_attack=bool(jump and not down and not (self.snowboard and self.snowboard.active))
        native.tick(g.knock if action==8 else direction,jump,down,action=action,boosted=bool(g.speed))
        if native.state[2]:self.jump_attack=False
        if native.fallen or action==4:
            if action!=4:g.die()
            g.pending=0
            self.rings.collected.clear();self.rings.sparkles.clear()
            g.collected_count=0
            if self.snowboard:self.snowboard.reset()
            self.icicles.reset()
            self.platforms.reset(native.clock)
            self.weather.reset();self.freezing.reset()
            self.elapsed=0
            if self.clear:self.clear.reset()
            self.enemies.reset();self.jump_attack=False;g.defeated.clear()
            if isinstance(self.boss,Froster):self.boss.bind(native)
            elif self.boss:self.boss.reset()
        else:
            if self.snowboard:self.snowboard.after_tick(native)
            self.rings.tick(*native.state[:2])
            g.collect(len(self.rings.collected))
            self.freezing.after_tick(native,g)
            if self.freezing.frozen:self.jump_attack=False
            self.icicles.tick(native,g,self.height)
            if not g.pending:
                bounce=self.enemies.tick(native,g,native.rolling or self.jump_attack)
                if bounce is not None:native.launch(*bounce)
            if self.boss and not g.pending:
                attacking=not self.freezing.frozen and (native.rolling or self.jump_attack)
                if isinstance(self.boss,Froster):bounce=self.boss.tick(native,attacking,g,self.freezing)
                else:bounce=self.boss.tick(native,attacking,g)
                if bounce is not None:native.launch(*bounce)
            self.weather.tick(*native.state[:2],native.vx,native.state[2],bool(self.snowboard and self.snowboard.active))
        if self.clear and not native.fallen and action!=4:
            if self.freezing.frozen or native.plane!=getattr(getattr(self.boss,'arena',None),'plane',0):
                self.clear.previous=None
            else:self.clear.tick(*native.state[:2],self.boss,g,self.elapsed)
        self.plane=native.plane
        self.blocks.observe(native)
        self.platforms.clock=native.clock
        if self.animated is not None:self.animated.clock=self.weather.age
        self.sonic.tick(native.vx,native.state[2],direction,native.charge,native.crouch,native.rolling)
        self.angle=native.angle if native.state[2] else 0

    def render(self,x,y):
        cx,cy=self.camera(x,y)
        image=Image.new('RGBA',(self.W,self.H),(112,160,208,255))
        for name in self.backgrounds:
            self.draw_layer(image,name,cx,cy,None,bg_offset=self.weather.age*self.weather.drift.get(name,0))
        if self.weather.intensity>0:self.weather.draw(image,cx,cy,0)
        for name in self.behind:
            if name not in self.backgrounds:self.draw_layer(image,name,cx,cy,None,transform=self.blocks.transform if name=='FG Low' else None)
        self.blocks.draw(image,cx,cy,self.tile)
        self.rings.draw(image,cx,cy)
        self.platforms.draw(image,cx,cy)
        self.icicles.draw(image,cx,cy)
        self.enemies.draw(image,cx,cy,self.game,self.plane)
        if self.boss and self.plane==self.boss.arena.plane:self.boss.draw(image,cx,cy)
        if self.clear:self.clear.draw(image,cx,cy)
        if self.weather.intensity>0:self.weather.draw(image,cx,cy,1)
        self.weather.draw_trail(image,cx,cy)
        if not self.snowboard or not self.snowboard.draw(image,x-cx,y-cy,self.angle):
            self.sonic.draw(image,round(x)-cx,round(y)-cy,self.angle)
        self.freezing.draw(image,cx,cy,x,y)
        for name in self.front:self.draw_layer(image,name,cx,cy,None,transform=self.blocks.transform if name=='FG High' else None)
        if self.weather.intensity>0:self.weather.draw(image,cx,cy,2)
        ImageDraw.Draw(image).text((5,5),f'ICECAP | RINGS {self.game.rings} LIVES {self.game.lives} SCORE {self.game.score}',fill='white',stroke_width=1,stroke_fill='black')
        if self.snowboard and self.snowboard.active:
            ImageDraw.Draw(image).text((5,18),'SNOWBOARD | LEFT/DOWN BRAKE | SPACE JUMP',fill='white',stroke_width=1,stroke_fill='black')
        if self.boss and self.boss.active and not self.boss.complete:
            ImageDraw.Draw(image).text((5,31),f'{self.boss.NAME} | HP {self.boss.hp}',fill='white',stroke_width=1,stroke_fill='black')
        if self.freezing.frozen:
            ImageDraw.Draw(image).text((5,45),f'FROZEN | JUMP {self.freezing.presses}/{self.freezing.ESCAPE_PRESSES}',fill='white',stroke_width=1,stroke_fill='black')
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
    p.add_argument('--snowboard',type=Path,help='Local snowboard route configuration')
    p.add_argument('--ice',type=Path,help='Local ice surface configuration')
    p.add_argument('--blocks',type=Path,help='Local breakable ice block configuration')
    p.add_argument('--icicles',type=Path,help='Local falling icicle configuration')
    p.add_argument('--platforms',type=Path,help='Local moving ice platform configuration')
    p.add_argument('--weather',type=Path,help='Local snow, background drift and animated tile configuration')
    p.add_argument('--enemies',type=Path,help='Local IceCap enemy sprite and placement configuration')
    p.add_argument('--icedus',type=Path,help='Local Big Icedus arena configuration')
    p.add_argument('--freeze',type=Path,help='Local IceCap Act 2 freezing hazard configuration')
    p.add_argument('--froster',type=Path,help='Local Egg Froster arena and linked platform configuration')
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
        return IceCap(pack,folder,act,a.snowboard,a.ice,a.blocks,a.icicles,a.platforms,a.weather,a.enemies,a.icedus,a.freeze,a.froster)
    scene=factory(Pack(a.pack),a.folder,a.act)
    with tempfile.TemporaryDirectory() as tmp:
        native=scene.start_native(a.probe,Path(tmp))
        from cnz_transition import CarnivalTransition
        from hcz_stage import next_regular_scene
        from launch_base import LaunchBase
        def launch_factory(pack,folder,act):return LaunchBase(pack,folder,act,a.lbz_security,a.lbz_cylinders,a.lbz_elevators,a.lbz_spikes,a.lbz_enemies,a.lbz_hammer,a.lbz_platforms,a.lbz_ball_shooter)
        transition=CarnivalTransition(scene,native,a.probe,Path(tmp),factory,next_regular_scene,ice_factory=factory,launch_factory=launch_factory)
        try:interactive(scene,native,transition,flight_controls=True)
        finally:transition.close()


if __name__=='__main__':main()
