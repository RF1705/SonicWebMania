"""Guarded CNZ capsule release with shared single-payment act results."""
from mgz_results import Results


class Capsule:
    BUTTON_Y=-48

    def __init__(self,x,y,sprites=None,animals=None):
        self.x=x;self.y=y;self.sprites=sprites;self.animals=animals
        self.reset()

    @classmethod
    def from_stage(cls,stage):
        from mgz_wheels import field
        from sprite_animation import SpriteFile
        rows=[]
        for slot,x,y,values in stage.entities.get('Capsule',[]):
            try:
                if field(values,'filter')!=255:continue
            except KeyError:
                continue
            rows.append((x/65536,y/65536))
        # Never guess which of multiple capsules belongs to the boss.
        if len(rows)!=1:return None
        try:
            sprites=SpriteFile(stage.pack,'3K_Global/Capsule.bin')
            animals=SpriteFile(stage.pack,'3K_Global/Animals.bin')
        except KeyError:return None
        if not all(name in sprites.animations and sprites.animations[name].frames for name in ('Capsule','Button')):return None
        return cls(*rows[0],sprites,animals)

    def reset(self):
        self.previous=None;self.visible=False;self.results=None

    @property
    def opened(self):return self.results is not None

    @property
    def complete(self):return self.opened and self.results.complete

    def tick(self,x,y,boss,g,elapsed,jump=False):
        if g.lives<=0 or g.pending:return
        if self.opened:
            self.results.tick(skip=jump)
            return
        if boss is None or not boss.complete:
            self.previous=None;return
        self.visible=True
        top=self.y+self.BUTTON_Y
        if self.previous is not None:
            px,py=self.previous
            if py<=top<=y and y>py:
                cross=px+(x-px)*(top-py)/(y-py)
                if abs(cross-self.x)<=16:self.results=Results(g,elapsed)
        self.previous=(x,y)

    def draw(self,image,cx,cy):
        if not self.visible or self.sprites is None:return
        def draw(sprite,name,index,x,y):
            if name not in sprite.animations:return
            anim=sprite.animations[name]
            if not anim.frames:return
            f=anim.frames[index%len(anim.frames)]
            im=sprite.image(f,1)
            if im.width and im.height:image.alpha_composite(im,(round(x)-cx+f.pivot[0],round(y)-cy+f.pivot[1]))
        draw(self.sprites,'Capsule',int(self.opened),self.x,self.y)
        if not self.opened:draw(self.sprites,'Button',0,self.x,self.y)
        elif self.animals is not None:
            for i,name in enumerate(('Flicky','Rocky','Picky','Pecky','Ricky','Cucky')):
                t=self.results.age-i*4
                if 0<=t<90:
                    direction=-1 if i%2 else 1
                    draw(self.animals,name,t//6,self.x+direction*t*(1+i%3*.25),self.y-16-min(48,t*2)+max(0,t-24)*.5)
