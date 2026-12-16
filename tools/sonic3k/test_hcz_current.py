#!/usr/bin/env python3
"""Validate HCZ original current vectors and preview flood sweep."""
import argparse
import struct
from pathlib import Path
from export_aiz import Pack,Reader
from hcz_current import Currents,IntroFlood


def main(pack):
    c=Currents(pack)
    assert len(c.rows)==16 and c.intro==((638,-32,220),)
    assert c.buttons==[(573,992,1464,1),(574,13424,2042,2)]
    assert {tag:sum(r[6]==tag for r in c.rows) for tag in (1,10,20)}=={1:3,10:8,20:5}
    for row in c.rows:
        slot,x,y,hw,hh,kind,tag,plane,wet,vx,vy=row
        c.reset();assert c.select(x,y+16,0,True) is None
        c.active_tags.add(tag)
        for p in (0,1):
            assert c.select(x,y+16,p,True)==(slot,vx,vy),(slot,p,c.select(x,y+16,p,True))
            assert c.select(x,y+16,p,False)==(slot,vx,vy)
        assert c.select(-1000,-1000,0,True) is None
        if kind==1:assert c.select(x,y+16,0,True,vertical=-1)==(slot,vx,vy-1)
        else:assert c.select(x,y+16,0,True,horizontal=-1)==(slot,-1,vy)
    c.reset();c.observe_button(992,1430);assert not c.active_tags
    c.observe_button(992,1464);assert c.active_tags=={1}
    assert c.select(1168,1456,0,True)==(640,254279/65536,-7864/65536)
    assert c.select(5328,2736,0,True) is None
    print('16 original strengthEX vectors, tag isolation, both planes, steering and entrance button OK')
    f=IntroFlood();f.tick(False);assert not f.columns and f.x==1048
    for _ in range(174):f.tick(True)
    assert f.finished and not f.active and f.columns==set(range(66,153))
    r=Reader(pack.read('Data/Stages/3K_HCZ1/Scene1.bin'),b'SCN\0');r.take(16);r.take(r.u8()+1)
    changed=0
    for _ in range(r.u8()):
        r.u8();name=r.string().rstrip('\0');r.take(2);w,h=r.u16(),r.u16();r.take(4);r.take(r.u16()*6);r.compressed();tiles=struct.unpack('<%dH'%(w*h),r.compressed())
        if name!='FG Low':continue
        for row in range(h):
            for col in range(w):
                value=tiles[row*w+col];new=f.tile(value,col,row)
                expected=value+114 if col in f.columns and 6<=row<=91 and value!=65535 and 86<=(value&255)<=97 else value
                assert new==expected
                changed+=new!=value
    assert changed>0
    f.reset();assert not f.columns and f.tile(86,66,91)==86
    print(f'Intro flood: 87 columns, 174 frames, {changed} original foreground tile substitutions, reset OK')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pack',type=Path)
    main(Pack(p.parse_args().pack))
