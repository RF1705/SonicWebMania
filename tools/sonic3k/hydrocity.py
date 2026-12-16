"""Local Hydrocity Acts 1/2 preview; not the original cutscenes."""
import argparse
from pathlib import Path
from PIL import Image, ImageDraw
from export_aiz import Pack
from rings import RingState
from plane_switches import write_switches
from sprite_animation import SpriteFile, SonicAnimator
from objects import GameState
from water import WaterState
from hcz_stage import HydroStage, next_regular_scene, next_hydro_act
from hcz_current import Currents, IntroFlood
from hcz_enemies import HydroEnemies
from hcz_extra_enemies import HydroExtraEnemies
from bigshaker import BigShaker
from screw_mobile import ScrewMobile
from hcz_clear import CapsuleClear, next_marble_garden
from jawzun import Jawzun
from hcz_wall import MovingWall


class Hydrocity(HydroStage):
    FOLDER='3K_HCZ1'

    def __init__(self,pack,folder='3K_HCZ1'):
        super().__init__(pack,folder)
        self.rings=RingState(pack,folder)
        self.sonic=SonicAnimator(SpriteFile(pack,'3K_Players/Sonic.bin'))
        self.rings_count=0
        self.game=GameState()
        self.water=WaterState(pack,self.entities["Water"])
        self.currents=Currents(pack,folder)
        self.intro_flood=IntroFlood()
        self.enemies=HydroEnemies(pack,folder)
        self.extra_enemies=HydroExtraEnemies(pack,folder)
        self.boss=BigShaker(pack) if folder=='3K_HCZ1' else ScrewMobile(pack,self)
        self.clear=CapsuleClear(pack,self) if folder=='3K_HCZ2' else None
        self.jawzun=Jawzun(pack,folder)
        self.wall=MovingWall(self) if folder=='3K_HCZ2' else None
        self.jump_attack=False

    def next_act(self):
        return next_hydro_act(self,Hydrocity)

    def next_zone(self):
        from marble_garden import MarbleGarden
        return next_marble_garden(self,MarbleGarden)

    def native_fixtures(self,directory):
        prefix=self.FOLDER.lower()
        geometry,springs,platforms,switches=(directory/(prefix+suffix) for suffix in ('.geo','-springs','-platforms','-switches'))
        self.fixture(geometry);springs.write_text('');platforms.write_text('')
        write_switches(self.pack,switches,self.FOLDER)
        return geometry,springs,platforms,switches

    def start_native(self,probe,directory,plane=0):
        from viewer import Native
        geometry,springs,platforms,switches=self.native_fixtures(directory)
        native=Native(probe,geometry,plane,springs,platforms,switches)
        if self.wall:
            try:native.configure_moving_layer(self.wall.tiles)
            except Exception:
                native.close()
                raise
        return native

    def reset_currents(self):
        self.currents.reset();self.intro_flood.reset()
        self.enemies.reset();self.extra_enemies.reset();self.jump_attack=False
        self.jawzun.reset()
        if self.clear:self.clear.reset()
        if self.wall:self.wall.reset()
        if self.boss:
            if not self.boss.defeated:self.boss.reset()
            self.boss.bounce=0

    def tick_native(self,native,direction=0,jump=False,down=False,up=False):
        if self.game.lives<=0:return
        if self.clear and self.clear.opened:
            self.clear.tick(*native.state[:2],self.boss,self.game)
            return
        if self.game.pending==4:
            native.tick(0,action=4)
            self.game.pending=0;self.water.reset();self.reset_currents()
            self.rings_count=self.game.rings
            return
        if self.game.pending==8:
            native.tick(self.game.knock,action=8)
            self.game.pending=0;self.jump_attack=False
            if self.boss:self.boss.bounce=0
            return
        if self.boss and self.boss.bounce:
            native.tick(self.boss.bounce,action=8)
            self.boss.bounce=0;self.jump_attack=False
            return
        x,y,was_grounded=native.state
        flow=self.currents.select(x,y,native.plane,self.water.underwater,horizontal=direction,vertical=int(down)-int(up))
        if self.boss and flow is None and not jump and not self.jump_attack:
            vortex=self.boss.vortex(x,y,self.water.underwater)
            if vortex is not None:flow=(-1,*vortex)
        if flow is None:
            if was_grounded:self.jump_attack=bool(jump and not down)
            native.tick(direction,jump,down,boosted=bool(self.game.speed))
        else:
            self.jump_attack=False
            native.tick_current(flow[1],flow[2])
        if native.fallen:
            self.game.die();self.game.pending=0;self.water.reset();self.reset_currents()
            self.rings_count=self.game.rings
            return
        x,y,grounded=native.state
        if grounded:self.jump_attack=False
        self.observe(x,y,native.vx,grounded,direction,attacking=self.jump_attack or native.rolling)
        if self.wall and self.game.pending!=4:
            native.set_moving_offset(int(self.wall.pixels))
            if native.fallen:
                self.game.die();self.game.pending=0;self.water.reset();self.reset_currents()
                self.rings_count=self.game.rings
                return
        if self.water.transition is not None:
            native.set_underwater(self.water.underwater)

    def observe(self,x,y,vx=0,grounded=False,direction=0,attacking=False):
        if self.game.lives<=0 or self.game.pending==4:return
        if self.clear and self.clear.opened:
            self.clear.tick(x,y,self.boss,self.game)
            return
        self.game.tick()
        self.rings.tick(x,y);self.game.collect(len(self.rings.collected))
        self.water.tick(x,y,self.game)
        if self.game.pending!=4:
            self.enemies.tick(x,y,attacking,self.water.underwater,direction,self.game)
            if self.game.pending!=4:self.extra_enemies.tick(x,y,attacking,self.game)
            if self.game.pending!=4:self.jawzun.tick(x,y,attacking,self.game)
            if self.wall and self.game.pending!=4:self.wall.tick(x,y)
            if self.boss and not self.game.pending:self.boss.tick(x,y,attacking,self.game)
            if self.clear:self.clear.tick(x,y,self.boss,self.game)
        self.rings_count=self.game.rings
        if self.game.pending!=4:
            self.currents.observe_button(x,y)
            if self.FOLDER=='3K_HCZ1':self.intro_flood.tick(1 in self.currents.active_tags)
        self.sonic.tick(vx,grounded,direction)

    def render(self,x,y):
        cx,cy=self.camera(x,y)
        image=Image.new('RGBA',(self.W,self.H),(32,64,96,255))
        mask=self.terrain_palette.mask(image.size,cx,cy,self.water.level,self.water.pools)
        for name in self.behind:
            if name=='Move' and self.wall:
                self.wall.draw(image,cx,cy,mask)
                continue
            transform=self.intro_flood.tile if name=='FG Low' and self.FOLDER=='3K_HCZ1' else None
            self.draw_layer(image,name,cx,cy,mask,transform)
        self.rings.draw(image,cx,cy);self.enemies.draw(image,cx,cy,self.game)
        self.extra_enemies.draw(image,cx,cy,self.game)
        self.jawzun.draw(image,cx,cy,self.game)
        if self.boss:self.boss.draw(image,cx,cy)
        if self.clear:self.clear.draw(image,cx,cy)
        self.sonic.draw(image,round(x)-cx,round(y)-cy)
        for name in self.front:self.draw_layer(image,name,cx,cy,mask)
        self.water.draw(image,cx,cy,x,y,tint_enabled=False)
        d=ImageDraw.Draw(image);d.rectangle((0,0,self.W,26),fill=(12,18,30))
        d.text((5,2),f'HYDROCITY {self.FOLDER[-1]} | water state preview',fill='white')
        d.text((5,14),f'RINGS {self.rings_count:03d} | LIVES {self.game.lives} | AIR {self.water.air/60:.1f}s',fill='white')
        if self.boss and self.boss.active:
            d.text((self.W-130,14),('BIGSHAKER' if self.FOLDER=='3K_HCZ1' else self.boss.NAME)+' '+('DEFEATED' if self.boss.defeated else f'{self.boss.hp}/{self.boss.HIT_POINTS}'),fill='white')
        if self.clear and self.clear.opened:
            d.text((self.W//2-80,80),'ZONE CLEAR' if self.clear.complete else 'CAPSULE OPEN',fill='white',stroke_width=1,stroke_fill='black')
            d.text((self.W//2-80,96),f'RING BONUS {self.clear.bonus} | SCORE {self.game.score}',fill='white',stroke_width=1,stroke_fill='black')
        return image.convert('RGB')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pack',type=Path);p.add_argument('--fixture',type=Path);p.add_argument('--screenshot',type=Path);p.add_argument('--view',nargs=2,type=float)
    p.add_argument('--act',type=int,choices=(1,2),default=1)
    a=p.parse_args();h=Hydrocity(Pack(a.pack),f'3K_HCZ{a.act}');x,y=a.view or [v/65536 for v in h.spawn]
    if a.fixture:h.fixture(a.fixture)
    if a.screenshot:h.render(x,y).resize((848,480),Image.Resampling.NEAREST).save(a.screenshot)
    print(f'{h.width}x{h.height} pixels; {h.entity_count} placements; {len(h.rings.positions)} fixed rings; original spawn {tuple(v/65536 for v in h.spawn)}')
