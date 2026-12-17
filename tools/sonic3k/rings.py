"""Preview-only fixed rings, read from the original AIZ1 scene."""
import struct
from export_aiz import Reader, md5, words
from sprite_animation import SpriteFile


def positions(pack, folder='3K_AIZ1', scene_id='1'):
    r = Reader(pack.read('Data/Stages/'+folder+'/Scene'+scene_id+'.bin'), b'SCN\0')
    r.take(16)
    r.take(r.u8()+1)
    for _ in range(r.u8()):
        r.u8()
        r.string()
        r.take(10)
        r.take(r.u16()*6)
        r.compressed()
        r.compressed()
    sizes = {0:1,1:2,2:4,3:1,4:2,5:4,6:4,7:4,9:8,10:4,11:4}
    result = []
    for _ in range(r.u8()):
        key, n = r.take(16), r.u8()
        if not n:
            raise ValueError('Invalid object schema')
        fields = [(r.take(16), r.u8()) for _ in range(n-1)]
        is_ring = key in (md5('Ring'), words(md5('Ring')))
        for _ in range(r.u16()):
            slot, x, y = struct.unpack('<Hii', r.take(10))
            values = {k:r.take(r.u16()*2 if t == 8 else sizes[t]) for k,t in fields}
            if is_ring:
                def field(name):
                    raw = values.get(md5(name), values.get(words(md5(name))))
                    if raw is None:
                        raise ValueError('Missing ring field: '+name)
                    return int.from_bytes(raw, 'little')
                # Only normal fixed rings on both planes, with no scene filter.
                if field('type') == field('moveType') == field('planeFilter') == 0 and field('filter') == 255:
                    result.append((slot, x/65536, y/65536))
    if r.pos != len(r.data) or len({p[0] for p in result}) != len(result):
        raise ValueError('Invalid scene object data')
    return result


class RingState:
    def __init__(self, pack, folder='3K_AIZ1', scene_id='1'):
        self.positions = positions(pack,folder,scene_id)
        self.sprites = SpriteFile(pack, '3K_Global/Ring.bin')
        self.collected = set()
        self.sparkles = {}
        self.age = 0
        self.previous = None

    def tick(self, x, feet_y):
        self.age += 1
        # Approximate body overlap, not the original Ring collision routine.
        for slot, rx, ry in self.positions:
            if slot not in self.collected and abs(rx-x) <= 16 and feet_y-32 <= ry <= feet_y+8:
                self.collected.add(slot)
                self.sparkles[slot] = self.age
        self.sparkles = {slot:start for slot,start in self.sparkles.items() if self.age-start < 20}

    def draw(self, image, cx, cy):
        for slot, x, y in self.positions:
            if not (-32 <= x-cx <= image.width+32 and -32 <= y-cy <= image.height+32):
                continue
            if slot in self.collected:
                if slot not in self.sparkles:
                    continue
                anim = self.sprites.animations['Sparkle']
                index = min(len(anim.frames)-1,(self.age-self.sparkles[slot])//4)
            else:
                anim = self.sprites.animations['Normal Ring']
                index = (self.age//5)%len(anim.frames)
            frame = anim.frames[index]
            sprite = self.sprites.image(frame, 1)
            if sprite.width and sprite.height:
                image.alpha_composite(sprite, (round(x)-cx+frame.pivot[0],round(y)-cy+frame.pivot[1]))
