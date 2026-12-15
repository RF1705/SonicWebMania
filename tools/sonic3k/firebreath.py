"""Experimental FireBreath encounter, using the local Act 2 placements/sprites."""
import math
from sprite_animation import SpriteFile


class FireBreath:
    # Preview balancing, not recovered original boss constants.
    HIT_POINTS = 6
    HIT_DELAY = 48
    REWARD = 1000

    def __init__(self, pack, placements):
        self.placements = tuple(placements)
        self.sprites = SpriteFile(pack, '3K_AIZ/FireBreath.bin')
        self.reset()

    def reset(self):
        self.active = None
        self.hp = self.HIT_POINTS
        self.age = self.cooldown = self.explosion = 0
        self.defeated = False
        self.touching = False
        self.shots = []
        self.x = self.y = 0
        self.facing = -1

    def tick(self, x, y, attacking, game):
        if game.lives <= 0 or self.defeated:
            if self.explosion: self.explosion -= 1
            return 0
        if self.active is None:
            candidates = [p for p in self.placements if abs(x-p[1]) <= 160 and abs(y-p[2]) <= 100]
            if not candidates: return 0
            self.active = min(candidates, key=lambda p: abs(y-p[2]))
        slot, ox, oy = self.active
        self.age += 1
        self.cooldown = max(0, self.cooldown-1)
        self.x = ox + 40*math.sin(self.age*math.tau/180)
        self.y = oy + 6*math.sin(self.age*math.tau/90)
        self.facing = 1 if x >= self.x else -1
        contact = abs(x-self.x) <= 35 and y >= self.y-24 and y-28 <= self.y+25
        bounce = 0
        if contact:
            if attacking or game.invincible:
                if not self.cooldown and not self.touching:
                    self.hp -= 1
                    self.cooldown = self.HIT_DELAY
                    bounce = -1 if x < self.x else 1
                    if not self.hp:
                        self.defeated = True
                        self.explosion = 48
                        self.shots.clear()
                        game.defeated.add(slot)
                        game.score += self.REWARD
            else:
                game.hurt(-1 if x < self.x else 1)
        self.touching = contact
        if self.defeated: return bounce
        if self.age % 120 == 60 and abs(x-self.x) <= 220:
            self.shots.append([self.x, self.y+18, self.facing*2, -1.5, 0])
        remaining = []
        for sx, sy, vx, vy, age in self.shots:
            sx += vx; sy += vy; vy += .16; age += 1
            if abs(x-sx) <= 14 and y-28 <= sy <= y+4:
                game.hurt(-1 if x < sx else 1)
            elif age < 85:
                remaining.append([sx,sy,vx,vy,age])
        self.shots = remaining
        return bounce

    def draw(self, image, cx, cy):
        if self.active is None: return
        def frame(name,index,x,y,facing=1):
            f=self.sprites.animations[name].frames[index]
            sprite=self.sprites.image(f,facing)
            px,py=f.pivot
            if facing<0: px=-px-sprite.width
            image.alpha_composite(sprite,(round(x)-cx+px,round(y)-cy+py))
        if self.defeated:
            if self.explosion:
                frame('FullExplosion', min(7,(48-self.explosion)//6),self.x,self.y)
            return
        if not self.cooldown or self.cooldown//4%2==0:
            frame('Body',0,self.x,self.y,self.facing)
            frame('ExhaustFlame',self.age//4%2,self.x,self.y,self.facing)
            frame('Hatch',1 if 45<=self.age%120<65 else 0,self.x,self.y,self.facing)
        for x,y,_,_,age in self.shots:
            frame('Bomb',age//4%2,x,y)
