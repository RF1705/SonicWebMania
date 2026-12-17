"""Original Marble Garden geometry preview, not a playable zone yet."""
import argparse
import struct
from pathlib import Path
from PIL import Image, ImageDraw
from export_aiz import Pack
from hcz_stage import HydroStage
from objects import GameState
from mgz_wrap import VerticalSeam
from mgz_wheels import DashWheels
from mgz_quake import Quake
from mgz_events import Events
from mgz_enemies import Enemies
from mgz_tunnelbot import Tunnelbot
from sprite_animation import SpriteFile,SonicAnimator


class MarbleGarden(HydroStage):
    def __init__(self,pack,scene_id='1',events=None):
        super().__init__(pack,'3K_MGZ',scene_id)
        self.game=GameState()
        self.sonic=SonicAnimator(SpriteFile(pack,'3K_Players/Sonic.bin'))
        self.player_angle=0
        self.seam=VerticalSeam.load(pack,self.layers) if scene_id=='1' else None
        if self.seam:self.layers=self.seam.apply(self.layers)
        self.wheels=DashWheels(pack,scene_id)
        self.enemies=Enemies.from_pack(pack,scene_id)
        self.boss=Tunnelbot.from_pack(pack,scene_id)
        self.quake=Quake()
        self.events=events if events is not None else Events()
        self.clock=0
        self.flight_pending=self.flight_requested=False
        if scene_id!='2' and any(e.flight for e in self.events.regions):raise ValueError('Flight event requires MGZ2')
        self.descent=self.descent_target=0
        self.moving_tiles={}
        if any(e.descend_to for e in self.events.regions):
            if scene_id!='2':raise ValueError('Descent preview is only supported in MGZ2')
            for name in ('Move Low','Move'):
                w,h,_,raw=self.layers[name]
                for i,(tile,) in enumerate(struct.iter_unpack('<H',raw)):
                    if tile==65535 or not tile&0xf000:continue
                    key=(i%w,i//w)
                    if key in self.moving_tiles and self.moving_tiles[key]!=tile:
                        raise ValueError('Overlapping moving collision tiles require separate masks')
                    if key[0]*16>=self.width or key[1]*16>=self.height:
                        raise ValueError('Moving collision tile outside native geometry')
                    self.moving_tiles[key]=tile
            if not 0<len(self.moving_tiles)<=4096:raise ValueError('Unsupported moving collision tile count')

    def start_native(self,probe,directory,plane=0):
        from viewer import Native
        fixture=directory/('mgz'+self.scene_id+'.geo')
        self.fixture(fixture)
        springs=directory/('mgz'+self.scene_id+'-springs')
        platforms=directory/('mgz'+self.scene_id+'-platforms')
        springs.write_text('');self.wheels.write_fixture(platforms)
        self.wheels.reset();self.enemies.reset()
        if self.boss:self.boss.reset()
        self.quake.reset();self.events.reset();self.clock=0
        self.flight_pending=self.flight_requested=False
        self.descent=self.descent_target=0
        native=Native(probe,fixture,plane,springs,platforms)
        try:
            if self.seam:native.configure_vertical_wrap(self.seam.buffer)
            if self.moving_tiles:native.configure_moving_layer(self.moving_tiles)
        except Exception:
            native.close()
            raise
        return native

    def tick_native(self,native,direction=0,jump=False,down=False):
        if self.game.lives<=0:return
        self.game.tick()
        action=self.game.pending;self.game.pending=0
        if action==4:
            native.tick(0,action=4)
            self.reset_after_death(count_life=False)
            return
        mounted=self.wheels.koma_rider is not None
        if action==8:
            self.wheels.koma_rider=None;self.wheels.koma_release=self.clock+20
            native.tick(self.game.knock,action=8)
        elif mounted:native.tick_koma(direction,jump)
        else:native.tick(direction,jump,down)
        self.clock=native.clock
        if native.fallen:
            self.reset_after_death()
            return
        event=self.events.tick(*native.state[:2],self.clock,self.quake)
        if event is not None:
            region=next(e for e in self.events.regions if e.name==event)
            self.descent_target=max(self.descent_target,region.descend_to)
            self.flight_pending=self.flight_pending or region.flight
        if self.descent<self.descent_target:
            self.descent+=1
            native.set_moving_offset_y(self.descent)
            if native.fallen:
                self.reset_after_death()
                return
        if self.flight_pending and self.descent==self.descent_target:
            self.flight_requested=True
            return
        self.wheels.update_koma_ride(*native.state,native.clock,jump)
        self.wheels.observe_koma(*native.state[:2],native.rolling,native.clock)
        for index in self.wheels.observe(*native.state[:2],native.rolling,native.clock):
            p=self.wheels.paths[index]
            native.start_platform_path(index,p.end[0]-p.start[0],p.end[1]-p.start[1],p.speed)

        self.sonic.tick(native.vx,native.state[2],direction,native.charge,native.crouch,native.rolling)
        self.player_angle=native.angle if native.state[2] else 0
        attacking=native.rolling or not native.state[2]
        self.enemies.tick(*native.state[:2],attacking,native.rolling,self.game)
        if self.boss:
            self.boss.tick(*native.state[:2],attacking,self.game)
            if self.boss.quake:self.trigger_quake(40,5)

    def reset_after_death(self,count_life=True):
        if count_life:self.game.die()
        self.game.pending=0
        self.wheels.reset();self.enemies.reset();self.quake.reset();self.events.reset()
        self.descent=self.descent_target=0
        self.flight_pending=self.flight_requested=False
        if self.boss and not self.boss.defeated:self.boss.reset()

    def trigger_quake(self,duration=60,amplitude=4):
        """Explicit preview event hook; original scene triggers are not decoded yet."""
        self.quake.trigger(self.clock,duration,amplitude)

    def render(self,x,y):
        cx,cy=self.camera(x,y)
        cy=max(0,min(max(0,self.height-self.H),cy+self.quake.offset(self.clock)))
        image=Image.new('RGBA',(self.W,self.H),(32,64,96,255))
        for name in self.behind:
            self.draw_layer(image,name,cx,cy-self.descent if name in ('Move Low','Move') else cy,None)
        self.wheels.draw(image,cx,cy)
        self.enemies.draw(image,cx,cy,self.game)
        if self.boss:self.boss.draw(image,cx,cy)
        if not self.game.immunity or self.game.immunity//4%2==0:
            self.sonic.draw(image,round(x)-cx,round(y)-cy,self.player_angle)
        for name in self.front:self.draw_layer(image,name,cx,cy,None)
        d=ImageDraw.Draw(image)
        d.text((5,5),f'MARBLE GARDEN {self.scene_id} | RINGS {self.game.rings} LIVES {self.game.lives} SCORE {self.game.score}',fill='white',stroke_width=1,stroke_fill='black')
        if self.boss and self.boss.active and not self.boss.defeated:
            d.text((5,18),f'TUNNELBOT | HP {self.boss.hp}',fill='white',stroke_width=1,stroke_fill='black')
        return image.convert('RGB')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pack',type=Path);p.add_argument('--act',choices=('1','2'),default='1')
    p.add_argument('--events',type=Path,help='Local JSON research regions keyed by act')
    p.add_argument('--quake-preview',action='store_true',help='Show a manually triggered earthquake in the screenshot')
    p.add_argument('--lbz-ball-shooter',type=Path,help='Local Egg Cannon arena configuration')
    p.add_argument('--lbz-platforms',type=Path,help='Local Launch Base moving platform configuration')
    p.add_argument('--lbz-hammer',type=Path,help='Local Twin Hammer arena configuration')
    p.add_argument('--lbz-enemies',type=Path,help='Local Launch Base enemy configuration')
    p.add_argument('--lbz-spikes',type=Path,help='Local rotating spike configuration')
    p.add_argument('--lbz-elevators',type=Path,help='Local Launch Base elevator configuration')
    p.add_argument('--lbz-cylinders',type=Path,help='Local Launch Base spiral transport configuration')
    p.add_argument('--lbz-security',type=Path,help='Local Launch Base alarm configuration')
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
    p.add_argument('--cnz-gravitron',type=Path,help='Local Egg Gravitron arena configuration for CNZ')
    p.add_argument('--cnz-bowling',type=Path,help='Local Bowling Spin arena configuration for CNZ')
    p.add_argument('--cnz-lighting',type=Path,help='Local Carnival Night lighting configuration')
    p.add_argument('--cnz-tiles-sprite',help='Explicit Carnival Night animated tile resource')
    p.add_argument('--cnz-orbits',type=Path,help='Local Carnival Night orbit configuration for the zone handoff')
    p.add_argument('--boss-sprite',help='Optional local Egg Drillster sprite resource path')
    p.add_argument('--probe',type=Path,help='Run the interactive native preview')
    p.add_argument('--fixture',type=Path);p.add_argument('--screenshot',type=Path)
    a=p.parse_args();s=MarbleGarden(Pack(a.pack),a.act,Events.load(a.events,a.act) if a.events else None)
    if a.quake_preview:s.trigger_quake()
    if a.fixture:s.fixture(a.fixture)
    if a.screenshot:s.render(*(v/65536 for v in s.spawn)).resize((848,480),Image.Resampling.NEAREST).save(a.screenshot)
    if a.probe:
        import tempfile
        from viewer import interactive
        from mgz_transition import Transition
        from carnival_night import CarnivalNight
        from icecap import IceCap
        from cnz_orbits import Orbits
        from cnz_lighting import Lighting
        from hcz_stage import next_regular_scene
        with tempfile.TemporaryDirectory() as tmp:
            native=s.start_native(a.probe,Path(tmp))
            target_events=Events.load(a.events,'2') if a.events else None
            def next_factory(pack,folder,act):
                config=Orbits.load(a.cnz_orbits,folder,act) if a.cnz_orbits else None
                lighting=Lighting.load(a.cnz_lighting,folder,act) if a.cnz_lighting else None
                scene=CarnivalNight(pack,folder,act,config,lighting,a.cnz_tiles_sprite,a.cnz_bowling,a.cnz_gravitron)
                if scene.animation_warning:print('Animated tiles unavailable:',scene.animation_warning)
                if scene.water_warning:print('Water unavailable:',scene.water_warning)
                return scene
            def ice_factory(pack,folder,act):
                return IceCap(pack,folder,act,a.icz_snowboard,a.icz_ice,a.icz_blocks,a.icz_icicles,a.icz_platforms,a.icz_weather,a.icz_enemies,a.icz_icedus,a.icz_freeze,a.icz_froster)
            from launch_base import LaunchBase
            def launch_factory(pack,folder,act):return LaunchBase(pack,folder,act,a.lbz_security,a.lbz_cylinders,a.lbz_elevators,a.lbz_spikes,a.lbz_enemies,a.lbz_hammer,a.lbz_platforms,a.lbz_ball_shooter)
            transition=Transition(s,native,a.probe,Path(tmp),MarbleGarden,next_regular_scene,target_events,boss_path=a.boss_sprite,next_factory=next_factory,ice_factory=ice_factory,launch_factory=launch_factory)
            try:interactive(s,native,transition,flight_controls=True)
            finally:transition.close()
    print(f'{s.width}x{s.height}; {s.entity_count} placements; spawn {tuple(v/65536 for v in s.spawn)}')
