"""Guarded preview handoffs from Carnival Night through Launch Base."""
ACT1={('3K_CNZ','1'),('3K_CNZ1','1')}
ACT2={('3K_CNZ','2'),('3K_CNZ2','1')}
ICECAP1={('3K_ICZ','1'),('3K_ICZ1','1')}
ICECAP2={('3K_ICZ','2'),('3K_ICZ2','1')}
LAUNCHBASE1={('3K_LBZ','1'),('3K_LBZ1','1')}
LAUNCHBASE2={('3K_LBZ','2'),('3K_LBZ2','1')}


class CarnivalTransition:
    DELAY=90

    def __init__(self,scene,native,probe,directory,factory,resolve_next,ice_factory=None,launch_factory=None):
        self.scene=scene;self.native=native
        self.probe=probe;self.directory=directory
        self.factory=factory;self.resolve_next=resolve_next
        self.age=0;self.ice_factory=ice_factory;self.launch_factory=launch_factory

    def ready(self):
        s=self.scene;g=s.game
        if g.lives<=0 or g.pending:return False
        key=(s.FOLDER,s.scene_id)
        if key in ACT1 or key in ICECAP1 or key in LAUNCHBASE1:return s.boss is not None and s.boss.complete
        if key in ACT2 or key in ICECAP2:
            clear=getattr(s,'clear',None)
            return s.boss is not None and s.boss.complete and clear is not None and clear.complete
        return False

    def tick(self,direction=0,jump=False,down=False,up=False):
        if not self.ready():
            self.age=0
            self.scene.tick_native(self.native,direction,jump,down,up=up)
            return
        self.age+=1
        if self.age<self.DELAY:return
        s=self.scene
        folder,act,*_=self.resolve_next(s.pack,s.FOLDER,s.scene_id)
        key=(s.FOLDER,s.scene_id)
        exiting=key in ACT2 or key in ICECAP2
        if key in LAUNCHBASE1 or key in ICECAP2:
            expected=LAUNCHBASE2 if key in LAUNCHBASE1 else LAUNCHBASE1
            if (folder,act) not in expected:raise ValueError('Unexpected next Launch Base scene')
            factory=self.launch_factory
            if factory is None:
                from launch_base import LaunchBase
                factory=LaunchBase
        elif key in ICECAP1:
            if (folder,act) not in ICECAP2:raise ValueError('Unexpected next IceCap scene')
            factory=self.ice_factory
            if factory is None:
                from icecap import IceCap
                factory=IceCap
        elif exiting:
            if (folder,act) not in ICECAP1:raise ValueError('Unexpected next zone after Carnival Night')
            factory=self.ice_factory
            if factory is None:
                from icecap import IceCap
                factory=IceCap
        else:
            if (folder,act) not in ACT2:raise ValueError('Unexpected next Carnival Night scene')
            factory=self.factory
        target=factory(s.pack,folder,act)
        for key in (('score','lives') if exiting else ('score','lives','rings')):
            setattr(target.game,key,getattr(s.game,key))
        if exiting:target.game.rings=0
        native=target.start_native(self.probe,self.directory,0)
        old=self.native
        self.scene=target;self.native=native;self.age=0
        old.close()

    def render(self):
        image=self.scene.render(*self.native.state[:2])
        if self.age:
            from PIL import Image,ImageDraw
            image=Image.blend(image,Image.new('RGB',image.size),min(.9,.9*self.age/self.DELAY))
            key=(self.scene.FOLDER,self.scene.scene_id)
            title='LAUNCH BASE ACT 2' if key in LAUNCHBASE1 else 'LAUNCH BASE ACT 1' if key in ICECAP2 else 'ICECAP ACT 2' if key in ICECAP1 else 'ICECAP ACT 1' if key in ACT2 else 'CARNIVAL NIGHT ACT 2'
            ImageDraw.Draw(image).text((5,image.height-18),title,fill='white')
        return image

    def close(self):
        self.native.close()
