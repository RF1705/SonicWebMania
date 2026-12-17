"""Initial Launch Base geometry preview with supported springs and plane switches."""
from pathlib import Path
from PIL import Image,ImageDraw
from hcz_stage import HydroStage
from objects import GameState
from rings import RingState
from springs import Springs
from lbz_security import Security
from lbz_cylinders import Cylinders
from lbz_elevators import Elevators
from lbz_spikes import Rotors
from lbz_enemies import Enemies
from lbz_twin_hammer import TwinHammer
from lbz_ball_shooter import BallShooter
from water import WaterState
from lbz_platforms import LaunchPlatforms
from plane_switches import write_switches
from sprite_animation import SpriteFile,SonicAnimator


class LaunchBase(HydroStage):
    def __init__(self,pack,folder,scene_id,security_config=None,cylinders_config=None,elevators_config=None,spikes_config=None,enemies_config=None,hammer_config=None,platforms_config=None,ball_shooter_config=None):
        super().__init__(pack,folder,scene_id)
        self.game=GameState()
        self.rings=RingState(pack,folder,scene_id)
        self.springs=Springs(pack,folder,scene_id)
        self.sonic=SonicAnimator(SpriteFile(pack,'3K_Players/Sonic.bin'))
        self.angle=0;self.boss=TwinHammer.load(self,hammer_config) if hammer_config is not None else None;self.jump_attack=False
        self.security=Security.load(self,security_config) if security_config is not None else Security()
        self.cylinders=Cylinders.load(self,cylinders_config) if cylinders_config is not None else Cylinders()
        self.elevators=Elevators.load(self,elevators_config) if elevators_config is not None else Elevators()
        self.rotors=Rotors.load(self,spikes_config) if spikes_config is not None else Rotors()
        self.enemies=Enemies.load(self,enemies_config) if enemies_config is not None else Enemies()
        self.platforms=LaunchPlatforms.load(self,platforms_config) if platforms_config is not None else LaunchPlatforms()
        if ball_shooter_config is not None and (folder,scene_id) in (('3K_LBZ','2'),('3K_LBZ2','1')):
            self.boss=BallShooter.load(self,ball_shooter_config,len(self.platforms.rows))
        rows=self.entities.get('Water',[])
        self.water=WaterState(pack,rows,dry_level=self.height+64) if rows else None

    def start_native(self,probe,directory,plane=0):
        from viewer import Native
        fixture,springs,platforms,switches=(Path(directory)/n for n in ('lbz.geo','lbz-springs','lbz-platforms','lbz-switches'))
        self.fixture(fixture)
        self.springs.write(springs);self.platforms.write(platforms)
        if isinstance(self.boss,BallShooter):self.boss.append(platforms)
        write_switches(self.pack,switches,self.FOLDER,self.scene_id)
        self.security.reset();self.cylinders.reset();self.elevators.reset();self.rotors.reset();self.enemies.reset();self.jump_attack=False
        if self.boss:self.boss.reset()
        native=Native(probe,fixture,plane,springs,platforms,switches)
        try:
            self.platforms.configure(native)
            if isinstance(self.boss,BallShooter):self.boss.bind(native)
            if self.water:
                self.water.reset()
                self.water.observe_native(native,self.game)
        except Exception:
            native.close()
            raise
        return native

    def tick_native(self,native,direction=0,jump=False,down=False,up=False):
        g=self.game
        if g.lives<=0:return
        g.tick()
        action=g.pending;g.pending=0
        before=native.state[:2];before_plane=native.plane
        if action:self.jump_attack=False
        elif native.state[2]:self.jump_attack=bool(jump and not down)
        transported=self.elevators.tick(native,up,down,action,allow_entry=self.cylinders.active is None)
        if not transported:transported=self.cylinders.tick(native,direction,jump,action)
        if transported:self.jump_attack=False
        else:native.tick(g.knock if action==8 else direction,jump,down,action=action,boosted=bool(g.speed))
        if native.state[2]:self.jump_attack=False
        if native.fallen or action==4:
            if action!=4:g.die()
            g.pending=0
            self.rings.collected.clear();self.rings.sparkles.clear()
            g.defeated.clear();g.collected_count=0;self.springs.age=0;self.springs.active.clear()
            self.security.reset();self.cylinders.reset();self.elevators.reset();self.rotors.reset();self.enemies.reset();self.jump_attack=False
            if isinstance(self.boss,BallShooter):self.boss.bind(native)
            elif self.boss:self.boss.reset()
            self.platforms.reset(native.clock)
            if self.water:
                self.water.reset()
                self.water.observe_native(native,g)
        else:
            self.rings.tick(*native.state[:2]);g.collect(len(self.rings.collected))
            self.springs.tick(native.fired)
            if self.water:self.water.observe_native(native,g)
            self.rotors.tick(native,before,g,before_plane)
            attacking=not transported and (native.rolling or self.jump_attack)
            bounce=self.enemies.tick(native,before,g,attacking,before_plane)
            if bounce is None and not g.pending:
                bounce=self.security.tick(native,before,g,attacking,before_plane)
            if self.boss and bounce is None and not g.pending:
                bounce=self.boss.tick(native,before,attacking,g,before_plane)
            if g.pending or bounce is not None:
                if self.cylinders.active:self.cylinders.stop('interrupted')
                if self.elevators.active:self.elevators.stop('interrupted')
                if bounce is not None and not g.pending:native.launch(*bounce)
        self.platforms.clock=native.clock
        self.sonic.tick(native.vx,native.state[2],direction,native.charge,native.crouch,native.rolling)
        self.angle=native.angle if native.state[2] else 0
        if self.cylinders.active:
            anim=self.sonic.sprites.animations.get('Spring CS')
            if anim and anim.frames:
                self.sonic.name='Spring CS';self.sonic.index=int(self.cylinders.age*self.cylinders.active.turns*len(anim.frames)/self.cylinders.active.duration)%len(anim.frames)
                self.sonic.timer=0

    def render(self,x,y):
        cx,cy=self.camera(x,y)
        image=Image.new('RGBA',(self.W,self.H),(52,72,100,255))
        for name in self.behind:self.draw_layer(image,name,cx,cy,None)
        self.rings.draw(image,cx,cy);self.springs.draw(image,cx,cy)
        self.security.draw(image,cx,cy)
        self.rotors.draw(image,cx,cy)
        self.enemies.draw(image,cx,cy,self.game,self.rotors.plane)
        if self.boss and self.boss.arena.plane==self.rotors.plane:self.boss.draw(image,cx,cy)
        self.platforms.draw(image,cx,cy)
        self.cylinders.draw(image,cx,cy)
        self.elevators.draw(image,cx,cy)
        self.sonic.draw(image,round(x)-cx,round(y)-cy,self.angle)
        self.cylinders.draw(image,cx,cy,front=True)
        self.elevators.draw(image,cx,cy,front=True)
        for name in self.front:self.draw_layer(image,name,cx,cy,None)
        if self.water:self.water.draw(image,cx,cy,x,y)
        act=2 if self.FOLDER=='3K_LBZ2' or self.scene_id=='2' else 1
        ImageDraw.Draw(image).text((5,5),f'LAUNCH BASE {act} | RINGS {self.game.rings} LIVES {self.game.lives} SCORE {self.game.score}',fill='white',stroke_width=1,stroke_fill='black')
        if self.water and self.water.underwater:
            ImageDraw.Draw(image).text((self.W-90,18),f'AIR {self.water.air/60:.1f}s',fill='white',stroke_width=1,stroke_fill='black')
        if self.security.active:
            ImageDraw.Draw(image).text((5,18),'ALARM | FLYBOT INTERCEPT',fill='#ffb0a0',stroke_width=1,stroke_fill='black')
        if self.elevators.active:
            phase=self.elevators.states[self.elevators.active.slot]['phase'].upper()
            ImageDraw.Draw(image).text((5,31),f'ELEVATOR | {phase}',fill='white',stroke_width=1,stroke_fill='black')
        if self.boss and self.boss.active and not self.boss.complete:
            ImageDraw.Draw(image).text((5,45),f'{self.boss.NAME} | HP {self.boss.hp}',fill='white',stroke_width=1,stroke_fill='black')
        return image.convert('RGB')


