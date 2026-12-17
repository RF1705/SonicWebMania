"""Experimental AIZ springs from local scene data; no original assets shipped."""
import struct
from export_aiz import Reader, md5, words
from sprite_animation import SpriteFile


def positions(pack, folder='3K_AIZ1', scene_id='1'):
    r = Reader(pack.read('Data/Stages/'+folder+'/Scene'+scene_id+'.bin'), b'SCN\0')
    r.take(16); r.take(r.u8()+1)
    for _ in range(r.u8()):
        r.u8(); r.string(); r.take(10); r.take(r.u16()*6)
        r.compressed(); r.compressed()
    sizes = {0:1,1:2,2:4,3:1,4:2,5:4,6:4,7:4,9:8,10:4,11:4}
    result = []
    for _ in range(r.u8()):
        key, n = r.take(16), r.u8()
        if not n: raise ValueError('Invalid object schema')
        fields = [(r.take(16), r.u8()) for _ in range(n-1)]
        for _ in range(r.u16()):
            slot, x, y = struct.unpack('<Hii', r.take(10))
            values = {k:r.take(r.u16()*2 if t == 8 else sizes[t]) for k,t in fields}
            if key not in (md5('Spring'), words(md5('Spring'))): continue
            def field(name):
                raw = values.get(md5(name), values.get(words(md5(name))))
                if raw is None: raise ValueError('Missing spring field: '+name)
                return int.from_bytes(raw, 'little')
            kind, flip, velocity = field('type'), field('flipFlag'), field('velOverride')
            if (kind not in (0,2,3) or flip not in (0,1) or field('filter') != 255
                or (velocity and (kind!=0 or flip!=0 or velocity>32))
                or any(field(k) for k in ('planeFilter','swap','passThrough','onGround'))):
                if folder=='3K_AIZ1': raise ValueError('Unsupported spring configuration')
                continue
            result.append((slot, x/65536, y/65536, kind, flip, velocity))
    if r.pos != len(r.data) or len({p[0] for p in result}) != len(result):
        raise ValueError('Invalid scene object data')
    return result


class Springs:
    def __init__(self, pack, folder='3K_AIZ1', scene_id='1'):
        self.positions = positions(pack,folder,scene_id)
        self.sprites = SpriteFile(pack, '3K_Global/Springs.bin') if self.positions else None
        self.age = 0
        self.active = {}

    def write(self, path):
        path.write_text(''.join(f'{slot} {x} {y} {kind} {flip} {velocity}\n' for slot,x,y,kind,flip,velocity in self.positions))

    def tick(self, slot):
        self.age += 1
        if slot >= 0: self.active[slot] = self.age

    def draw(self, image, cx, cy):
        for slot,x,y,kind,flip,velocity in self.positions:
            if not (-32 <= x-cx <= image.width+32 and -32 <= y-cy <= image.height+32): continue
            anim = self.sprites.animations[{0:'Yellow V',2:'Yellow H',3:'Red H'}[kind]]
            elapsed = self.age-self.active.get(slot,-100)
            index = min(len(anim.frames)-1,elapsed//3) if elapsed < 15 else 0
            frame = anim.frames[index]
            sprite = self.sprites.image(frame, -1 if flip else 1)
            px,py = frame.pivot
            if flip: px = -px-sprite.width
            image.alpha_composite(sprite, (round(x)-cx+px,round(y)-cy+py))
