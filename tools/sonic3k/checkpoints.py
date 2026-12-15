"""Local AIZ1 StarPost preview; bonus stages not implemented."""
import struct
from export_aiz import Reader, md5, words
from sprite_animation import SpriteFile


def load_posts(pack, folder='3K_AIZ1'):
    r=Reader(pack.read('Data/Stages/'+folder+'/Scene1.bin'),b'SCN\0')
    r.take(16); r.take(r.u8()+1)
    for _ in range(r.u8()):
        r.u8(); r.string(); r.take(10); r.take(r.u16()*6)
        r.compressed(); r.compressed()
    sizes={0:1,1:2,2:4,3:1,4:2,5:4,6:4,7:4,9:8,10:4,11:4}
    posts=[]
    for _ in range(r.u8()):
        key,n=r.take(16),r.u8()
        if not n: raise ValueError('Invalid object schema')
        fields=[(r.take(16),r.u8()) for _ in range(n-1)]
        for _ in range(r.u16()):
            slot,x,y=struct.unpack('<Hii',r.take(10))
            values={k:r.take(r.u16()*2 if t==8 else sizes[t]) for k,t in fields}
            if key not in (md5('StarPost'),words(md5('StarPost'))): continue
            def field(name):
                raw=values.get(md5(name),values.get(words(md5(name))))
                if raw is None: raise ValueError('Missing StarPost field: '+name)
                return int.from_bytes(raw,'little')
            if field('filter')!=255: continue
            posts.append((slot,x/65536,y/65536,field('id'),field('direction')))
    if r.pos!=len(r.data) or len({p[0] for p in posts})!=len(posts):
        raise ValueError('Invalid scene object data')
    return posts


class Checkpoints:
    def __init__(self,pack, folder='3K_AIZ1'):
        self.posts=load_posts(pack,folder)
        self.sprites=SpriteFile(pack,'3K_Global/StarPost.bin')
        self.active=None
        self.used=set()
        self.age=0

    def tick(self,x,y,native):
        self.age+=1
        for slot,px,py,post_id,direction in self.posts:
            if slot in self.used or abs(x-px)>18 or not py-20<=y<=py+44:
                continue
            # The native probe validates a nearby floor before accepting a save.
            native.save_checkpoint(int(px),int(py),native.plane,native.priority,direction)
            if native.checkpoint_saved:
                self.used.add(slot)
                self.active=post_id

    def draw(self,image,cx,cy):
        for slot,x,y,_,_ in self.posts:
            if not (-32<=x-cx<=image.width+32 and -48<=y-cy<=image.height+48): continue
            for name,index,offset in [('Post',0,0),('Bulb Used' if slot in self.used else 'Bulb Unused',self.age//8%2 if slot in self.used else 0,-24)]:
                frame=self.sprites.animations[name].frames[index]
                image.alpha_composite(self.sprites.image(frame,1),(round(x)-cx+frame.pivot[0],round(y)-cy+offset+frame.pivot[1]))
