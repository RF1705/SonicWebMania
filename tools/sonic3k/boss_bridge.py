"""Experimental AIZ2 boss bridge: original placements and recovered fall constants."""
from sprite_animation import SpriteFile


class BossBridge:
    INITIAL_DELAY=12
    PROPAGATION=8
    GRAVITY=0x3800/65536

    def __init__(self,pack,flame):
        self.rows=tuple(flame.bridges)
        self.groups={}
        for slot,x,y in flame.placements:
            group=tuple(i for i,(_,bx,by,_) in enumerate(self.rows) if x<=bx<x+192 and abs(by-y)<120)
            if len(group)!=6:raise ValueError('Invalid boss bridge group')
            self.groups[slot]=group
        if len(set(i for group in self.groups.values() for i in group))!=len(self.rows):
            raise ValueError('Invalid boss bridge membership')
        self.sprites=SpriteFile(pack,'3K_AIZ/BossBridge.bin')
        self.clock=0
        self.starts={}
        self.disabled=set()

    def write(self,path):
        # Append to the ordinary platform fixture, preserving existing indices.
        with path.open('a') as f:
            for slot,x,y,_ in self.rows:
                f.write(f'{slot} {x} {y} 0 0 0 -16 -8 16\n')

    def reset(self):
        enabled=sorted(self.disabled)
        self.clock=0;self.starts.clear();self.disabled.clear()
        return enabled

    def ignite(self,slot):
        group=self.groups[slot]
        if any(i in self.starts for i in group):return
        for offset,i in enumerate(group):
            self.starts[i]=self.clock+self.INITIAL_DELAY+offset*self.PROPAGATION

    def tick(self,active,shots):
        self.clock+=1
        # Preview trigger: a downward projectile reaches the active bridge.
        # The original has a separate projectile/state callback for ignition.
        if active is not None:
            slot=active[0];group=self.groups[slot]
            for kind,x,y,*_ in shots:
                if kind=='Down' and any(abs(x-self.rows[i][1])<=16 and abs(y-(self.rows[i][2]-8))<=8 for i in group):
                    self.ignite(slot);break
        changed=sorted(i for i,start in self.starts.items() if self.clock>=start and i not in self.disabled)
        self.disabled.update(changed)
        return changed

    def age(self,i):
        return self.clock-self.starts[i] if i in self.starts else -1

    def displacement(self,i):
        # Euler integration: position += velocity, then velocity += 0x3800.
        age=max(0,self.age(i))
        return self.GRAVITY*age*(age+1)/2

    def draw(self,image,cx,cy):
        def draw(name,index,x,y):
            f=self.sprites.animations[name].frames[index];img=self.sprites.image(f,1)
            image.alpha_composite(img,(round(x)-cx+f.pivot[0],round(y)-cy+f.pivot[1]))
        for i,(_,x,y,kind) in enumerate(self.rows):
            age=self.age(i)
            if age>=72:continue
            y+=self.displacement(i)
            if not (-48<=x-cx<=image.width+48 and -48<=y-cy<=image.height+48):continue
            if kind in (0,1):draw('BridgeEnds',kind,x,y)
            else:draw('Bridge',1,x,y)
            if age>=0:draw('BridgeBurn',age//4%5,x,y)
