"""Experimental HCZ2 capsule release and guarded zone completion."""
from sprite_animation import SpriteFile
from hcz_stage import next_regular_scene


class CapsuleClear:
    # Button pivot from the original Capsule.bin; contact/timing are preview rules.
    BUTTON_Y=-48
    DELAY=120
    RING_VALUE=100  # related Mania ActClear rule; not independently verified in Origins

    def __init__(self,pack,stage):
        if stage.FOLDER!='3K_HCZ2':raise ValueError('Capsule clear requires HCZ2')
        self.capsules={slot:(x/65536,y/65536) for slot,x,y,v in stage.entities['Capsule']}
        if len(self.capsules)!=2:raise ValueError('Expected two HCZ2 capsules')
        self.sprites=SpriteFile(pack,'3K_Global/Capsule.bin')
        self.animals=SpriteFile(pack,'3K_Global/Animals.bin')
        self.reset()

    def reset(self):
        self.previous=None;self.selected=None;self.opened=False;self.complete=False
        self.age=0;self.bonus=0;self.paid=0

    def tick(self,x,y,boss,g):
        if self.complete or g.lives<=0 or g.pending==4:return
        if self.opened:
            self.age+=1
            if self.age>=self.DELAY:
                g.score+=self.bonus;self.paid=self.bonus;self.complete=True
            return
        if not boss.defeated or boss.explosion or boss.arena is None or g.pending:
            self.previous=None;return
        slot=boss.arena.capsule
        if slot not in self.capsules:raise ValueError('Unknown boss capsule')
        cx,cy=self.capsules[slot];top=cy+self.BUTTON_Y
        self.selected=slot
        if self.previous is not None:
            px,py=self.previous
            if py<=top<=y and y>py:
                cross_x=px+(x-px)*(top-py)/(y-py)
                if abs(cross_x-cx)<=16:
                    self.opened=True;self.bonus=g.rings*self.RING_VALUE
        self.previous=(x,y)

    def draw(self,image,cx,cy):
        if self.selected is None:return
        x,y=self.capsules[self.selected]
        def draw(s,name,index,px,py):
            anim=s.animations[name];f=anim.frames[index%len(anim.frames)];im=s.image(f,1)
            if im.width and im.height:image.alpha_composite(im,(round(px)-cx+f.pivot[0],round(py)-cy+f.pivot[1]))
        draw(self.sprites,'Capsule',int(self.opened),x,y)
        if not self.opened:draw(self.sprites,'Button',0,x,y)
        else:
            for i,name in enumerate(('Flicky','Rocky','Picky','Pecky','Ricky','Cucky')):
                t=self.age-i*4
                if 0<=t<90:
                    direction=-1 if i%2 else 1
                    draw(self.animals,name,t//6,x+direction*t*(1+i%3*.25),y-16-min(48,t*2)+max(0,t-24)*.5)


def next_marble_garden(scene,factory):
    if scene.FOLDER!='3K_HCZ2' or not scene.clear.complete or scene.game.lives<=0 or scene.game.pending:
        raise ValueError('Complete the HCZ2 capsule release first')
    folder,scene_id,_,_=next_regular_scene(scene.pack,scene.FOLDER)
    if (folder,scene_id)!=('3K_MGZ','1'):raise ValueError('Unexpected next zone')
    result=factory(scene.pack,scene_id)
    result.game.lives=scene.game.lives;result.game.score=scene.game.score
    return result
