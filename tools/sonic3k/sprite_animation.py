"""RSDKv5 sprite animation reader and experimental Sonic preview animator."""
from dataclasses import dataclass
import io
import struct
from PIL import Image
from export_aiz import Reader


@dataclass(frozen=True)
class Frame:
    sheet: int
    duration: int
    rect: tuple
    pivot: tuple
    hitboxes: tuple
    frame_id: int=0


@dataclass(frozen=True)
class Animation:
    speed: int
    loop: int
    rotation: int
    frames: tuple


class SpriteFile:
    def __init__(self, pack, path, *, animation_encoding='utf-8', animation_aliases=None):
        r = Reader(pack.read('Data/Sprites/' + path), b'SPR\0')
        expected = r.u32()
        self.sheets = []
        for _ in range(r.u8()):
            name = r.string()
            with Image.open(io.BytesIO(pack.read('Data/Sprites/' + name))) as img:
                if img.mode != 'P':
                    raise ValueError('Expected indexed sprite sheet')
                rgba = img.convert('RGBA')
                rgba.putalpha(img.point([0]+[255]*255, mode='L'))
                self.sheets.append(rgba)
        self.hitbox_names = tuple(r.string() for _ in range(r.u8()))
        self.animations = {}
        self.animation_names = []
        animation_aliases = animation_aliases or {}
        actual = 0
        for index in range(r.u16()):
            name = r.take(r.u8()).decode(animation_encoding).rstrip('\0')
            self.animation_names.append(name)
            name = animation_aliases.get(index, name)
            n, speed, loop, rotation = r.u16(), r.u16(), r.u8(), r.u8()
            if name in self.animations or (n and loop >= n):
                raise ValueError('Invalid animation definition')
            frames = []
            for _ in range(n):
                sheet, duration, frame_id, x, y, w, h, px, py = struct.unpack('<BHHHHHHhh', r.take(17))
                boxes = tuple(struct.unpack('<hhhh', r.take(8)) for _ in self.hitbox_names)
                if sheet >= len(self.sheets) or x+w > self.sheets[sheet].width or y+h > self.sheets[sheet].height:
                    raise ValueError('Invalid sprite frame bounds')
                frames.append(Frame(sheet, duration, (x, y, x+w, y+h), (px, py), boxes, frame_id))
            actual += n
            self.animations[name] = Animation(speed, loop, rotation, tuple(frames))
        if actual != expected or r.pos != len(r.data):
            raise ValueError('Invalid sprite frame count or trailing bytes')
        self.frame_count = actual
        self.cache = {}

    def image(self, frame, facing):
        key = (frame, facing)
        if key not in self.cache:
            img = self.sheets[frame.sheet].crop(frame.rect)
            if facing < 0:
                img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            self.cache[key] = img
        return self.cache[key]


class SonicAnimator:
    """Preview-only state selection; original animation timing, not player logic."""
    def __init__(self, sprites):
        self.sprites = sprites
        self.name = 'Idle'
        self.index = self.timer = 0
        self.facing = 1

    def tick(self, vx, grounded, direction=0, charge=0, crouch=False, rolling=False, hanging=False):
        if direction:
            self.facing = direction
        elif abs(vx) > 0.1:
            self.facing = 1 if vx > 0 else -1
        speed = abs(vx)
        name = 'Jump' if not grounded else ('Idle' if speed < 0.1 else 'Walk' if speed < 2 else 'Jog' if speed < 4.5 else 'Run')
        if crouch: name = 'Spindash' if charge else 'Crouch'
        elif rolling: name = 'Jump'
        if hanging: name = 'HangGimmick'
        if self.name != name:
            self.name, self.index, self.timer = name, 0, 0
        anim = self.sprites.animations[self.name]
        if not anim.frames:
            raise ValueError('Missing preview animation')
        # RSDK adds speed to a timer and advances when timer > frame duration.
        self.timer += anim.speed
        while self.timer > max(1, anim.frames[self.index].duration):
            self.timer -= max(1, anim.frames[self.index].duration)
            self.index += 1
            if self.index == len(anim.frames):
                self.index = anim.loop

    def draw(self, image, x, feet_y, angle=0, full_rotation=False):
        frame = self.sprites.animations[self.name].frames[self.index]
        sprite = self.sprites.image(frame, self.facing)
        if not sprite.width or not sprite.height:
            return
        px, py = frame.pivot
        # Convert the point sensor to a sprite origin using the outer hitbox.
        bottom = frame.hitboxes[0][3] if frame.hitboxes else 0
        if self.name == 'HangGimmick': bottom = 10
        if self.facing < 0:
            px = -px - sprite.width
        if angle and (full_rotation or abs(angle)<48):
            # Rotate around the contact sensor, not the sprite's bounding box.
            pad = max(64, abs(px)+sprite.width+2, abs(py-bottom)+sprite.height+2)
            canvas = Image.new('RGBA', (2*pad, 2*pad))
            canvas.alpha_composite(sprite, (pad+px, pad-bottom+py))
            canvas = canvas.rotate(-angle*360/256, resample=Image.Resampling.NEAREST)
            image.alpha_composite(canvas, (round(x)-pad, round(feet_y)-pad))
        else:
            image.alpha_composite(sprite, (round(x)+px, round(feet_y)-bottom+py))
