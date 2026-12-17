"""Guarded Carnival Night Act 1 -> Act 2 preview transition."""
ACT1={('3K_CNZ','1'),('3K_CNZ1','1')}
ACT2={('3K_CNZ','2'),('3K_CNZ2','1')}


class CarnivalTransition:
    DELAY=90

    def __init__(self,scene,native,probe,directory,factory,resolve_next):
        self.scene=scene;self.native=native
        self.probe=probe;self.directory=directory
        self.factory=factory;self.resolve_next=resolve_next
        self.age=0

    def ready(self):
        s=self.scene;g=s.game
        return ((s.FOLDER,s.scene_id) in ACT1 and s.boss is not None
                and s.boss.complete and g.lives>0 and not g.pending)

    def tick(self,direction=0,jump=False,down=False,up=False):
        if not self.ready():
            self.age=0
            self.scene.tick_native(self.native,direction,jump,down,up=up)
            return
        self.age+=1
        if self.age<self.DELAY:return
        s=self.scene
        folder,act,*_=self.resolve_next(s.pack,s.FOLDER,s.scene_id)
        if (folder,act) not in ACT2:
            raise ValueError('Unexpected next Carnival Night scene')
        target=self.factory(s.pack,folder,act)
        for key in ('score','lives','rings'):
            setattr(target.game,key,getattr(s.game,key))
        native=target.start_native(self.probe,self.directory,0)
        old=self.native
        self.scene=target;self.native=native;self.age=0
        old.close()

    def render(self):
        image=self.scene.render(*self.native.state[:2])
        if self.age:
            from PIL import Image,ImageDraw
            image=Image.blend(image,Image.new('RGB',image.size),min(.9,.9*self.age/self.DELAY))
            ImageDraw.Draw(image).text((5,image.height-18),'CARNIVAL NIGHT ACT 2',fill='white')
        return image

    def close(self):
        self.native.close()