def main():
    import argparse
    import tempfile
    from export_aiz import Pack
    from viewer import interactive
    from cnz_transition import CarnivalTransition
    from hcz_stage import next_regular_scene
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('pack',type=Path);p.add_argument('probe',type=Path)
    p.add_argument('--folder',required=True);p.add_argument('--act',default='1',choices=('1','2'))
    p.add_argument('--security',type=Path,help='Local Launch Base alarm and Flybot configuration')
    p.add_argument('--cylinders',type=Path,help='Local Launch Base spiral transport configuration')
    p.add_argument('--elevators',type=Path,help='Local Launch Base elevator configuration')
    p.add_argument('--spikes',type=Path,help='Local rotating spike configuration')
    p.add_argument('--enemies',type=Path,help='Local Launch Base enemy configuration')
    p.add_argument('--hammer',type=Path,help='Local Twin Hammer arena configuration')
    p.add_argument('--platforms',type=Path,help='Local Launch Base moving platform configuration')
    p.add_argument('--ball-shooter',type=Path,help='Local Egg Cannon arena configuration')
    a=p.parse_args()
    def factory(pack,folder,act):return LaunchBase(pack,folder,act,a.security,a.cylinders,a.elevators,a.spikes,a.enemies,a.hammer,a.platforms,a.ball_shooter)
    scene=factory(Pack(a.pack),a.folder,a.act)
    with tempfile.TemporaryDirectory() as tmp:
        native=scene.start_native(a.probe,Path(tmp))
        transition=CarnivalTransition(scene,native,a.probe,Path(tmp),factory,next_regular_scene,launch_factory=factory)
        try:interactive(scene,native,transition,flight_controls=True)
        finally:transition.close()


if __name__=='__main__':main()
