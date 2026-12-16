"""Scripted rescue and landing preview around the standalone air battle."""


class Rescue:
    RESCUE_TICKS=60
    LAND_TICKS=90

    def __init__(self,battle,sprites=None):
        self.battle=battle;self.sprites=sprites or {}
        self.phase='rescue';self.age=0;self.origin=None
        f=battle.flight
        f.y=192;f.sy=f.y+24

    @property
    def complete(self):
        return self.phase=='clear'

    def tick(self,direction=0,up=False,down=False,jump=False):
        if self.complete or self.battle.game.lives<=0:return
        f=self.battle.flight
        if self.phase=='battle':
            self.battle.tick(direction,up,down,jump)
            if self.battle.boss.complete:
                self.phase='landing';self.age=0
                self.origin=(f.x,f.y,f.sx,f.sy)
            return
        self.age+=1
        if self.phase=='rescue':
            t=min(1,self.age/self.RESCUE_TICKS)
            f.y=192-77*t;f.sy=f.y+24;f.age+=1
            if t==1:self.phase='battle';self.age=0
        elif self.phase=='landing':
            t=min(1,self.age/self.LAND_TICKS)
            x,y,sx,sy=self.origin
            f.x=x+(212-x)*t;f.y=y+(176-y)*t
            f.sx=sx+(212-sx)*t;f.sy=sy+(200-sy)*t
            f.age+=1
            if t==1:
                f.carried=False;f.attack_age=32
                self.phase='clear'

    def render(self):
        from PIL import ImageDraw
        from mgz_flight_viewer import render_battle
        image=render_battle(self.battle,self.sprites,show_boss=self.phase=='battle')
        d=ImageDraw.Draw(image)
        if self.phase in ('landing','clear'):
            # Preview landing platform, not original MGZ2 terrain.
            ground=round(240-40*min(1,self.age/self.LAND_TICKS))
            d.rectangle((0,ground,image.width,240),fill='#9d854b')
        messages={'rescue':'TAILS RESCUE','landing':'LANDING','clear':'ACT 2 CLEAR (PREVIEW)'}
        if self.phase in messages:
            d.text((5,image.height-18),messages[self.phase],fill='white',stroke_width=1,stroke_fill='black')
        return image
