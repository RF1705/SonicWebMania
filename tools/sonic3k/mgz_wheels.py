"""Marble Garden wheel-tag links and one-shot platform path preview."""
from dataclasses import dataclass
import math
import struct
from export_aiz import Reader, md5, words


def scene_rows(pack, act, extra_names=()):
    if act not in ('1','2'):raise ValueError('Unsupported MGZ act')
    r=Reader(pack.read('Data/Stages/3K_MGZ/Scene'+act+'.bin'),b'SCN\0')
    r.take(16);r.take(r.u8()+1)
    for _ in range(r.u8()):
        r.u8();r.string();r.take(10);r.take(r.u16()*6);r.compressed();r.compressed()
    sizes={0:1,1:2,2:4,3:1,4:2,5:4,6:4,7:4,9:8,10:4,11:4}
    names={k:n for n in ('Koma','DashWheel','PlatformControl','PlatformNode','Platform',*extra_names) for k in (md5(n),words(md5(n)))}
    rows={}
    for _ in range(r.u8()):
        key,n=r.take(16),r.u8()
        if not n:raise ValueError('Invalid object schema')
        fields=[(r.take(16),r.u8()) for _ in range(n-1)]
        for _ in range(r.u16()):
            slot,x,y=struct.unpack('<Hii',r.take(10))
            values={k:r.take(r.u16()*2 if t==8 else sizes[t]) for k,t in fields}
            if key in names:
                if slot in rows:raise ValueError('Duplicate MGZ slot')
                rows[slot]=(names[key],x/65536,y/65536,values)
    if r.pos!=len(r.data):raise ValueError('Invalid scene length')
    return rows


def field(values,name):
    k=md5(name)
    return int.from_bytes(values[k] if k in values else values[words(k)],'little')


@dataclass(frozen=True)
class Path:
    slot: int
    tag: int
    start: tuple
    end: tuple
    speed: float
    frame: int
    box: tuple

    def position(self,elapsed):
        dx,dy=(b-a for a,b in zip(self.start,self.end))
        distance=max(abs(dx),abs(dy))
        t=min(1,max(0,elapsed)*self.speed/distance)
        return self.start[0]+dx*t,self.start[1]+dy*t


