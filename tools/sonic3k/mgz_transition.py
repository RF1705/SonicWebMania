"""Guarded MGZ1 -> MGZ2 preview handoff; original cutscene not reconstructed."""


class Transition:
    DELAY=90

    def __init__(self,scene,native,probe,directory,factory,resolve_next,events=None):
        self.scene=scene;self.native=native
        self.probe=probe;self.directory=directory
        self.factory=factory;self.resolve_next=resolve_next;self.events=events
        self.age=None

    def ready(self):
        s=self.scene;g=s.game;b=s.boss
        return (s.scene_id=='1' and b is not None and b.defeated and
                not b.explosion and g.lives>0 and not g.pending)

    def tick(self,direction,jump=False,down=False):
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

    def render(self):
        image=self.scene.render(*self.native.state[:2])
        if self.age is not None:
            from PIL import Image,ImageDraw
            image=Image.blend(image,Image.new('RGB',image.size),(0.85*self.age/self.DELAY))
            ImageDraw.Draw(image).text((5,image.height-18),'MARBLE GARDEN ACT 2',fill='white')
        return image

    def close(self):
        self.native.close()
