"""Guarded MGZ1 -> MGZ2 preview handoff; original cutscene not reconstructed."""


class Transition:
    DELAY=90

    def __init__(self,scene,native,probe,directory,factory,resolve_next,events=None,boss_path=None,next_factory=None,ice_factory=None,launch_factory=None):
        self.scene=scene;self.native=native
        self.probe=probe;self.directory=directory
        self.factory=factory;self.resolve_next=resolve_next;self.events=events
        self.age=None
        self.air=None;self.boss_path=boss_path
        self.next_factory=next_factory;self.results=None;self.elapsed=0;self.zone_complete=False
        self.cnz=None;self.ice_factory=ice_factory;self.launch_factory=launch_factory

    def ready(self):
        s=self.scene;g=s.game;b=s.boss
        return (s.scene_id=='1' and b is not None and b.defeated and
                not b.explosion and g.lives>0 and not g.pending)

    def tick(self,direction,jump=False,down=False,up=False):
        if self.zone_complete:
            if self.cnz is not None:
                self.cnz.tick(direction,jump,down,up)
                self.scene=self.cnz.scene;self.native=self.cnz.native
            else:self.scene.tick_native(self.native,direction,jump,down,up=up)
            return
        if self.results is not None:
            self.results.tick(skip=jump)
            if self.results.complete and self.next_factory is not None:
                self.advance_zone()
            return
        if self.air is not None:
            self.elapsed+=1
            self.air.tick(direction,up,down,jump)
            if self.air.complete and self.scene.game.lives>0:
                from mgz_results import Results
                self.results=Results(self.scene.game,self.elapsed)
            return
        if self.scene.scene_id=='2':self.elapsed+=1
        if self.scene.scene_id=='2' and getattr(self.scene,'flight_requested',False):
            from mgz_rescue import Rescue
            from mgz_flight_viewer import Battle,load_sprites
            self.air=Rescue(Battle(game=self.scene.game),load_sprites(self.scene.pack,self.boss_path))
            return
        if not self.ready():
            self.age=None
            self.scene.tick_native(self.native,direction,jump,down)
            return
        if self.age is None:self.age=0
        self.age+=1
        if self.age<self.DELAY:return
        s=self.scene
        folder,act,*_=self.resolve_next(s.pack,s.FOLDER,s.scene_id)
        if (folder,act)!=('3K_MGZ','2'):
            raise ValueError('Unexpected next Marble Garden scene')
        target=self.factory(s.pack,act,self.events)
        # Preview policy: preserve the run totals, reset local objects and powers.
        for key in ('score','lives','rings'):
            setattr(target.game,key,getattr(s.game,key))
        native=target.start_native(self.probe,self.directory,0)
        old=self.native
        self.native=native;self.scene=target;self.age=None
        old.close()
        self.elapsed=0

    def advance_zone(self):
        import re
        s=self.scene
        if self.zone_complete or self.results is None or not self.results.complete:
            raise ValueError('Complete the MGZ2 results first')
        folder,act,name,_=self.resolve_next(s.pack,s.FOLDER,s.scene_id)
        if not re.fullmatch(r'3K_CNZ(?:1)?',folder) or act!='1':
            raise ValueError(f'Unexpected next scene: {name} ({folder}/{act})')
        target=self.next_factory(s.pack,folder,act)
        target.game.lives=s.game.lives;target.game.score=s.game.score
        native=target.start_native(self.probe,self.directory,0)
        old=self.native
        self.scene=target;self.native=native;self.zone_complete=True
        self.air=None;self.results=None
        from cnz_transition import CarnivalTransition
        self.cnz=CarnivalTransition(target,native,self.probe,self.directory,self.next_factory,self.resolve_next,ice_factory=self.ice_factory,launch_factory=self.launch_factory)
        old.close()

    def render(self):
        if self.cnz is not None:return self.cnz.render()
        if self.air is not None:
            image=self.air.render()
            return self.results.draw(image) if self.results is not None else image
        image=self.scene.render(*self.native.state[:2])
        if self.age is not None:
            from PIL import Image,ImageDraw
            image=Image.blend(image,Image.new('RGB',image.size),(0.85*self.age/self.DELAY))
            ImageDraw.Draw(image).text((5,image.height-18),'MARBLE GARDEN ACT 2',fill='white')
        return image

    def close(self):
        self.native.close()