class DashWheels:
    def __init__(self,pack,act):
        from sprite_animation import SpriteFile
        rows=scene_rows(pack,act)
        self.wheels=[];self.paths=[];self.koma=[]
        self.sprites=SpriteFile(pack,'3K_MGZ/Wheel.bin')
        self.platforms=SpriteFile(pack,'3K_MGZ/Platform.bin')
        self.tops=SpriteFile(pack,'3K_MGZ/Koma.bin')
        for slot,(name,x,y,v) in rows.items():
            if field(v,'filter')!=255:continue
            if name=='DashWheel':
                self.wheels.append((slot,x,y,field(v,'tag'),field(v,'direction')))
            elif name=='Koma':self.koma.append((slot,x,y,field(v,'type'),field(v,'direction')))
        tags={w[3] for w in self.wheels}
        if len(tags)!=len(self.wheels):raise ValueError('Duplicate wheel tag')
        for slot,(name,x,y,v) in rows.items():
            if name!='PlatformControl' or field(v,'filter')!=255 or field(v,'buttonTag') not in tags:continue
            if field(v,'type')!=3:raise ValueError('Unsupported wheel control')
            a,b,p=(rows[slot+i] for i in (1,2,3))
            if a[0]!='PlatformNode' or b[0]!='PlatformNode' or p[0]!='Platform' or p[1:3]!=a[1:3] or field(p[3],'type')!=5:
                raise ValueError('Unsupported platform slot sequence')
            speed=field(v,'speed')/4
            frame=field(p[3],'frameID');f=self.platforms.animations['Main'].frames[frame]
            box=f.hitboxes[1]  # Original solid box, used as top support in the probe.
            if not speed or a[1:3]==b[1:3] or box[0]>=box[2]:raise ValueError('Invalid platform path')
            self.paths.append(Path(slot+3,field(v,'buttonTag'),a[1:3],b[1:3],speed,frame,box))
        self.paths.sort(key=lambda p:p.slot)
        if {p.tag for p in self.paths}!=tags:raise ValueError('Unlinked wheel')
        self.reset()

    def reset(self):self.started={};self.clock=0;self.koma_spin={};self.koma_rider=None;self.koma_positions={};self.koma_release=0

    def update_koma_ride(self,x,y,grounded,clock,jump=False):
        """Experimental mount on ground contact; no position snapping."""
        self.clock=clock
        if self.koma_rider is not None:
            slot=self.koma_rider
            self.koma_positions[slot]=(x,y)
            if jump or not grounded:
                self.koma_rider=None
                self.koma_release=clock+20
            return
        if not grounded or jump or clock<self.koma_release:return
        candidates=[]
        for slot,kx,ky,kind,direction in self.koma:
            kx,ky=self.koma_positions.get(slot,(kx,ky))
            if abs(x-kx)<12 and abs(y-ky)<24:
                candidates.append((abs(x-kx)+abs(y-ky),slot))
        if candidates:
            self.koma_rider=min(candidates)[1]
            self.koma_positions[self.koma_rider]=(x,y)
            self.koma_spin[self.koma_rider]=clock

    def observe_koma(self,x,y,rolling,clock):
        """Approximate spin preview when a rolling player contacts a top.

        This is visual state only; it does not attach or move the player.
        """
        self.clock=clock
        for slot,kx,ky,kind,direction in self.koma:
            if rolling and abs(x-kx)<24 and ky-24<y<ky+16:
                self.koma_spin.setdefault(slot,clock)
        self.koma_spin={slot:start for slot,start in self.koma_spin.items() if clock-start<60 or slot==self.koma_rider}

    def koma_frame(self,slot):
        frames=self.tops.animations['Top'].frames
        if slot not in self.koma_spin:return 0
        return ((self.clock-self.koma_spin[slot])//3)%len(frames)

    def observe(self,x,y,rolling,clock):
        self.clock=clock;activated=[]
        if rolling:
            for slot,wx,wy,tag,direction in self.wheels:
                if tag not in self.started and abs(x-wx)<40 and y>wy-32 and y-24<wy+32:
                    self.started[tag]=clock
                    activated.extend(i for i,p in enumerate(self.paths) if p.tag==tag)
        return activated

    def position(self,path):
        return path.position(self.clock-self.started[path.tag]) if path.tag in self.started else path.start

    def write_fixture(self,path):
        path.write_text(''.join(f'{p.slot} {p.start[0]} {p.start[1]} 0 0 0 {p.box[0]} {p.box[1]} {p.box[2]}\n' for p in self.paths))

    def draw(self,image,cx,cy):
        def draw(s,name,index,x,y):
            f=s.animations[name].frames[index];im=s.image(f,1)
            if im.width and im.height and -128<x-cx<image.width+128 and -128<y-cy<image.height+128:
                image.alpha_composite(im,(round(x)-cx+f.pivot[0],round(y)-cy+f.pivot[1]))
        for p in self.paths:draw(self.platforms,'Main',p.frame,*self.position(p))
        for slot,x,y,tag,direction in self.wheels:
            draw(self.sprites,'Wheel',0,x,y)
            angle=(self.clock-self.started[tag])*0.2 if tag in self.started else 0
            for i in range(3):
                a=angle+i*math.tau/3
                draw(self.sprites,'Knob',1,x+20*math.cos(a),y+20*math.sin(a))
        # Pedestal remains at its original placement; the top follows its rider.
        for slot,x,y,kind,direction in self.koma:
            draw(self.tops,'Pedestal',0,x,y)
            draw(self.tops,'Top',self.koma_frame(slot),*self.koma_positions.get(slot,(x,y)))
