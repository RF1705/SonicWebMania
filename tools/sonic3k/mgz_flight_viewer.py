#!/usr/bin/env python3
"""Standalone interactive MGZ2 aerial boss research preview."""
import argparse
from pathlib import Path
from mgz_flight import Flight,Drillster
from objects import GameState


class Battle:
    def __init__(self,rings=10,game=None):
        self.game=game if game is not None else GameState()
        if game is None:self.game.rings=rings
        self.flight=Flight();self.boss=Drillster()

    def tick(self,direction=0,up=False,down=False,jump=False):
        g=self.game
        if g.lives<=0 or self.boss.complete:return
        g.tick()
        action=g.pending;g.pending=0
        if action==4:
            self.flight.reset();self.boss.reset()
            return
        if action==8:
            self.flight.reset()
        self.flight.tick(direction,up,down,jump and not action)
        self.boss.tick(self.flight,g)


def render_battle(battle,sprites,show_boss=True):
    from PIL import Image,ImageDraw
    f,b,g=battle.flight,battle.boss,battle.game
    image=Image.new('RGBA',(f.W,f.H),(108,176,224,255))
    d=ImageDraw.Draw(image)
    def sprite(key,names,x,y,face,age):
        if key not in sprites:return False
        s=sprites[key]
        anim=next((s.animations[n] for n in names if n in s.animations and s.animations[n].frames),None)
        if anim is None:return False
        frame=anim.frames[(age//5)%len(anim.frames)]
        im=s.image(frame,face);px,py=frame.pivot
        if face<0:px=-px-im.width
        image.alpha_composite(im,(round(x)+px,round(y)+py))
        return True
    if not sprite('tails',('Fly','Flying'),f.x,f.y,f.facing,f.age):
        d.ellipse((f.x-10,f.y-9,f.x+10,f.y+9),fill='#e99832',outline='#fff')
    if not g.immunity or g.immunity//4%2==0:
        if not sprite('sonic',('HangGimmick','Jump') if f.carried else ('Jump',),f.sx,f.sy-10,f.facing,f.age):
            d.ellipse((f.sx-9,f.sy-19,f.sx+9,f.sy-1),fill='#2258ce',outline='#fff')
    if show_boss and not b.complete and (not b.cooldown or b.cooldown%2==0):
        if not sprite('boss',('Main','Body'),b.x,b.y,b.dx or 1,b.age):
            d.rounded_rectangle((b.x-24,b.y-14,b.x+24,b.y+14),6,fill='#77818b',outline='#343a42')
        if not b.defeated and b.phase!='turn':
            px=b.x+34*b.dx;py=b.y+34*b.dy
            d.ellipse((px-10,py-10,px+10,py+10),fill='#bf4e45')
    d.rectangle((0,0,f.W,25),fill='#142233')
    d.text((5,2),f'EGG DRILLSTER | HP {b.hp} | RINGS {g.rings} | LIVES {g.lives}',fill='white')
    d.text((5,14),f'SCORE {g.score} | '+('CARRY' if f.carried else 'ATTACK' if f.attacking else 'RECOVER'),fill='white')
    if show_boss and b.complete:d.text((150,100),'BOSS DEFEATED',fill='white')
    if not g.lives:d.text((160,100),'GAME OVER',fill='white')
    return image.convert('RGB')


def load_sprites(pack,boss_path=None):
    from sprite_animation import SpriteFile
    sprites={}
    for key,path in [('sonic','3K_Players/Sonic.bin'),('tails','3K_Players/Tails.bin'),('boss',boss_path)]:
        if path:
            try:sprites[key]=SpriteFile(pack,path)
            except KeyError:continue
    return sprites


def main():
    import tkinter as tk
    from PIL import Image,ImageTk
    from export_aiz import Pack
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--pack',type=Path,help='Optional owned local Origins archive')
    p.add_argument('--boss-sprite',help='Explicit local boss resource path, relative to Data/Sprites')
    a=p.parse_args()
    if a.boss_sprite and not a.pack:p.error('--boss-sprite needs --pack')
    sprites=load_sprites(Pack(a.pack),a.boss_sprite) if a.pack else {}
    battle=Battle()
    root=tk.Tk();root.title('MGZ2 air battle prototype | arrows + space')
    label=tk.Label(root);label.pack()
    keys=set();jump=False
    def press(e):
        nonlocal jump
        if e.keysym=='space' and 'space' not in keys:jump=True
        keys.add(e.keysym)
    def blur(e):
        nonlocal jump
        keys.clear();jump=False
    root.bind('<KeyPress>',press)
    root.bind('<KeyRelease>',lambda e:keys.discard(e.keysym))
    root.bind('<FocusOut>',blur)
    root.bind('<Escape>',lambda e:root.destroy())
    def frame():
        nonlocal jump
        battle.tick(int('Right' in keys)-int('Left' in keys),'Up' in keys,'Down' in keys,jump)
        jump=False
        image=render_battle(battle,sprites)
        photo=ImageTk.PhotoImage(image.resize((image.width*2,image.height*2),Image.Resampling.NEAREST))
        label.configure(image=photo);label.image=photo
        root.after(16,frame)
    frame();root.mainloop()


if __name__=='__main__':main()
