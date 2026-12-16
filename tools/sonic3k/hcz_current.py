"""Original HCZ1 current vectors and experimental intro flood tile substitutions."""
import struct
from export_aiz import Reader, md5, words


def scene_rows(pack,folder='3K_HCZ1'):
    r=Reader(pack.read('Data/Stages/'+folder+'/Scene1.bin'),b'SCN\0')
    r.take(16);r.take(r.u8()+1)
    for _ in range(r.u8()):
        r.u8();r.string();r.take(10);r.take(r.u16()*6);r.compressed();r.compressed()
    sizes={0:1,1:2,2:4,3:1,4:2,5:4,6:4,7:4,9:8,10:4,11:4}
    names={h:n for n in ('Current','Button','HCZIntroTunnel') for h in (md5(n),words(md5(n)))}
    result={n:[] for n in names.values()}
    for _ in range(r.u8()):
        key,n=r.take(16),r.u8()
        if not n:raise ValueError('Invalid object schema')
        fields=[(r.take(16),r.u8()) for _ in range(n-1)]
        for _ in range(r.u16()):
            slot,x,y=struct.unpack('<Hii',r.take(10))
            values={k:r.take(r.u16()*2 if t==8 else sizes[t]) for k,t in fields}
            if key in names:result[names[key]].append((slot,x/65536,y/65536,values))
    if r.pos!=len(r.data):raise ValueError('Invalid scene length')
    return result


def raw(values,name):
    k=md5(name)
    return values[k] if k in values else values[words(k)]


def field(values,name):return int.from_bytes(raw(values,name),'little')


class Currents:
    def __init__(self,pack,folder='3K_HCZ1'):
        data=scene_rows(pack,folder);self.rows=[];self.buttons=[]
        self.intro=tuple(row[:3] for row in data['HCZIntroTunnel'])
        for slot,x,y,v in data['Current']:
            if field(v,'filter')!=255:continue
            kind,tag,plane,wet=(field(v,k) for k in ('type','buttonTag','planeFilter','waterOnly'))
            w,h=struct.unpack('<ii',raw(v,'size'))
            vx,vy=struct.unpack('<ii',raw(v,'strengthEX'))
            if kind not in range(4) or w<=0 or h<=0 or plane>4 or wet>1 or not (vx or vy):
                raise ValueError('Unsupported HCZ current')
            self.rows.append((slot,x,y,w/131072,h/131072,kind,tag,plane,bool(wet),vx/65536,vy/65536))
        for slot,x,y,v in data['Button']:
            if field(v,'filter')==255:self.buttons.append((slot,x,y,field(v,'tag')))
        self.reset()

    def reset(self):self.active_tags=set()

    def observe_button(self,x,feet_y):
        # Only the actual entrance button is connected in this preview.
        # Later tag 10/20 linkage has not been recovered.
        for _,bx,by,tag in self.buttons:
            if tag==1 and abs(x-bx)<=16 and abs(feet_y-by)<=12:
                self.active_tags.add(tag)

    def select(self,x,feet_y,plane,underwater,horizontal=0,vertical=0):
        if plane not in (0,1) or horizontal not in (-1,0,1) or vertical not in (-1,0,1):
            raise ValueError('Invalid current input')
        y=feet_y-16
        for slot,cx,cy,hw,hh,kind,tag,p,wet,vx,vy in self.rows:
            if tag and tag not in self.active_tags:continue
            if (p and (p-1)&1!=plane) or (wet and not underwater):continue
            if abs(x-cx)>=hw or abs(y-cy)>=hh:continue
            # Preview uses center contact and first matching scene row.
            # EX vectors are original; steering on the perpendicular axis
            # follows the inspected callbacks in simplified form.
            if kind<2:vy+=vertical
            elif horizontal:vx=float(horizontal)
            return slot,vx,vy
        return None


class IntroFlood:
    """Visual-only sweep based on HCZIntroTunnel callback RVA 0x149790."""
    def __init__(self):self.reset()

    def reset(self):
        self.x=1048;self.active=False;self.finished=False;self.columns=set()

    def tick(self,activated):
        if self.finished:return
        if activated:self.active=True
        if not self.active:return
        self.x+=8
        if self.x>2432:
            self.active=False;self.finished=True;return
        if self.x%16==0:self.columns.add(self.x//16)

    def tile(self,value,col,row):
        # The original edits a selected stage layer; FG Low is used by
        # the preview. Keep flags and apply the transform only once.
        if col in self.columns and 6<=row<=91 and value!=65535 and 86<=(value&255)<=97:
            return value+114
        return value
